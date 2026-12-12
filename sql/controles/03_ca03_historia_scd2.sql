-- Control CA03 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: SCD2 de dim_escuela: vigencias sin solape, una versión por (escuela, año) con registro, años sin registro sin versión, 0 discrepancias de Aceso_a_Internet
--   Capa: oro (dim_escuela, hecho_escuela_anio) contra plata   Severidad: error
-- Resultado esperado: solapes=0; (escuela,año) sin exactamente una versión=0; hecho sin su versión=0; años con versión pero sin registro=0;
--   escuelas con huecos=1088; discrepancias de internet=0; escuela_sk único=0 repetidas; (amie, vigente_desde) único=0 repetidas; máx. 1 vigente por amie
-- Supuesto de nombres: oro.dim_escuela(escuela_sk, amie, conectividad 'Con internet'/'Sin internet', vigente_desde, vigente_hasta (9999 = abierta), es_vigente);
--   oro.hecho_escuela_anio(anio_lectivo_id, amie, escuela_sk, escuela_con_internet); plata.amie_escuela_anio(aceso_a_internet 'Si'/'No'). La fila -1 «Desconocido» se excluye.
WITH v AS (
    SELECT * FROM oro.dim_escuela WHERE escuela_sk <> -1
), solapes AS (
    SELECT count(*) AS n
    FROM v a JOIN v b ON a.amie = b.amie AND a.escuela_sk < b.escuela_sk
                     AND a.vigente_desde <= b.vigente_hasta AND b.vigente_desde <= a.vigente_hasta
), una_version AS (
    SELECT count(*) AS n FROM (
        SELECT h.anio_lectivo_id, h.amie
        FROM oro.hecho_escuela_anio h
        LEFT JOIN v e ON e.amie = h.amie AND h.anio_lectivo_id BETWEEN e.vigente_desde AND e.vigente_hasta
        GROUP BY h.anio_lectivo_id, h.amie
        HAVING count(e.escuela_sk) <> 1)
), hecho_sin_su_version AS (
    SELECT count(*) AS n
    FROM oro.hecho_escuela_anio h
    LEFT JOIN v e ON e.escuela_sk = h.escuela_sk AND e.amie = h.amie
                 AND h.anio_lectivo_id BETWEEN e.vigente_desde AND e.vigente_hasta
    WHERE e.escuela_sk IS NULL
), inventadas AS (
    SELECT count(*) AS n FROM (
        SELECT e.amie, CAST(y.anio AS BIGINT) AS anio
        FROM v e, generate_series(CAST(e.vigente_desde AS BIGINT),
                                  CAST(least(e.vigente_hasta, (SELECT max(anio_lectivo_id) FROM oro.hecho_escuela_anio)) AS BIGINT)) AS y(anio)
    ) x
    ANTI JOIN oro.hecho_escuela_anio h ON h.amie = x.amie AND h.anio_lectivo_id = x.anio
), huecos AS (
    SELECT count(*) AS n FROM (
        SELECT amie FROM oro.hecho_escuela_anio GROUP BY amie
        HAVING max(anio_lectivo_id) - min(anio_lectivo_id) + 1 > count(DISTINCT anio_lectivo_id))
), discrepancias AS (
    SELECT count(*) AS n
    FROM oro.hecho_escuela_anio h
    LEFT JOIN plata.amie_escuela_anio p ON p.anio_lectivo_id = h.anio_lectivo_id AND p.amie = h.amie
    LEFT JOIN v e ON e.escuela_sk = h.escuela_sk
    WHERE p.amie IS NULL OR e.escuela_sk IS NULL
       OR (e.conectividad = 'Con internet') <> (p.aceso_a_internet = 'Si')
       OR h.escuela_con_internet <> CAST((p.aceso_a_internet = 'Si') AS INTEGER)
), claves AS (
    SELECT (SELECT count(*) FROM (SELECT escuela_sk FROM v GROUP BY escuela_sk HAVING count(*) > 1)) AS sk_rep,
           (SELECT count(*) FROM (SELECT amie, vigente_desde FROM v GROUP BY amie, vigente_desde HAVING count(*) > 1)) AS av_rep,
           (SELECT count(*) FROM (SELECT amie FROM v GROUP BY amie HAVING sum(CAST(es_vigente AS INTEGER)) > 1)) AS vig_mas_de_1
)
SELECT 'CA03' AS control,
       'solapes=0; una_version_incumple=0; hecho_sin_su_version=0; versiones_inventadas=0; escuelas_con_huecos=1088; discrepancias_internet=0; sk_repetidas=0; amie_desde_repetidas=0; amie_con_mas_de_1_vigente=0' AS esperado,
       'solapes=' || solapes.n || '; una_version_incumple=' || una_version.n || '; hecho_sin_su_version=' || hecho_sin_su_version.n ||
       '; versiones_inventadas=' || inventadas.n || '; escuelas_con_huecos=' || huecos.n || '; discrepancias_internet=' || discrepancias.n ||
       '; sk_repetidas=' || claves.sk_rep || '; amie_desde_repetidas=' || claves.av_rep || '; amie_con_mas_de_1_vigente=' || claves.vig_mas_de_1 AS obtenido,
       (solapes.n = 0 AND una_version.n = 0 AND hecho_sin_su_version.n = 0 AND inventadas.n = 0 AND huecos.n = 1088
        AND discrepancias.n = 0 AND claves.sk_rep = 0 AND claves.av_rep = 0 AND claves.vig_mas_de_1 = 0) AS ok
FROM solapes, una_version, hecho_sin_su_version, inventadas, huecos, discrepancias, claves;
