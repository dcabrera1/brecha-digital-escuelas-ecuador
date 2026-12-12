# Proyecto final · Fundamentos de Arquitectura de Datos

Arquitectura de datos pequeña (data warehouse o lakehouse) construida con **Python + DuckDB**,
desde al menos una fuente de datos, con sus decisiones justificadas y verificadas.

- **Entrega:** jueves 17 de diciembre de 2026 · PDF ≤ 10 páginas + enlace al notebook.
- **Autor:** David de Jesús Cabrera O.

## Estructura
```
docs/          decisiones, investigación, fichas, ADR, controles y registro de errores del asistente
docs/fuentes/  manifiesto.csv: URL, tamaño, SHA-256 y fecha de cada archivo descargado
scripts/       descargar_fuentes.py: baja todas las fuentes a data/raw/ (solo biblioteca estándar)
data/raw/      datos descargados (no se versionan)
notebooks/     el notebook que corre de principio a fin desde cero (se agrega al construir)
```
Los datos no se versionan: el notebook los descarga o genera en cada ejecución.

## Estado
| Paso | Entregable | Estado |
|---|---|---|
| 1 | Investigación de fuentes — docs/01* (tema elegido: **brecha digital y educación**, verificación final en [docs/01h-verificacion-final-tema1.md](docs/01h-verificacion-final-tema1.md)) | hecho |

**Entorno:** se desarrolla en esta máquina (Windows, 8 GB) con Python + DuckDB; el stack de la
práctica 7 (Docker + Postgres + Airflow) se usa solo si aporta a los opcionales.
