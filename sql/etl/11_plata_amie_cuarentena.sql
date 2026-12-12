-- Plata · AMIE · paso 2: cuarentena D4. Una clave (año, AMIE) repetida pone TODAS sus filas en cuarentena (con aviso, no se descarta)
-- y la clave queda fuera de plata y del hecho: para ese año la escuela «no tiene registro» (CA03).
-- Lee: etl.amie_tipada. Escribe: etl.amie_plata_nueva, etl.amie_cuarentena_nueva.
CREATE OR REPLACE TABLE etl.amie_cuarentena_nueva AS
SELECT t.*, 'clave (año, AMIE) repetida: D4' AS motivo,
       md5(concat_ws('|', t.anio_lectivo_id, t.amie, t.nombre_institucion, t.provincia_codigo, t.canton_codigo, t.parroquia_codigo,
                     t.sostenimiento, t.area, t.aceso_a_internet, t.total_estudiantes)) AS huella_fila
FROM etl.amie_tipada t
WHERE (t.anio_lectivo_id, t.amie) IN (SELECT (anio_lectivo_id, amie) FROM etl.amie_tipada GROUP BY ALL HAVING count(*) > 1);

CREATE OR REPLACE TABLE etl.amie_plata_nueva AS
SELECT * FROM etl.amie_tipada
WHERE (anio_lectivo_id, amie) NOT IN (SELECT (anio_lectivo_id, amie) FROM etl.amie_cuarentena_nueva)
ORDER BY anio_lectivo_id, amie;
