-- Control CA10 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: carga hasta 2024-2025 + incremento 2025-2026 = carga completa, capa por capa (bronce, plata, oro)   Capa: bronce, plata, oro   Severidad: error
-- Resultado esperado: en las 6 tablas comparadas, mismas filas, misma suma de la medida y misma huella en ambas carpetas; ninguna tabla vacía
-- HUELLA DE TABLA (skill duckdb-lakehouse): count(*) y sum(hash(t)) sobre la fila completa t. sum(hash(t)) no depende del orden y, junto con count(*),
--   detecta filas duplicadas o cambiadas (no se usa bit_xor: dos duplicados se anulan). Se añade la suma de la medida para que se vea qué cifra difiere.
-- Supuesto de nombres: vistas cmp_completa.* y cmp_incremental.* (00_soporte, S-R5). La carpeta «incremental» la deja el notebook tras cargar hasta 2024-2025 y luego 2025-2026.
--   La comparación de escuela_sk de dim_escuela está incluida en la huella: si el incremento renumerara las claves, la huella cambia (ficha de modelado, SCD2).
WITH h AS (
    SELECT 'bronce.amie_historico' AS tabla, 'completa' AS lado, count(*) AS filas, sum(hash(t)) AS huella,
           CAST(coalesce(sum(try_cast(t.Total_Estudiantes AS BIGINT)), 0) AS HUGEINT) AS suma
    FROM cmp_completa.bronce_amie_historico AS t
    UNION ALL
    SELECT 'bronce.amie_historico', 'incremental', count(*), sum(hash(t)), CAST(coalesce(sum(try_cast(t.Total_Estudiantes AS BIGINT)), 0) AS HUGEINT)
    FROM cmp_incremental.bronce_amie_historico AS t
    UNION ALL
    SELECT 'plata.amie_escuela_anio', 'completa', count(*), sum(hash(t)), CAST(coalesce(sum(t.total_estudiantes), 0) AS HUGEINT)
    FROM cmp_completa.plata_amie_escuela_anio AS t
    UNION ALL
    SELECT 'plata.amie_escuela_anio', 'incremental', count(*), sum(hash(t)), CAST(coalesce(sum(t.total_estudiantes), 0) AS HUGEINT)
    FROM cmp_incremental.plata_amie_escuela_anio AS t
    UNION ALL
    SELECT 'plata.ineval_estudiante', 'completa', count(*), sum(hash(t)), CAST(coalesce(sum(t.inev), 0) AS HUGEINT)
    FROM cmp_completa.plata_ineval_estudiante AS t
    UNION ALL
    SELECT 'plata.ineval_estudiante', 'incremental', count(*), sum(hash(t)), CAST(coalesce(sum(t.inev), 0) AS HUGEINT)
    FROM cmp_incremental.plata_ineval_estudiante AS t
    UNION ALL
    SELECT 'oro.dim_escuela', 'completa', count(*), sum(hash(t)), CAST(coalesce(sum(t.escuela_sk), 0) AS HUGEINT)
    FROM cmp_completa.oro_dim_escuela AS t
    UNION ALL
    SELECT 'oro.dim_escuela', 'incremental', count(*), sum(hash(t)), CAST(coalesce(sum(t.escuela_sk), 0) AS HUGEINT)
    FROM cmp_incremental.oro_dim_escuela AS t
    UNION ALL
    SELECT 'oro.hecho_escuela_anio', 'completa', count(*), sum(hash(t)), CAST(coalesce(sum(t.total_estudiantes), 0) AS HUGEINT)
    FROM cmp_completa.oro_hecho_escuela_anio AS t
    UNION ALL
    SELECT 'oro.hecho_escuela_anio', 'incremental', count(*), sum(hash(t)), CAST(coalesce(sum(t.total_estudiantes), 0) AS HUGEINT)
    FROM cmp_incremental.oro_hecho_escuela_anio AS t
    UNION ALL
    SELECT 'oro.hecho_evaluacion_grupo', 'completa', count(*), sum(hash(t)), CAST(coalesce(sum(t.n_evaluados), 0) AS HUGEINT)
    FROM cmp_completa.oro_hecho_evaluacion_grupo AS t
    UNION ALL
    SELECT 'oro.hecho_evaluacion_grupo', 'incremental', count(*), sum(hash(t)), CAST(coalesce(sum(t.n_evaluados), 0) AS HUGEINT)
    FROM cmp_incremental.oro_hecho_evaluacion_grupo AS t
), d AS (
    SELECT tabla,
           count(DISTINCT (filas, huella, suma)) = 1 AND count(*) = 2 AND min(filas) > 0 AS igual,
           max(filas) FILTER (WHERE lado = 'completa') AS filas_completa,
           max(filas) FILTER (WHERE lado = 'incremental') AS filas_incremental
    FROM h GROUP BY tabla
)
SELECT 'CA10' AS control,
       '6 tablas con filas, suma y huella iguales (completa = hasta 2024-2025 + incremento 2025-2026)' AS esperado,
       count(*) FILTER (WHERE igual) || ' de ' || count(*) || ' iguales' ||
       coalesce('; difieren: ' || string_agg(tabla || ' (completa=' || filas_completa || ', incremental=' || filas_incremental || ')', ', ' ORDER BY tabla) FILTER (WHERE NOT igual), '') AS obtenido,
       (count(*) = 6 AND bool_and(igual)) AS ok
FROM d;
