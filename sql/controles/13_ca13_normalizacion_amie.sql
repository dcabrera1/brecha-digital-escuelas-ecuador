-- Control CA13 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: el código AMIE se compara con upper(trim()) en todas las fuentes; 09h02009 queda con una sola clave y la unión INEVAL ↔ AMIE del mismo año usa los códigos normalizados   Capa: plata, oro   Severidad: error
-- Resultado esperado: códigos de plata (AMIE e INEVAL) y de oro distintos de upper(trim(código)) = 0; claves distintas de 09H02009 en dim_escuela y en el hecho = 1;
--   evaluados de INEVAL que unen con AMIE del mismo año: 50 475 (2023-2024) y 50 578 (2024-2025); sin normalizar serían 50 335 y 50 508 (cifras del spec, no se recalculan aquí)
-- Evidencia informativa en `obtenido` (no cuenta para ok): cuántas grafías crudas de 09H02009 trae bronce (se espera 2: 09H02009 y 09h02009).
-- Supuesto de nombres: plata.amie_escuela_anio(amie), plata.ineval_estudiante(anio_lectivo_id, amie), oro.dim_escuela(amie), oro.hecho_escuela_anio(anio_lectivo_id, amie), bronce.amie_historico(Codigo_Institucion).
WITH sin_normalizar AS (
    SELECT (SELECT count(*) FROM plata.amie_escuela_anio WHERE amie <> upper(trim(amie))) +
           (SELECT count(*) FROM plata.ineval_estudiante WHERE amie <> upper(trim(amie))) +
           (SELECT count(*) FROM oro.dim_escuela WHERE amie <> upper(trim(amie))) +
           (SELECT count(*) FROM oro.hecho_escuela_anio WHERE amie <> upper(trim(amie))) AS n
), una_clave AS (
    SELECT (SELECT count(DISTINCT amie) FROM oro.dim_escuela WHERE upper(trim(amie)) = '09H02009') AS en_dim,
           (SELECT count(DISTINCT amie) FROM oro.hecho_escuela_anio WHERE upper(trim(amie)) = '09H02009') AS en_hecho,
           (SELECT count(DISTINCT Codigo_Institucion) FROM bronce.amie_historico WHERE upper(trim(Codigo_Institucion)) = '09H02009') AS grafias_bronce
), union_mismo_anio AS (
    SELECT count(*) FILTER (WHERE i.anio_lectivo_id = 2023) AS u23, count(*) FILTER (WHERE i.anio_lectivo_id = 2024) AS u24
    FROM plata.ineval_estudiante i
    JOIN oro.hecho_escuela_anio h
      ON upper(trim(h.amie)) = upper(trim(i.amie)) AND h.anio_lectivo_id = i.anio_lectivo_id
    WHERE i.anio_lectivo_id IN (2023, 2024)
)
SELECT 'CA13' AS control,
       'sin_normalizar=0; claves_09H02009=1 en dim y hecho; unen_2023=50475; unen_2024=50578' AS esperado,
       'sin_normalizar=' || sin_normalizar.n || '; claves_09H02009=' || una_clave.en_dim || ' en dim y ' || una_clave.en_hecho || ' en hecho' ||
       '; unen_2023=' || u23 || '; unen_2024=' || u24 || '; grafias_crudas_en_bronce=' || una_clave.grafias_bronce AS obtenido,
       (sin_normalizar.n = 0 AND una_clave.en_dim = 1 AND una_clave.en_hecho = 1 AND u23 = 50475 AND u24 = 50578) AS ok
FROM sin_normalizar, una_clave, union_mismo_anio;
