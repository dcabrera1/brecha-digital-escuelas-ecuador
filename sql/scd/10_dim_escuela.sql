-- SCD2 de dim_escuela con el AÑO LECTIVO como unidad de tiempo (ficha de modelado). Lee solo src.amie_escuela_anio (plata).
--   Tipo 2: conectividad, área, sostenimiento. Tipo 1: nombre_ultimo y parroquia_codigo_ultima (el valor del último año de la escuela).
--   Una versión nueva nace cuando cambia un atributo tipo 2 o cuando hay un hueco (un año sin registro no tiene versión y no se inventa).
--   vigente_hasta = último año con registro de la versión; 9999 si la versión llega hasta el último año cargado (es_vigente).
--   Una escuela ausente en el último año cargado queda sin versión vigente.
--   escuela_sk = row_number() ordenado por (vigente_desde, amie): estable con el incremento porque las versiones nuevas empiezan en el año nuevo.
CREATE OR REPLACE TABLE etl.dim_escuela AS
WITH base AS (
    SELECT anio_lectivo_id AS anio, amie, aceso_a_internet, area, sostenimiento, nombre_institucion, parroquia_codigo
    FROM src.amie_escuela_anio),
marcado AS (
    SELECT *, CASE WHEN lag(anio) OVER w = anio - 1
                    AND lag(aceso_a_internet) OVER w = aceso_a_internet
                    AND lag(area) OVER w = area
                    AND lag(sostenimiento) OVER w = sostenimiento THEN 0 ELSE 1 END AS nueva
    FROM base WINDOW w AS (PARTITION BY amie ORDER BY anio)),
islas AS (
    SELECT *, sum(nueva) OVER (PARTITION BY amie ORDER BY anio) AS isla FROM marcado),
versiones AS (
    SELECT amie, isla, min(anio) AS vigente_desde, max(anio) AS ultimo_anio,
           any_value(aceso_a_internet) AS aceso_a_internet, any_value(area) AS area, any_value(sostenimiento) AS sostenimiento
    FROM islas GROUP BY amie, isla),
ultimo AS (SELECT max(anio) AS anio_max FROM base),
tipo1 AS (
    SELECT amie, arg_max(nombre_institucion, anio) AS nombre_ultimo, arg_max(parroquia_codigo, anio) AS parroquia_codigo_ultima
    FROM base GROUP BY amie)
SELECT CAST(row_number() OVER (ORDER BY v.vigente_desde, v.amie) AS INTEGER)           AS escuela_sk,
       v.amie,
       CASE v.aceso_a_internet WHEN 'Si' THEN 'Con internet' ELSE 'Sin internet' END   AS conectividad,
       v.area, v.sostenimiento,
       t.nombre_ultimo, t.parroquia_codigo_ultima,
       CAST(v.vigente_desde AS INTEGER)                                                 AS vigente_desde,
       CAST(CASE WHEN v.ultimo_anio = u.anio_max THEN 9999 ELSE v.ultimo_anio END AS INTEGER) AS vigente_hasta,
       v.ultimo_anio = u.anio_max                                                       AS es_vigente
FROM versiones v JOIN tipo1 t USING (amie), ultimo u
UNION ALL
-- Fila «Desconocido» (D3): sin vigencia, para los evaluados de INEVAL cuya escuela no está en AMIE ese año
SELECT -1, 'DESCONOCIDO', 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido', NULL, NULL, NULL, false
ORDER BY escuela_sk;
