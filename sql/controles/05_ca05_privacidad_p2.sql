-- Control CA05 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: privacidad en oro: sin columnas personales, sin grano de persona ni de escuela de INEVAL, P2 con n >= 30 y >= 3 escuelas,
--   y sin totales que contengan grupos suprimidos (supresión complementaria por diseño, ficha de modelado «Supresión de P2»)   Capa: oro   Severidad: error
-- Resultado esperado: columnas personales en oro=0; tablas de oro con medidas de INEVAL y clave de escuela/persona=0; tablas de oro que se llamen ineval_*=0;
--   filas de hecho_evaluacion_grupo con n_evaluados<30 o n_escuelas<3 =0; columnas de resumen_supresion_p2 = solo
--   (anio_lectivo_id, grupos_suprimidos, evaluados_suprimidos, evaluados_desconocido) y una fila por ciclo; sumas de fex/inev solo en hecho_evaluacion_grupo
-- Supuesto de nombres: las vistas del esquema oro (00_soporte) muestran las columnas reales de las tablas Delta en information_schema.
--   Lista de columnas personales: codigo, sexo, tp_sexo, na_eano, anio_nacimiento, etnia, etnibee, isec, quintil (ficha-ineval, «Datos personales»).
WITH col AS (
    SELECT lower(table_name) AS t, lower(column_name) AS c FROM information_schema.columns
    WHERE table_schema = 'oro' AND table_catalog = current_database()   -- sin el esquema oro de Postgres adjunto
), personales AS (
    SELECT count(*) AS n FROM col
    WHERE c IN ('codigo', 'sexo', 'tp_sexo', 'na_eano', 'anio_nacimiento', 'etnia', 'etnibee', 'isec', 'quintil')
), grano_ineval AS (
    SELECT count(*) AS n FROM (
        SELECT t FROM col GROUP BY t
        HAVING count(*) FILTER (WHERE c IN ('n_evaluados', 'suma_fex_inev', 'suma_fex_inev_x_inev', 'inev', 'fex_inev')) > 0
           AND count(*) FILTER (WHERE c IN ('amie', 'escuela_sk', 'codigo')) > 0)
), nombres_ineval AS (
    SELECT count(DISTINCT t) AS n FROM col WHERE t LIKE 'ineval%'
), p2_bajo AS (
    SELECT count(*) AS n FROM oro.hecho_evaluacion_grupo WHERE n_evaluados < 30 OR n_escuelas < 3
), p2_nulos AS (
    SELECT count(*) AS n FROM oro.hecho_evaluacion_grupo WHERE n_evaluados IS NULL OR n_escuelas IS NULL
), resumen_cols AS (
    SELECT string_agg(c, ',' ORDER BY c) AS cols FROM col WHERE t = 'resumen_supresion_p2'
), resumen_filas AS (
    SELECT count(*) AS filas, count(DISTINCT anio_lectivo_id) AS ciclos FROM oro.resumen_supresion_p2
), sumas_fuera AS (
    SELECT count(DISTINCT t) AS n FROM col
    WHERE c IN ('suma_fex_inev', 'suma_fex_inev_x_inev', 'fex_inev', 'inev') AND t <> 'hecho_evaluacion_grupo'
)
SELECT 'CA05' AS control,
       'personales=0; grano_ineval=0; tablas_ineval=0; p2_bajo_minimo=0; p2_nulos=0; resumen=anio_lectivo_id,evaluados_desconocido,evaluados_suprimidos,grupos_suprimidos con una fila por ciclo; sumas_fex_fuera_del_hecho=0' AS esperado,
       'personales=' || personales.n || '; grano_ineval=' || grano_ineval.n || '; tablas_ineval=' || nombres_ineval.n ||
       '; p2_bajo_minimo=' || p2_bajo.n || '; p2_nulos=' || p2_nulos.n ||
       '; resumen=' || coalesce(resumen_cols.cols, 'sin tabla') || ' con ' || resumen_filas.filas || ' filas y ' || resumen_filas.ciclos || ' ciclos' ||
       '; sumas_fex_fuera_del_hecho=' || sumas_fex.n AS obtenido,
       (personales.n = 0 AND grano_ineval.n = 0 AND nombres_ineval.n = 0 AND p2_bajo.n = 0 AND p2_nulos.n = 0
        AND coalesce(resumen_cols.cols, '') = 'anio_lectivo_id,evaluados_desconocido,evaluados_suprimidos,grupos_suprimidos'
        AND resumen_filas.filas = resumen_filas.ciclos AND resumen_filas.filas > 0
        AND sumas_fex.n = 0) AS ok
FROM personales, grano_ineval, nombres_ineval, p2_bajo, p2_nulos, resumen_cols, resumen_filas, sumas_fuera AS sumas_fex;
