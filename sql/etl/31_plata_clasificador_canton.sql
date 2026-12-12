-- Plata · clasificador geográfico 2024 (cantones). Se usa la versión 2024 para todos los años de AMIE y para el Censo (ficha de modelado).
-- La 2025 y la 2026 quedan en bronce: solo sirven para vigilar altas de códigos. Marcador: {{ARCHIVO}} = bronce/dpa/clasificador_2024.parquet
CREATE OR REPLACE TABLE etl.clasificador_canton AS
SELECT lpad(trim(dpa_canton), 4, '0') AS canton_codigo, trim(dpa_descan) AS canton_nombre,
       lpad(trim(dpa_provin), 2, '0') AS provincia_codigo, trim(dpa_despro) AS provincia_nombre
FROM read_parquet({{ARCHIVO}})
WHERE dpa_canton IS NOT NULL
ORDER BY 1;
