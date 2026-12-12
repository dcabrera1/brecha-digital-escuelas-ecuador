"""Bitácora de corridas (base data/control/bitacora.duckdb). Declarada en sql/controles/00_soporte (S-R6)."""
from __future__ import annotations

from datetime import datetime

import duckdb

from .config import BITACORA_DB, CONTROL, rel


def adjuntar(con: duckdb.DuckDBPyConnection) -> None:
    """Adjunta la bitácora y crea sus tablas si faltan (mismo DDL de corridas que 00_soporte)."""
    CONTROL.mkdir(parents=True, exist_ok=True)
    con.execute(f"ATTACH IF NOT EXISTS '{rel(BITACORA_DB)}' AS bitacora")
    con.execute("""CREATE TABLE IF NOT EXISTS bitacora.corridas (
        corrida_id BIGINT, corrida_tipo VARCHAR, capa VARCHAR, tabla VARCHAR, filas_antes BIGINT, huella_antes HUGEINT,
        filas_despues BIGINT, huella_despues HUGEINT, filas_insertadas BIGINT, filas_actualizadas BIGINT,
        segundos DOUBLE, iniciado_en TIMESTAMP, terminado_en TIMESTAMP)""")
    # Registro de conversiones de Landing: un archivo (SHA-256) se convierte una sola vez
    con.execute("""CREATE TABLE IF NOT EXISTS bitacora.cargas (
        sha256 VARCHAR, fuente VARCHAR, archivo VARCHAR, destino VARCHAR, filas BIGINT, segundos DOUBLE, cargado_en TIMESTAMP)""")
    # Huella por año lectivo de cada corte del histórico AMIE (control S1 del ADR-001)
    con.execute("""CREATE TABLE IF NOT EXISTS bitacora.huella_anio_amie (
        sha256 VARCHAR, anio_lectivo_id INTEGER, filas BIGINT, huella HUGEINT)""")


def siguiente_id(con: duckdb.DuckDBPyConnection) -> int:
    return int(con.execute("SELECT coalesce(max(corrida_id), 0) + 1 FROM bitacora.corridas").fetchall()[0][0])


def tipo_anterior(con: duckdb.DuckDBPyConnection) -> str | None:
    r = con.execute("""SELECT corrida_tipo FROM bitacora.corridas WHERE capa = 'total'
                       ORDER BY corrida_id DESC LIMIT 1""").fetchall()
    return r[0][0] if r else None


def registrar(con: duckdb.DuckDBPyConnection, corrida_id: int, tipo: str, filas: list[dict],
              inicio: datetime, fin: datetime, segundos_total: float) -> None:
    """Inserta una fila por tabla y una fila `total` por corrida (más la de conversión, si la hubo)."""
    for f in filas:
        con.execute("INSERT INTO bitacora.corridas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
            corrida_id, tipo, f["capa"], f["tabla"], f.get("filas_antes"), f.get("huella_antes"),
            f.get("filas_despues"), f.get("huella_despues"), f.get("insertadas", 0), f.get("actualizadas", 0),
            f.get("segundos"), inicio, fin])
    con.execute("INSERT INTO bitacora.corridas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        corrida_id, tipo, "total", "corrida", None, None, None, None, None, None, segundos_total, inicio, fin])


def marcar_en_rojo(corrida_id: int) -> None:
    """Una corrida cuyos controles fallaron queda registrada, pero fuera de las lecturas de CA10b/CA11."""
    con = duckdb.connect(str(BITACORA_DB))
    con.execute("UPDATE corridas SET corrida_tipo = corrida_tipo || '_rojo' WHERE corrida_id = ?", [corrida_id])
    con.close()
