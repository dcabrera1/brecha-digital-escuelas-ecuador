-- Plata · Censo 2022 agregado por cantón: nunca baja a persona (221 filas). Marcador: {{ARCHIVO}} = Parquet de bronce (CANTON, P03, P2102).
-- P2102 = 1 es «usó internet en los últimos 3 meses» y solo se pregunta a las personas de 5 años o más.
CREATE OR REPLACE TABLE etl.censo_canton AS
SELECT lpad(trim(CANTON), 4, '0')                                                           AS canton_codigo,
       CAST(count(*) FILTER (WHERE try_cast(trim(P03) AS INTEGER) >= 5) AS BIGINT)          AS personas_5_mas,
       CAST(count(*) FILTER (WHERE try_cast(trim(P03) AS INTEGER) >= 5 AND trim(P2102) = '1') AS BIGINT) AS personas_5_mas_usan_internet
FROM read_parquet({{ARCHIVO}})
GROUP BY 1
ORDER BY 1;
