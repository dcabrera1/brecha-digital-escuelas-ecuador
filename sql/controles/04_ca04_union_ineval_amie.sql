-- Control CA04 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: cada evaluado de INEVAL une con la versión de dim_escuela vigente en el año de su ciclo; el JOIN no multiplica ni pierde filas; los «Desconocido» se cuentan   Capa: plata contra oro   Severidad: error
-- Resultado esperado: evaluados por ciclo 39 339 / 50 545 / 50 578; con versión 39 339 / 50 475 / 50 578; sin versión (escuela_sk = -1) 0 / 70 / 0;
--   filas después del JOIN = filas antes en cada ciclo; evaluados_desconocido de 2023-2024 en resumen_supresion_p2 = 69 (los 70 menos 1 sin inev, cifra [M] de la ficha)
-- Supuesto de nombres: plata.ineval_estudiante(anio_lectivo_id 2022/2023/2024, amie, inev), oro.dim_escuela, oro.resumen_supresion_p2(anio_lectivo_id, evaluados_desconocido).
--   El JOIN se hace aquí con upper(trim()) en ambos lados, como en la ficha de modelado (la unión real ocurre al cargar oro).
WITH j AS (
    SELECT i.anio_lectivo_id AS anio, i.codigo, e.escuela_sk
    FROM plata.ineval_estudiante i
    LEFT JOIN oro.dim_escuela e
           ON upper(trim(e.amie)) = upper(trim(i.amie)) AND e.escuela_sk <> -1
          AND i.anio_lectivo_id BETWEEN e.vigente_desde AND e.vigente_hasta
), antes AS (
    SELECT anio_lectivo_id AS anio, count(*) AS n FROM plata.ineval_estudiante GROUP BY anio_lectivo_id
), despues AS (
    SELECT anio, count(*) AS n, count(escuela_sk) AS con_version FROM j GROUP BY anio
), r AS (
    SELECT max(a.n) FILTER (WHERE a.anio = 2022) AS t22, max(a.n) FILTER (WHERE a.anio = 2023) AS t23, max(a.n) FILTER (WHERE a.anio = 2024) AS t24,
           max(d.con_version) FILTER (WHERE d.anio = 2022) AS v22, max(d.con_version) FILTER (WHERE d.anio = 2023) AS v23, max(d.con_version) FILTER (WHERE d.anio = 2024) AS v24,
           bool_and(a.n = d.n) AS sin_multiplicar
    FROM antes a JOIN despues d USING (anio)
), desc_p2 AS (
    SELECT max(evaluados_desconocido) FILTER (WHERE anio_lectivo_id = 2023) AS d23 FROM oro.resumen_supresion_p2
)
SELECT 'CA04' AS control,
       'total=39339/50545/50578; con_version=39339/50475/50578; sin_version=0/70/0; filas_JOIN=filas_antes; evaluados_desconocido_2023=69' AS esperado,
       'total=' || coalesce(t22, 0) || '/' || coalesce(t23, 0) || '/' || coalesce(t24, 0) ||
       '; con_version=' || coalesce(v22, 0) || '/' || coalesce(v23, 0) || '/' || coalesce(v24, 0) ||
       '; sin_version=' || (coalesce(t22, 0) - coalesce(v22, 0)) || '/' || (coalesce(t23, 0) - coalesce(v23, 0)) || '/' || (coalesce(t24, 0) - coalesce(v24, 0)) ||
       '; filas_JOIN=filas_antes: ' || coalesce(CAST(sin_multiplicar AS VARCHAR), 'sin dato') ||
       '; evaluados_desconocido_2023=' || coalesce(CAST(d23 AS VARCHAR), 'sin dato') AS obtenido,
       coalesce(t22 = 39339 AND t23 = 50545 AND t24 = 50578
                AND v22 = 39339 AND v23 = 50475 AND v24 = 50578
                AND sin_multiplicar AND d23 = 69, false) AS ok
FROM r, desc_p2;
