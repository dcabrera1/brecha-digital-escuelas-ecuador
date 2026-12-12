"""Escritura Delta desde Python (DuckDB 2.0.1 solo lee Delta; ADR-001, costo 3) y escritura Parquet con comparación de huella.

Regla común: no se crea una versión (ni un archivo) si el contenido no cambia, para que la 2.ª corrida deje 0 filas tocadas (CA10b).
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import duckdb
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

from .config import TMP_CONV, huella, rel


def existe_delta(ruta: Path) -> bool:
    return (Path(ruta) / "_delta_log").exists()


def _arrow(con: duckdb.DuckDBPyConnection, tabla: str) -> pa.Table:
    return con.sql(f"SELECT * FROM {tabla}").to_arrow_table()


def huella_delta(con, ruta: Path) -> tuple[int, int]:
    return huella(con, f"delta_scan('{rel(ruta)}')") if existe_delta(ruta) else (0, 0)


def _diferencia(con, a: str, b: str) -> int:
    """Filas de `a` que no están en `b` (comparación por fila completa)."""
    return int(con.execute(f"SELECT count(*) FROM (SELECT * FROM {a} EXCEPT ALL SELECT * FROM {b})").fetchall()[0][0])


def reemplazar_delta(con, tabla_etl: str, ruta: Path) -> dict:
    """Escribe la tabla en `ruta` solo si cambió (una versión nueva por corrida con cambios). Devuelve las métricas."""
    ruta = Path(ruta)
    datos = _arrow(con, tabla_etl)
    if not existe_delta(ruta):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        write_deltalake(str(ruta), datos, mode="overwrite")
        return {"insertadas": datos.num_rows, "actualizadas": 0, "cambio": True}
    # Se escribe primero a un temporal para comparar con lo que hay (mismos tipos de ambos lados)
    tmp = TMP_CONV / ("cmp_" + ruta.name)
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    write_deltalake(str(tmp), datos, mode="overwrite")
    nuevo, viejo = f"delta_scan('{rel(tmp)}')", f"delta_scan('{rel(ruta)}')"
    if huella(con, nuevo) == huella(con, viejo):
        shutil.rmtree(tmp, ignore_errors=True)
        return {"insertadas": 0, "actualizadas": 0, "cambio": False}
    ins, quitadas = _diferencia(con, nuevo, viejo), _diferencia(con, viejo, nuevo)
    shutil.rmtree(tmp, ignore_errors=True)
    write_deltalake(str(ruta), datos, mode="overwrite", schema_mode="overwrite")   # versión nueva con la historia previa
    return {"insertadas": ins, "actualizadas": quitadas, "cambio": True}


def merge_delta(con, tabla_etl: str, ruta: Path, claves: list[str], anios: list[int] | None) -> dict:
    """MERGE por clave. UPDATE solo si algún valor es distinto (R2 del ADR-001); INSERT de las claves nuevas;
    DELETE de las filas del alcance que ya no vienen en la fuente (alcance = los años dados, o toda la tabla si `anios` es None).
    En `actualizadas` se cuentan las filas modificadas y las borradas."""
    ruta = Path(ruta)
    datos = _arrow(con, tabla_etl)
    if not existe_delta(ruta):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        write_deltalake(str(ruta), datos, mode="overwrite")
        return {"insertadas": datos.num_rows, "actualizadas": 0, "cambio": True}
    columnas = datos.column_names
    otras = [c for c in columnas if c not in claves]
    union = " AND ".join(f"t.{k} = s.{k}" for k in claves)
    m = DeltaTable(str(ruta)).merge(source=datos, predicate=union, source_alias="s", target_alias="t")
    if otras:
        distinto = " OR ".join(f"(t.{c} IS DISTINCT FROM s.{c})" for c in otras)
        m = m.when_matched_update(updates={c: f"s.{c}" for c in columnas}, predicate=distinto)
    m = m.when_not_matched_insert(updates={c: f"s.{c}" for c in columnas})
    if anios is None:
        m = m.when_not_matched_by_source_delete()
    else:
        lista = ", ".join(str(int(a)) for a in anios)
        m = m.when_not_matched_by_source_delete(predicate=f"t.anio_lectivo_id IN ({lista})")
    r = m.execute()
    ins, act, bor = r["num_target_rows_inserted"], r["num_target_rows_updated"], r["num_target_rows_deleted"]
    return {"insertadas": ins, "actualizadas": act + bor, "cambio": bool(ins or act or bor)}


def reemplazar_parquet(con, tabla_etl: str, destino: Path) -> dict:
    """Escribe un Parquet (una unidad: un ciclo) solo si su contenido cambió; reemplazo atómico con os.replace."""
    destino = Path(destino)
    if destino.exists():
        viejo = f"read_parquet('{rel(destino)}')"
        if huella(con, tabla_etl) == huella(con, viejo):
            return {"insertadas": 0, "actualizadas": 0, "cambio": False}
        ins, quitadas = _diferencia(con, tabla_etl, viejo), _diferencia(con, viejo, tabla_etl)
    else:
        ins, quitadas = int(con.execute(f"SELECT count(*) FROM {tabla_etl}").fetchall()[0][0]), 0
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".parcial")
    con.execute(f"COPY (SELECT * FROM {tabla_etl}) TO '{rel(tmp)}' (FORMAT parquet, COMPRESSION zstd)")
    os.replace(tmp, destino)
    return {"insertadas": ins, "actualizadas": quitadas, "cambio": True}
