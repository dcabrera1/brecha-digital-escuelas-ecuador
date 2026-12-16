"""Publica oro (Delta) en Postgres: copia de solo lectura para consumo (ADR-001, capa de servicio). Hay un único escritor: este script.

  python scripts/publicar_postgres.py           copia las 9 tablas de data/oro al esquema `oro` de Postgres
  python scripts/publicar_postgres.py --cs01    ejecuta el control CS01 (Delta vs Postgres) con el rol de solo lectura

Conexión por variables de entorno (nunca en el código):
  PF_POSTGRES_URL          escritor, p. ej. postgresql://usuario:clave@host:puerto/base   (publicar)
  PF_POSTGRES_LECTOR_URL   rol `lector` (solo SELECT)                                     (--cs01)

Idempotente y atómico: todo ocurre en UNA transacción de Postgres. Se construye el esquema `oro_nuevo` completo, se comprueban las filas
contra Delta y solo entonces se intercambia con `oro` (DROP + RENAME + GRANT). Si algo falla, ROLLBACK: `oro` queda como estaba.
Repetir la publicación deja el mismo resultado. Oro en Delta es la fuente de verdad; aquí nunca se corrige nada a mano.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
ORO = RAIZ / "data" / "oro"
CS01 = RAIZ / "sql" / "controles" / "15_cs01_servicio_delta_postgres.sql"
TABLAS = ["dim_escuela", "dim_canton", "dim_anio_lectivo", "dim_subnivel", "dim_perfil_escuela",
          "hecho_escuela_anio", "hecho_evaluacion_grupo", "hecho_censo_canton", "resumen_supresion_p2"]


def _url(variable: str) -> str:
    valor = os.environ.get(variable)
    if not valor:
        raise SystemExit(f"ROJO: falta la variable de entorno {variable}")
    return valor


def _conectar() -> duckdb.DuckDBPyConnection:
    """DuckDB con los mismos límites que el pipeline (PF_MEMORY_LIMIT, PF_THREADS) y las extensiones delta y postgres."""
    con = duckdb.connect(":memory:", config={"memory_limit": os.environ.get("PF_MEMORY_LIMIT", "1.5GB"),
                                              "threads": int(os.environ.get("PF_THREADS", "2"))})
    con.execute("INSTALL delta; LOAD delta; INSTALL postgres; LOAD postgres;")
    return con


def _adjuntar(con, url: str, solo_lectura: bool) -> None:
    url = url.replace("'", "''")
    con.execute(f"ATTACH '{url}' AS servicio (TYPE postgres{', READ_ONLY' if solo_lectura else ''})")


def publicar() -> int:
    faltan = [t for t in TABLAS if not (ORO / t / "_delta_log").exists()]
    if faltan:
        print(f"ROJO: no hay oro publicado en data/oro para: {faltan}. Ejecute primero run.py --completa")
        return 2
    con = _conectar()
    _adjuntar(con, _url("PF_POSTGRES_URL"), solo_lectura=False)
    con.execute("BEGIN")
    try:
        # Una sentencia por llamada: Postgres no admite varios comandos en un statement preparado (caso real 2026-12-16)
        for sql in ("DROP SCHEMA IF EXISTS oro_nuevo CASCADE", "CREATE SCHEMA oro_nuevo"):
            con.execute(f"CALL postgres_execute('servicio', '{sql}')")
        for t in TABLAS:
            origen = f"delta_scan('{(ORO / t).as_posix()}')"
            con.execute(f"CREATE TABLE servicio.oro_nuevo.{t} AS SELECT * FROM {origen}")
            n_delta = con.execute(f"SELECT count(*) FROM {origen}").fetchall()[0][0]
            n_pg = con.execute(f"SELECT count(*) FROM servicio.oro_nuevo.{t}").fetchall()[0][0]
            if n_delta != n_pg:
                raise RuntimeError(f"{t}: Delta tiene {n_delta} filas y la copia {n_pg}")
            print(f"  {t}: {n_pg} filas")
        # Intercambio en la misma transacción: los lectores ven el esquema viejo hasta el COMMIT
        for sql in ("DROP SCHEMA IF EXISTS oro CASCADE",
                    "ALTER SCHEMA oro_nuevo RENAME TO oro",
                    "GRANT USAGE ON SCHEMA oro TO lector",
                    "GRANT SELECT ON ALL TABLES IN SCHEMA oro TO lector",
                    "ALTER DEFAULT PRIVILEGES IN SCHEMA oro GRANT SELECT ON TABLES TO lector"):
            con.execute(f"CALL postgres_execute('servicio', '{sql}')")
        con.execute("COMMIT")
    except Exception as e:
        try:
            con.execute("ROLLBACK")
        except Exception:
            pass
        print(f"ROJO: la publicación se revirtió y `oro` en Postgres quedó como estaba ({type(e).__name__}): {e}")
        return 1
    print(f"VERDE: {len(TABLAS)} tablas publicadas en Postgres, esquema oro")
    return 0


def control_cs01() -> int:
    """Ejecuta sql/controles/15_cs01_*.sql tal cual, con Delta como `oro` y Postgres como `servicio` (rol lector, READ_ONLY)."""
    con = _conectar()
    con.execute("CREATE SCHEMA IF NOT EXISTS oro")
    for t in TABLAS:
        con.execute(f"CREATE OR REPLACE VIEW oro.{t} AS SELECT * FROM delta_scan('{(ORO / t).as_posix()}')")
    _adjuntar(con, _url("PF_POSTGRES_LECTOR_URL"), solo_lectura=True)
    control, esperado, obtenido, ok = con.execute(CS01.read_text(encoding="utf-8")).fetchall()[0]
    print(f"{control} {'OK' if ok else 'ROJO'}\n  esperado: {esperado}\n  obtenido: {obtenido}")
    return 0 if ok else 1


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cs01", action="store_true", help="solo ejecuta el control CS01 (no publica)")
    return control_cs01() if ap.parse_args().cs01 else publicar()


if __name__ == "__main__":
    sys.exit(main())
