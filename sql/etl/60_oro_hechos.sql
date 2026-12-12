-- Oro · hechos. Lee `src.*` (plata) y las dimensiones ya construidas en etl.* (la unión INEVAL ↔ AMIE ocurre aquí, no en plata).
-- Grano: hecho_escuela_anio = una fila por institución y año con registro; hecho_evaluacion_grupo = una por ciclo, subnivel y perfil;
--        hecho_censo_canton = una por cantón del Censo.
CREATE OR REPLACE TABLE etl.hecho_escuela_anio AS
SELECT a.anio_lectivo_id, a.amie, e.escuela_sk, p.perfil_sk, c.canton_sk,
       CAST(a.aceso_a_internet = 'Si' AS INTEGER) AS escuela_con_internet,
       a.total_estudiantes
FROM src.amie_escuela_anio a
LEFT JOIN etl.dim_escuela e ON e.amie = a.amie AND e.escuela_sk <> -1 AND a.anio_lectivo_id BETWEEN e.vigente_desde AND e.vigente_hasta
LEFT JOIN etl.dim_perfil_escuela p ON p.conectividad = e.conectividad AND p.area = e.area AND p.sostenimiento = e.sostenimiento
LEFT JOIN etl.dim_canton c ON c.canton_codigo = a.canton_codigo
ORDER BY a.anio_lectivo_id, a.amie;

-- P2: cada celda escuela-grado se une con la versión de la escuela vigente en el año del ciclo (D5: área y sostenimiento de AMIE, no de INEVAL)
CREATE OR REPLACE TABLE etl.p2_celdas AS
SELECT g.anio_lectivo_id, g.grado, g.amie, g.n_evaluados, g.suma_fex_inev, g.suma_fex_inev_x_inev,
       coalesce(e.escuela_sk, -1) AS escuela_sk, p.perfil_sk
FROM src.ineval_escuela_grado g
LEFT JOIN etl.dim_escuela e ON upper(trim(e.amie)) = upper(trim(g.amie)) AND e.escuela_sk <> -1
                           AND g.anio_lectivo_id BETWEEN e.vigente_desde AND e.vigente_hasta
LEFT JOIN etl.dim_perfil_escuela p ON p.conectividad = e.conectividad AND p.area = e.area AND p.sostenimiento = e.sostenimiento;

-- Todos los grupos con versión; solo los de n >= 30 evaluados y >= 3 escuelas son publicables (CA05)
CREATE OR REPLACE TABLE etl.p2_grupos AS
SELECT anio_lectivo_id, grado AS subnivel_id, perfil_sk,
       CAST(sum(n_evaluados) AS BIGINT)                        AS n_evaluados,
       CAST(count(DISTINCT amie) AS BIGINT)                    AS n_escuelas,
       CAST(sum(suma_fex_inev) AS DOUBLE)                      AS suma_fex_inev,
       CAST(sum(suma_fex_inev_x_inev) AS DOUBLE)               AS suma_fex_inev_x_inev
FROM etl.p2_celdas WHERE escuela_sk <> -1
GROUP BY anio_lectivo_id, grado, perfil_sk;

-- Supresión primaria: n < 30 o < 3 escuelas. Supresión complementaria (revisión de privacidad 04, M1): si un ciclo x subnivel queda con
-- EXACTAMENTE un grupo suprimido, su n se despejaría restando lo publicado del total nacional; se suprime también el grupo publicado
-- de menor n (empate: menos escuelas, luego menor perfil_sk) para que lo no publicado sea la suma de al menos dos grupos (CA05c)
CREATE OR REPLACE TABLE etl.p2_publicacion AS
WITH base AS (
    SELECT *, (n_evaluados >= 30 AND n_escuelas >= 3) AS publicable FROM etl.p2_grupos
), par AS (
    SELECT anio_lectivo_id, subnivel_id, count(*) FILTER (WHERE NOT publicable) AS suprimidos FROM base GROUP BY 1, 2
), orden AS (
    SELECT b.*, p.suprimidos,
           row_number() OVER (PARTITION BY b.anio_lectivo_id, b.subnivel_id ORDER BY b.n_evaluados, b.n_escuelas, b.perfil_sk) AS rango
    FROM base b JOIN par p USING (anio_lectivo_id, subnivel_id) WHERE b.publicable
)
SELECT b.*, coalesce(NOT (o.suprimidos = 1 AND o.rango = 1), b.publicable) AS publicado
FROM base b LEFT JOIN orden o USING (anio_lectivo_id, subnivel_id, perfil_sk);

CREATE OR REPLACE TABLE etl.hecho_evaluacion_grupo AS
SELECT anio_lectivo_id, subnivel_id, perfil_sk, n_evaluados, n_escuelas, suma_fex_inev, suma_fex_inev_x_inev
FROM etl.p2_publicacion WHERE publicado
ORDER BY anio_lectivo_id, subnivel_id, perfil_sk;

-- Solo conteos (sin sumas de fex ni de inev, sin separar por subnivel): supresión complementaria (ficha de modelado)
CREATE OR REPLACE TABLE etl.resumen_supresion_p2 AS
SELECT c.anio_lectivo_id,
       CAST(coalesce(s.grupos_suprimidos, 0) AS BIGINT)      AS grupos_suprimidos,
       CAST(coalesce(s.evaluados_suprimidos, 0) AS BIGINT)   AS evaluados_suprimidos,
       CAST(coalesce(d.evaluados_desconocido, 0) AS BIGINT)  AS evaluados_desconocido
FROM (SELECT DISTINCT anio_lectivo_id FROM src.ineval_escuela_grado) c
LEFT JOIN (SELECT anio_lectivo_id, count(*) AS grupos_suprimidos, sum(n_evaluados) AS evaluados_suprimidos
           FROM etl.p2_publicacion WHERE NOT publicado GROUP BY 1) s USING (anio_lectivo_id)
LEFT JOIN (SELECT anio_lectivo_id, sum(n_evaluados) AS evaluados_desconocido
           FROM etl.p2_celdas WHERE escuela_sk = -1 GROUP BY 1) d USING (anio_lectivo_id)
ORDER BY 1;

CREATE OR REPLACE TABLE etl.hecho_censo_canton AS
SELECT c.canton_sk, k.personas_5_mas, k.personas_5_mas_usan_internet
FROM src.censo_canton k LEFT JOIN etl.dim_canton c ON c.canton_codigo = k.canton_codigo
ORDER BY c.canton_sk;
