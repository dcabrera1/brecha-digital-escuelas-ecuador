-- Plata · INEVAL · una fila por escuela, ciclo y grado, solo con evaluados con inev; medidas aditivas (la media es un cociente en oro)
-- Lee: etl.ineval_est. Escribe: etl.ineval_celdas. Este grano NO pasa a oro (muchas celdas tienen menos de 30 evaluados: CA05).
CREATE OR REPLACE TABLE etl.ineval_celdas AS
SELECT anio_lectivo_id, amie, grado,
       CAST(count(*) AS BIGINT)                          AS n_evaluados,
       CAST(sum(fex_inev) AS DECIMAL(38, 9))             AS suma_fex_inev,
       CAST(sum(CAST(fex_inev AS DECIMAL(24, 9)) * inev) AS DECIMAL(38, 13))     AS suma_fex_inev_x_inev
FROM etl.ineval_est
WHERE inev IS NOT NULL
GROUP BY anio_lectivo_id, amie, grado
ORDER BY amie, grado;
