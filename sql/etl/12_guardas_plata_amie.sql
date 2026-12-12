-- Guardas de plata AMIE: cada fila debe tener `violaciones = 0` o la corrida se detiene (el contrato se rompe)
SELECT 'amie: aceso_a_internet fuera de Si/No' AS guarda, CAST(count(*) AS BIGINT) AS violaciones FROM etl.amie_plata_nueva WHERE aceso_a_internet NOT IN ('Si', 'No')
UNION ALL SELECT 'amie: area fuera de Urbana/Rural', count(*) FROM etl.amie_plata_nueva WHERE area NOT IN ('Urbana', 'Rural')
UNION ALL SELECT 'amie: sostenimiento fuera de los 4 valores', count(*) FROM etl.amie_plata_nueva WHERE sostenimiento NOT IN ('Fiscal', 'Fiscomisional', 'Municipal', 'Particular')
UNION ALL SELECT 'amie: código AMIE que no tiene 8 caracteres', count(*) FROM etl.amie_plata_nueva WHERE length(amie) <> 8
UNION ALL SELECT 'amie: total_estudiantes nulo o menor que 1', count(*) FROM etl.amie_plata_nueva WHERE total_estudiantes IS NULL OR total_estudiantes < 1;
