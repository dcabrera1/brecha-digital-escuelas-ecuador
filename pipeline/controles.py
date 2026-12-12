"""Ejecuta el soporte y los controles de sql/controles/ (escritos antes del código; aquí no se modifica su lógica).

Cada control devuelve UNA fila: control, esperado, obtenido, ok. Los de severidad `error` con ok = false ponen la corrida en rojo;
los de `aviso` se imprimen y no la detienen. Los controles leen rutas relativas a la raíz (data/plata, data/oro...): para controlar
la carpeta temporal antes de publicar, el soporte se ejecuta con esas dos rutas apuntando a la carpeta de trabajo.
"""
from __future__ import annotations

import re
import textwrap
from pathlib import Path

from .config import CONTROLES, rel

SOPORTE = CONTROLES / "00_soporte_vistas_y_bitacora.sql"
ESTADO = {"fragmentos_ia": False}   # ¿existe la capa para IA en la carpeta que se controla? (si no, CI01 se omite como CS01)
ULTIMO: list[dict] = []   # resultados de la última ejecución (el notebook los muestra como tabla)


def preparar(con, base: Path | None, con_ca10: bool) -> None:
    """Ejecuta el soporte (vistas y bitácora). `base` redirige data/plata y data/oro a la carpeta de trabajo."""
    texto = SOPORTE.read_text(encoding="utf-8")
    texto = re.sub(r"--[^\n]*", "", texto)          # los comentarios del soporte traen «;»
    if base is not None:
        texto = texto.replace("'data/plata/", f"'{rel(base)}/plata/").replace("'data/oro/", f"'{rel(base)}/oro/")
    carpeta = rel(base) + "/oro" if base is not None else "data/oro"
    ESTADO["fragmentos_ia"] = (Path(carpeta) / "fragmentos_ia" / "_delta_log").exists()
    for sentencia in texto.split(";"):
        s = sentencia.strip()
        if not s:
            continue
        if "fragmentos_ia" in s and not ESTADO["fragmentos_ia"]:   # la vista no se puede crear sin la carpeta Delta
            continue
        try:
            con.execute(s)
        except Exception:
            if "cmp_" in s and not con_ca10:   # las vistas de CA10 solo existen cuando --ca10 construyó las carpetas
                continue
            raise


def _severidad(texto: str) -> str:
    m = re.search(r"Severidad: (error|aviso)", texto)
    return m.group(1) if m else "error"


def ejecutar(con, incluir: set[str] | None = None, excluir: set[str] | None = None, log=print) -> list[dict]:
    """Ejecuta los controles 01..16 (menos los excluidos) y devuelve una lista de resultados."""
    resultados = []
    for archivo in sorted(CONTROLES.glob("[0-9][0-9]*_*.sql")):
        prefijo = archivo.name.split("_")[0]
        if prefijo == "00":
            continue
        if (incluir is not None and prefijo not in incluir) or (excluir and prefijo in excluir):
            continue
        texto = archivo.read_text(encoding="utf-8")
        sev = _severidad(texto)
        if prefijo == "15":
            resultados.append({"archivo": archivo.name, "control": "CS01", "esperado": "cuadre Delta ↔ Postgres",
                               "obtenido": "omitido: no hay servicio Postgres adjunto (opcional, pasos 7b-7c)", "ok": True, "sev": "omitido"})
            continue
        if prefijo == "16" and not ESTADO["fragmentos_ia"]:
            resultados.append({"archivo": archivo.name, "control": "CI01", "esperado": "fragmentos con fuente, fecha, versión y cifra = oro",
                               "obtenido": "omitido: no existe la capa oro para IA (opcional +3, ADR-002)", "ok": True, "sev": "omitido"})
            continue
        try:
            fila = con.execute(texto).fetchall()
            if len(fila) != 1 or len(fila[0]) != 4:
                raise ValueError(f"el control debe devolver una fila de 4 columnas y devolvió {len(fila)} filas")
            control, esperado, obtenido, ok = fila[0]
        except Exception as e:  # un control que no se puede evaluar es un control en rojo
            control, esperado, obtenido, ok = archivo.name.split("_")[1].upper(), "-", f"ERROR al ejecutar: {str(e)[:300]}", False
        resultados.append({"archivo": archivo.name, "control": control, "esperado": esperado, "obtenido": obtenido,
                           "ok": bool(ok), "sev": sev})
    ULTIMO[:] = resultados
    return resultados


def imprimir(resultados: list[dict], log=print) -> bool:
    """Imprime la tabla control / esperado / obtenido / ok. Devuelve True si no hay ningún `error` en rojo."""
    log("")
    log(f"{'control':8} {'sev':7} {'ok':5} esperado / obtenido")
    log("-" * 100)
    for r in resultados:
        marca = "OK" if r["ok"] else ("ROJO" if r["sev"] == "error" else "AVISO")
        log(f"{r['control']:8} {r['sev']:7} {marca:5} esperado: " + textwrap.shorten(str(r["esperado"]), 220))
        log(f"{'':22} obtenido: " + textwrap.shorten(str(r["obtenido"]), 300))
    rojos = [r["control"] for r in resultados if not r["ok"] and r["sev"] == "error"]
    avisos = [r["control"] for r in resultados if not r["ok"] and r["sev"] == "aviso"]
    log("-" * 100)
    log(f"controles: {sum(r['ok'] for r in resultados)} ok de {len(resultados)}; "
        f"rojo (error): {rojos or 'ninguno'}; aviso: {avisos or 'ninguno'}")
    return not rojos


def negativos(con, log=print) -> bool:
    """Ejecuta sql/controles/negativos/*.sql: cada uno debe devolver ok = false (demuestra que los controles pueden fallar)."""
    todos = True
    for archivo in sorted((CONTROLES / "negativos").glob("*.sql")):
        control, esperado, obtenido, ok = con.execute(archivo.read_text(encoding="utf-8")).fetchall()[0]
        falla_como_se_espera = not ok
        todos &= falla_como_se_espera
        log(f"{control:14} {'FALLA como se espera' if falla_como_se_espera else 'NO FALLÓ (el control no detecta el lote malo)':42} obtenido: {obtenido}")
    return todos
