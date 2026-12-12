-- Control CA02 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: grano de hecho_escuela_anio (una fila por institución y año) y cuarentena D4   Capa: bronce, plata, oro   Severidad: error
-- Resultado esperado: 0 claves (año, AMIE) repetidas en el hecho; cuarentena = 4 filas y 2 claves; hecho = plata;
--   hecho + cuarentena = filas leídas de bronce = 338 817 (interpretación de «filas de plata» del spec: plata + cuarentena = bronce, ficha de modelado, tabla de garantías)
-- Supuesto de nombres: oro.hecho_escuela_anio(anio_lectivo_id, amie), plata.amie_escuela_anio, plata.amie_cuarentena(anio_lectivo_id, amie), bronce.amie_historico.
WITH h AS (
    SELECT count(*) AS filas FROM oro.hecho_escuela_anio
), rep AS (
    SELECT count(*) AS n FROM (
        SELECT anio_lectivo_id, amie FROM oro.hecho_escuela_anio GROUP BY anio_lectivo_id, amie HAVING count(*) > 1)
), c AS (
    SELECT count(*) AS filas, count(DISTINCT (anio_lectivo_id, amie)) AS claves FROM plata.amie_cuarentena
), p AS (
    SELECT count(*) AS filas FROM plata.amie_escuela_anio
), b AS (
    SELECT count(*) AS filas FROM bronce.amie_historico
)
SELECT 'CA02' AS control,
       'repetidas=0; cuarentena=4 filas y 2 claves; hecho=plata; hecho+cuarentena=bronce=338817' AS esperado,
       'repetidas=' || rep.n || '; cuarentena=' || c.filas || ' filas y ' || c.claves || ' claves; hecho=' || h.filas ||
       '; plata=' || p.filas || '; hecho+cuarentena=' || (h.filas + c.filas) || '; bronce=' || b.filas AS obtenido,
       (rep.n = 0 AND c.filas = 4 AND c.claves = 2 AND h.filas = p.filas
        AND h.filas + c.filas = b.filas AND b.filas = 338817) AS ok
FROM h, rep, c, p, b;
