-- Oro lee SOLO de plata: vistas `src.*` sobre la plata de la carpeta de trabajo (marcador {{PLATA}} = carpeta plata/ de la corrida)
CREATE OR REPLACE VIEW src.amie_escuela_anio    AS SELECT * FROM delta_scan('{{PLATA}}/amie_escuela_anio');
CREATE OR REPLACE VIEW src.ineval_estudiante    AS SELECT * FROM read_parquet('{{PLATA}}/ineval_estudiante/*.parquet');
CREATE OR REPLACE VIEW src.ineval_escuela_grado AS SELECT * FROM read_parquet('{{PLATA}}/ineval_escuela_grado/*.parquet');
CREATE OR REPLACE VIEW src.censo_canton         AS SELECT * FROM read_parquet('{{PLATA}}/censo_canton.parquet');
CREATE OR REPLACE VIEW src.clasificador_canton  AS SELECT * FROM read_parquet('{{PLATA}}/clasificador_canton.parquet');
