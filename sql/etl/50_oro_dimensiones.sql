-- Oro · dimensiones generadas o simples (dim_escuela, la SCD2, está en sql/scd/10_dim_escuela.sql). Lee solo `src.*` (plata).
CREATE OR REPLACE TABLE etl.dim_anio_lectivo AS
SELECT CAST(y AS INTEGER) AS anio_lectivo_id, y || '-' || (y + 1) AS etiqueta,
       y IN (SELECT DISTINCT anio_lectivo_id FROM src.ineval_estudiante) AS es_ciclo_ineval
FROM (SELECT DISTINCT anio_lectivo_id AS y FROM src.amie_escuela_anio
      UNION SELECT DISTINCT anio_lectivo_id FROM src.ineval_estudiante)
ORDER BY 1;

CREATE OR REPLACE TABLE etl.dim_subnivel AS
SELECT CAST(subnivel_id AS INTEGER) AS subnivel_id, subnivel, CAST(orden AS INTEGER) AS orden
FROM (VALUES (4, 'Elemental', 1), (7, 'Media', 2), (10, 'Superior', 3), (3, 'Bachillerato', 4)) AS v(subnivel_id, subnivel, orden);

-- Dimensión reducida de dim_escuela: 2 x 2 x 4 = 16 perfiles desde los dominios cerrados (Si -> Con internet, No -> Sin internet)
CREATE OR REPLACE TABLE etl.dim_perfil_escuela AS
SELECT CAST(row_number() OVER (ORDER BY c.conectividad, a.area, s.sostenimiento) AS INTEGER) AS perfil_sk,
       c.conectividad, a.area, s.sostenimiento
FROM (VALUES ('Con internet'), ('Sin internet')) AS c(conectividad)
CROSS JOIN (VALUES ('Rural'), ('Urbana')) AS a(area)
CROSS JOIN (VALUES ('Fiscal'), ('Fiscomisional'), ('Municipal'), ('Particular')) AS s(sostenimiento)
ORDER BY perfil_sk;

-- Cantón: el código del clasificador 2024 + los códigos históricos que AMIE aún usa y que solo están en su PDF (ficha DPA, CA9).
-- Los nombres y notas de 0808, 9001, 9003 y 9004 salen del PDF del clasificador 2024 (ficha-dpa), no de una hoja del xlsx.
CREATE OR REPLACE TABLE etl.dim_canton AS
WITH historico(canton_codigo, canton_nombre, tipo_territorio, nota_territorio) AS (VALUES
    ('0808', 'LA CONCORDIA', 'código histórico',
     'La Concordia, pasó a 2302, Decreto 2011-946, R.O. 20, junio de 2013 (PDF del clasificador 2024)'),
    ('9001', 'LAS GOLONDRINAS', 'zona en estudio', 'Zona en estudio (PDF del clasificador 2024, con asterisco: código ya retirado)'),
    ('9003', 'MANGA DEL CURA',   'zona en estudio', 'Zona en estudio (PDF del clasificador 2024, con asterisco: código ya retirado)'),
    ('9004', 'EL PIEDRERO',      'zona en estudio', 'Zona en estudio (PDF del clasificador 2024, con asterisco: código ya retirado)')),
vigentes AS (
    SELECT c.canton_codigo, c.canton_nombre, c.provincia_nombre,
           CASE WHEN c.provincia_codigo = '90' THEN 'zona en estudio' ELSE 'cantón' END AS tipo_territorio,
           CASE WHEN c.provincia_codigo = '90' THEN 'Zona en estudio vigente (clasificador 2024, JUVAL, Cañar-Chimborazo); sin cantón en el Censo 2022' END AS nota_territorio
    FROM src.clasificador_canton c),
todos AS (
    SELECT * FROM vigentes
    UNION ALL
    SELECT h.canton_codigo, h.canton_nombre,
           (SELECT min(p.provincia_nombre) FROM src.clasificador_canton p WHERE p.provincia_codigo = left(h.canton_codigo, 2)),
           h.tipo_territorio, h.nota_territorio
    FROM historico h WHERE h.canton_codigo NOT IN (SELECT canton_codigo FROM vigentes))
SELECT CAST(canton_codigo AS INTEGER) AS canton_sk, canton_codigo, canton_nombre, left(canton_codigo, 2) AS provincia_codigo,
       provincia_nombre, tipo_territorio,
       canton_codigo IN (SELECT canton_codigo FROM src.censo_canton) AS en_censo_2022, nota_territorio
FROM todos
UNION ALL
SELECT -1, '-1', 'Desconocido', '-1', 'Desconocido', 'desconocido', false, 'Fila «Desconocido» (D3): sin cantón'
ORDER BY canton_sk;
