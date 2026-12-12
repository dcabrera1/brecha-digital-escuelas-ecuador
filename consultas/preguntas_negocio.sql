-- Preguntas de negocio P1-P4 sobre oro (las 8 tablas de la estrella). Cada bloque `-- name: <id>` lo ejecuta el notebook (pipeline/consultas.py).
-- Grano declarado en cada bloque. Los cantones se agrupan por CÓDIGO, nunca por nombre (en 2025-26 BOLIVAR y OLMEDO son dos cantones cada uno).
-- Los cuartiles (D1) usan el percentil 25 con empates incluidos (quantile_disc) entre los cantones con 5 escuelas o más en 2025-2026; 9006 no es cantón.

-- name: p1_serie_nacional
-- Grano: un % por año lectivo (todo el país). El % es una razón: se calcula como suma(con internet) / cuenta(escuelas), nunca se promedia.
SELECT a.etiqueta AS anio_lectivo, count(*) AS escuelas, sum(h.escuela_con_internet) AS con_internet,
       round(100.0 * sum(h.escuela_con_internet) / count(*), 1) AS pct_con_internet
FROM oro.hecho_escuela_anio h JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id)
GROUP BY a.anio_lectivo_id, a.etiqueta ORDER BY a.anio_lectivo_id;

-- name: p1_por_provincia_area_sostenimiento
-- Grano: año lectivo x provincia x área x sostenimiento (geografía y perfil de ese año). Se muestran 2009-2010, 2024-2025 y 2025-2026.
SELECT a.etiqueta AS anio_lectivo, c.provincia_codigo, c.provincia_nombre, p.area, p.sostenimiento, count(*) AS escuelas,
       round(100.0 * sum(h.escuela_con_internet) / count(*), 1) AS pct_con_internet
FROM oro.hecho_escuela_anio h JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id)
JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_perfil_escuela p USING (perfil_sk)
WHERE h.anio_lectivo_id IN (2009, 2024, 2025)
GROUP BY ALL ORDER BY c.provincia_codigo, p.area, p.sostenimiento, a.etiqueta;

-- name: p1_cantones_rezagados
-- Grano: un cantón (código) en 2025-2026. Rezagado = % de escuelas con internet en el cuartil inferior (D1).
WITH esc AS (SELECT canton_sk, avg(escuela_con_internet) AS pct_esc, count(*) AS n_escuelas
             FROM oro.hecho_escuela_anio WHERE anio_lectivo_id = 2025 GROUP BY canton_sk),
     base AS (SELECT * FROM esc JOIN oro.dim_canton USING (canton_sk) WHERE n_escuelas >= 5 AND canton_codigo <> '9006'),
     u AS (SELECT quantile_disc(pct_esc, 0.25) AS q FROM base)
SELECT canton_codigo, canton_nombre, provincia_nombre, n_escuelas, round(100 * pct_esc, 1) AS pct_escuelas_con_internet
FROM base, u WHERE pct_esc <= q ORDER BY pct_esc, canton_codigo;

-- name: p2_brecha
-- Grano: ciclo x subnivel x área x sostenimiento, solo celdas con grupos publicados (n >= 30 y >= 3 escuelas) con Y sin internet.
-- Asociación entre grupos, no efecto causal. media = suma(fex*inev) / suma(fex); brecha = media con internet - media sin internet.
SELECT a.etiqueta AS ciclo, s.subnivel, p.area, p.sostenimiento,
       round(sum(g.suma_fex_inev_x_inev) FILTER (p.conectividad = 'Con internet') / sum(g.suma_fex_inev) FILTER (p.conectividad = 'Con internet'), 1) AS media_con_internet,
       round(sum(g.suma_fex_inev_x_inev) FILTER (p.conectividad = 'Sin internet') / sum(g.suma_fex_inev) FILTER (p.conectividad = 'Sin internet'), 1) AS media_sin_internet,
       round(sum(g.suma_fex_inev_x_inev) FILTER (p.conectividad = 'Con internet') / sum(g.suma_fex_inev) FILTER (p.conectividad = 'Con internet')
           - sum(g.suma_fex_inev_x_inev) FILTER (p.conectividad = 'Sin internet') / sum(g.suma_fex_inev) FILTER (p.conectividad = 'Sin internet'), 1) AS brecha,
       sum(g.n_evaluados) FILTER (p.conectividad = 'Con internet') AS n_con, sum(g.n_evaluados) FILTER (p.conectividad = 'Sin internet') AS n_sin
FROM oro.hecho_evaluacion_grupo g JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id)
JOIN oro.dim_subnivel s USING (subnivel_id) JOIN oro.dim_perfil_escuela p USING (perfil_sk)
GROUP BY a.etiqueta, s.orden, s.subnivel, p.area, p.sostenimiento
HAVING count(*) FILTER (p.conectividad = 'Con internet') > 0 AND count(*) FILTER (p.conectividad = 'Sin internet') > 0
ORDER BY a.etiqueta, s.orden, p.area, p.sostenimiento;

-- name: p3_priorizacion
-- Grano: un cantón (código) en 2025-2026 con Censo 2022. Prioridad = cuartil inferior en escuelas con internet Y en uso de internet de 5+ años (D1).
WITH esc AS (SELECT canton_sk, avg(escuela_con_internet) AS pct_esc, count(*) AS n_escuelas
             FROM oro.hecho_escuela_anio WHERE anio_lectivo_id = 2025 GROUP BY canton_sk),
     base AS (SELECT e.*, c.canton_codigo, c.canton_nombre, c.provincia_nombre, k.personas_5_mas_usan_internet * 1.0 / k.personas_5_mas AS pct_pob
              FROM esc e JOIN oro.dim_canton c USING (canton_sk) JOIN oro.hecho_censo_canton k USING (canton_sk) WHERE e.n_escuelas >= 5),
     u AS (SELECT quantile_disc(pct_esc, 0.25) AS q_esc, quantile_disc(pct_pob, 0.25) AS q_pob FROM base)
SELECT canton_codigo, canton_nombre, provincia_nombre, n_escuelas, round(100 * pct_esc, 1) AS pct_escuelas_con_internet,
       round(100 * pct_pob, 1) AS pct_poblacion_usa_internet
FROM base, u WHERE pct_esc <= q_esc AND pct_pob <= q_pob ORDER BY pct_esc, pct_pob;

-- name: p4_estudiantes_sin_internet
-- Grano: un cantón (código) en 2025-2026. Suma de estudiantes de escuelas sin internet (total_estudiantes es aditiva entre escuelas).
SELECT c.canton_codigo, c.canton_nombre, c.provincia_nombre,
       coalesce(sum(h.total_estudiantes) FILTER (h.escuela_con_internet = 0), 0) AS estudiantes_sin_internet,
       sum(h.total_estudiantes) AS estudiantes_total
FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c USING (canton_sk)
WHERE h.anio_lectivo_id = 2025
GROUP BY ALL ORDER BY estudiantes_sin_internet DESC, c.canton_codigo;
