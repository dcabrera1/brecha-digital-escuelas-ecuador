-- Control CA01 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: P1, el % nacional de escuelas con internet en oro   Capa: oro (hecho_escuela_anio)   Severidad: error
-- Resultado esperado: 18,9 % (2009-2010), 61,1 % (2024-2025) y 69,3 % (2025-2026); aquí con punto decimal
-- Supuesto de nombres: oro.hecho_escuela_anio(anio_lectivo_id = año de inicio, escuela_con_internet 0/1); ver 00_soporte y README.
WITH p AS (
    SELECT anio_lectivo_id AS anio,
           CAST(100.0 * sum(escuela_con_internet) / count(*) AS DECIMAL(5, 1)) AS pct
    FROM oro.hecho_escuela_anio
    WHERE anio_lectivo_id IN (2009, 2024, 2025)
    GROUP BY anio_lectivo_id
), r AS (
    SELECT max(pct) FILTER (WHERE anio = 2009) AS a0910,
           max(pct) FILTER (WHERE anio = 2024) AS a2425,
           max(pct) FILTER (WHERE anio = 2025) AS a2526
    FROM p
)
SELECT 'CA01' AS control,
       '2009-2010=18.9; 2024-2025=61.1; 2025-2026=69.3' AS esperado,
       '2009-2010=' || coalesce(CAST(a0910 AS VARCHAR), 'sin dato') ||
       '; 2024-2025=' || coalesce(CAST(a2425 AS VARCHAR), 'sin dato') ||
       '; 2025-2026=' || coalesce(CAST(a2526 AS VARCHAR), 'sin dato') AS obtenido,
       coalesce(a0910 = 18.9 AND a2425 = 61.1 AND a2526 = 69.3, false) AS ok
FROM r;
