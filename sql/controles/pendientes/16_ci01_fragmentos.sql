-- Control CI01 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: la capa oro para IA (ADR-002): cada fragmento lleva fuente, fecha de corte, versión y clasificación; ningún fragmento sale de un grupo
--   suprimido de P2 ni de una suma de celdas de P2 (CA5); la cifra del texto = la cifra recalculada en oro, en una muestra de 20 por pregunta   Capa: oro (fragmentos_ia)   Severidad: error
-- Resultado esperado: filas>0 con fragmento_id único; preguntas=4 (P1..P4); sin_trazabilidad=0; fuente_mal_formada=0; fecha_incoherente=0;
--   clasificacion_invalida=0; clave_incompleta=0 (un P2 sin subnivel, área o sostenimiento sería un total); p2_de_grupo_suprimido=0; inev_fuera_de_p2=0;
--   cifras distintas de oro en la muestra=0 (un texto que la expresión no puede leer cuenta como distinto)
-- Solo se ejecuta si se generó la capa IA (opcional +3): pipeline/controles.py debe omitirlo, como a CS01, si no existe data/oro/fragmentos_ia; si existe, es error.
-- Vista que falta en 00_soporte (no se agrega desde aquí; va junto a las demás de oro para que apunte a la carpeta temporal antes de publicar):
--   CREATE OR REPLACE VIEW oro.fragmentos_ia AS SELECT * FROM delta_scan('data/oro/fragmentos_ia');
-- Supuesto de nombres (ADR-002): fragmento_id, pregunta ('P1'..'P4'), anio_lectivo_id, canton_codigo (P1, P3, P4), subnivel_id, area, sostenimiento (P2),
--   texto, fuente, fecha_corte, version_delta, clasificacion ('pública' | 'agregada'). Las cifras del texto siguen las plantillas del ADR-002: enteros sin
--   separador de miles, decimales con coma (printf + replace). Muestra reproducible: las 20 primeras por hash(fragmento_id) en cada pregunta.
--   La marca «Prioridad P3: sí|no» no se recalcula aquí (cuartiles de D1): la comprueba la consulta de P3.
WITH f AS (
    SELECT * FROM oro.fragmentos_ia
), base AS (
    SELECT count(*) AS filas, count(DISTINCT f.fragmento_id) AS ids,
           count(DISTINCT f.pregunta) FILTER (WHERE f.pregunta IN ('P1', 'P2', 'P3', 'P4')) AS preguntas,
           count(*) FILTER (WHERE f.fragmento_id IS NULL OR f.texto IS NULL OR trim(f.texto) = '' OR f.fuente IS NULL OR trim(f.fuente) = ''
                              OR f.fecha_corte IS NULL OR trim(CAST(f.fecha_corte AS VARCHAR)) = '' OR f.version_delta IS NULL) AS sin_trazabilidad,
           count(*) FILTER (WHERE NOT coalesce(regexp_matches(f.fuente, 'oro\.[a-z_]+') AND regexp_matches(f.fuente, 'sha256:[0-9a-f]{64}'), false)) AS fuente_mal,
           count(*) FILTER (WHERE CAST(f.fecha_corte AS VARCHAR) IS DISTINCT FROM
                              CASE WHEN f.pregunta = 'P3' THEN a.etiqueta || ' y Censo 2022' ELSE a.etiqueta END) AS fecha_incoherente,
           count(*) FILTER (WHERE f.clasificacion IS NULL OR f.clasificacion NOT IN ('pública', 'agregada')
                              OR (f.pregunta = 'P2') IS DISTINCT FROM (f.clasificacion = 'agregada')) AS clasif_mal,
           count(*) FILTER (WHERE NOT coalesce(CASE f.pregunta
                                  WHEN 'P1' THEN f.anio_lectivo_id IS NOT NULL AND f.canton_codigo IS NOT NULL
                                  WHEN 'P2' THEN f.anio_lectivo_id IS NOT NULL AND f.subnivel_id IS NOT NULL AND f.area IS NOT NULL
                                                 AND f.sostenimiento IS NOT NULL AND f.canton_codigo IS NULL
                                  WHEN 'P3' THEN f.anio_lectivo_id = 2025 AND f.canton_codigo IS NOT NULL
                                  WHEN 'P4' THEN f.anio_lectivo_id = 2025 AND f.canton_codigo IS NOT NULL
                                  ELSE false END, false)) AS clave_incompleta,
           count(*) FILTER (WHERE f.pregunta IS DISTINCT FROM 'P2'
                              AND (lower(f.texto) LIKE '%inev%' OR lower(f.texto) LIKE '%evaluad%')) AS inev_fuera
    FROM f LEFT JOIN oro.dim_anio_lectivo a ON a.anio_lectivo_id = f.anio_lectivo_id
), p2_pub AS (   -- celdas de P2 en oro (oro solo guarda grupos con n >= 30 y >= 3 escuelas; se vuelve a exigir aquí)
    SELECT g.anio_lectivo_id, g.subnivel_id, p.area, p.sostenimiento, count(*) AS lados,
           bool_and(g.n_evaluados >= 30 AND g.n_escuelas >= 3) AS sobre_minimo,
           max(g.n_evaluados) FILTER (WHERE p.conectividad = 'Con internet') AS n_con,
           max(g.n_evaluados) FILTER (WHERE p.conectividad = 'Sin internet') AS n_sin,
           max(g.suma_fex_inev_x_inev / g.suma_fex_inev) FILTER (WHERE p.conectividad = 'Con internet') AS media_con,
           max(g.suma_fex_inev_x_inev / g.suma_fex_inev) FILTER (WHERE p.conectividad = 'Sin internet') AS media_sin
    FROM oro.hecho_evaluacion_grupo g JOIN oro.dim_perfil_escuela p ON p.perfil_sk = g.perfil_sk
    GROUP BY ALL
), supr AS (
    SELECT count(*) AS p2_suprimidos
    FROM f LEFT JOIN p2_pub k ON k.anio_lectivo_id = f.anio_lectivo_id AND k.subnivel_id = f.subnivel_id
                             AND k.area = f.area AND k.sostenimiento = f.sostenimiento
    WHERE f.pregunta = 'P2'
      AND (k.lados IS DISTINCT FROM 2 OR k.n_con IS NULL OR k.n_sin IS NULL OR NOT coalesce(k.sobre_minimo, false))
), p_oro AS (    -- P1, P3 y P4: cifras por año lectivo y cantón (código del registro de ese año)
    SELECT h.anio_lectivo_id, c.canton_codigo, sum(h.escuela_con_internet) AS n_con, count(*) AS n_tot,
           coalesce(sum(h.total_estudiantes) FILTER (WHERE h.escuela_con_internet = 0), 0) AS est_sin,
           coalesce(sum(h.total_estudiantes), 0) AS est_tot
    FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c ON c.canton_sk = h.canton_sk
    GROUP BY ALL
), c_oro AS (    -- P3: uso de internet de la población de 5 años o más (Censo 2022)
    SELECT c.canton_codigo, 100.0 * h.personas_5_mas_usan_internet / h.personas_5_mas AS pct_pob
    FROM oro.hecho_censo_canton h JOIN oro.dim_canton c ON c.canton_sk = h.canton_sk
), muestra AS (
    SELECT * FROM f
    QUALIFY row_number() OVER (PARTITION BY pregunta ORDER BY hash(fragmento_id), fragmento_id) <= 20
), cmp AS (
    SELECT m.fragmento_id, coalesce(CASE m.pregunta
        WHEN 'P1' THEN o.n_tot IS NULL
            OR TRY_CAST(regexp_extract(m.texto, '([0-9]+) de ([0-9]+) escuelas', 1) AS BIGINT) IS DISTINCT FROM o.n_con
            OR TRY_CAST(regexp_extract(m.texto, '([0-9]+) de ([0-9]+) escuelas', 2) AS BIGINT) IS DISTINCT FROM o.n_tot
            OR NOT coalesce(abs(TRY_CAST(replace(regexp_extract(m.texto, '\(([0-9]+,[0-9]) %\)', 1), ',', '.') AS DOUBLE)
                                - 100.0 * o.n_con / o.n_tot) <= 0.0501, false)
        WHEN 'P2' THEN k.lados IS NULL
            OR TRY_CAST(regexp_extract(m.texto, 'con internet \(([0-9]+) evaluados\)', 1) AS BIGINT) IS DISTINCT FROM k.n_con
            OR TRY_CAST(regexp_extract(m.texto, 'sin internet \(([0-9]+) evaluados\)', 1) AS BIGINT) IS DISTINCT FROM k.n_sin
            OR NOT coalesce(abs(TRY_CAST(replace(regexp_extract(m.texto, '(-?[0-9]+,[0-9]{2}) con internet', 1), ',', '.') AS DOUBLE)
                                - k.media_con) <= 0.00501, false)
            OR NOT coalesce(abs(TRY_CAST(replace(regexp_extract(m.texto, '(-?[0-9]+,[0-9]{2}) sin internet', 1), ',', '.') AS DOUBLE)
                                - k.media_sin) <= 0.00501, false)
            OR NOT coalesce(abs(TRY_CAST(replace(regexp_extract(m.texto, 'diferencia de (-?[0-9]+,[0-9]{2})', 1), ',', '.') AS DOUBLE)
                                - (k.media_con - k.media_sin)) <= 0.00501, false)
        WHEN 'P3' THEN o.n_tot IS NULL OR z.pct_pob IS NULL
            OR TRY_CAST(regexp_extract(m.texto, '% de las ([0-9]+) escuelas', 1) AS BIGINT) IS DISTINCT FROM o.n_tot
            OR NOT coalesce(abs(TRY_CAST(replace(regexp_extract(m.texto, 'el ([0-9]+,[0-9]) % de las', 1), ',', '.') AS DOUBLE)
                                - 100.0 * o.n_con / o.n_tot) <= 0.0501, false)
            OR NOT coalesce(abs(TRY_CAST(replace(regexp_extract(m.texto, 'el ([0-9]+,[0-9]) % de su población', 1), ',', '.') AS DOUBLE)
                                - z.pct_pob) <= 0.0501, false)
        WHEN 'P4' THEN o.n_tot IS NULL
            OR TRY_CAST(regexp_extract(m.texto, '([0-9]+) de ([0-9]+) estudiantes', 1) AS BIGINT) IS DISTINCT FROM o.est_sin
            OR TRY_CAST(regexp_extract(m.texto, '([0-9]+) de ([0-9]+) estudiantes', 2) AS BIGINT) IS DISTINCT FROM o.est_tot
        ELSE true END, true) AS distinta
    FROM muestra m
    LEFT JOIN p_oro o ON o.anio_lectivo_id = m.anio_lectivo_id AND o.canton_codigo = m.canton_codigo
    LEFT JOIN c_oro z ON z.canton_codigo = m.canton_codigo
    LEFT JOIN p2_pub k ON k.anio_lectivo_id = m.anio_lectivo_id AND k.subnivel_id = m.subnivel_id
                      AND k.area = m.area AND k.sostenimiento = m.sostenimiento
), cifras AS (
    SELECT count(*) AS n, count(*) FILTER (WHERE distinta) AS distintas,
           string_agg(fragmento_id, ', ' ORDER BY fragmento_id) FILTER (WHERE distinta) AS ejemplos
    FROM cmp
)
SELECT 'CI01' AS control,
       'filas>0 con fragmento_id único; preguntas=4; sin_trazabilidad=0; fuente_mal_formada=0; fecha_incoherente=0; clasificacion_invalida=0; clave_incompleta=0; p2_de_grupo_suprimido=0; inev_fuera_de_p2=0; cifras distintas de oro en la muestra=0' AS esperado,
       'filas=' || b.filas || ' (ids=' || b.ids || '); preguntas=' || b.preguntas || '; sin_trazabilidad=' || b.sin_trazabilidad ||
       '; fuente_mal_formada=' || b.fuente_mal || '; fecha_incoherente=' || b.fecha_incoherente || '; clasificacion_invalida=' || b.clasif_mal ||
       '; clave_incompleta=' || b.clave_incompleta || '; p2_de_grupo_suprimido=' || s.p2_suprimidos || '; inev_fuera_de_p2=' || b.inev_fuera ||
       '; cifras distintas=' || c.distintas || ' de ' || c.n || coalesce(' (' || c.ejemplos || ')', '') AS obtenido,
       (b.filas > 0 AND b.ids = b.filas AND b.preguntas = 4 AND b.sin_trazabilidad = 0 AND b.fuente_mal = 0 AND b.fecha_incoherente = 0
        AND b.clasif_mal = 0 AND b.clave_incompleta = 0 AND s.p2_suprimidos = 0 AND b.inev_fuera = 0
        AND c.n > 0 AND c.distintas = 0) AS ok
FROM base b, supr s, cifras c;
