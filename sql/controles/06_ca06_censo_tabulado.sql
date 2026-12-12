-- Control CA06 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: P2102 de las personas de 5 años o más en oro suma lo oficial y coincide con el tabulado 1.1 del Censo en todos los cantones   Capa: oro contra control externo   Severidad: error
-- Resultado esperado: 221 cantones; sum(personas_5_mas_usan_internet) = 10 864 274; sum(personas_5_mas) = 15 645 661; 221 de 221 cantones coinciden con el tabulado 1.1
--   (suma del tabulado = 10 864 274)
-- Supuesto de nombres: oro.hecho_censo_canton(canton_sk, personas_5_mas, personas_5_mas_usan_internet); control.tabulado_tic_1_1(canton_nombre, usa_internet) (00_soporte, S-R7).
--   Como bronce solo trae CANTON, P03 y P2102 (ADR-001), la coincidencia se hace por la cifra de internet (C13 de la ficha de Censo): el tabulado no trae código de cantón.
--   Esa unión es débil si dos cantones tuvieran la misma cifra (supuesto S4 de la ficha); por eso se exige además la suma exacta.
WITH h AS (
    SELECT count(*) AS cantones, sum(personas_5_mas_usan_internet) AS internet, sum(personas_5_mas) AS cinco_mas
    FROM oro.hecho_censo_canton
), t AS (
    SELECT count(*) AS cantones, sum(usa_internet) AS internet FROM control.tabulado_tic_1_1
), c AS (
    SELECT count(*) AS coinciden
    FROM oro.hecho_censo_canton h
    WHERE EXISTS (SELECT 1 FROM control.tabulado_tic_1_1 t WHERE t.usa_internet = h.personas_5_mas_usan_internet)
)
SELECT 'CA06' AS control,
       'cantones=221; internet=10864274; personas_5_mas=15645661; coinciden_con_tabulado=221 de 221; internet_tabulado=10864274' AS esperado,
       'cantones=' || h.cantones || '; internet=' || coalesce(CAST(h.internet AS VARCHAR), 'sin dato') ||
       '; personas_5_mas=' || coalesce(CAST(h.cinco_mas AS VARCHAR), 'sin dato') ||
       '; coinciden_con_tabulado=' || c.coinciden || ' de ' || h.cantones ||
       '; internet_tabulado=' || coalesce(CAST(t.internet AS VARCHAR), 'sin dato') AS obtenido,
       coalesce(h.cantones = 221 AND h.internet = 10864274 AND h.cinco_mas = 15645661
                AND c.coinciden = 221 AND t.cantones = 221 AND t.internet = 10864274, false) AS ok
FROM h, t, c;
