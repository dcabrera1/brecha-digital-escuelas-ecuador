"""Modos de run.py: --completa, --incremental y --ca10. Atomicidad: se construye en una carpeta temporal, se controla y
solo entonces se publica; si un control `error` falla, la salida es distinta de 0 y lo publicado queda como estaba."""
from __future__ import annotations

import os
import shutil
import time
import traceback
from datetime import datetime
from pathlib import Path

from . import bitacora, capas, controles, landing
from .config import BRONCE, CA10, DATA, ORO, PLATA, STAGE, ErrorDeContrato, conectar, rel


def _hhmm(s: float) -> str:
    return f"{s:,.1f} s"


def recuperar_publicacion() -> None:
    """Si una publicación anterior se interrumpió entre los dos renombrados, devuelve lo publicado a su sitio."""
    for capa in ("plata", "oro"):
        viejo, destino = DATA / f"{capa}.old", DATA / capa
        if viejo.exists() and not destino.exists():
            os.rename(viejo, destino)
        elif viejo.exists():
            shutil.rmtree(viejo, ignore_errors=True)


def publicar(stage: Path) -> None:
    """Reemplaza data/plata y data/oro por lo construido en la carpeta temporal (renombrado de carpeta, no copia)."""
    for capa in ("plata", "oro"):
        origen, destino, viejo = stage / capa, DATA / capa, DATA / f"{capa}.old"
        if not origen.exists():
            continue
        shutil.rmtree(viejo, ignore_errors=True)
        if destino.exists():
            os.rename(destino, viejo)
        os.rename(origen, destino)
        shutil.rmtree(viejo, ignore_errors=True)
    shutil.rmtree(stage, ignore_errors=True)


def _filas_bitacora(antes: dict, despues: dict, met: dict, extra_segundos: dict | None = None) -> list[dict]:
    filas = []
    for (capa, tabla), (fd, hd) in despues.items():
        fa, ha = antes.get((capa, tabla), (0, 0))
        m = met.get((capa, tabla))
        if capa == "bronce":   # bronce solo agrega: lo insertado es la diferencia de filas
            m = {"insertadas": max(fd - fa, 0), "actualizadas": 0, "segundos": (extra_segundos or {}).get(tabla)}
        filas.append({"capa": capa, "tabla": tabla, "filas_antes": fa, "huella_antes": ha, "filas_despues": fd,
                       "huella_despues": hd, "insertadas": (m or {}).get("insertadas", 0),
                       "actualizadas": (m or {}).get("actualizadas", 0),
                       "segundos": round((m or {}).get("segundos") or 0.0, 3)})
    return filas


def _una_corrida(con, ctx, modo: str, tipo: str, antes_bronce_snapshot=None, conversion=None, preparar_bronce=None, log=print):
    """Construye una corrida sobre `ctx`, registra su bitácora y devuelve (corrida_id, segundos, resumen)."""
    inicio = datetime.now()
    t0 = time.time()
    antes = capas.snapshot(con, ctx)
    if antes_bronce_snapshot:
        antes.update({k: v for k, v in antes_bronce_snapshot.items() if k[0] == "bronce"})
    seg_bronce = {}
    if preparar_bronce:
        t1 = time.time()
        preparar_bronce()
        seg_bronce = {"amie_historico": time.time() - t1}
    met = capas.construir(con, ctx, modo, log=log)
    despues = capas.snapshot(con, ctx)
    segundos = time.time() - t0
    fin = datetime.now()
    filas = _filas_bitacora(antes, despues, met, seg_bronce)
    return inicio, fin, segundos, filas


def _tipo_incremental(con, filas: list[dict]) -> str:
    """'incremental_2' = repetición del incremento sin cambios, detrás de otra corrida incremental."""
    cambios = sum((f["insertadas"] or 0) + (f["actualizadas"] or 0) for f in filas)
    anterior = bitacora.tipo_anterior(con)
    return "incremental_2" if (anterior in ("incremental", "incremental_2") and cambios == 0) else "incremental"


def _inyectar_fallo(stage: Path) -> None:
    """Solo para la prueba de atomicidad (run.py --atomicidad): con PF_INYECTAR_FALLO=ca02 agrega a la carpeta TEMPORAL una fila
    duplicada del hecho, de modo que el control CA02 real la detecte y la corrida salga en rojo. Nunca toca lo publicado."""
    if os.environ.get("PF_INYECTAR_FALLO", "").lower() != "ca02":
        return
    from deltalake import DeltaTable, write_deltalake
    ruta = str(stage / "oro" / "hecho_escuela_anio")
    fila = DeltaTable(ruta).to_pyarrow_dataset().head(1)
    write_deltalake(ruta, fila, mode="append")
    print("  [PF_INYECTAR_FALLO=ca02] fila duplicada agregada a la carpeta temporal (no a lo publicado)")


def correr_principal(modo: str, hasta: int | None = None) -> int:
    """--completa (desde Landing) o --incremental sobre data/. Devuelve el código de salida.
    `hasta` (solo con --completa): carga inicial parcial, AMIE hasta ese año lectivo e INEVAL hasta el ciclo anterior; sirve para que
    lo publicado tenga historia real (oro v0 = hasta 2024-25, v1 = tras el incremento). Parte de un data/ sin plata ni oro."""
    t_inicio = time.time()
    recuperar_publicacion()
    if hasta is not None:
        if modo != "completa":
            print("ROJO: --hasta solo se combina con --completa")
            return 2
        if (PLATA).exists() or (ORO).exists():
            print("ROJO: --hasta parte de un data/ sin plata ni oro (son derivados: borre data/plata y data/oro; bronce y Landing no se tocan)")
            return 2
    con = conectar()
    bitacora.adjuntar(con)
    shutil.rmtree(STAGE, ignore_errors=True)
    corridas: list[int] = []
    try:
        if modo == "incremental" and not (PLATA / "amie_escuela_anio" / "_delta_log").exists():
            raise ErrorDeContrato("no hay nada publicado: ejecute primero run.py --completa")
        # carpeta temporal = copia de lo publicado (conserva las versiones de Delta); si no hay nada, parte vacía
        for capa in ("plata", "oro"):
            if (DATA / capa).exists():
                shutil.copytree(DATA / capa, STAGE / capa)
        ctx = capas.Contexto(base=STAGE, bronce_amie=BRONCE / "amie_historico", bronce_ineval=BRONCE / "ineval",
                             hasta_amie=hasta, hasta_ineval=None if hasta is None else hasta - 1)
        antes_bronce = capas.snapshot(con, ctx)           # bronce antes de convertir Landing (lo nuevo cuenta como insertado)
        print(f"== run.py --{modo}: Landing -> bronce (conversión por SHA-256) -> plata -> oro")
        t1 = time.time()
        conv = landing.convertir_todo(con)
        seg_conv = time.time() - t1
        hechas = [k for k, v in conv.items() if v]
        print(f"  conversión de Landing: {hechas or 'nada nuevo (las huellas no cambiaron)'} en {_hhmm(seg_conv)}")
        for k, v in conv.items():
            for item in (v if isinstance(v, list) else [v] if v else []):
                print(f"    {k}: {item}")
        inicio, fin, seg, filas = _una_corrida(con, ctx, modo, modo, antes_bronce_snapshot=antes_bronce)
        seg = time.time() - t_inicio     # el total de la corrida incluye la conversión de Landing (CA11: «desde Landing»)
        tipo = ("completa_parcial" if hasta is not None else "completa") if modo == "completa" else _tipo_incremental(con, filas)
        cid = bitacora.siguiente_id(con)
        bitacora.registrar(con, cid, tipo, filas, inicio, fin, seg)
        if conv.get("amie"):
            con.execute("INSERT INTO bitacora.corridas VALUES (?,?,?,?,NULL,NULL,NULL,NULL,NULL,NULL,?,?,?)",
                        [cid, tipo, "conversion", "xlsx_amie", conv["amie"]["segundos"], inicio, fin])
        corridas.append(cid)
        print(f"  corrida {cid} ({tipo}): {_hhmm(seg)} sin contar los controles")
        cambios = [(f["capa"], f["tabla"], f["insertadas"], f["actualizadas"]) for f in filas if f["insertadas"] or f["actualizadas"]]
        print(f"  tablas con filas insertadas/actualizadas: {len(cambios)} de {len(filas)}")
        _inyectar_fallo(STAGE)
        if hasta is not None:
            # Los controles 01-15 describen el estado final (338 813 filas, 4 039 650 estudiantes 2025-26...): sobre una carga parcial
            # fallarían por diseño. Aquí rigen las guardas de cada capa (ya corrieron); los controles se evalúan tras el incremento.
            print(f"  carga parcial hasta {hasta}: controles 01-15 omitidos; se evalúan en la corrida --incremental que sigue")
            ok = True
        else:
            # controles sobre la carpeta temporal, antes de publicar
            controles.preparar(con, STAGE, con_ca10=False)
            excluir = {"10", "11", "15"} | (set() if tipo == "incremental_2" else {"10b"})
            res = controles.ejecutar(con, excluir=excluir)
            ok = controles.imprimir(res)
    except (ErrorDeContrato, Exception) as e:
        print(f"\nROJO: la corrida se detuvo y NO se publicó nada ({type(e).__name__}): {e}")
        if not isinstance(e, ErrorDeContrato):
            traceback.print_exc()
        con.close()
        shutil.rmtree(STAGE, ignore_errors=True)
        if corridas:
            bitacora.marcar_en_rojo(corridas[0])
        return 2
    con.close()
    if not ok:
        print("\nROJO: un control con severidad error falló; lo publicado en data/plata y data/oro queda como estaba.")
        shutil.rmtree(STAGE, ignore_errors=True)
        bitacora.marcar_en_rojo(corridas[0])
        return 1
    publicar(STAGE)
    print(f"\nVERDE: publicado en data/plata y data/oro. Tiempo total (con controles): {_hhmm(time.time() - t_inicio)}")
    return 0


def correr_ca10() -> int:
    """--ca10: carga completa vs (hasta 2024-25 + incremento 2025-26) en data/ca10/{completa,incremental} y los controles 00-15."""
    t_inicio = time.time()
    recuperar_publicacion()
    if not (ORO / "hecho_escuela_anio" / "_delta_log").exists():
        print("ROJO: --ca10 compara contra lo publicado: ejecute primero run.py --completa")
        return 2
    con = conectar()
    bitacora.adjuntar(con)
    principal = capas.Contexto(base=DATA, bronce_amie=BRONCE / "amie_historico", bronce_ineval=BRONCE / "ineval")
    corridas: list[int] = []
    try:
        shutil.rmtree(CA10, ignore_errors=True)
        ctx_c = capas.Contexto(base=CA10 / "completa", bronce_amie=CA10 / "completa/bronce/amie_historico",
                               bronce_ineval=CA10 / "completa/bronce/ineval", principal=False)
        ctx_i = capas.Contexto(base=CA10 / "incremental", bronce_amie=CA10 / "incremental/bronce/amie_historico",
                               bronce_ineval=CA10 / "incremental/bronce/ineval", principal=False)
        pasos = [
            ("completa (todo)", ctx_c, "completa", "ca10_completa", None, None),
            ("incremental: carga inicial hasta 2024-25", ctx_i, "completa", "ca10_inicial", 2024, 2023),
            ("incremental: incremento 2025-26 (INEVAL 2024-25)", ctx_i, "incremental", "incremental", 2025, 2024),
            ("incremental: repetición sin cambios", ctx_i, "incremental", "incremental_2", 2025, 2024)]
        for nombre, ctx, modo, tipo, h_amie, h_ineval in pasos:
            print(f"== ca10 · {nombre}")
            inicio, fin, seg, filas = _una_corrida(
                con, ctx, modo, tipo,
                preparar_bronce=lambda c=ctx, a=h_amie, i=h_ineval: capas.sincronizar_bronce(principal, c, a, i))
            cid = bitacora.siguiente_id(con)
            bitacora.registrar(con, cid, tipo, filas, inicio, fin, seg)
            corridas.append(cid)
            cambios = sum((f["insertadas"] or 0) + (f["actualizadas"] or 0) for f in filas)
            print(f"  corrida {cid} ({tipo}): {_hhmm(seg)}; filas insertadas+actualizadas: {cambios}")
        controles.preparar(con, None, con_ca10=True)
        res = controles.ejecutar(con)
        ok = controles.imprimir(res)
    except Exception as e:
        print(f"\nROJO: --ca10 se detuvo ({type(e).__name__}): {e}")
        traceback.print_exc()
        con.close()
        for cid in corridas:
            bitacora.marcar_en_rojo(cid)
        return 2
    con.close()
    if not ok:
        for cid in corridas:
            bitacora.marcar_en_rojo(cid)
        print("\nROJO: un control con severidad error falló (lo publicado en data/oro no se tocó: --ca10 solo escribe en data/ca10).")
        return 1
    print(f"\nVERDE: CA10 y el resto de controles. Tiempo total: {_hhmm(time.time() - t_inicio)}")
    return 0
