-- Control CA07 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: P4 en 2025-2026: con internet + sin internet = total; sin internet = 231 501; cantones del Censo + 9006 (JUVAL) = total   Capa: oro   Severidad: error
-- Resultado esperado: total 4 039 650; sin dato de internet = 0 escuelas; sin internet 231 501; con internet = 4 039 650 - 231 501 = 3 808 149;
--   estudiantes en cantones del Censo + 337 de 9006 (8 escuelas) = 4 039 650; 222 cantones en el corte de P4 (221 + 9006)
-- Supuesto de nombres: oro.hecho_escuela_anio(anio_lectivo_id = 2025, canton_sk, escuela_con_internet 0/1, total_estudiantes), oro.dim_canton(canton_sk, canton_codigo, en_censo_2022).
WITH h AS (
    SELECT sum(total_estudiantes) AS total,
           sum(total_estudiantes) FILTER (WHERE escuela_con_internet = 1) AS con_internet,
           sum(total_estudiantes) FILTER (WHERE escuela_con_internet = 0) AS sin_internet,
           count(*) FILTER (WHERE escuela_con_internet IS NULL) AS escuelas_sin_dato,
           count(DISTINCT canton_sk) AS cantones
    FROM oro.hecho_escuela_anio WHERE anio_lectivo_id = 2025
), j AS (
    SELECT sum(h.total_estudiantes) FILTER (WHERE c.en_censo_2022) AS en_censo,
           sum(h.total_estudiantes) FILTER (WHERE c.canton_codigo = '9006') AS juval,
           count(*) FILTER (WHERE c.canton_codigo = '9006') AS escuelas_9006
    FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c USING (canton_sk)
    WHERE h.anio_lectivo_id = 2025
)
SELECT 'CA07' AS control,
       'total=4039650; sin_dato=0; sin_internet=231501; con+sin=total; censo+9006=total (9006: 337 estudiantes en 8 escuelas); cantones=222' AS esperado,
       'total=' || coalesce(CAST(total AS VARCHAR), 'sin dato') || '; sin_dato=' || escuelas_sin_dato ||
       '; sin_internet=' || coalesce(CAST(sin_internet AS VARCHAR), 'sin dato') ||
       '; con+sin=' || coalesce(CAST(con_internet + sin_internet AS VARCHAR), 'sin dato') ||
       '; censo+9006=' || coalesce(CAST(en_censo + juval AS VARCHAR), 'sin dato') ||
       ' (9006: ' || coalesce(CAST(juval AS VARCHAR), '0') || ' estudiantes en ' || escuelas_9006 || ' escuelas); cantones=' || cantones AS obtenido,
       coalesce(total = 4039650 AND escuelas_sin_dato = 0 AND sin_internet = 231501 AND con_internet + sin_internet = total
                AND en_censo + juval = total AND juval = 337 AND escuelas_9006 = 8 AND cantones = 222, false) AS ok
FROM h, j;
