-- Control CA05b · escrito 2026-12-12 (antes del código de transformación)
-- Cifras actualizadas el 2026-12-12 por la corrección de supresión complementaria (04-revision-privacidad.md); la lógica del control no cambió.
-- Qué prueba: que lo publicado de P2 + lo suprimido + los «Desconocido» = los evaluados con inev de plata, por ciclo (nada se pierde ni se publica de más),
--   y las cifras de supresión de la ficha de modelado   Capa: plata contra oro   Severidad: error
-- Resultado esperado: por ciclo 2022 / 2023 / 2024 (cifras [M] de la ficha, que `verificacion` recalcula):
--   grupos publicados 53 / 45 / 50; evaluados suprimidos 193 / 467 / 425; grupos suprimidos 7 / 13 / 9 (de 60 / 58 / 59);
--   publicados + suprimidos = evaluados con inev y con versión 36 078 / 47 270 / 47 308; y + desconocido = todos los evaluados con inev de plata en cada ciclo
-- Supuesto de nombres: plata.ineval_estudiante(anio_lectivo_id, inev NULL si no hay índice), oro.hecho_evaluacion_grupo(anio_lectivo_id, n_evaluados),
--   oro.resumen_supresion_p2(anio_lectivo_id, grupos_suprimidos, evaluados_suprimidos, evaluados_desconocido).
WITH pub AS (
    SELECT anio_lectivo_id AS anio, count(*) AS grupos, sum(n_evaluados) AS evaluados
    FROM oro.hecho_evaluacion_grupo GROUP BY anio_lectivo_id
), tot AS (
    SELECT anio_lectivo_id AS anio, count(inev) AS con_inev FROM plata.ineval_estudiante GROUP BY anio_lectivo_id
), res AS (
    SELECT anio_lectivo_id AS anio, grupos_suprimidos, evaluados_suprimidos, evaluados_desconocido FROM oro.resumen_supresion_p2
), m AS (
    SELECT t.anio, p.grupos, p.evaluados, r.grupos_suprimidos, r.evaluados_suprimidos, r.evaluados_desconocido, t.con_inev
    FROM tot t LEFT JOIN pub p USING (anio) LEFT JOIN res r USING (anio)
)
SELECT 'CA05b' AS control,
       'grupos_publicados=53/45/50; evaluados_suprimidos=193/467/425; grupos_suprimidos=7/13/9; publicados+suprimidos=36078/47270/47308; publicados+suprimidos+desconocido=evaluados_con_inev' AS esperado,
       'grupos_publicados=' || coalesce(string_agg(CAST(grupos AS VARCHAR), '/' ORDER BY anio), 'sin dato') ||
       '; evaluados_suprimidos=' || coalesce(string_agg(CAST(evaluados_suprimidos AS VARCHAR), '/' ORDER BY anio), 'sin dato') ||
       '; grupos_suprimidos=' || coalesce(string_agg(CAST(grupos_suprimidos AS VARCHAR), '/' ORDER BY anio), 'sin dato') ||
       '; publicados+suprimidos=' || coalesce(string_agg(CAST(evaluados + evaluados_suprimidos AS VARCHAR), '/' ORDER BY anio), 'sin dato') ||
       '; cuadra_con_evaluados_con_inev=' || coalesce(CAST(bool_and(evaluados + evaluados_suprimidos + evaluados_desconocido = con_inev) AS VARCHAR), 'sin dato') AS obtenido,
       coalesce(count(*) = 3
                AND string_agg(CAST(grupos AS VARCHAR), '/' ORDER BY anio) = '53/45/50'
                AND string_agg(CAST(evaluados_suprimidos AS VARCHAR), '/' ORDER BY anio) = '193/467/425'
                AND string_agg(CAST(grupos_suprimidos AS VARCHAR), '/' ORDER BY anio) = '7/13/9'
                AND string_agg(CAST(evaluados + evaluados_suprimidos AS VARCHAR), '/' ORDER BY anio) = '36078/47270/47308'
                AND bool_and(evaluados + evaluados_suprimidos + evaluados_desconocido = con_inev), false) AS ok
FROM m;
