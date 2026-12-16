# Datos publicados (copia del 2026-12-16)

Copia de las capas del lakehouse generadas por `notebooks/proyecto_final.ipynb` (ejecutado desde cero el 2026-12-16; 20/20 controles en verde).
Permite consultar los resultados sin descargar las fuentes. La fuente de verdad sigue siendo el pipeline: `data/` se regenera desde Landing.

| Carpeta | Formato | Contenido |
|---|---|---|
| `oro/` | Delta (10 tablas) | Estrella completa: `dim_*`, `hecho_escuela_anio`, `hecho_evaluacion_grupo`, `hecho_censo_canton`, `resumen_supresion_p2` y `fragmentos_ia` (ADR-002). Versión 0 = hasta 2024-2025; versión 1 = con el incremento 2025-2026 |
| `plata/amie_escuela_anio`, `plata/amie_cuarentena` | Delta | Registro administrativo AMIE tipado (institución × año lectivo; 338 813 filas + 4 en cuarentena) |
| `plata/censo_canton.parquet`, `plata/clasificador_canton.parquet` | Parquet | Censo 2022 agregado a 221 cantones y clasificador DPA 2024 |

**No se publica (privacidad):** `plata/ineval_estudiante` (código seudónimo y puntaje de cada estudiante) ni `plata/ineval_escuela_grado`
(celdas escuela × grado con menos de 30 evaluados), según `docs/reportes/proyecto-final-brecha-digital/04-revision-privacidad.md`.
Tampoco bronce (incluye microdatos del Censo por persona) ni Landing. En oro, P2 solo trae grupos con n ≥ 30 y ≥ 3 escuelas, con supresión complementaria (CA05c).

```python
import duckdb
con = duckdb.connect(); con.execute("INSTALL delta; LOAD delta;")
con.sql("SELECT * FROM delta_scan('publicado/oro/hecho_escuela_anio') LIMIT 5").show()
con.sql("SELECT count(*) FROM delta_scan('publicado/oro/hecho_escuela_anio', version => 0)").show()   # viaje en el tiempo
```

**Fuentes y licencia:** datos abiertos del Ministerio de Educación (AMIE), INEVAL (Ser Estudiante) e INEC (Censo 2022, clasificador DPA),
usados con fines académicos; detalle, URL y SHA-256 en `docs/fuentes/fuentes-y-descarga.md`.
