"""Rutas, límites de memoria y utilidades comunes (conexión DuckDB, SQL con parámetros, huellas)."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
DATA = RAIZ / "data"
LANDING = DATA / "landing"
BRONCE = DATA / "bronce"
PLATA = DATA / "plata"
ORO = DATA / "oro"
CONTROL = DATA / "control"
CA10 = DATA / "ca10"
STAGE = DATA / "_stage"          # carpeta temporal: se construye aquí y se publica al final
TMP_CONV = DATA / "_tmp_conv"    # conversiones en curso (se renombran a bronce al terminar)
SQL = RAIZ / "sql"
CONTROLES = SQL / "controles"
BITACORA_DB = CONTROL / "bitacora.duckdb"

# Equipo de 8 GB: límites de DuckDB (se pueden cambiar con variables de entorno)
MEMORY_LIMIT = os.environ.get("PF_MEMORY_LIMIT", "1.5GB")
THREADS = int(os.environ.get("PF_THREADS", "2"))
TEMP_DIR = Path(os.environ.get("PF_TEMP_DIR", str(DATA / "_tmp_duckdb")))


class ErrorDeContrato(RuntimeError):
    """Un dato o una regla rompe el contrato: la corrida se detiene y lo publicado no cambia."""


def utf8() -> None:
    """La consola de Windows no es UTF-8 por defecto (con `python -I` PYTHONIOENCODING se ignora)."""
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")


def conectar() -> duckdb.DuckDBPyConnection:
    """Conexión en memoria con límites y la extensión delta; `chdir` a la raíz (los controles usan rutas relativas)."""
    os.chdir(RAIZ)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    CONTROL.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:", config={"memory_limit": MEMORY_LIMIT, "threads": THREADS,
                                              "temp_directory": str(TEMP_DIR)})
    con.execute("INSTALL delta; LOAD delta;")
    return con


def rel(ruta: Path | str) -> str:
    """Ruta relativa a la raíz y con `/` (para SQL y para los logs)."""
    p = Path(ruta)
    try:
        p = p.relative_to(RAIZ)
    except ValueError:
        pass
    return p.as_posix()


def leer_sql(archivo: str, **parametros: str) -> str:
    """Lee `sql/<archivo>` y reemplaza los marcadores {{NOMBRE}}; falla si queda alguno sin reemplazar."""
    texto = (SQL / archivo).read_text(encoding="utf-8")
    for clave, valor in parametros.items():
        texto = texto.replace("{{" + clave + "}}", str(valor))
    pendiente = re.findall(r"\{\{(\w+)\}\}", texto)
    if pendiente:
        raise ErrorDeContrato(f"{archivo}: marcadores sin valor {pendiente}")
    return texto


def ejecutar_sql(con: duckdb.DuckDBPyConnection, archivo: str, **parametros: str):
    return con.execute(leer_sql(archivo, **parametros))


def lista_sql(archivos: list[Path]) -> str:
    """Literal de lista de archivos para read_parquet([...])."""
    return "[" + ", ".join("'" + rel(a) + "'" for a in archivos) + "]"


def huella(con: duckdb.DuckDBPyConnection, origen: str) -> tuple[int, int]:
    """Huella de tabla (skill duckdb-lakehouse): count(*) y sum(hash(t)); `origen` es una expresión FROM."""
    r = con.execute(f"SELECT count(*), coalesce(sum(hash(t)), 0) FROM {origen} AS t").fetchall()[0]
    return int(r[0]), int(r[1])
