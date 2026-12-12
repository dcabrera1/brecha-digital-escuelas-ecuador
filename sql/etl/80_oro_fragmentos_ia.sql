-- Oro para IA (ADR-002) · fragmentos de texto por plantilla SQL (sin modelo de lenguaje). Lee SOLO tablas oro (vistas `oro.*` sobre la
-- carpeta de trabajo, ya escritas) y docs/fuentes/landing.csv para citar el archivo de Landing con su SHA-256.
-- Grano: una fila por pregunta, unidad y corte. P1 = cantón x año lectivo; P2 = celda ciclo x subnivel x área x sostenimiento con los DOS
-- lados (con y sin internet) publicados en oro (n >= 30 y >= 3 escuelas); P3 y P4 = cantón en 2025-2026. Clave: fragmento_id.
-- P2 hereda CA5: nunca sale un grupo suprimido ni una suma de celdas (sin totales por subnivel ni nacionales).
-- Parámetros: {{V_ESCUELA}}, {{V_GRUPO}}, {{V_CENSO}} = versión Delta de hecho_escuela_anio, hecho_evaluacion_grupo y hecho_censo_canton.
CREATE OR REPLACE TABLE etl.fragmentos_ia AS
WITH l AS (
    SELECT fuente, archivo, sha256,
           archivo || ' sha256:' || sha256 AS cita,
           CASE WHEN fuente = 'ineval' THEN CAST(2000 + CAST(regexp_extract(archivo, 'SEST([0-9]{2})', 1) AS INTEGER) - 1 AS INTEGER) END AS ciclo
    FROM read_csv('docs/fuentes/landing.csv', header = true, all_varchar = true)
    WHERE rol = 'nucleo' AND fuente IN ('amie', 'ineval', 'censo2022')
), amie AS (SELECT cita FROM l WHERE fuente = 'amie'),
   censo AS (SELECT cita FROM l WHERE fuente = 'censo2022'),
-- cifras por cantón y año (código del registro de ese año; nunca por nombre)
esc AS (
    SELECT h.anio_lectivo_id, h.canton_sk, sum(h.escuela_con_internet) AS n_con, count(*) AS n_tot,
           coalesce(sum(h.total_estudiantes) FILTER (WHERE h.escuela_con_internet = 0), 0) AS est_sin,
           coalesce(sum(h.total_estudiantes), 0) AS est_tot
    FROM oro.hecho_escuela_anio h WHERE h.canton_sk <> -1 GROUP BY ALL
),
-- P3 (D1): cuartil inferior, con empates, entre los cantones con 5 escuelas o más en 2025-2026 y Censo 2022
p3b AS (
    SELECT e.canton_sk, e.n_con, e.n_tot, 1.0 * e.n_con / e.n_tot AS pct_esc,
           1.0 * k.personas_5_mas_usan_internet / k.personas_5_mas AS pct_pob
    FROM esc e JOIN oro.hecho_censo_canton k USING (canton_sk) WHERE e.anio_lectivo_id = 2025
), p3q AS (
    SELECT quantile_disc(pct_esc, 0.25) AS q_esc, quantile_disc(pct_pob, 0.25) AS q_pob FROM p3b WHERE n_tot >= 5
), p1 AS (
    SELECT 'P1-' || c.canton_codigo || '-' || e.anio_lectivo_id AS fragmento_id, 'P1' AS pregunta, e.anio_lectivo_id,
           c.canton_codigo, NULL::INTEGER AS subnivel_id, NULL::VARCHAR AS area, NULL::VARCHAR AS sostenimiento,
           'En el año lectivo ' || a.etiqueta || ', ' || e.n_con || ' de ' || e.n_tot || ' escuelas del cantón ' || c.canton_nombre
             || ' (código ' || c.canton_codigo || ', ' || c.provincia_nombre || ') tenían internet ('
             || replace(printf('%.1f', 100.0 * e.n_con / e.n_tot), '.', ',') || ' %).' AS texto,
           'oro.hecho_escuela_anio · ' || amie.cita AS fuente,
           a.etiqueta AS fecha_corte, CAST({{V_ESCUELA}} AS BIGINT) AS version_delta, 'pública' AS clasificacion
    FROM esc e JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id), amie
), p2 AS (
    -- Solo celdas con los dos lados presentes en oro (oro ya guarda solo grupos publicables; se vuelve a exigir el mínimo)
    SELECT g.anio_lectivo_id, g.subnivel_id, p.area, p.sostenimiento,
           max(g.n_evaluados) FILTER (WHERE p.conectividad = 'Con internet') AS n_con,
           max(g.n_evaluados) FILTER (WHERE p.conectividad = 'Sin internet') AS n_sin,
           max(g.suma_fex_inev_x_inev / g.suma_fex_inev) FILTER (WHERE p.conectividad = 'Con internet') AS media_con,
           max(g.suma_fex_inev_x_inev / g.suma_fex_inev) FILTER (WHERE p.conectividad = 'Sin internet') AS media_sin
    FROM oro.hecho_evaluacion_grupo g JOIN oro.dim_perfil_escuela p USING (perfil_sk)
    WHERE g.n_evaluados >= 30 AND g.n_escuelas >= 3
    GROUP BY ALL HAVING count(*) = 2 AND n_con IS NOT NULL AND n_sin IS NOT NULL
), p2f AS (
    SELECT 'P2-' || k.anio_lectivo_id || '-' || k.subnivel_id || '-' || k.area || '-' || k.sostenimiento AS fragmento_id,
           'P2' AS pregunta, k.anio_lectivo_id, NULL::VARCHAR AS canton_codigo, k.subnivel_id, k.area, k.sostenimiento,
           'En el ciclo ' || a.etiqueta || ', subnivel ' || s.subnivel || ', escuelas de área ' || lower(k.area) || ' y sostenimiento '
             || lower(k.sostenimiento) || ': media ponderada de inev de ' || replace(printf('%.2f', k.media_con), '.', ',')
             || ' con internet (' || k.n_con || ' evaluados) y de ' || replace(printf('%.2f', k.media_sin), '.', ',')
             || ' sin internet (' || k.n_sin || ' evaluados), diferencia de '
             || replace(printf('%.2f', k.media_con - k.media_sin), '.', ',')
             || '. Es una asociación entre grupos, no un efecto.' AS texto,
           'oro.hecho_evaluacion_grupo · ' || l.cita AS fuente,
           a.etiqueta AS fecha_corte, CAST({{V_GRUPO}} AS BIGINT) AS version_delta, 'agregada' AS clasificacion
    FROM p2 k JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id) JOIN oro.dim_subnivel s USING (subnivel_id)
    JOIN l ON l.ciclo = k.anio_lectivo_id
), p3 AS (
    SELECT 'P3-' || c.canton_codigo || '-2025' AS fragmento_id, 'P3' AS pregunta, 2025 AS anio_lectivo_id, c.canton_codigo,
           NULL::INTEGER AS subnivel_id, NULL::VARCHAR AS area, NULL::VARCHAR AS sostenimiento,
           'En ' || a.etiqueta || ', el ' || replace(printf('%.1f', 100.0 * b.n_con / b.n_tot), '.', ',') || ' % de las ' || b.n_tot
             || ' escuelas del cantón ' || c.canton_nombre || ' (código ' || c.canton_codigo || ', ' || c.provincia_nombre
             || ') tienen internet; en el Censo 2022, el ' || replace(printf('%.1f', 100.0 * b.pct_pob), '.', ',')
             || ' % de su población de 5 años o más usa internet. Prioridad P3: '
             || CASE WHEN b.n_tot < 5 THEN 'sin clasificar (menos de 5 escuelas).'
                     WHEN b.pct_esc <= q.q_esc AND b.pct_pob <= q.q_pob THEN 'sí.' ELSE 'no.' END AS texto,
           'oro.hecho_escuela_anio, oro.hecho_censo_canton · ' || amie.cita || ' · ' || censo.cita AS fuente,
           a.etiqueta || ' y Censo 2022' AS fecha_corte,
           CAST(greatest({{V_ESCUELA}}, {{V_CENSO}}) AS BIGINT) AS version_delta, 'pública' AS clasificacion
    FROM p3b b JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_anio_lectivo a ON a.anio_lectivo_id = 2025, p3q q, amie, censo
), p4 AS (
    SELECT 'P4-' || c.canton_codigo || '-2025' AS fragmento_id, 'P4' AS pregunta, 2025 AS anio_lectivo_id, c.canton_codigo,
           NULL::INTEGER AS subnivel_id, NULL::VARCHAR AS area, NULL::VARCHAR AS sostenimiento,
           'En ' || a.etiqueta || ', ' || e.est_sin || ' de ' || e.est_tot || ' estudiantes del cantón ' || c.canton_nombre
             || ' (código ' || c.canton_codigo || ', ' || c.provincia_nombre || ') asisten a escuelas sin internet.' AS texto,
           'oro.hecho_escuela_anio · ' || amie.cita AS fuente,
           a.etiqueta AS fecha_corte, CAST({{V_ESCUELA}} AS BIGINT) AS version_delta, 'pública' AS clasificacion
    FROM esc e JOIN oro.dim_canton c USING (canton_sk) JOIN oro.dim_anio_lectivo a USING (anio_lectivo_id), amie
    WHERE e.anio_lectivo_id = 2025
)
SELECT * FROM p1 UNION ALL SELECT * FROM p2f UNION ALL SELECT * FROM p3 UNION ALL SELECT * FROM p4
ORDER BY pregunta, fragmento_id;
