-- Control CA02-negativo · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: que el predicado de grano de CA02 y el de rango de CQ01 DETECTAN un lote malo: una clave (año, AMIE) repetida y un total de estudiantes < 1   Capa: lote de prueba en memoria   Severidad: error
-- Resultado esperado: ok = false (FALLA A PROPÓSITO): 1 clave repetida y 1 fila fuera de rango frente a esperado = 0 y 0
-- NO es parte de la corrida de publicación: vive en negativos/; lo ejecuta la prueba de controles (verificacion), que exige ok = false. Base para
--   expect_column_values_to_be_unique y expect_column_values_to_be_between de Great Expectations (skill great-expectations).
-- Supuesto de nombres: no lee ninguna tabla; el lote tiene las columnas (anio_lectivo_id, amie, total_estudiantes) de plata.amie_escuela_anio.
WITH lote_malo (anio_lectivo_id, amie, total_estudiantes) AS (
    VALUES (2025, '01H00001', 100),
           (2025, '01H00001', 120),   -- clave repetida
           (2025, '01H00002', -5)     -- fuera de rango
), m AS (
    SELECT (SELECT count(*) FROM (SELECT anio_lectivo_id, amie FROM lote_malo GROUP BY anio_lectivo_id, amie HAVING count(*) > 1)) AS repetidas,
           (SELECT count(*) FROM lote_malo WHERE total_estudiantes IS NULL OR total_estudiantes < 1) AS fuera_de_rango
)
SELECT 'CA02-negativo' AS control,
       'lote de prueba con repetidas=0 y fuera_de_rango=0' AS esperado,
       'repetidas=' || repetidas || '; fuera_de_rango=' || fuera_de_rango AS obtenido,
       (repetidas = 0 AND fuera_de_rango = 0) AS ok
FROM m;
