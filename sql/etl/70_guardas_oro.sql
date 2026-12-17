-- Guardas de oro (de la corrida, distintas de los controles de aceptación): `violaciones = 0` o la corrida se detiene antes de publicar
SELECT 'hecho_escuela_anio: filas distintas de plata' AS guarda,
       CAST(abs((SELECT count(*) FROM etl.hecho_escuela_anio) - (SELECT count(*) FROM src.amie_escuela_anio)) AS BIGINT) AS violaciones
UNION ALL SELECT 'hecho_escuela_anio: sin versión de escuela, perfil o cantón (código sin dimensión)',
       count(*) FROM etl.hecho_escuela_anio WHERE escuela_sk IS NULL OR perfil_sk IS NULL OR canton_sk IS NULL
UNION ALL SELECT 'hecho_escuela_anio: clave (año, AMIE) repetida',
       count(*) FROM (SELECT 1 FROM etl.hecho_escuela_anio GROUP BY anio_lectivo_id, amie HAVING count(*) > 1)
UNION ALL SELECT 'dim_escuela: escuela_sk o (amie, vigente_desde) repetidos',
       (SELECT count(*) FROM (SELECT 1 FROM etl.dim_escuela GROUP BY escuela_sk HAVING count(*) > 1))
     + (SELECT count(*) FROM (SELECT 1 FROM etl.dim_escuela GROUP BY amie, vigente_desde HAVING count(*) > 1))
UNION ALL SELECT 'p2: la unión multiplica o pierde celdas',
       abs((SELECT count(*) FROM etl.p2_celdas) - (SELECT count(*) FROM src.ineval_escuela_grado))
UNION ALL SELECT 'p2: grado sin subnivel', count(*) FROM etl.p2_celdas c WHERE c.grado NOT IN (SELECT subnivel_id FROM etl.dim_subnivel)
UNION ALL SELECT 'p2: celda con versión pero sin perfil', count(*) FROM etl.p2_celdas WHERE escuela_sk <> -1 AND perfil_sk IS NULL
UNION ALL SELECT 'hecho_evaluacion_grupo: clave (ciclo, subnivel, perfil) repetida',
       count(*) FROM (SELECT 1 FROM etl.hecho_evaluacion_grupo GROUP BY anio_lectivo_id, subnivel_id, perfil_sk HAVING count(*) > 1)
UNION ALL SELECT 'hecho_censo_canton: canton_sk repetido o filas distintas de plata',
       (SELECT count(*) FROM (SELECT 1 FROM etl.hecho_censo_canton GROUP BY canton_sk HAVING count(*) > 1))
     + abs((SELECT count(*) FROM etl.hecho_censo_canton) - (SELECT count(*) FROM src.censo_canton))
UNION ALL SELECT 'censo: cantón del Censo sin dim_canton', count(*) FROM etl.hecho_censo_canton WHERE canton_sk IS NULL;
