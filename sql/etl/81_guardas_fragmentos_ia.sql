-- Guardas de la capa para IA (de la corrida; el control de aceptación es CI01): `violaciones = 0` o la corrida se detiene antes de publicar
SELECT 'fragmentos_ia: fragmento_id repetido o nulo' AS guarda,
       (SELECT count(*) FROM (SELECT 1 FROM etl.fragmentos_ia GROUP BY fragmento_id HAVING count(*) > 1)) + count(*) FILTER (WHERE fragmento_id IS NULL) AS violaciones
FROM etl.fragmentos_ia
UNION ALL SELECT 'fragmentos_ia: sin texto, fuente, fecha de corte o versión',
       count(*) FROM etl.fragmentos_ia WHERE texto IS NULL OR fuente IS NULL OR fecha_corte IS NULL OR version_delta IS NULL
UNION ALL SELECT 'fragmentos_ia: P2 de una celda que no está publicada en oro con los dos lados',
       count(*) FROM etl.fragmentos_ia f WHERE pregunta = 'P2' AND NOT EXISTS (
           SELECT 1 FROM oro.hecho_evaluacion_grupo g JOIN oro.dim_perfil_escuela p USING (perfil_sk)
           WHERE g.anio_lectivo_id = f.anio_lectivo_id AND g.subnivel_id = f.subnivel_id AND p.area = f.area AND p.sostenimiento = f.sostenimiento
             AND p.conectividad = 'Con internet' AND g.n_evaluados >= 30 AND g.n_escuelas >= 3)
UNION ALL SELECT 'fragmentos_ia: P2 sin el lado sin internet publicado',
       count(*) FROM etl.fragmentos_ia f WHERE pregunta = 'P2' AND NOT EXISTS (
           SELECT 1 FROM oro.hecho_evaluacion_grupo g JOIN oro.dim_perfil_escuela p USING (perfil_sk)
           WHERE g.anio_lectivo_id = f.anio_lectivo_id AND g.subnivel_id = f.subnivel_id AND p.area = f.area AND p.sostenimiento = f.sostenimiento
             AND p.conectividad = 'Sin internet' AND g.n_evaluados >= 30 AND g.n_escuelas >= 3)
UNION ALL SELECT 'fragmentos_ia: P2 con anio_lectivo_id sin archivo de Landing citado',
       count(*) FROM etl.fragmentos_ia WHERE pregunta = 'P2' AND fuente NOT LIKE '%sha256:%';
