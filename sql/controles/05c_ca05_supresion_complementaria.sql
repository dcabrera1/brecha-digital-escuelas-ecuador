-- Control CA05c · escrito 2026-12-12 (antes del código de transformación) · 12:05, antes del código de la corrección de supresión complementaria
-- Qué prueba: que la supresión de P2 no se pueda despejar por diferencia: (1) ningún par ciclo × subnivel tiene exactamente UN grupo suprimido
--   (grupos con versión − grupos publicados <> 1) y (2) lo no publicado de cada par (n con inev de plata − Σ n publicados) es 0 o >= 30,
--   así ningún grupo publicado ni suprimido sale como «total − suma de los demás publicados»   Capa: plata contra oro   Severidad: error
-- Resultado esperado: pares_con_un_solo_suprimido=0; pares_con_resto_entre_1_y_29=0 (revisión de privacidad 04, hallazgo M1: hoy el primero da 3)
-- Supuesto de nombres: plata.ineval_estudiante(anio_lectivo_id, grado, inev), plata.ineval_escuela_grado(anio_lectivo_id, grado, amie, n_evaluados),
--   oro.dim_escuela(amie, escuela_sk, vigente_desde, vigente_hasta, conectividad, area, sostenimiento), oro.hecho_evaluacion_grupo(anio_lectivo_id, subnivel_id, perfil_sk, n_evaluados).
WITH grupos AS (   -- grupos con versión de escuela (el mismo criterio de unión que el oro), con su n
    SELECT g.anio_lectivo_id AS anio, g.grado AS sub, e.conectividad, e.area, e.sostenimiento
    FROM plata.ineval_escuela_grado g
    JOIN oro.dim_escuela e ON upper(trim(e.amie)) = upper(trim(g.amie)) AND e.escuela_sk <> -1
                          AND g.anio_lectivo_id BETWEEN e.vigente_desde AND e.vigente_hasta
    GROUP BY 1, 2, 3, 4, 5
), con_version AS (
    SELECT anio, sub, count(*) AS grupos FROM grupos GROUP BY 1, 2
), publicados AS (
    SELECT anio_lectivo_id AS anio, subnivel_id AS sub, count(*) AS pub, sum(n_evaluados) AS n_pub
    FROM oro.hecho_evaluacion_grupo GROUP BY 1, 2
), total AS (
    SELECT anio_lectivo_id AS anio, grado AS sub, count(inev) AS n_total FROM plata.ineval_estudiante GROUP BY 1, 2
), par AS (
    SELECT t.anio, t.sub, coalesce(v.grupos, 0) - coalesce(p.pub, 0) AS suprimidos, t.n_total - coalesce(p.n_pub, 0) AS resto
    FROM total t LEFT JOIN con_version v USING (anio, sub) LEFT JOIN publicados p USING (anio, sub)
), m AS (
    SELECT count(*) AS pares,
           count(*) FILTER (WHERE suprimidos = 1) AS un_solo,
           count(*) FILTER (WHERE resto BETWEEN 1 AND 29) AS resto_bajo
    FROM par
)
SELECT 'CA05c' AS control,
       'pares_con_un_solo_grupo_suprimido=0; pares_con_resto_entre_1_y_29=0' AS esperado,
       'pares_con_un_solo_grupo_suprimido=' || un_solo || '; pares_con_resto_entre_1_y_29=' || resto_bajo || '; pares_revisados=' || pares AS obtenido,
       (pares > 0 AND un_solo = 0 AND resto_bajo = 0) AS ok
FROM m;
