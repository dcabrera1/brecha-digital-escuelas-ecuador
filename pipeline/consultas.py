"""Ejecuta las preguntas de negocio (sql/consultas/preguntas_negocio.sql) sobre lo publicado en data/oro (solo lectura)."""
from __future__ import annotations

import re

from . import controles
from .config import RAIZ, conectar

ARCHIVO = RAIZ / "sql" / "consultas" / "preguntas_negocio.sql"


def bloques() -> dict[str, str]:
    """{nombre: SQL} a partir de los marcadores `-- name: <id>`."""
    partes = re.split(r"^-- name: (\w+)\s*$", ARCHIVO.read_text(encoding="utf-8"), flags=re.M)
    return {partes[i]: partes[i + 1].strip() for i in range(1, len(partes), 2)}


def abrir():
    """Conexión de solo lectura sobre lo publicado: las vistas oro.* del soporte de controles."""
    con = conectar()
    controles.preparar(con, None, con_ca10=False)
    return con


def correr(con, nombre: str):
    """Devuelve un DataFrame de pandas con el resultado de la pregunta `nombre`."""
    return con.sql(bloques()[nombre]).df()
