-- Guardas de plata INEVAL: `violaciones = 0` o la corrida se detiene
SELECT 'ineval: evaluado con inev y sin fex_inev' AS guarda, CAST(count(*) AS BIGINT) AS violaciones FROM etl.ineval_est WHERE inev IS NOT NULL AND fex_inev IS NULL
UNION ALL SELECT 'ineval: codigo vacío o repetido en el ciclo', (SELECT count(*) FROM etl.ineval_est WHERE codigo IS NULL OR codigo = '') + (SELECT count(*) FROM (SELECT codigo FROM etl.ineval_est GROUP BY codigo HAVING count(*) > 1))
UNION ALL SELECT 'ineval: suma de n_evaluados distinta de los evaluados con inev', abs((SELECT coalesce(sum(n_evaluados), 0) FROM etl.ineval_celdas) - (SELECT count(inev) FROM etl.ineval_est))
UNION ALL SELECT 'ineval: grado fuera de 3, 4, 7, 10', count(*) FROM etl.ineval_est WHERE grado NOT IN (3, 4, 7, 10);
