-- Control CA08 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: histórico (oro) frente al CSV anual 2025-2026 de Landing; se reporta y NO se carga (D2)   Capa: Landing (control) contra oro   Severidad: aviso
-- Resultado esperado: 60 escuelas solo en el CSV; 0 solo en el histórico; 947 con otro número de estudiantes
-- Es aviso: la diferencia es un hallazgo conocido y reportado (spec «limites»), no un defecto que deba detener la publicación. Si las cifras cambian, el aviso lo dice.
-- Supuesto de nombres: CSV data/landing/amie/registro_2025_2026_inicio.csv (landing.csv), separador «;», columnas AMIE y Total_Estudiantes (ficha-amie A21);
--   el punto de miles se quita antes de convertir («1.234»). Histórico = oro.hecho_escuela_anio de 2025.
WITH c AS (
    SELECT upper(trim(AMIE)) AS amie, try_cast(replace(Total_Estudiantes, '.', '') AS BIGINT) AS est
    FROM read_csv('data/landing/amie/registro_2025_2026_inicio.csv', delim = ';', header = true, all_varchar = true)
), h AS (
    SELECT amie, total_estudiantes AS est FROM oro.hecho_escuela_anio WHERE anio_lectivo_id = 2025
), m AS (
    SELECT (SELECT count(*) FROM c ANTI JOIN h USING (amie)) AS solo_csv,
           (SELECT count(*) FROM h ANTI JOIN c USING (amie)) AS solo_historico,
           (SELECT count(*) FROM c JOIN h USING (amie) WHERE c.est <> h.est) AS otro_numero
)
SELECT 'CA08' AS control,
       'solo_csv=60; solo_historico=0; otro_numero_de_estudiantes=947' AS esperado,
       'solo_csv=' || solo_csv || '; solo_historico=' || solo_historico || '; otro_numero_de_estudiantes=' || otro_numero AS obtenido,
       (solo_csv = 60 AND solo_historico = 0 AND otro_numero = 947) AS ok
FROM m;
