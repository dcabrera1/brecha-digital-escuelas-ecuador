-- Control CQ01-negativo · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: que el predicado de CQ01 DETECTA un lote malo: 3 filas de prueba, una con el separador de miles «1.234» sin limpiar   Capa: bronce (lote de prueba en memoria)   Severidad: error
-- Resultado esperado: ok = false (FALLA A PROPÓSITO): obtenido = 1 fila con separador de miles frente a esperado = 0
-- NO es parte de la corrida de publicación: vive en negativos/ y lo ejecuta solo la prueba de controles (verificacion), que exige ok = false.
--   Es la base del opcional de Great Expectations: el mismo lote pasado por expect_column_values_to_match_regex('^[0-9]+$') debe fallar con 1 fila inesperada.
-- Supuesto de nombres: no lee ninguna tabla; el lote es una lista VALUES con las columnas del bronce de AMIE (Codigo_Institucion, Total_Estudiantes en texto).
WITH lote_malo (Codigo_Institucion, Total_Estudiantes) AS (
    VALUES ('01H00001', '1234'),
           ('01H00002', '1.234'),   -- el defecto: punto de miles sin limpiar
           ('01H00003', '850')
), m AS (
    SELECT count(*) FILTER (WHERE Total_Estudiantes IS NULL OR NOT regexp_full_match(trim(Total_Estudiantes), '[0-9]+')) AS no_numericas
    FROM lote_malo
)
SELECT 'CQ01-negativo' AS control,
       'lote de prueba con 0 filas con separador de miles' AS esperado,
       no_numericas || ' fila(s) con separador de miles (1.234)' AS obtenido,
       (no_numericas = 0) AS ok
FROM m;
