-- Plata · AMIE · paso 1: tipar y normalizar las filas de bronce de los años a cargar (CA13, CQ01)
-- Lee: bronce (Parquet, todo texto). Escribe: etl.amie_tipada (en memoria). Marcador: {{ARCHIVOS}} = lista de Parquet de bronce.
-- Regla: upper(trim()) del código AMIE; códigos geográficos con ceros a la izquierda; el separador de miles («1.234»)
-- se quita antes de castear (CQ01). Un valor que no castea DETIENE la corrida (el cast es estricto): no se descarta en silencio.
CREATE OR REPLACE TABLE etl.amie_tipada AS
SELECT CAST(left(trim("Año_lectivo"), 4) AS INTEGER)                                   AS anio_lectivo_id,
       upper(trim(Codigo_Institucion))                                                 AS amie,
       trim(Nombre_Institucion)                                                        AS nombre_institucion,
       lpad(trim(Cod_Provincia), 2, '0')                                               AS provincia_codigo,
       lpad(trim(Cod_Canton), 4, '0')                                                  AS canton_codigo,
       lpad(trim(Cod_Parroquia), 6, '0')                                               AS parroquia_codigo,
       trim(Sostenimiento)                                                             AS sostenimiento,
       trim(Area)                                                                      AS area,
       trim(Aceso_a_Internet)                                                          AS aceso_a_internet,
       CAST(CASE WHEN regexp_full_match(trim(Total_Estudiantes), '[0-9]{1,3}(\.[0-9]{3})+')
                 THEN replace(trim(Total_Estudiantes), '.', '') ELSE trim(Total_Estudiantes) END AS BIGINT) AS total_estudiantes
FROM read_parquet({{ARCHIVOS}});
