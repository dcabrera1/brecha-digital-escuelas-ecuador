-- Control CS01 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: cuadre entre oro en Delta (fuente de verdad) y su copia en Postgres (capa de servicio, ADR-001 S3): mismas tablas, filas y sumas   Capa: servicio (Postgres)   Severidad: error
-- Resultado esperado: las 9 tablas de oro existen en Postgres; mismas filas y misma suma de la medida en 6 tablas (5 + hecho de Censo y de evaluación) = diferencias 0
-- Solo se ejecuta si se publicó el servicio opcional (+Postgres): run.py lo omite, y lo dice, si el servicio no está adjunto; si está adjunto, es error.
-- Supuesto de nombres: Postgres adjunto con el alias `servicio` (ATTACH '…' AS servicio (TYPE postgres, READ_ONLY); el esquema de Postgres es `oro` y las tablas llevan el
--   mismo nombre que en Delta (servicio.oro.<tabla>). La copia se compara por filas y sumas; la huella sum(hash(t)) no sirve entre motores (tipos distintos).
WITH d AS (
    SELECT 'dim_escuela' AS tabla, 'delta' AS lado, count(*) AS filas, CAST(coalesce(sum(escuela_sk), 0) AS HUGEINT) AS suma FROM oro.dim_escuela
    UNION ALL SELECT 'dim_escuela', 'postgres', count(*), CAST(coalesce(sum(escuela_sk), 0) AS HUGEINT) FROM servicio.oro.dim_escuela
    UNION ALL SELECT 'dim_canton', 'delta', count(*), CAST(coalesce(sum(canton_sk), 0) AS HUGEINT) FROM oro.dim_canton
    UNION ALL SELECT 'dim_canton', 'postgres', count(*), CAST(coalesce(sum(canton_sk), 0) AS HUGEINT) FROM servicio.oro.dim_canton
    UNION ALL SELECT 'dim_perfil_escuela', 'delta', count(*), CAST(coalesce(sum(perfil_sk), 0) AS HUGEINT) FROM oro.dim_perfil_escuela
    UNION ALL SELECT 'dim_perfil_escuela', 'postgres', count(*), CAST(coalesce(sum(perfil_sk), 0) AS HUGEINT) FROM servicio.oro.dim_perfil_escuela
    UNION ALL SELECT 'hecho_escuela_anio', 'delta', count(*), CAST(coalesce(sum(total_estudiantes), 0) AS HUGEINT) FROM oro.hecho_escuela_anio
    UNION ALL SELECT 'hecho_escuela_anio', 'postgres', count(*), CAST(coalesce(sum(total_estudiantes), 0) AS HUGEINT) FROM servicio.oro.hecho_escuela_anio
    UNION ALL SELECT 'hecho_evaluacion_grupo', 'delta', count(*), CAST(coalesce(sum(n_evaluados), 0) AS HUGEINT) FROM oro.hecho_evaluacion_grupo
    UNION ALL SELECT 'hecho_evaluacion_grupo', 'postgres', count(*), CAST(coalesce(sum(n_evaluados), 0) AS HUGEINT) FROM servicio.oro.hecho_evaluacion_grupo
    UNION ALL SELECT 'hecho_censo_canton', 'delta', count(*), CAST(coalesce(sum(personas_5_mas_usan_internet), 0) AS HUGEINT) FROM oro.hecho_censo_canton
    UNION ALL SELECT 'hecho_censo_canton', 'postgres', count(*), CAST(coalesce(sum(personas_5_mas_usan_internet), 0) AS HUGEINT) FROM servicio.oro.hecho_censo_canton
), x AS (
    SELECT tabla,
           count(DISTINCT (filas, suma)) = 1 AND count(*) = 2 AND min(filas) > 0 AS igual,
           max(filas) FILTER (WHERE lado = 'delta') AS filas_delta, max(filas) FILTER (WHERE lado = 'postgres') AS filas_pg
    FROM d GROUP BY tabla
), t AS (
    SELECT count(*) AS tablas_pg FROM duckdb_tables()
    WHERE database_name = 'servicio' AND schema_name = 'oro'
      AND table_name IN ('dim_escuela', 'dim_canton', 'dim_anio_lectivo', 'dim_subnivel', 'dim_perfil_escuela',
                         'hecho_escuela_anio', 'hecho_evaluacion_grupo', 'hecho_censo_canton', 'resumen_supresion_p2')
)
SELECT 'CS01' AS control,
       'tablas_en_postgres=9; filas y sumas iguales en 6 tablas' AS esperado,
       'tablas_en_postgres=' || t.tablas_pg || '; iguales=' || count(*) FILTER (WHERE x.igual) || ' de ' || count(*) ||
       coalesce('; difieren: ' || string_agg(x.tabla || ' (delta=' || x.filas_delta || ', postgres=' || x.filas_pg || ')', ', ' ORDER BY x.tabla) FILTER (WHERE NOT x.igual), '') AS obtenido,
       (t.tablas_pg = 9 AND count(*) = 6 AND bool_and(x.igual)) AS ok
FROM x, t
GROUP BY t.tablas_pg;
