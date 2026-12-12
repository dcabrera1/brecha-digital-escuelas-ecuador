-- Soporte de los controles · escrito 2026-12-12 (antes del código de transformación)
-- NO es un control (no devuelve la fila control/esperado/obtenido/ok): run.py lo ejecuta primero y sin evaluar.
-- Qué hace: declara los nombres que usan los controles 01..15 como vistas de solo lectura sobre las capas, y la bitácora de corridas.
--
-- SUPUESTOS (la ficha de modelado define tablas y columnas, pero NO rutas de archivos; las de abajo son una propuesta):
--   S-R1  Rutas relativas a la raíz de proyecto-final/: bronce data/bronce/, plata data/plata/, oro data/oro/ (ADR-001: bronce Parquet,
--         plata Delta para AMIE y Parquet para INEVAL/Censo/clasificador, oro Delta). Si el código usa otras rutas, se cambia solo este archivo.
--   S-R2  Los controles leen `bronce.*`, `plata.*`, `oro.*` (vistas con el nombre de la tabla de la ficha). Las vistas no se escriben desde aquí.
--   S-R3  Columnas que la ficha no nombra y se suponen: plata.amie_escuela_anio(anio_lectivo_id, amie, aceso_a_internet 'Si'/'No', total_estudiantes),
--         plata.amie_cuarentena(anio_lectivo_id, amie), plata.ineval_estudiante(anio_lectivo_id, amie, grado, codigo, inev, fex_inev),
--         bronce.amie_historico(Codigo_Institucion, Aceso_a_Internet, Total_Estudiantes; todo texto, nombres de la fuente).
--   S-R4  anio_lectivo_id = año de inicio (2009 = 2009-2010), como dim_anio_lectivo en la ficha.
--   S-R5  CA10: dos carpetas de prueba con las mismas tablas: data/ca10/completa/ (carga completa) y data/ca10/incremental/ (hasta 2024-2025 + incremento 2025-2026).
--   S-R6  Bitácora de corridas: base data/control/bitacora.duckdb, tabla bitacora.corridas (la escribe el notebook; los controles CA10b y CA11 la leen).
--   S-R7  Tabulado 1.1 del Censo ya convertido a UTF-8 (ficha-censo, C12) en data/control/tabulado_tic_1_1_utf8.csv.

CREATE SCHEMA IF NOT EXISTS bronce;
CREATE SCHEMA IF NOT EXISTS plata;
CREATE SCHEMA IF NOT EXISTS oro;
CREATE SCHEMA IF NOT EXISTS control;
CREATE SCHEMA IF NOT EXISTS cmp_completa;
CREATE SCHEMA IF NOT EXISTS cmp_incremental;

-- Bronce (Parquet)
CREATE OR REPLACE VIEW bronce.amie_historico AS SELECT * FROM read_parquet('data/bronce/amie_historico/*.parquet');

-- Plata
CREATE OR REPLACE VIEW plata.amie_escuela_anio     AS SELECT * FROM delta_scan('data/plata/amie_escuela_anio');
CREATE OR REPLACE VIEW plata.amie_cuarentena       AS SELECT * FROM delta_scan('data/plata/amie_cuarentena');
CREATE OR REPLACE VIEW plata.ineval_estudiante     AS SELECT * FROM read_parquet('data/plata/ineval_estudiante/*.parquet');
CREATE OR REPLACE VIEW plata.ineval_escuela_grado  AS SELECT * FROM read_parquet('data/plata/ineval_escuela_grado/*.parquet');
CREATE OR REPLACE VIEW plata.censo_canton          AS SELECT * FROM read_parquet('data/plata/censo_canton.parquet');
CREATE OR REPLACE VIEW plata.clasificador_canton   AS SELECT * FROM read_parquet('data/plata/clasificador_canton.parquet');

-- Oro (Delta): las 8 tablas de la estrella y resumen_supresion_p2
CREATE OR REPLACE VIEW oro.dim_escuela             AS SELECT * FROM delta_scan('data/oro/dim_escuela');
CREATE OR REPLACE VIEW oro.dim_canton              AS SELECT * FROM delta_scan('data/oro/dim_canton');
CREATE OR REPLACE VIEW oro.dim_anio_lectivo        AS SELECT * FROM delta_scan('data/oro/dim_anio_lectivo');
CREATE OR REPLACE VIEW oro.dim_subnivel            AS SELECT * FROM delta_scan('data/oro/dim_subnivel');
CREATE OR REPLACE VIEW oro.dim_perfil_escuela      AS SELECT * FROM delta_scan('data/oro/dim_perfil_escuela');
CREATE OR REPLACE VIEW oro.hecho_escuela_anio      AS SELECT * FROM delta_scan('data/oro/hecho_escuela_anio');
CREATE OR REPLACE VIEW oro.hecho_evaluacion_grupo  AS SELECT * FROM delta_scan('data/oro/hecho_evaluacion_grupo');
CREATE OR REPLACE VIEW oro.hecho_censo_canton      AS SELECT * FROM delta_scan('data/oro/hecho_censo_canton');
CREATE OR REPLACE VIEW oro.resumen_supresion_p2    AS SELECT * FROM delta_scan('data/oro/resumen_supresion_p2');
-- Capa oro para IA (ADR-002): solo existe si la corrida la generó; controles.py omite esta vista y CI01 si falta la carpeta
CREATE OR REPLACE VIEW oro.fragmentos_ia           AS SELECT * FROM delta_scan('data/oro/fragmentos_ia');

-- Control externo del Censo (tabulado 1.1: filas «Total <cantón>»; cifras ya sin coma de miles). TRY_CAST (paso 7): con CAST el optimizador evalúa la conversión antes del WHERE y falla con «Uso de internet» de las filas de encabezado (en CA06, con el EXISTS); CA06 sigue exigiendo 221 cantones y la suma exacta, así que un valor malo no pasa.
CREATE OR REPLACE VIEW control.tabulado_tic_1_1 AS
SELECT column02 AS canton_nombre, TRY_CAST(replace(column07, ',', '') AS BIGINT) AS usa_internet
FROM read_csv('data/control/tabulado_tic_1_1_utf8.csv', header = false, all_varchar = true, null_padding = true)
WHERE column03 LIKE 'Total %' AND column04 LIKE 'Total %' AND column02 IS NOT NULL
  AND column02 NOT LIKE 'Total%' AND column02 NOT LIKE 'Nacional%';

-- CA10: las mismas tablas en las dos carpetas de prueba (completa vs hasta 2024-2025 + incremento 2025-2026)
CREATE OR REPLACE VIEW cmp_completa.bronce_amie_historico     AS SELECT * FROM read_parquet('data/ca10/completa/bronce/amie_historico/*.parquet');
CREATE OR REPLACE VIEW cmp_completa.plata_amie_escuela_anio   AS SELECT * FROM delta_scan('data/ca10/completa/plata/amie_escuela_anio');
CREATE OR REPLACE VIEW cmp_completa.plata_ineval_estudiante   AS SELECT * FROM read_parquet('data/ca10/completa/plata/ineval_estudiante/*.parquet');
CREATE OR REPLACE VIEW cmp_completa.oro_dim_escuela           AS SELECT * FROM delta_scan('data/ca10/completa/oro/dim_escuela');
CREATE OR REPLACE VIEW cmp_completa.oro_hecho_escuela_anio    AS SELECT * FROM delta_scan('data/ca10/completa/oro/hecho_escuela_anio');
CREATE OR REPLACE VIEW cmp_completa.oro_hecho_evaluacion_grupo AS SELECT * FROM delta_scan('data/ca10/completa/oro/hecho_evaluacion_grupo');
CREATE OR REPLACE VIEW cmp_incremental.bronce_amie_historico     AS SELECT * FROM read_parquet('data/ca10/incremental/bronce/amie_historico/*.parquet');
CREATE OR REPLACE VIEW cmp_incremental.plata_amie_escuela_anio   AS SELECT * FROM delta_scan('data/ca10/incremental/plata/amie_escuela_anio');
CREATE OR REPLACE VIEW cmp_incremental.plata_ineval_estudiante   AS SELECT * FROM read_parquet('data/ca10/incremental/plata/ineval_estudiante/*.parquet');
CREATE OR REPLACE VIEW cmp_incremental.oro_dim_escuela           AS SELECT * FROM delta_scan('data/ca10/incremental/oro/dim_escuela');
CREATE OR REPLACE VIEW cmp_incremental.oro_hecho_escuela_anio    AS SELECT * FROM delta_scan('data/ca10/incremental/oro/hecho_escuela_anio');
CREATE OR REPLACE VIEW cmp_incremental.oro_hecho_evaluacion_grupo AS SELECT * FROM delta_scan('data/ca10/incremental/oro/hecho_evaluacion_grupo');

-- Bitácora de corridas (tabla declarada: una fila por corrida y tabla, más una fila capa = 'total' por corrida y,
-- si hubo conversión del xlsx, una fila capa = 'conversion'). La escribe el notebook; los controles solo leen.
ATTACH IF NOT EXISTS 'data/control/bitacora.duckdb' AS bitacora;
CREATE TABLE IF NOT EXISTS bitacora.corridas (
    corrida_id        BIGINT,      -- consecutivo
    corrida_tipo      VARCHAR,     -- 'completa' | 'incremental' | 'incremental_2' (repetición del incremento sin cambios)
    capa              VARCHAR,     -- 'bronce' | 'plata' | 'oro' | 'total' | 'conversion'
    tabla             VARCHAR,     -- nombre de la tabla ('corrida' en la fila total, 'xlsx_amie' en la conversión)
    filas_antes       BIGINT,      -- huella de la tabla ANTES de la corrida (count(*))
    huella_antes      HUGEINT,     -- sum(hash(t)) antes
    filas_despues     BIGINT,
    huella_despues    HUGEINT,
    filas_insertadas  BIGINT,      -- métricas del MERGE (INSERT) o de la carga
    filas_actualizadas BIGINT,     -- métricas del MERGE (UPDATE): solo filas con algún valor distinto (R2 del ADR-001)
    segundos          DOUBLE,      -- cronómetro del notebook
    iniciado_en       TIMESTAMP,
    terminado_en      TIMESTAMP
);
