# Proyecto final · Fundamentos de Arquitectura de Datos

**Tema:** brecha digital y educación en Ecuador. Es una arquitectura de datos pequeña (data warehouse o
lakehouse) construida con **Python + DuckDB**, con sus decisiones justificadas y verificadas.

- **Entrega:** jueves 17 de diciembre de 2026 · PDF de 10 páginas como máximo + enlace al notebook.
- **Autor:** David de Jesús Cabrera O.

## Arquitectura (misma organización que la práctica 7)
| PR7 | Este proyecto | Qué es |
|---|---|---|
| `source_system/` (la fuente; nadie más escribe ahí) | `fuentes/seleccion.csv` + `data/landing/` | Las fuentes: archivos oficiales tal como se publicaron. Landing es inmutable |
| `airflow/sql/etl/` numerados | `sql/etl/` numerados | La lógica de datos en SQL de DuckDB, en el orden de ejecución |
| `airflow/sql/scd/` | `sql/scd/` | La historia tipo 2 |
| controles en `03_load` | `sql/controles/` | Si un control falla, la carga queda en rojo y lo publicado no cambia |
| `airflow/dags/*.py` | `pipeline/` + `notebooks/` | Python que solo ordena y ejecuta los SQL |
| `exercises/business_questions.sql` | `consultas/preguntas_negocio.sql` | Las preguntas de negocio sobre la estrella |
| `docs/MEMORIA_PRACTICA.md` | `docs/` | Caso, ficha, ADR, verificación y diagrama |
| `run.sh` | `run.py` | Un solo punto de entrada |

Las carpetas `sql/`, `pipeline/`, `notebooks/`, `consultas/` y `run.py` se crean al construir cada paso.

## Estructura actual
```
fuentes/seleccion.csv       qué archivos entran a Landing, con su rol (núcleo, control, complemento, diccionario)
scripts/descargar_fuentes.py  baja las fuentes públicas a data/raw/ (solo biblioteca estándar)
scripts/seleccionar_fuentes.py  copia lo útil a data/landing/ (idempotente; --verificar comprueba las huellas)
data/                       no se versiona
  raw/                      todo lo descargado automáticamente
  landing/                  solo lo que sirve, por fuente: amie/ ineval/ censo2022/ dpa/ poblacion/ enemdu_tic/ internacional/
run.py                      punto de entrada: --completa [--hasta 2024], --incremental, --ca10, --negativos, --atomicidad, --viaje
pipeline/                   Python que solo orquesta (conversión de Landing, Delta, controles, bitácora)
sql/etl/, sql/scd/          la lógica de datos, numerada: plata (10-31), vistas y oro (40-70), SCD2 de dim_escuela
sql/controles/              controles de aceptación escritos antes del código (paso 6)
consultas/                  preguntas de negocio P1-P4 sobre oro
notebooks/proyecto_final.ipynb  celdas delgadas e independientes entre sí (cada una importa lo que usa); llaman a pipeline/
docs/investigacion/         paso 1: investigación y elección del tema (01 a 01i)
docs/fuentes/               manifiesto.csv (descargas), landing.csv (selección) y verificacion-datos.md
docs/errores-asistente.md   errores reales del asistente (recuadro del informe)
```

## Convenciones (de PR7)
- **Nombres de tablas en español del curso:** `dim_…`, `hecho_…`.
- **La lógica de datos va en SQL**, en archivos numerados. Python solo ordena y ejecuta.
- **Cada script se puede repetir sin duplicar:** se crea con `CREATE OR REPLACE` o se parte de un estado conocido.
- **Cada capa lee solo la anterior.** Ningún dato se corrige a mano: se corrige la regla y se vuelve a cargar.
- **No se inventan cifras:** toda cifra del informe sale de una consulta ejecutada.
- **El código de este proyecto ya estaba en español**, así que sigue así. PR7 escribe sus archivos en inglés.

## Cómo reproducir
```
python scripts/descargar_fuentes.py                  # fuentes públicas → data/raw/
python scripts/seleccionar_fuentes.py --manual ../datos   # raw + descargas manuales → data/landing/
python scripts/seleccionar_fuentes.py --verificar    # huellas de Landing contra docs/fuentes/landing.csv
python run.py --completa                             # Landing -> bronce -> plata -> oro; controles; publica solo si todo está en verde
# Flujo con historia de versiones Delta (oro v0 = hasta 2024-25; v1 = tras el incremento 2025-26). Parte de un data/ sin plata ni oro
# (son derivados: rm -rf data/plata data/oro; bronce y landing no se tocan y el xlsx no se vuelve a convertir si su SHA-256 ya está):
python run.py --completa --hasta 2024                # carga inicial parcial -> oro v0 (sin controles 01-15: describen el estado final)
python run.py --incremental                          # agrega 2025-26 por MERGE -> oro v1, con los 14 controles
python run.py --viaje                                # oro v0 frente a v1: % con internet y estudiantes sin internet
python run.py --incremental                          # año o ciclo nuevo (repetirlo deja 0 filas tocadas)
python run.py --ca10                                 # completa vs hasta 2024-25 + incremento, con los controles 00-15
python run.py --negativos                            # los controles REALES 02, 05 y 14 contra un lote envenenado deben fallar (y pasar limpios)
python run.py --atomicidad                           # --incremental con fallo inyectado: salida != 0, <tipo>_rojo, lo publicado idéntico
```
**Descarga manual:** el Censo 2022 y AMIE se bajan desde una red de Ecuador, porque sus portales bloquean el acceso
desde el exterior. Las rutas están en `docs/investigacion/`.

## Estado
| Paso | Entregable | Estado |
|---|---|---|
| 1 | Investigación de fuentes (`docs/investigacion/`) | hecho |
| 1b | Verificación de los datos y selección para Landing (7 fuentes, con INEVAL) ([docs/fuentes/verificacion-datos.md](docs/fuentes/verificacion-datos.md)) | hecho |
| 2 | Caso y preguntas ([docs/02-caso-y-preguntas.md](docs/02-caso-y-preguntas.md)), spec y plan aprobado el 2026-12-12 | hecho |
| 3 | Fichas de la fuente (`docs/fichas/`) | hecho y revisado |
| 4 | ADR-001 de almacenamiento: lakehouse con Delta + oro en Postgres (`docs/adr/`) | aceptado y revisado |
| 5 | Modelo dimensional y HEFESTO (`docs/modelo/`) | hecho y revisado |
| 6 | Controles CA01-CA13 escritos antes del código (`sql/controles/`) | hecho (commit a8e3807) |
| 6b | Factibilidad de Docker con el stack de PR7 + carga del censo ([reporte](docs/reportes/proyecto-final-brecha-digital/02-desarrollo-factibilidad-docker.md)) | viable con condiciones |
| 7 | Ingesta y capas: `run.py`, `pipeline/`, `sql/etl/`, `sql/scd/`, notebook ejecutado desde cero con sus salidas | hecho: 20/20 controles; completa 465,6 s; incremento 6,8 s; 2.ª corrida 0 cambios |
| 7b-7d | Opcionales: Docker Compose (Postgres + pgweb + Airflow), DAG con reintentos, MCP de auditoría (rol `lector`), Great Expectations, Delta v0/v1, capa oro para IA (ADR-002) | hecho, con capturas en `docs/pdf/capturas/` |
| 8 | Verificación independiente ([QA](docs/reportes/proyecto-final-brecha-digital/03-qa-ingesta.md)) | aprobado |
| 9 | Privacidad ([revisión](docs/reportes/proyecto-final-brecha-digital/04-revision-privacidad.md)): supresión complementaria de P2 (CA05c) | corregido |
| 10 | Revisión contra la rúbrica ([final](docs/reportes/proyecto-final-brecha-digital/04-revision-final.md), [PDF](docs/reportes/proyecto-final-brecha-digital/04-revision-pdf.md)) | listo con cambios aplicados |
| 11 | Diagramas (`docs/diagramas/`) e informe ([PDF](docs/pdf/cabrera_david_proyecto_final.pdf), fuente `docs/pdf/informe.md`, `scripts/construir_pdf.py`) | hecho; falta la URL del repositorio |
| — | Datos publicados en el repo (`publicado/`): oro completo (Delta v0/v1) y plata sin INEVAL; ver [publicado/README.md](publicado/README.md) | hecho (2026-12-16) |
| 7 | Ingesta y capas con Python + DuckDB + Delta, `run.py` y controles en verde ([reporte](docs/reportes/proyecto-final-brecha-digital/02-desarrollo-ingesta.md)) | hecho (sin Postgres ni Airflow: 7b-7c) |

**Entorno:** se desarrolla en esta máquina (Windows, 8 GB de RAM) con Python + DuckDB. El stack de la práctica 7
(Docker + Postgres + Airflow) se usa solo si aporta a los opcionales.
