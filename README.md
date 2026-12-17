# Brecha digital y aprendizaje en las escuelas del Ecuador

Proyecto final del curso **Fundamentos de Arquitectura de Datos** (CEDIA, diciembre de 2026) · David Cabrera

Este repositorio lleva tres fuentes públicas del Ecuador, desde el archivo original hasta una tabla de consumo confiable. Son el registro de instituciones educativas AMIE del MinEduc (2009-2026), la evaluación Ser Estudiante de Ineval (2022-2025) y el Censo 2022 del INEC. Con ellas respondo a una pregunta concreta: **en qué cantones y en qué tipo de escuela conviene invertir primero en internet escolar**.

La solución es un **lakehouse local** con Python y DuckDB: los archivos pasan por Landing, bronce (Parquet), plata y oro (Delta). Cada decisión está justificada en un documento y cada cifra sale de una consulta ejecutada.

- **Informe entregado:** [`docs/pdf/cabrera_david_proyecto_final.pdf`](docs/pdf/cabrera_david_proyecto_final.pdf) (10 páginas con el anexo; también en [Word](docs/pdf/cabrera_david_proyecto_final.docx)).
- **Notebook, ya ejecutado y con sus salidas:** [`notebooks/proyecto_final.ipynb`](notebooks/proyecto_final.ipynb).
- **Dashboard interactivo:** [`dashboard/index.html`](dashboard/index.html). Se descarga y se abre en cualquier navegador; no necesita conexión.

## Qué responde

Las cifras de P1, P2 y P4 cuentan las escuelas que **declaran** tener internet en el registro AMIE (supuesto S1).

| Pregunta | Respuesta |
|---|---|
| **P1.** ¿Cómo evolucionó el porcentaje de escuelas con internet y qué cantones están rezagados? | Pasó de 18,9 % en 2009-2010 a 69,3 % en 2025-2026. Hay 54 cantones rezagados: el cuartil inferior, con 48,9 % o menos. |
| **P2.** ¿Cuánto difiere el aprendizaje (índice inev) entre estudiantes de escuelas con y sin internet? | Se publican 53, 45 y 50 grupos por ciclo, solo con 30 estudiantes y 3 escuelas o más. La diferencia es una asociación, no un efecto causal. |
| **P3.** ¿Qué cantones combinan poca conectividad escolar y poco uso de internet en su población? | 35 cantones priorizados, de 221. |
| **P4.** ¿Cuántos estudiantes van a escuelas sin internet? | 231 501 de 4 039 650 (5,7 %), repartidos en 222 cantones. |

## Cómo está construido

```mermaid
flowchart LR
  fuentes["Fuentes abiertas<br/>AMIE · INEVAL · Censo · DPA"]
  subgraph P["Lakehouse local · Python + DuckDB"]
    direction LR
    land[("Landing<br/>originales, SHA-256")]
    bro[("Bronce · Parquet<br/>una conversión por huella")]
    pla[("Plata · Delta/Parquet<br/>tipada, sin duplicados")]
    oro[("Oro · Delta<br/>estrella + SCD2")]
    ctl["Controles SQL<br/>rojo = no se publica"]
  end
  equipo["Equipo de planificación"]
  fuentes --> land --> bro --> pla --> oro --> equipo
  ctl --> oro
  oro -.-> pg[("Postgres + pgweb<br/>copia de solo lectura")]
```

| Capa | Formato | Regla |
|---|---|---|
| Landing | Archivos originales | Inmutable. Cada archivo con su huella SHA-256 |
| Bronce | Parquet | Una conversión por huella, solo con las columnas permitidas. Solo se agrega |
| Plata | Delta (AMIE) y Parquet (INEVAL, Censo) | Pone tipos, quita duplicados y aparta la cuarentena. El seudónimo de cada estudiante no pasa de aquí |
| Oro | Delta | Estrella para P1-P4 leída solo de plata. Versión nueva únicamente si cambia la huella |

El modelo tiene tres tablas de hechos (escuela por año, grupo evaluado y cantón del Censo) y cinco dimensiones. La conectividad, el área y el sostenimiento de cada escuela guardan su historia (SCD tipo 2), porque P2 compara a cada escuela según cómo estaba ese año. Por qué elegí un lakehouse y no un warehouse está en el [ADR-001](docs/adr/ADR-001-almacenamiento.md).

## Cómo lo verifiqué

Escribí 20 controles en SQL **antes** del código de transformación: el commit `b919790` es de las 04:13 del 12-12 y el primer código llegó a las 10:14. Todos están en verde. Cada uno devuelve una fila con lo esperado, lo obtenido y si cuadra.

| Prueba | Resultado |
|---|---|
| Doble ejecución | La segunda corrida del incremento inserta 0 filas y actualiza 0, sin versión Delta nueva |
| Incremental contra completa (CA10) | Las 6 tablas comparadas son idénticas en filas, sumas y huella |
| Atomicidad | Con un fallo provocado, la corrida termina en error y oro queda exactamente como estaba |
| Tiempos (RNF1) | Incremento: 6,8 s (límite 120 s). Corrida completa desde Landing: 465,6 s (límite 1 200 s) |
| Controles que fallan a propósito | CA02, CQ01 y CA05 detectan los lotes envenenados |

El recuadro del asistente del informe resume tres de los 13 errores reales que cometió el asistente de IA durante el trabajo; todos están en [`docs/errores-asistente.md`](docs/errores-asistente.md).

## Recorrido del repositorio

| Carpeta | Qué contiene |
|---|---|
| [`notebooks/`](notebooks/) | El notebook de la entrega. Es delgado: llama a `run.py` y a `pipeline/`, y muestra resultados |
| [`run.py`](run.py), [`pipeline/`](pipeline/) | El único punto de entrada y el Python que solo ordena y ejecuta los SQL |
| [`sql/etl/`](sql/etl/), [`sql/scd/`](sql/scd/) | Toda la lógica de datos, en archivos numerados en el orden de ejecución |
| [`sql/controles/`](sql/controles/) | Los 20 controles de aceptación y los lotes envenenados de `negativos/` |
| [`consultas/`](consultas/) | Las preguntas P1-P4 sobre oro, cada una con su grano declarado |
| [`fuentes/`](fuentes/), [`docs/fuentes/`](docs/fuentes/) | Qué archivos entran a Landing, de dónde salen, cuándo se bajaron y su SHA-256 |
| [`publicado/`](publicado/) | Una copia de oro y de plata (sin INEVAL) para consultar los resultados sin bajar las fuentes |
| [`calidad/`](calidad/) | La suite de Great Expectations sobre plata y oro |
| [`infra/`](infra/) | Docker Compose con Postgres 16, pgweb y Airflow 3, el DAG y la configuración del MCP |
| [`dashboard/`](dashboard/) | El dashboard interactivo y su plantilla |
| [`scripts/`](scripts/) | Descarga de fuentes, publicación en Postgres y construcción del PDF, el Word y el dashboard |
| [`docs/`](docs/) | El caso, las fichas de las fuentes, los ADR, el modelo, los diagramas, los supuestos y los reportes de cada etapa |

## Cómo reproducirlo

1. **Dependencias** (Python 3.13): `python -m pip install -r requirements.txt`. Las versiones están fijadas.
2. **Fuentes.** Los archivos públicos con URL fija se bajan solos: `python scripts/descargar_fuentes.py`. AMIE, INEVAL y la base del Censo hay que bajarlos a mano, porque sus portales bloquean las descargas automáticas. Los pasos están en [`docs/fuentes/fuentes-y-descarga.md`](docs/fuentes/fuentes-y-descarga.md). Después se copian a Landing y se comprueban las huellas:
   ```
   python scripts/seleccionar_fuentes.py --manual ../datos
   python scripts/seleccionar_fuentes.py --verificar
   ```
3. **Carga.** `python run.py --completa` recorre Landing, bronce, plata y oro, corre los controles y publica solo si todo está en verde. Los demás modos:

   | Comando | Qué hace |
   |---|---|
   | `python run.py --completa --hasta 2024` | Carga inicial hasta 2024-2025, que deja la versión 0 de oro |
   | `python run.py --incremental` | Agrega el año o ciclo nuevo. Repetirlo deja 0 filas tocadas |
   | `python run.py --viaje` | Compara la versión 0 de oro con la versión 1 (viaje en el tiempo de Delta) |
   | `python run.py --ca10` | Comprueba que el incremental da lo mismo que la carga completa |
   | `python run.py --negativos` | Corre los controles reales contra lotes envenenados: deben fallar |
   | `python run.py --atomicidad` | Provoca un fallo y comprueba que lo publicado no cambia |

4. **Notebook:** `jupyter nbconvert --to notebook --execute notebooks/proyecto_final.ipynb`. Corre de principio a fin y su primera celda verifica las 84 huellas de Landing.

El proyecto corre en local, en un equipo de 8 GB. No lo preparé para Colab: los archivos que se bajan a mano no pueden redistribuirse.

## Datos y privacidad

- **No se suben** los datos crudos (`data/`, Landing y bronce). La licencia de INEVAL no permite redistribuirlos y bronce contiene microdatos del Censo por persona. Sus fuentes, fechas y huellas están documentadas.
- **Sí se sube** [`publicado/`](publicado/README.md): oro completo y la plata de AMIE y del Censo. Quedan fuera las tablas de plata de INEVAL, que llevan el seudónimo de cada estudiante y celdas con menos de 30 evaluados.
- En P2 solo se publican grupos de 30 estudiantes y 3 escuelas o más. Cuando un subnivel queda con un único grupo suprimido, se suprime también otro, para que no pueda deducirse por diferencia (control CA05c). La revisión completa está en [`04-revision-privacidad.md`](docs/reportes/proyecto-final-brecha-digital/04-revision-privacidad.md).

## Opcionales

| Opcional | Dónde está | Evidencia |
|---|---|---|
| HEFESTO completo | [`docs/modelo/hefesto.md`](docs/modelo/hefesto.md) | Sus 4 pasos aplicados al caso |
| Airflow | [`infra/airflow/dags/brecha_digital.py`](infra/airflow/dags/brecha_digital.py) | DAG ejecutado tres veces, con reintentos y registro de corrida |
| Docker Compose y Postgres | [`infra/`](infra/README.md) | Postgres 16 y pgweb levantados; oro publicado con un rol de solo lectura |
| Asistente por MCP | [`infra/mcp/`](infra/mcp/README.md) | Responde P1 y P4 y rechaza un `DELETE` |
| Delta con versión anterior | `python run.py --viaje` | Versión 0: 61,1 %; versión 1: 69,3 % |
| Great Expectations | [`calidad/gx_suite.py`](calidad/gx_suite.py) | Suite sobre plata y oro, con un lote que falla a propósito |
| Capa oro para IA generativa | [ADR-002](docs/adr/ADR-002-consumidor-ia.md) | 4 281 fragmentos con fuente, fecha, versión y clasificación |

Las capturas de cada uno están en [`docs/pdf/capturas/`](docs/pdf/capturas/), y cada una tiene en el informe su línea «Demuestra». Los resultados de Great Expectations (Data Docs) no se versionan; se regeneran con `python calidad/gx_suite.py`.

## Documentos

- **Caso y preguntas:** [`docs/02-caso-y-preguntas.md`](docs/02-caso-y-preguntas.md).
- **Fichas de las fuentes:** [`docs/fichas/`](docs/fichas/). Cada campo lleva su marca de verificación.
- **Decisiones:** [ADR-001](docs/adr/ADR-001-almacenamiento.md) (almacenamiento) y [ADR-002](docs/adr/ADR-002-consumidor-ia.md) (consumidor de IA).
- **Modelo:** [`docs/modelo/ficha-modelado.md`](docs/modelo/ficha-modelado.md).
- **Diagramas:** [`docs/diagramas/`](docs/diagramas/), con los niveles de contexto y de contenedores.
- **Supuestos:** [`docs/supuestos.md`](docs/supuestos.md), del S1 al S25, cada uno con lo que se rompe si es falso.
- **Reportes de cada etapa:** [`docs/reportes/proyecto-final-brecha-digital/`](docs/reportes/proyecto-final-brecha-digital/). Empiece por el [resumen](docs/reportes/proyecto-final-brecha-digital/00-resumen.md).

## Licencias

El código es mío. Los datos son de sus dueños y se usan con fines académicos:
- MinEduc (AMIE), con licencia CC BY-SA.
- Ineval (Ser Estudiante), con todos los derechos reservados.
- INEC (Censo 2022 y clasificador DPA), cuya licencia no está declarada en los archivos.
