-- Control CA03b · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: tamaño de dim_escuela según las cifras [M] de la ficha de modelado (calculadas por el modelador; `verificacion` las recalcula)   Capa: oro   Severidad: aviso
-- Resultado esperado: 51 558 versiones de 31 668 escuelas; 16 215 vigentes (una por escuela del último año cargado)
-- Es aviso porque las cifras no salen del spec sino de una consulta del modelador; la garantía de estructura está en CA03 (error).
-- Supuesto de nombres: oro.dim_escuela(escuela_sk, amie, es_vigente); se excluye la fila -1 «Desconocido».
WITH v AS (
    SELECT * FROM oro.dim_escuela WHERE escuela_sk <> -1
), m AS (
    SELECT count(*) AS versiones, count(DISTINCT amie) AS escuelas,
           count(*) FILTER (WHERE es_vigente) AS vigentes
    FROM v
)
SELECT 'CA03b' AS control,
       'versiones=51558; escuelas=31668; vigentes=16215' AS esperado,
       'versiones=' || versiones || '; escuelas=' || escuelas || '; vigentes=' || vigentes AS obtenido,
       (versiones = 51558 AND escuelas = 31668 AND vigentes = 16215) AS ok
FROM m;
