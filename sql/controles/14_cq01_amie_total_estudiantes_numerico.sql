-- Control CQ01 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: calidad de validez de Total_Estudiantes de AMIE: solo dígitos en bronce (sin separador de miles «1.234» ni texto) y >= 1 en plata   Capa: bronce, plata   Severidad: error
-- Resultado esperado: 0 filas de bronce con Total_Estudiantes que no sea solo dígitos; 0 filas de plata con total_estudiantes nulo o < 1 (ficha AMIE: 0 nulos, mínimo 1)
-- Por qué existe: el CSV de 2025-2026 escribe con punto los miles en 1 008 filas; una conversión directa daría 2 450 865 en lugar de 4 039 650 (verificacion-datos).
--   El mismo predicado se prueba contra un lote malo en negativos/90_cq01_lote_con_separador_de_miles.sql (debe fallar). Base del opcional de Great Expectations
--   (expect_column_values_to_match_regex con '^[0-9]+$' y expect_column_values_to_be_between(min_value=1)).
-- Supuesto de nombres: bronce.amie_historico(Total_Estudiantes texto), plata.amie_escuela_anio(total_estudiantes entero).
WITH b AS (
    SELECT count(*) AS filas,
           count(*) FILTER (WHERE Total_Estudiantes IS NULL OR NOT regexp_full_match(trim(Total_Estudiantes), '[0-9]+')) AS no_numericas
    FROM bronce.amie_historico
), p AS (
    SELECT count(*) AS filas, count(*) FILTER (WHERE total_estudiantes IS NULL OR total_estudiantes < 1) AS fuera_de_rango
    FROM plata.amie_escuela_anio
)
SELECT 'CQ01' AS control,
       'bronce_no_numericas=0; plata_nulo_o_menor_que_1=0; con filas en ambas capas' AS esperado,
       'bronce_no_numericas=' || b.no_numericas || ' de ' || b.filas || '; plata_nulo_o_menor_que_1=' || p.fuera_de_rango || ' de ' || p.filas AS obtenido,
       (b.filas > 0 AND p.filas > 0 AND b.no_numericas = 0 AND p.fuera_de_rango = 0) AS ok
FROM b, p;
