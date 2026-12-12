"""Plata y oro: orquesta los SQL numerados de sql/etl y sql/scd; la lógica de datos vive en el SQL.

Cada capa lee solo la anterior: plata lee bronce, oro lee plata (vistas `src.*`). Una «carpeta de trabajo» (`Contexto.base`)
contiene plata/ y oro/; en la corrida principal es una carpeta temporal que se publica al final (atomicidad).
"""
from __future__ import annotations

import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from deltalake import DeltaTable

from . import delta_io
from .config import BRONCE, ErrorDeContrato, ejecutar_sql, huella, lista_sql, rel

ORO_TABLAS = ["dim_escuela", "dim_canton", "dim_anio_lectivo", "dim_subnivel", "dim_perfil_escuela",
              "hecho_escuela_anio", "hecho_evaluacion_grupo", "hecho_censo_canton", "resumen_supresion_p2"]
ORO_IA = "fragmentos_ia"   # capa oro para IA (ADR-002): se genera después de las tablas de ORO_TABLAS, solo desde ellas


@dataclass
class Contexto:
    base: Path              # contiene plata/ y oro/
    bronce_amie: Path       # carpeta de Parquet de AMIE (un archivo por año)
    bronce_ineval: Path     # carpeta de Parquet de INEVAL (un archivo por ciclo)
    bronce_comun: Path = BRONCE   # Censo y clasificador: se leen siempre de data/bronce
    principal: bool = True  # False en las carpetas de prueba de CA10 (su bronce es una copia por años)
    hasta_amie: int | None = None    # tope de año lectivo de AMIE que se carga (carga inicial parcial: run.py --completa --hasta)
    hasta_ineval: int | None = None  # tope de ciclo de INEVAL que se carga

    @property
    def plata(self) -> Path:
        return self.base / "plata"

    @property
    def oro(self) -> Path:
        return self.base / "oro"


def anios(carpeta: Path, prefijo: str) -> list[int]:
    return sorted(int(p.stem.split("_")[-1]) for p in Path(carpeta).glob(f"{prefijo}*.parquet"))


# ------------------------------------------------------------------ huellas de todas las tablas (bitácora)
def _tablas(ctx: Contexto) -> list[tuple[str, str, str]]:
    """(capa, tabla, expresión FROM). La expresión es None si la tabla aún no existe."""
    t = [("bronce", "amie_historico", f"read_parquet('{rel(ctx.bronce_amie)}/*.parquet')"),
         ("bronce", "ineval", f"read_parquet('{rel(ctx.bronce_ineval)}/*.parquet')")]
    if ctx.principal:
        t += [("bronce", "censo_poblacion", f"read_parquet('{rel(ctx.bronce_comun)}/censo_poblacion/*.parquet')"),
              ("bronce", "clasificador", f"read_parquet('{rel(ctx.bronce_comun)}/dpa/*.parquet')")]
    p = rel(ctx.plata)
    t += [("plata", "amie_escuela_anio", f"delta_scan('{p}/amie_escuela_anio')"),
          ("plata", "amie_cuarentena", f"delta_scan('{p}/amie_cuarentena')"),
          ("plata", "ineval_estudiante", f"read_parquet('{p}/ineval_estudiante/*.parquet')"),
          ("plata", "ineval_escuela_grado", f"read_parquet('{p}/ineval_escuela_grado/*.parquet')"),
          ("plata", "censo_canton", f"read_parquet('{p}/censo_canton.parquet')"),
          ("plata", "clasificador_canton", f"read_parquet('{p}/clasificador_canton.parquet')")]
    t += [("oro", n, f"delta_scan('{rel(ctx.oro)}/{n}')") for n in ORO_TABLAS + ([ORO_IA] if ctx.principal else [])]
    return t


def _existe(origen: str) -> bool:
    m = re.search(r"'([^']+)'", origen)
    ruta = Path(m.group(1))
    if origen.startswith("delta_scan"):
        return (ruta / "_delta_log").exists()
    if "*" in ruta.name:
        return any(ruta.parent.glob(ruta.name))
    return ruta.exists()


def snapshot(con, ctx: Contexto) -> dict[tuple[str, str], tuple[int, int]]:
    """Huella (count(*), sum(hash(t))) de cada tabla existente; (0, 0) si aún no existe."""
    s = {}
    for capa, tabla, origen in _tablas(ctx):
        s[(capa, tabla)] = huella(con, origen) if _existe(origen) else (0, 0)
    return s


# ------------------------------------------------------------------ guardas: el contrato roto detiene la corrida
def _guardas(con, archivo: str) -> None:
    malas = [(g, n) for g, n in ejecutar_sql(con, archivo).fetchall() if n]
    if malas:
        detalle = "; ".join(f"{g} = {n}" for g, n in malas)
        raise ErrorDeContrato(f"{archivo}: el contrato se rompe y la corrida se detiene (no se publica nada): {detalle}")


def _metricas(acum: dict, clave: tuple[str, str], r: dict, seg: float) -> None:
    a = acum.setdefault(clave, {"insertadas": 0, "actualizadas": 0, "segundos": 0.0})
    a["insertadas"] += r["insertadas"]
    a["actualizadas"] += r["actualizadas"]
    a["segundos"] += seg


# ------------------------------------------------------------------ construcción
def construir(con, ctx: Contexto, modo: str, log=print) -> dict[tuple[str, str], dict]:
    """Construye plata y oro dentro de ctx.base. modo = 'completa' (todo lo que hay en bronce) o 'incremental'
    (años o ciclos que faltan en plata, más el último ya cargado, que se vuelve a fusionar para ver si cambió).
    Devuelve {(capa, tabla): {insertadas, actualizadas, segundos}}."""
    if modo not in ("completa", "incremental"):
        raise ValueError(modo)
    con.execute("CREATE SCHEMA IF NOT EXISTS etl; CREATE SCHEMA IF NOT EXISTS src;")
    met: dict = {}
    ctx.plata.mkdir(parents=True, exist_ok=True)
    ctx.oro.mkdir(parents=True, exist_ok=True)

    # ---- plata AMIE (Delta, MERGE)
    t0 = time.time()
    bronce = [a for a in anios(ctx.bronce_amie, "amie_") if ctx.hasta_amie is None or a <= ctx.hasta_amie]
    if not bronce:
        raise ErrorDeContrato("bronce de AMIE vacío: nada que cargar")
    ruta_amie = ctx.plata / "amie_escuela_anio"
    if modo == "incremental":
        if not delta_io.existe_delta(ruta_amie):
            raise ErrorDeContrato("no hay plata publicada: ejecute primero run.py --completa")
        en_plata = [int(r[0]) for r in con.execute(
            f"SELECT DISTINCT anio_lectivo_id FROM delta_scan('{rel(ruta_amie)}')").fetchall()]
        objetivo = sorted((set(bronce) - set(en_plata)) | {max(en_plata)})
    else:
        objetivo = bronce
    log(f"  plata AMIE ({modo}): años {objetivo[0]}..{objetivo[-1]} ({len(objetivo)} de {len(bronce)} en bronce)")
    ejecutar_sql(con, "etl/10_plata_amie_tipada.sql", ARCHIVOS=lista_sql([ctx.bronce_amie / f"amie_{a}.parquet" for a in objetivo]))
    ejecutar_sql(con, "etl/11_plata_amie_cuarentena.sql")
    _guardas(con, "etl/12_guardas_plata_amie.sql")
    alcance = None if modo == "completa" else objetivo
    r = delta_io.merge_delta(con, "etl.amie_plata_nueva", ruta_amie, ["anio_lectivo_id", "amie"], alcance)
    _metricas(met, ("plata", "amie_escuela_anio"), r, time.time() - t0)
    t0 = time.time()
    r = delta_io.merge_delta(con, "etl.amie_cuarentena_nueva", ctx.plata / "amie_cuarentena",
                             ["anio_lectivo_id", "amie", "huella_fila"], alcance)
    _metricas(met, ("plata", "amie_cuarentena"), r, time.time() - t0)
    cuarentena = con.execute("SELECT count(*), count(DISTINCT (anio_lectivo_id, amie)) FROM etl.amie_cuarentena_nueva").fetchall()[0]
    if cuarentena[0]:
        log(f"  AVISO cuarentena D4: {cuarentena[0]} filas ({cuarentena[1]} claves) en los años cargados; quedan fuera del hecho")

    # ---- plata INEVAL (Parquet por ciclo)
    t0 = time.time()
    ciclos = [c for c in anios(ctx.bronce_ineval, "ineval_") if ctx.hasta_ineval is None or c <= ctx.hasta_ineval]
    d_est, d_cel = ctx.plata / "ineval_estudiante", ctx.plata / "ineval_escuela_grado"
    existentes = anios(d_est, "ineval_estudiante_")
    if modo == "incremental" and existentes:
        objetivo_c = sorted((set(ciclos) - set(existentes)) | {max(existentes)})
    else:
        objetivo_c = ciclos
    log(f"  plata INEVAL ({modo}): ciclos {objetivo_c}")
    for y in objetivo_c:
        ejecutar_sql(con, "etl/20_plata_ineval_estudiante.sql", ARCHIVO=f"'{rel(ctx.bronce_ineval / f'ineval_{y}.parquet')}'")
        ejecutar_sql(con, "etl/21_plata_ineval_escuela_grado.sql")
        _guardas(con, "etl/22_guardas_plata_ineval.sql")
        r1 = delta_io.reemplazar_parquet(con, "etl.ineval_est", d_est / f"ineval_estudiante_{y}.parquet")
        _metricas(met, ("plata", "ineval_estudiante"), r1, 0.0)
        r2 = delta_io.reemplazar_parquet(con, "etl.ineval_celdas", d_cel / f"ineval_escuela_grado_{y}.parquet")
        _metricas(met, ("plata", "ineval_escuela_grado"), r2, 0.0)
    for carpeta, prefijo in ((d_est, "ineval_estudiante_"), (d_cel, "ineval_escuela_grado_")):
        if modo == "completa":   # ciclos de plata que ya no están en bronce
            for y in set(anios(carpeta, prefijo)) - set(ciclos):
                (carpeta / f"{prefijo}{y}.parquet").unlink()
    for clave in (("plata", "ineval_estudiante"), ("plata", "ineval_escuela_grado")):
        met.setdefault(clave, {"insertadas": 0, "actualizadas": 0, "segundos": 0.0})["segundos"] += (time.time() - t0) / 2

    # ---- plata Censo y clasificador (fuentes únicas: se reconstruyen en la carga completa o si faltan)
    for nombre, sql, origen, destino in (
            ("censo_canton", "etl/30_plata_censo_canton.sql", ctx.bronce_comun / "censo_poblacion" / "censo_poblacion.parquet",
             ctx.plata / "censo_canton.parquet"),
            ("clasificador_canton", "etl/31_plata_clasificador_canton.sql", ctx.bronce_comun / "dpa" / "clasificador_2024.parquet",
             ctx.plata / "clasificador_canton.parquet")):
        if modo == "completa" or not destino.exists():
            t0 = time.time()
            ejecutar_sql(con, sql, ARCHIVO=f"'{rel(origen)}'")
            _metricas(met, ("plata", nombre), delta_io.reemplazar_parquet(con, f"etl.{nombre}", destino), time.time() - t0)
        else:
            met.setdefault(("plata", nombre), {"insertadas": 0, "actualizadas": 0, "segundos": 0.0})

    # ---- oro: solo desde plata (vistas src.*)
    t0 = time.time()
    ejecutar_sql(con, "etl/40_vistas_plata.sql", PLATA=rel(ctx.plata))
    ejecutar_sql(con, "etl/50_oro_dimensiones.sql")
    ejecutar_sql(con, "scd/10_dim_escuela.sql")
    ejecutar_sql(con, "etl/60_oro_hechos.sql")
    _guardas(con, "etl/70_guardas_oro.sql")
    t_sql = time.time() - t0
    for nombre in ORO_TABLAS:
        t1 = time.time()
        r = delta_io.reemplazar_delta(con, f"etl.{nombre}", ctx.oro / nombre)
        _metricas(met, ("oro", nombre), r, time.time() - t1 + t_sql / len(ORO_TABLAS))
    todas = list(ORO_TABLAS)
    if ctx.principal:
        _fragmentos_ia(con, ctx, met)
        todas.append(ORO_IA)
    cambios = [n for n in todas if met[("oro", n)]["insertadas"] or met[("oro", n)]["actualizadas"]]
    log(f"  oro: {len(cambios)} de {len(todas)} tablas con versión nueva" + (f" ({', '.join(cambios)})" if cambios else ""))
    return met


def _fragmentos_ia(con, ctx: Contexto, met: dict) -> None:
    """Capa oro para IA (ADR-002): lee SOLO las tablas oro recién escritas en la carpeta de trabajo (vistas `oro.*`), las cita con
    la versión Delta leída y escribe fragmentos_ia como una tabla oro más (versión nueva solo si cambia la huella)."""
    t0 = time.time()
    con.execute("CREATE SCHEMA IF NOT EXISTS oro")
    for n in ORO_TABLAS:
        con.execute(f"CREATE OR REPLACE VIEW oro.{n} AS SELECT * FROM delta_scan('{rel(ctx.oro / n)}')")
    v = {n: DeltaTable(str(ctx.oro / n)).version() for n in ("hecho_escuela_anio", "hecho_evaluacion_grupo", "hecho_censo_canton")}
    ejecutar_sql(con, "etl/80_oro_fragmentos_ia.sql", V_ESCUELA=v["hecho_escuela_anio"], V_GRUPO=v["hecho_evaluacion_grupo"],
                 V_CENSO=v["hecho_censo_canton"])
    _guardas(con, "etl/81_guardas_fragmentos_ia.sql")
    t_sql = time.time() - t0
    r = delta_io.reemplazar_delta(con, f"etl.{ORO_IA}", ctx.oro / ORO_IA)
    _metricas(met, ("oro", ORO_IA), r, t_sql)


# ------------------------------------------------------------------ carpetas de prueba de CA10: bronce por años
def sincronizar_bronce(origen: Contexto, destino: Contexto, hasta_amie: int | None, hasta_ineval: int | None) -> None:
    """Copia a la carpeta de prueba los Parquet de bronce hasta un año (solo agrega; no reescribe lo ya copiado)."""
    for carpeta_o, carpeta_d, prefijo, tope in ((origen.bronce_amie, destino.bronce_amie, "amie_", hasta_amie),
                                                (origen.bronce_ineval, destino.bronce_ineval, "ineval_", hasta_ineval)):
        carpeta_d.mkdir(parents=True, exist_ok=True)
        for y in anios(carpeta_o, prefijo):
            if (tope is None or y <= tope) and not (carpeta_d / f"{prefijo}{y}.parquet").exists():
                shutil.copy2(carpeta_o / f"{prefijo}{y}.parquet", carpeta_d / f"{prefijo}{y}.parquet")
