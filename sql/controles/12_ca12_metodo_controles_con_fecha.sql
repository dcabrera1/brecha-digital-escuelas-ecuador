-- Control CA12 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: que cada control tenga el encabezado con la fecha «escrito 2026-12-12 (antes del código de transformación)», su resultado esperado y su severidad,
--   y que existan controles para CA01..CA13 (parte que se puede probar en SQL)   Capa: método (archivos de sql/controles/)   Severidad: error
-- Resultado esperado: todos los archivos sql/controles/NN_*.sql con encabezado válido (fecha 2026-12-12, «Resultado esperado:», «Severidad: error|aviso»); CA01..CA13 presentes
--
-- LA PARTE QUE SQL NO PUEDE PROBAR es el orden en el tiempo, y se prueba con el historial de git (descrito aquí; este control NO ejecuta git):
--   1) Primer commit de cada control:   git log --diff-filter=A --format=%cI -- sql/controles/<archivo>.sql   (la fecha del commit que lo agregó)
--   2) Primer commit de la transformación: git log --diff-filter=A --format=%cI -- sql/etl/ sql/scd/   (el más antiguo de todos los archivos)
--   3) Se cumple CA12 si, para los 13 controles CA01..CA13, la fecha de (1) es anterior a la de (2), y la fecha del encabezado (2026-12-12) no es posterior a la de (1).
--   Si (2) no existe todavía (no hay código de transformación), CA12 se cumple por vacuidad y se vuelve a comprobar al entregar. Evidencia para el PDF: las dos fechas.
-- Supuesto: run.py ejecuta los controles con la carpeta de trabajo en la raíz de proyecto-final/ (rutas relativas, como el resto de los controles).
WITH f AS (
    SELECT filename, content FROM read_text('sql/controles/[0-9][0-9]*_*.sql')
), c AS (
    SELECT filename, content,
           regexp_extract(content, '^-- Control (C[A-Z][0-9]{2})', 1) AS id,
           regexp_matches(content, '^-- Control C[A-Z][0-9]{2}[a-z]? · escrito 2026-12-12 \(antes del código de transformación\)') AS fecha_ok,
           content LIKE '%Resultado esperado:%' AS esperado_ok,
           regexp_matches(content, 'Severidad: (error|aviso)') AS severidad_ok
    FROM f
), k AS (
    SELECT * FROM c WHERE id <> ''
), m AS (
    SELECT count(*) AS archivos,
           count(*) FILTER (WHERE fecha_ok AND esperado_ok AND severidad_ok) AS validos,
           (SELECT count(DISTINCT id) FROM k WHERE id IN ('CA01', 'CA02', 'CA03', 'CA04', 'CA05', 'CA06', 'CA07', 'CA08', 'CA09', 'CA10', 'CA11', 'CA12', 'CA13')) AS ca_presentes,
           coalesce(string_agg(regexp_replace(filename, '^.*/', ''), ', ' ORDER BY filename) FILTER (WHERE NOT (fecha_ok AND esperado_ok AND severidad_ok)), '') AS invalidos
    FROM k
)
SELECT 'CA12' AS control,
       'encabezado_valido=todos; CA01..CA13 presentes=13' AS esperado,
       'archivos=' || archivos || '; encabezado_valido=' || validos || '; CA_presentes=' || ca_presentes ||
       CASE WHEN invalidos = '' THEN '' ELSE '; invalidos: ' || invalidos END AS obtenido,
       (archivos > 0 AND validos = archivos AND ca_presentes = 13) AS ok
FROM m;
