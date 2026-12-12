-- Control CA11 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: RNF1, los tiempos de la última corrida de cada tipo; los mide el cronómetro del notebook y este control solo LEE la bitácora   Capa: corrida (bitácora)   Severidad: error
-- Resultado esperado: incremento (desde bronce, con el xlsx ya convertido; ADR-001 S1) <= 120 s; corrida completa desde Landing <= 1200 s;
--   la conversión de un corte nuevo del xlsx (unos 7 min) se informa aparte y no cuenta para el incremento
-- Supuesto de nombres: bitacora.corridas(corrida_id, corrida_tipo, capa, tabla, segundos); una fila capa = 'total' por corrida con los segundos de toda la corrida,
--   y opcionalmente una fila capa = 'conversion' con lo que tardó convertir el xlsx (00_soporte, S-R6). La corrida completa DEBE incluir la conversión de Landing (spec: 20 min desde Landing).
WITH u AS (
    SELECT corrida_tipo, max(corrida_id) AS id FROM bitacora.corridas WHERE capa = 'total' GROUP BY corrida_tipo
), t AS (
    SELECT max(c.segundos) FILTER (WHERE c.corrida_tipo = 'incremental') AS seg_inc,
           max(c.segundos) FILTER (WHERE c.corrida_tipo = 'completa') AS seg_completa
    FROM bitacora.corridas c JOIN u ON c.corrida_id = u.id AND c.corrida_tipo = u.corrida_tipo
    WHERE c.capa = 'total'
), conv AS (
    SELECT max(segundos) AS seg FROM bitacora.corridas WHERE capa = 'conversion'
)
SELECT 'CA11' AS control,
       'incremental<=120 s; completa<=1200 s; conversion del xlsx informada aparte' AS esperado,
       'incremental=' || coalesce(CAST(round(seg_inc, 1) AS VARCHAR), 'sin medir') || ' s; completa=' || coalesce(CAST(round(seg_completa, 1) AS VARCHAR), 'sin medir') ||
       ' s; conversion=' || coalesce(CAST(round(conv.seg, 1) AS VARCHAR), 'sin medir') || ' s (aparte)' AS obtenido,
       coalesce(seg_inc <= 120 AND seg_completa <= 1200, false) AS ok
FROM t, conv;
