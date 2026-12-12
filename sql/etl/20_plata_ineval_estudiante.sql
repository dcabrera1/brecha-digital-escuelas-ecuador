-- Plata · INEVAL · una fila por estudiante evaluado de un ciclo (el `codigo` seudónimo vive solo aquí, nunca en oro)
-- Lee: bronce (texto). Escribe: etl.ineval_est. Marcador: {{ARCHIVO}} = Parquet de bronce del ciclo.
-- Deriva de esquema: el decimal es «,» o «.» según el ciclo y los vacíos pueden ser espacios; los códigos se normalizan con upper(trim()) (CA13).
-- Decimales exactos (DECIMAL): la suma en oro no depende del orden de lectura, así que incremento y carga completa dan la misma huella (CA10).
CREATE OR REPLACE TABLE etl.ineval_est AS
SELECT CAST(left(trim(ciclo), 4) AS INTEGER)                                          AS anio_lectivo_id,
       upper(trim(amie))                                                              AS amie,
       CAST(trim(grado) AS INTEGER)                                                   AS grado,
       trim(codigo)                                                                   AS codigo,
       CAST(replace(nullif(trim(inev), ''), ',', '.') AS DECIMAL(12, 4))              AS inev,
       CAST(replace(nullif(trim(fex_inev), ''), ',', '.') AS DECIMAL(18, 9))          AS fex_inev
FROM read_parquet({{ARCHIVO}})
ORDER BY codigo;
