-- Control CA10b · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: la 2.ª corrida del incremento (sin cambios en la fuente) no inserta ni modifica nada: huella igual y MERGE sin filas tocadas (R2 del ADR-001)   Capa: bronce, plata, oro   Severidad: error
-- Resultado esperado: en la última corrida 'incremental_2': filas_insertadas = 0 y filas_actualizadas = 0 en todas las tablas,
--   filas_antes = filas_despues y huella_antes = huella_despues; hay filas de las 3 capas; sin métricas vacías; esa corrida es posterior a una corrida 'incremental'
-- Declara la tabla de bitácora bitacora.corridas (columnas en 00_soporte, S-R6). La huella es count(*) y sum(hash(t)) de cada tabla (skill duckdb-lakehouse).
--   Las métricas del MERGE de deltalake no están verificadas todavía (ADR-001, R2): si el notebook no puede leerlas, deja NULL y este control queda en rojo a propósito.
WITH u AS (
    SELECT max(corrida_id) FILTER (WHERE corrida_tipo = 'incremental_2') AS id2,
           max(corrida_id) FILTER (WHERE corrida_tipo = 'incremental') AS id1
    FROM bitacora.corridas
), t AS (
    SELECT c.* FROM bitacora.corridas c JOIN u ON c.corrida_id = u.id2
    WHERE c.capa IN ('bronce', 'plata', 'oro')
), m AS (
    SELECT count(*) AS tablas, count(DISTINCT capa) AS capas,
           coalesce(sum(filas_insertadas), 0) AS insertadas, coalesce(sum(filas_actualizadas), 0) AS actualizadas,
           count(*) FILTER (WHERE filas_insertadas IS NULL OR filas_actualizadas IS NULL OR huella_antes IS NULL OR huella_despues IS NULL) AS sin_metrica,
           count(*) FILTER (WHERE filas_antes IS DISTINCT FROM filas_despues OR huella_antes IS DISTINCT FROM huella_despues) AS huella_cambia
    FROM t
)
SELECT 'CA10b' AS control,
       'insertadas=0; actualizadas=0; huella_cambia=0; sin_metrica=0; capas=3; incremental_2 posterior a incremental' AS esperado,
       'tablas=' || m.tablas || '; capas=' || m.capas || '; insertadas=' || m.insertadas || '; actualizadas=' || m.actualizadas ||
       '; huella_cambia=' || m.huella_cambia || '; sin_metrica=' || m.sin_metrica ||
       '; incremental_2 posterior a incremental=' || coalesce(CAST(u.id2 > u.id1 AS VARCHAR), 'sin dato') AS obtenido,
       coalesce(m.tablas > 0 AND m.capas = 3 AND m.insertadas = 0 AND m.actualizadas = 0
                AND m.huella_cambia = 0 AND m.sin_metrica = 0 AND u.id2 > u.id1, false) AS ok
FROM m, u;
