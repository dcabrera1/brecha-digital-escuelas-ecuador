"""Construye el dashboard interactivo (dashboard/index.html) con los datos de oro.

Uso: python scripts/construir_dashboard.py [--oro resultados/oro] [--salida dashboard/index.html]
Lee las tablas Delta de oro con DuckDB, aplica las mismas reglas que sql/consultas/preguntas_negocio.sql
(cuartil inferior con quantile_disc entre cantones con 5 escuelas o más; 9006 no es cantón) y
mete los agregados como JSON en dashboard/plantilla.html. No publica nada por debajo del grano
de oro: P2 usa solo los grupos ya publicados (n >= 30 y >= 3 escuelas).
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]


def filas(con, sql):
    cur = con.execute(sql)
    cols = [c[0] for c in cur.description]
    return cols, cur.fetchall()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--oro", default=str(RAIZ / "resultados" / "oro"))
    ap.add_argument("--salida", default=str(RAIZ / "dashboard" / "index.html"))
    args = ap.parse_args()

    con = duckdb.connect()
    con.execute("INSTALL delta; LOAD delta; CREATE SCHEMA oro")
    oro = Path(args.oro)
    for t in ("dim_anio_lectivo", "dim_canton", "dim_perfil_escuela", "dim_subnivel", "hecho_escuela_anio",
              "hecho_evaluacion_grupo", "hecho_censo_canton", "resumen_supresion_p2"):
        con.execute(f"CREATE VIEW oro.{t} AS SELECT * FROM delta_scan('{(oro / t).as_posix()}')")

    datos: dict = {}

    # P1: escuelas y con internet por año x provincia x área x sostenimiento (geografía y perfil de ese año)
    datos["p1"] = filas(con, """
        SELECT h.anio_lectivo_id AS a, c.provincia_nombre AS pv, p.area AS ar, p.sostenimiento AS so,
               count(*) AS e, sum(h.escuela_con_internet)::INT AS i, sum(h.total_estudiantes)::INT AS et,
               coalesce(sum(h.total_estudiantes) FILTER (h.escuela_con_internet = 0), 0)::INT AS es
        FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_perfil_escuela p USING (perfil_sk)
        GROUP BY ALL ORDER BY ALL""")[1]

    # Dinámica entre años consecutivos, por escuela (amie): ganó o perdió internet, siguió igual, entró o salió del registro.
    # Las escuelas que salen se cuentan en el año al que ya no llegan, con su provincia y perfil del año anterior.
    datos["trans"] = filas(con, """
        WITH f AS (SELECT h.anio_lectivo_id AS a, h.amie, h.escuela_con_internet AS x, c.provincia_nombre AS pv, p.area AS ar, p.sostenimiento AS so
                   FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_perfil_escuela p USING (perfil_sk)),
             par AS (SELECT coalesce(d.a, o.a + 1) AS a, coalesce(d.pv, o.pv) AS pv, coalesce(d.ar, o.ar) AS ar, coalesce(d.so, o.so) AS so,
                            CASE WHEN o.amie IS NULL THEN 'nueva' WHEN d.amie IS NULL THEN 'salio'
                                 WHEN o.x = 0 AND d.x = 1 THEN 'gano' WHEN o.x = 1 AND d.x = 0 THEN 'perdio'
                                 WHEN d.x = 1 THEN 'sigue_con' ELSE 'sigue_sin' END AS tipo
                     FROM (SELECT * FROM f WHERE a < 2025) o FULL JOIN (SELECT * FROM f WHERE a > 2009) d ON d.amie = o.amie AND d.a = o.a + 1)
        SELECT a, pv, ar, so, tipo, count(*)::INT AS n FROM par GROUP BY ALL ORDER BY ALL""")[1]
    # Compacta: una fila por año x provincia x área x sostenimiento con escuelas, estudiantes y transiciones; textos como índices
    TIPOS = ["gano", "perdio", "sigue_con", "sigue_sin", "nueva", "salio"]
    dic = {"pv": sorted({r[1] for r in datos["p1"] + datos["trans"]}), "ar": sorted({r[2] for r in datos["p1"] + datos["trans"]}),
           "so": sorted({r[3] for r in datos["p1"] + datos["trans"]}), "tipo": TIPOS}
    fil: dict = {}
    for a_, pv, ar, so, e, i, et, es in datos.pop("p1"):
        fil[(a_, pv, ar, so)] = [e, i, et, es] + [0] * len(TIPOS)
    for a_, pv, ar, so, tipo, n in datos.pop("trans"):
        fil.setdefault((a_, pv, ar, so), [0] * (4 + len(TIPOS)))[4 + TIPOS.index(tipo)] = n
    datos["dic"] = dic
    datos["f"] = [[k[0], dic["pv"].index(k[1]), dic["ar"].index(k[2]), dic["so"].index(k[3])] + v for k, v in sorted(fil.items())]
    datos["anios"] = dict(con.execute("SELECT anio_lectivo_id, etiqueta FROM oro.dim_anio_lectivo ORDER BY 1").fetchall())

    # Cantones en 2025-2026: escuelas, internet, estudiantes y uso de internet del Censo, con las marcas de P1 y P3
    datos["cantones"] = filas(con, """
        WITH esc AS (
            SELECT canton_sk, count(*) AS n_escuelas, sum(escuela_con_internet)::INT AS con_internet,
                   avg(escuela_con_internet) AS pct_esc, sum(total_estudiantes)::INT AS est_total,
                   coalesce(sum(total_estudiantes) FILTER (escuela_con_internet = 0), 0)::INT AS est_sin
            FROM oro.hecho_escuela_anio WHERE anio_lectivo_id = 2025 GROUP BY canton_sk),
        b AS (SELECT e.*, c.canton_codigo, c.canton_nombre, c.provincia_nombre,
                     k.personas_5_mas_usan_internet * 1.0 / k.personas_5_mas AS pct_pob
              FROM esc e JOIN oro.dim_canton c USING (canton_sk) LEFT JOIN oro.hecho_censo_canton k USING (canton_sk)),
        q1 AS (SELECT quantile_disc(pct_esc, 0.25) AS q FROM b WHERE n_escuelas >= 5 AND canton_codigo <> '9006'),
        q3 AS (SELECT quantile_disc(pct_esc, 0.25) AS qe, quantile_disc(pct_pob, 0.25) AS qp FROM b WHERE n_escuelas >= 5 AND pct_pob IS NOT NULL)
        SELECT canton_codigo AS cod, canton_nombre AS nom, provincia_nombre AS pv, n_escuelas AS e, con_internet AS i,
               est_total AS et, est_sin AS es, round(100 * pct_pob, 1) AS pp,
               (n_escuelas >= 5 AND canton_codigo <> '9006' AND pct_esc <= q1.q) AS rz,
               (n_escuelas >= 5 AND pct_pob IS NOT NULL AND pct_esc <= q3.qe AND pct_pob <= q3.qp) AS pr
        FROM b, q1, q3 ORDER BY canton_codigo""")
    # Mismo año por cantón x área x sostenimiento, para que los filtros recalculen P4 y la tabla
    datos["cp"] = filas(con, """
        SELECT c.canton_codigo AS cod, p.area AS ar, p.sostenimiento AS so, count(*) AS e,
               sum(h.escuela_con_internet)::INT AS i, sum(h.total_estudiantes)::INT AS et,
               coalesce(sum(h.total_estudiantes) FILTER (h.escuela_con_internet = 0), 0)::INT AS es
        FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_perfil_escuela p USING (perfil_sk)
        WHERE h.anio_lectivo_id = 2025 GROUP BY ALL ORDER BY ALL""")[1]
    datos["umbrales"] = dict(zip(["p1_esc", "p3_esc", "p3_pob"], con.execute("""
        WITH esc AS (SELECT canton_sk, avg(escuela_con_internet) AS pct_esc, count(*) AS n FROM oro.hecho_escuela_anio
                     WHERE anio_lectivo_id = 2025 GROUP BY canton_sk),
             b AS (SELECT e.*, c.canton_codigo, k.personas_5_mas_usan_internet * 1.0 / k.personas_5_mas AS pct_pob
                   FROM esc e JOIN oro.dim_canton c USING (canton_sk) LEFT JOIN oro.hecho_censo_canton k USING (canton_sk) WHERE n >= 5)
        SELECT round(100 * (SELECT quantile_disc(pct_esc, 0.25) FROM b WHERE canton_codigo <> '9006'), 1),
               round(100 * (SELECT quantile_disc(pct_esc, 0.25) FROM b WHERE pct_pob IS NOT NULL), 1),
               round(100 * (SELECT quantile_disc(pct_pob, 0.25) FROM b WHERE pct_pob IS NOT NULL), 1)""").fetchall()[0]))

    # P2: solo grupos publicados; la media ponderada se arma en la página como suma(fex*inev) / suma(fex)
    datos["p2"] = filas(con, """
        SELECT a.etiqueta AS c, s.subnivel AS sn, s.orden AS o, p.conectividad AS cx, p.area AS ar, p.sostenimiento AS so,
               g.n_evaluados AS n, g.n_escuelas AS ne, g.suma_fex_inev AS f, g.suma_fex_inev_x_inev AS fi
        FROM oro.hecho_evaluacion_grupo g JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id)
        JOIN oro.dim_subnivel s USING (subnivel_id) JOIN oro.dim_perfil_escuela p USING (perfil_sk) ORDER BY ALL""")[1]
    datos["supresion"] = filas(con, """SELECT a.etiqueta, r.grupos_suprimidos, r.evaluados_suprimidos, r.evaluados_desconocido
        FROM oro.resumen_supresion_p2 r JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id) ORDER BY 1""")[1]
    datos["generado"] = date.today().strftime("%d-%m-%Y")

    plantilla = (RAIZ / "dashboard" / "plantilla.html").read_text(encoding="utf-8")
    js = json.dumps(datos, ensure_ascii=False, separators=(",", ":"), default=float).replace("</", "<\\/")
    salida = Path(args.salida)
    salida.write_text(plantilla.replace("/*DATOS*/null", js), encoding="utf-8")

    cant = datos["cantones"][1]
    print(f"Dashboard: {salida} ({salida.stat().st_size / 1024:.0f} KB)")
    r = con.execute("""WITH esc AS (SELECT canton_sk, avg(escuela_con_internet) AS px, count(*) AS n FROM oro.hecho_escuela_anio
                                    WHERE anio_lectivo_id = 2025 GROUP BY canton_sk)
        SELECT count(*), round(corr(px, k.personas_5_mas_usan_internet * 1.0 / k.personas_5_mas), 3),
               round(regr_r2(k.personas_5_mas_usan_internet * 1.0 / k.personas_5_mas, px), 3)
        FROM esc JOIN oro.hecho_censo_canton k USING (canton_sk) WHERE n >= 5""").fetchall()[0]
    print(f"control P3: {r[0]} cantones, Pearson r = {r[1]}, R2 = {r[2]}")
    print(f"cantones: {len(cant)}; rezagados: {sum(r[8] for r in cant)}; priorizados: {sum(r[9] for r in cant)}; "
          f"estudiantes sin internet: {sum(r[6] for r in cant)} de {sum(r[5] for r in cant)}; umbrales: {datos['umbrales']}")


if __name__ == "__main__":
    main()
