-- Control CA09 · escrito 2026-12-12 (antes del código de transformación)
-- Qué prueba: los códigos de cantón de AMIE que no unen con el Censo se listan por año y tienen explicación (nota_territorio)   Capa: oro   Severidad: error
-- Resultado esperado: años lectivos por su año de inicio (2009 = 2009-2010), «código:desde-hasta(años con registro)»:
--   0808:2009-2016(8); 9001:2011-2019(9); 9003:2011-2019(9); 9004:2011-2019(9); 9006:2024-2025(2); todos con nota_territorio no nula
-- Supuesto de nombres: oro.dim_canton(canton_sk, canton_codigo VARCHAR(4), en_censo_2022 booleano, nota_territorio), oro.hecho_escuela_anio(canton_sk, anio_lectivo_id).
--   Un código nuevo sin Censo (p. ej. 1413 o 0809 llegando en AMIE) pone este control en rojo, como pide la ficha de modelado.
WITH s AS (
    SELECT c.canton_codigo, min(h.anio_lectivo_id) AS desde, max(h.anio_lectivo_id) AS hasta,
           count(DISTINCT h.anio_lectivo_id) AS anios, bool_and(c.nota_territorio IS NOT NULL AND trim(c.nota_territorio) <> '') AS con_nota
    FROM oro.hecho_escuela_anio h JOIN oro.dim_canton c USING (canton_sk)
    WHERE NOT c.en_censo_2022
    GROUP BY c.canton_codigo
), t AS (
    SELECT coalesce(string_agg(canton_codigo || ':' || desde || '-' || hasta || '(' || anios || ')', '; ' ORDER BY canton_codigo), 'ninguno') AS lista,
           coalesce(bool_and(con_nota), false) AS todas_con_nota
    FROM s
)
SELECT 'CA09' AS control,
       '0808:2009-2016(8); 9001:2011-2019(9); 9003:2011-2019(9); 9004:2011-2019(9); 9006:2024-2025(2); todos con nota_territorio' AS esperado,
       lista || CASE WHEN todas_con_nota THEN '; todos con nota_territorio' ELSE '; hay códigos SIN nota_territorio' END AS obtenido,
       (lista = '0808:2009-2016(8); 9001:2011-2019(9); 9003:2011-2019(9); 9004:2011-2019(9); 9006:2024-2025(2)' AND todas_con_nota) AS ok
FROM t;
