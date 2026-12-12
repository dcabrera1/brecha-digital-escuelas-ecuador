"""Great Expectations 1.25 sobre plata y oro (opcional +4). Complementa, no reemplaza, los controles SQL de sql/controles/.

  python calidad/gx_suite.py

1. Suites sobre los datos reales (deben pasar): plata `amie_escuela_anio`, oro `hecho_escuela_anio`, `hecho_evaluacion_grupo` y
   `dim_perfil_escuela` (la conectividad vive en la dimensión). Verifican no nulos, unicidad de la clave del grano, dominios y rangos,
   y en P2 `n_evaluados >= 30` y `n_escuelas >= 3` (CA05).
2. Un lote que FALLA A PROPÓSITO: copia en memoria con una clave duplicada y un grupo de n < 30. Si GX no lo detecta, el script falla.
Salida: código 0 solo si (1) pasa y (2) falla como se espera. Data Docs en calidad/gx/uncommitted/data_docs (no versionable).
Solo lee data/plata y data/oro; no escribe ningún dato del proyecto.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb
import great_expectations as gx
import pandas as pd
import great_expectations.expectations as gxe
from great_expectations.checkpoint import UpdateDataDocsAction

RAIZ = Path(__file__).resolve().parents[1]
PLATA, ORO = RAIZ / "data" / "plata", RAIZ / "data" / "oro"


def cargar(ruta: Path):
    """Lee una tabla Delta con DuckDB y la devuelve como DataFrame de pandas (las tablas de oro y AMIE caben en memoria)."""
    con = duckdb.connect(":memory:", config={"memory_limit": os.environ.get("PF_MEMORY_LIMIT", "1.5GB"),
                                              "threads": int(os.environ.get("PF_THREADS", "2"))})
    con.execute("INSTALL delta; LOAD delta;")
    try:
        return con.execute(f"SELECT * FROM delta_scan('{ruta.as_posix()}')").fetchdf()
    finally:
        con.close()


def no_nulos(*columnas):
    return [gxe.ExpectColumnValuesToNotBeNull(column=c) for c in columnas]


# --- Expectativas por tabla ---------------------------------------------------------------------------------------------------
def esperas_plata_amie():
    return [*no_nulos("anio_lectivo_id", "amie", "aceso_a_internet"),
            gxe.ExpectCompoundColumnsToBeUnique(column_list=["anio_lectivo_id", "amie"]),          # grano: institución x año
            gxe.ExpectColumnValuesToBeInSet(column="aceso_a_internet", value_set=["Si", "No"]),
            gxe.ExpectColumnValuesToBeBetween(column="anio_lectivo_id", min_value=2009, max_value=2026),
            gxe.ExpectColumnValuesToBeBetween(column="total_estudiantes", min_value=0)]


def esperas_hecho_escuela():
    return [*no_nulos("anio_lectivo_id", "amie", "escuela_sk", "perfil_sk", "canton_sk", "escuela_con_internet"),
            gxe.ExpectCompoundColumnsToBeUnique(column_list=["anio_lectivo_id", "amie"]),          # PK del grano
            gxe.ExpectColumnValuesToBeInSet(column="escuela_con_internet", value_set=[0, 1]),
            gxe.ExpectColumnValuesToBeBetween(column="anio_lectivo_id", min_value=2009, max_value=2026),
            gxe.ExpectColumnValuesToBeBetween(column="total_estudiantes", min_value=0)]


def esperas_hecho_evaluacion():
    return [*no_nulos("anio_lectivo_id", "subnivel_id", "perfil_sk", "n_evaluados", "n_escuelas"),
            gxe.ExpectCompoundColumnsToBeUnique(column_list=["anio_lectivo_id", "subnivel_id", "perfil_sk"]),   # PK del grano
            gxe.ExpectColumnValuesToBeInSet(column="subnivel_id", value_set=[3, 4, 7, 10]),
            gxe.ExpectColumnValuesToBeBetween(column="n_evaluados", min_value=30),                  # CA05: supresión por celda
            gxe.ExpectColumnValuesToBeBetween(column="n_escuelas", min_value=3),
            gxe.ExpectColumnValuesToBeBetween(column="suma_fex_inev", min_value=0)]


def esperas_dim_perfil():
    return [*no_nulos("perfil_sk", "conectividad", "area", "sostenimiento"),
            gxe.ExpectColumnValuesToBeUnique(column="perfil_sk"),
            gxe.ExpectColumnValuesToBeInSet(column="conectividad", value_set=["Con internet", "Sin internet"])]


# (nombre de la suite, tabla, esperas): el nombre identifica la suite en los Data Docs
SUITES = [("plata_amie_escuela_anio", PLATA / "amie_escuela_anio", esperas_plata_amie),
          ("oro_hecho_escuela_anio", ORO / "hecho_escuela_anio", esperas_hecho_escuela),
          ("oro_hecho_evaluacion_grupo", ORO / "hecho_evaluacion_grupo", esperas_hecho_evaluacion),
          ("oro_dim_perfil_escuela", ORO / "dim_perfil_escuela", esperas_dim_perfil)]


def validar(ctx, nombre: str, df, esperas):
    """Crea (o actualiza) suite, definición y checkpoint de `nombre` y valida `df`. Devuelve el resultado del checkpoint."""
    fuente = ctx.data_sources.add_or_update_pandas(name="pandas")
    activo = fuente.add_dataframe_asset(name=nombre) if nombre not in [a.name for a in fuente.assets] else fuente.get_asset(nombre)
    lote = activo.add_batch_definition_whole_dataframe(name="completo") if not activo.batch_definitions else activo.batch_definitions[0]
    suite = ctx.suites.add_or_update(gx.ExpectationSuite(name=nombre, expectations=esperas))
    vd = ctx.validation_definitions.add_or_update(gx.ValidationDefinition(name=nombre, data=lote, suite=suite))
    cp = ctx.checkpoints.add_or_update(gx.Checkpoint(name=nombre, validation_definitions=[vd],
                                                      actions=[UpdateDataDocsAction(name="data_docs")]))
    return cp.run(batch_parameters={"dataframe": df})


def fallos(resultado) -> list[str]:
    """Una línea por expectativa que falló."""
    lineas = []
    for vr in resultado.run_results.values():
        for r in vr.results:
            if not r.success:
                cfg = r.expectation_config
                lineas.append(f"{cfg.type} {cfg.kwargs.get('column') or cfg.kwargs.get('column_list')}")
    return lineas


def lote_malo(df_hecho, df_p2):
    """Copias en memoria con defectos sembrados: una clave duplicada en el hecho y un grupo con n < 30 (y < 3 escuelas) en P2."""
    h = df_hecho.head(1000).copy()
    h = pd.concat([h, h.iloc[[0]]], ignore_index=True)
    p = df_p2.copy()
    p.loc[p.index[0], ["n_evaluados", "n_escuelas"]] = [10, 2]
    return h, p


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    faltan = [str(r) for _, r, _ in SUITES if not (r / "_delta_log").exists()]
    if faltan:
        print(f"ROJO: no hay datos publicados (ejecute run.py --completa primero): {faltan}")
        return 2
    ctx = gx.get_context(mode="file", project_root_dir=str(RAIZ / "calidad"))   # crea calidad/gx/
    rojo = False
    datos = {}
    for nombre, ruta, esperas in SUITES:
        datos[nombre] = cargar(ruta)
        res = validar(ctx, nombre, datos[nombre], esperas())
        print(f"{'OK  ' if res.success else 'ROJO'} {nombre} ({len(datos[nombre])} filas)")
        for linea in fallos(res):
            print(f"       falló: {linea}")
        rojo |= not res.success

    # Lote que debe fallar: demuestra que la suite detecta clave duplicada y grupos con n < 30
    h_malo, p_malo = lote_malo(datos["oro_hecho_escuela_anio"], datos["oro_hecho_evaluacion_grupo"])
    for nombre, df, esperas in (("lote_malo_hecho_escuela_anio", h_malo, esperas_hecho_escuela()),
                                ("lote_malo_hecho_evaluacion_grupo", p_malo, esperas_hecho_evaluacion())):
        res = validar(ctx, nombre, df, esperas)
        detectado = fallos(res)
        print(f"{'OK  ' if not res.success else 'ROJO'} {nombre}: {'falló como se esperaba' if not res.success else 'NO falló: la suite no detecta el defecto'}")
        for linea in detectado:
            print(f"       detectó: {linea}")
        rojo |= res.success   # que pase el lote malo es un control roto

    ctx.build_data_docs()
    print("Data Docs: calidad/gx/uncommitted/data_docs/local_site/index.html")
    print("ROJO" if rojo else "VERDE")
    return 1 if rojo else 0


if __name__ == "__main__":
    sys.exit(main())
