"""Pruebas de los controles y de la corrida (no son controles de publicación):
  - negativos_reales(): los archivos SQL REALES de sql/controles/ (sin modificarlos) contra un lote envenenado; deben fallar, y limpios, pasar.
  - atomicidad(): una corrida --incremental real con fallo inyectado deja lo publicado idéntico.
  - viaje_en_el_tiempo(): oro v0 frente a oro v1 (Delta).
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap

import duckdb
from deltalake import DeltaTable

from . import controles
from .config import BITACORA_DB, CONTROLES, DATA, ORO, PLATA, RAIZ, STAGE, conectar, huella


def _control(prefijo: str):
    return next(CONTROLES.glob(f"{prefijo}_*.sql"))


def _ejecutar(con, archivo) -> tuple:
    fila = con.execute(archivo.read_text(encoding="utf-8")).fetchall()
    return fila[0]


# Cada caso: (id, prefijo del control real, qué se envenena, SQL que reemplaza una vista por una tabla = vista real + una fila mala)
# La fila mala es una copia de una fila real con un campo cambiado: el resto de la tabla es lo publicado.
CASOS = [
    ("CA02 clave (año, AMIE) repetida", "02", "oro.hecho_escuela_anio",
     "SELECT * FROM delta_scan('data/oro/hecho_escuela_anio') UNION ALL (SELECT * FROM delta_scan('data/oro/hecho_escuela_anio') LIMIT 1)"),
    ("CQ01 total con separador de miles «1.234»", "14", "bronce.amie_historico",
     "SELECT * FROM read_parquet('data/bronce/amie_historico/*.parquet') UNION ALL "
     "(SELECT * REPLACE ('1.234' AS Total_Estudiantes) FROM read_parquet('data/bronce/amie_historico/*.parquet') LIMIT 1)"),
    ("CA05 grupo de P2 con n < 30", "05", "oro.hecho_evaluacion_grupo",
     "SELECT * FROM delta_scan('data/oro/hecho_evaluacion_grupo') UNION ALL "
     "(SELECT * REPLACE (12 AS n_evaluados, 5 AS n_escuelas) FROM delta_scan('data/oro/hecho_evaluacion_grupo') LIMIT 1)"),
    ("CA05 grupo de P2 con menos de 3 escuelas", "05", "oro.hecho_evaluacion_grupo",
     "SELECT * FROM delta_scan('data/oro/hecho_evaluacion_grupo') UNION ALL "
     "(SELECT * REPLACE (100 AS n_evaluados, 2 AS n_escuelas) FROM delta_scan('data/oro/hecho_evaluacion_grupo') LIMIT 1)"),
]


def negativos_reales(log=print) -> bool:
    """Ejecuta los controles reales (02, 05, 14), tal como están escritos, sobre las vistas de lo publicado (deben dar ok = true)
    y sobre las mismas vistas con UNA tabla envenenada (deben dar ok = false). Todo en memoria: no escribe nada en data/."""
    log("== negativos reales: el archivo SQL del control, sin modificar, contra un lote envenenado")
    todo = True
    # 1) línea base: los tres controles pasan con lo publicado (si no, el negativo no probaría nada)
    con = conectar()
    controles.preparar(con, None, con_ca10=False)
    for prefijo in ("02", "05", "14"):
        control, _, obtenido, ok = _ejecutar(con, _control(prefijo))
        todo &= bool(ok)
        log(f"  base limpia   {control:5} {'ok' if ok else 'ROJO (la base ya falla: prueba inválida)':40} {textwrap.shorten(str(obtenido), 150)}")
    con.close()
    # 2) lote envenenado: una conexión nueva por caso, con la vista reemplazada por una tabla = vista real + fila mala
    for nombre, prefijo, objeto, sql in CASOS:
        con = conectar()
        controles.preparar(con, None, con_ca10=False)
        con.execute(f"DROP VIEW {objeto}")
        con.execute(f"CREATE TABLE {objeto} AS {sql}")
        control, _, obtenido, ok = _ejecutar(con, _control(prefijo))
        con.close()
        falla = not ok
        todo &= falla
        log(f"  {nombre:46} {control:5} {'FALLA como se espera' if falla else 'NO FALLÓ (el control no lo detecta)':36} {textwrap.shorten(str(obtenido), 150)}")
    log("negativos reales: " + ("todos fallan con su lote malo y pasan limpios" if todo else "HAY UN CONTROL QUE NO DETECTA SU LOTE MALO"))
    return todo


# ------------------------------------------------------------------ atomicidad de extremo a extremo
def _estado_publicado() -> dict:
    """Huella (filas, sum(hash)) y versión Delta de cada tabla publicada en data/plata y data/oro."""
    con = conectar()
    estado = {}
    for capa in (PLATA, ORO):
        for carpeta in sorted(p for p in capa.iterdir()):
            if (carpeta / "_delta_log").exists():
                estado[f"{capa.name}/{carpeta.name}"] = (huella(con, f"delta_scan('{carpeta.relative_to(RAIZ).as_posix()}')"),
                                                         DeltaTable(str(carpeta)).version())
            else:   # Parquet (INEVAL, Censo, clasificador): huella sobre todos sus archivos
                patron = carpeta.relative_to(RAIZ).as_posix() + ("/*.parquet" if carpeta.is_dir() else "")
                estado[f"{capa.name}/{carpeta.name}"] = (huella(con, f"read_parquet('{patron}')"), None)
    con.close()
    return estado


def _ultima_corrida() -> tuple[int, str]:
    con = duckdb.connect(str(BITACORA_DB), read_only=True)
    r = con.execute("SELECT corrida_id, corrida_tipo FROM corridas WHERE capa = 'total' ORDER BY corrida_id DESC LIMIT 1").fetchall()[0]
    con.close()
    return int(r[0]), r[1]


def atomicidad(log=print) -> bool:
    """Corre `run.py --incremental` con PF_INYECTAR_FALLO=ca02 (fila duplicada en la carpeta temporal) y comprueba: código de salida != 0,
    corrida `<tipo>_rojo` en la bitácora, huella y versión Delta de lo publicado idénticas y sin carpeta temporal."""
    log("== atomicidad de extremo a extremo (run.py --incremental con fallo inyectado)")
    antes = _estado_publicado()
    id_antes, _ = _ultima_corrida()
    entorno = dict(os.environ, PF_INYECTAR_FALLO="ca02", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--incremental"], cwd=RAIZ, env=entorno,
                       capture_output=True, text=True, encoding="utf-8")
    cola = [l for l in r.stdout.splitlines() if "ROJO" in l or "CA02" in l or "INYECTAR" in l]
    for l in cola[:6]:
        log("    | " + textwrap.shorten(l, 200))
    despues = _estado_publicado()
    id_despues, tipo = _ultima_corrida()
    diferencias = [k for k in antes if antes[k] != despues.get(k)]
    comprobaciones = {
        "salida distinta de 0": r.returncode != 0,
        "bitácora <tipo>_rojo en una corrida nueva": tipo.endswith("_rojo") and id_despues > id_antes,
        "huella y versión Delta de plata y oro idénticas": not diferencias and antes.keys() == despues.keys(),
        "sin carpeta temporal (data/_stage) ni *.old": not STAGE.exists() and not list(DATA.glob("*.old")),
    }
    oro_v = {k: v for k, v in antes.items() if k.startswith("oro/")}
    log(f"  salida del proceso: {r.returncode}; última corrida de la bitácora: {id_despues} ({tipo}); antes era {id_antes}")
    log(f"  huella antes   (oro/hecho_escuela_anio): filas={antes['oro/hecho_escuela_anio'][0][0]}, sum(hash)={antes['oro/hecho_escuela_anio'][0][1]}, "
        f"versión Delta {antes['oro/hecho_escuela_anio'][1]}")
    log(f"  huella después (oro/hecho_escuela_anio): filas={despues['oro/hecho_escuela_anio'][0][0]}, sum(hash)={despues['oro/hecho_escuela_anio'][0][1]}, "
        f"versión Delta {despues['oro/hecho_escuela_anio'][1]}")
    log(f"  versiones Delta de oro antes/después: {({k[4:]: v[1] for k, v in oro_v.items()})} / {({k[4:]: despues[k][1] for k in oro_v})}")
    for nombre, ok in comprobaciones.items():
        log(f"  {'OK  ' if ok else 'FALLA'} {nombre}")
    return all(comprobaciones.values())


# ------------------------------------------------------------------ viaje en el tiempo (opcional Delta, ADR-001)
def viaje_en_el_tiempo(log=print):
    """Compara oro/hecho_escuela_anio en cada versión Delta: % de escuelas con internet y estudiantes sin internet. Devuelve un DataFrame."""
    ruta = ORO / "hecho_escuela_anio"
    ruta_sql = ruta.relative_to(RAIZ).as_posix()
    version_actual = DeltaTable(str(ruta)).version()
    for i, h in enumerate(DeltaTable(str(ruta)).history()):   # la más reciente primero
        log(f"  Delta v{version_actual - i}: {h.get('operation')}")
    con = conectar()
    partes = []
    for v in range(version_actual + 1):
        origen = f"delta_scan('{ruta_sql}', version => {v})"
        partes.append(f"""
            SELECT {v} AS version_oro, anio_lectivo_id, count(*) AS escuelas,
                   round(100.0 * sum(escuela_con_internet) / count(*), 1) AS pct_con_internet,
                   coalesce(sum(total_estudiantes) FILTER (WHERE escuela_con_internet = 0), 0) AS estudiantes_sin_internet
            FROM {origen}
            WHERE anio_lectivo_id IN (2024, (SELECT max(anio_lectivo_id) FROM {origen}))
            GROUP BY anio_lectivo_id""")
    df = con.sql(" UNION ALL ".join(partes) + " ORDER BY version_oro, anio_lectivo_id").df()
    con.close()
    log(df.to_string(index=False))
    return df
