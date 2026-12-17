# Brecha digital y aprendizaje en las escuelas del Ecuador

Proyecto final del curso **Fundamentos de Arquitectura de Datos** (CEDIA, diciembre de 2026) · David Cabrera

El proyecto lleva tres fuentes públicas del Ecuador desde el archivo original hasta una tabla de consumo confiable:
- el registro de instituciones educativas AMIE del MinEduc (2009-2026);
- la evaluación Ser Estudiante de Ineval (2022-2025);
- el Censo 2022 del INEC.

Con ellas responde a una pregunta concreta: **en qué cantones y en qué tipo de escuela conviene invertir primero en internet escolar**.

La solución es un **lakehouse local** con Python y DuckDB: los archivos pasan por Landing, bronce (Parquet), plata y oro (Delta). Cada cifra sale de una consulta ejecutada, y cada capa se valida con controles escritos antes del código.

- **Notebook, ya ejecutado y con sus salidas:** [`notebooks/proyecto_final.ipynb`](notebooks/proyecto_final.ipynb).
- **Dashboard interactivo:** [dcabrera1.github.io/brecha-digital-escuelas-ecuador/dashboard](https://dcabrera1.github.io/brecha-digital-escuelas-ecuador/dashboard/). Es [`dashboard/index.html`](dashboard/index.html), publicado con GitHub Pages; también se puede descargar y abrir sin conexión.

## Qué responde

Las cifras de P1, P2 y P4 cuentan las escuelas que **declaran** tener internet en el registro AMIE.

| Pregunta | Respuesta |
|---|---|
| **P1.** ¿Cómo evolucionó el porcentaje de escuelas con internet y qué cantones están rezagados? | Pasó de 18,9 % en 2009-2010 a 69,3 % en 2025-2026. Hay 54 cantones rezagados: el cuartil inferior, con 48,9 % o menos. |
| **P2.** ¿Cuánto difiere el aprendizaje (índice inev) entre estudiantes de escuelas con y sin internet? | Se publican 53, 45 y 50 grupos por ciclo, solo con 30 estudiantes y 3 escuelas o más. La diferencia es una asociación, no un efecto causal. |
| **P3.** ¿Qué cantones combinan poca conectividad escolar y poco uso de internet en su población? | 35 cantones priorizados, de 221: los que tienen 48,9 % o menos de escuelas con internet y 49,0 % o menos de población que usa internet (el cuartil inferior de cada variable). |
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

El modelo tiene tres tablas de hechos (escuela por año, grupo evaluado y cantón del Censo) y cinco dimensiones. La conectividad, el área y el sostenimiento de cada escuela guardan su historia (SCD tipo 2), porque P2 compara a cada escuela según cómo estaba ese año.

Se eligió un lakehouse y no un warehouse en un solo archivo `.duckdb` por dos razones. La primera es que había que auditar oro antes y después de cada incremento: con Delta, la versión anterior se consulta sin pasos manuales. La segunda es que un `.duckdb` admite un solo escritor. El precio es que el histórico de AMIE se vuelve a convertir completo en cada corte, lo que toma unos 7 minutos.

## Recorrido del repositorio

| Carpeta | Qué contiene |
|---|---|
| [`notebooks/`](notebooks/) | El notebook. Es delgado: llama a `run.py` y a `pipeline/`, y muestra resultados |
| [`run.py`](run.py), [`pipeline/`](pipeline/) | El único punto de entrada y el Python que solo ordena y ejecuta los SQL |
| [`sql/etl/`](sql/etl/), [`sql/scd/`](sql/scd/) | Toda la lógica de datos, en archivos numerados en el orden de ejecución |
| [`sql/controles/`](sql/controles/) | Los 20 controles de aceptación y los lotes envenenados de `negativos/` |
| [`sql/consultas/`](sql/consultas/) | Las preguntas P1-P4 sobre oro, cada una con su grano declarado |
| [`fuentes/`](fuentes/) | Qué archivos entran a Landing (`seleccion.csv`), de dónde se bajaron (`manifiesto.csv`) y la huella SHA-256 de cada uno (`landing.csv`) |
| [`resultados/`](resultados/) | Una copia de oro y de plata (sin INEVAL) para consultar los resultados sin bajar las fuentes |
| [`calidad/`](calidad/) | La suite de Great Expectations sobre plata y oro |
| [`infra/`](infra/) | Docker Compose con Postgres 16, pgweb y Airflow 3, el DAG y la configuración del MCP |
| [`diagramas/`](diagramas/) | Código Mermaid de los diagramas C4 de contexto y de contenedores |
| [`dashboard/`](dashboard/) | El dashboard interactivo y su plantilla |
| [`scripts/`](scripts/) | Descarga y selección de fuentes, publicación de oro en Postgres y construcción del dashboard |

## Cómo reproducir lo que pide la práctica

Cada paso indica el comando y el resultado que debe verse. Todo corre en local, en un equipo de 8 GB.

### 1. Entorno
Python 3.13 y las dependencias con versión fija: `python -m pip install -r requirements.txt`.

### 2. Fuentes y Landing inmutable
- Los archivos públicos con URL fija se bajan solos: `python scripts/descargar_fuentes.py`.
- AMIE, INEVAL y la base del Censo se bajan a mano, porque sus portales bloquean las descargas automáticas y los accesos desde fuera del Ecuador. Su nombre oficial y su SHA-256 están en [`fuentes/landing.csv`](fuentes/landing.csv).

Después se copian a Landing y se comprueban las huellas:
```
python scripts/seleccionar_fuentes.py --manual ../datos
python scripts/seleccionar_fuentes.py --verificar
```
**Resultado esperado:** «Landing: 84/84 archivos con la huella del manifiesto».

### 3. Carga de las capas (bronce, plata y oro)
`python run.py --completa` recorre Landing, bronce, plata y oro, corre los controles y publica solo si todo está en verde.
**Resultado esperado:** 338 813 filas en `hecho_escuela_anio`, con 4 en cuarentena, y todos los controles en verde. Tarda unos 8 minutos, de los cuales unos 7 son la conversión del xlsx de AMIE.

### 4. Doble ejecución sin cambios
- Repetir la carga incremental: `python run.py --incremental`. **Resultado esperado:** 0 filas insertadas, 0 actualizadas y ninguna versión Delta nueva.
- Comprobar que cargar por partes da lo mismo que cargar todo: `python run.py --ca10`. **Resultado esperado:** las 6 tablas comparadas, iguales en filas, sumas y huella.

### 5. Controles escritos antes del código
Los 20 controles de [`sql/controles/`](sql/controles/) se escribieron antes de la transformación: el commit `2ac97aa` es de las 04:13 del 12-12 y el primer código llegó a las 10:14. Cada uno devuelve una fila con lo esperado, lo obtenido y si cuadra.
- `python run.py --ca10` los ejecuta. **Resultado esperado:** 20 de 20 en verde. CS01, que compara Delta con Postgres, aparece aquí como omitido y se comprueba con `python scripts/publicar_postgres.py --cs01` (ver opcionales).
- `python run.py --negativos` demuestra que pueden fallar. **Resultado esperado:** CA02, CQ01 y CA05 dan `ok = false` con lotes envenenados.
- `python run.py --atomicidad` provoca un fallo. **Resultado esperado:** la corrida termina en error y oro queda idéntico.

### 6. Preguntas de negocio sobre oro
Las cuatro preguntas están en [`sql/consultas/preguntas_negocio.sql`](sql/consultas/preguntas_negocio.sql), y el notebook las ejecuta. **Resultado esperado:** los valores de la tabla «Qué responde».

### 7. El notebook de principio a fin
`jupyter nbconvert --to notebook --execute notebooks/proyecto_final.ipynb`. Su primera celda verifica las 84 huellas de Landing y se detiene si alguna no coincide; la última muestra la tabla de controles.

### 8. Opcionales

| Opcional | Cómo se reproduce | Resultado esperado |
|---|---|---|
| Delta con versión anterior | `python run.py --completa --hasta 2024`, luego `python run.py --incremental` y `python run.py --viaje` | Versión 0: 61,1 % de escuelas con internet; versión 1: 69,3 % |
| Great Expectations | `python calidad/gx_suite.py` | Suites en verde sobre plata y oro, y los lotes `lote_malo_*` en rojo a propósito |
| Docker Compose y Postgres | Copiar `infra/.env.example` a `infra/.env` con contraseñas propias y levantar los contenedores de [`infra/compose.yaml`](infra/compose.yaml) con `docker compose -f infra/compose.yaml up -d` (Postgres 16 en el puerto 25433, pgweb en 25081 y Airflow en 25080). Después, `python scripts/publicar_postgres.py` y `python scripts/publicar_postgres.py --cs01`. Detalle en [`infra/README.md`](infra/README.md) | Oro copiado a Postgres con un rol de solo lectura; CS01 en verde |
| Airflow | Disparar el DAG `brecha_digital` (incremental, controles, publicación, CS01), según [`infra/README.md`](infra/README.md) | Tareas en verde, con reintentos configurados y registro de corrida |
| Asistente por MCP | [`infra/mcp/README.md`](infra/mcp/README.md) | Consulta oro con el rol `lector` y rechaza cualquier escritura |
| Capa oro para IA generativa | Se construye con la carga; control CI01 | `oro.fragmentos_ia` con 4 281 fragmentos que llevan fuente, fecha, versión y clasificación |

Los resultados de Great Expectations (Data Docs) no se versionan; se regeneran con la suite.

## Datos y privacidad

- **No se suben** los datos crudos (`data/`, Landing y bronce). La licencia de INEVAL no permite redistribuirlos y bronce contiene microdatos del Censo por persona.
- **Sí se sube** [`resultados/`](resultados/README.md): oro completo y la plata de AMIE y del Censo. Quedan fuera las tablas de plata de INEVAL, que llevan el seudónimo de cada estudiante y celdas con menos de 30 evaluados.
- En P2 solo se publican grupos de 30 estudiantes y 3 escuelas o más. Cuando un subnivel queda con un único grupo suprimido, se suprime también otro, para que no pueda deducirse por diferencia (control CA05c).

## Licencias de los datos

Los datos pertenecen a sus dueños y se usan con fines académicos:
- MinEduc (AMIE), con licencia CC BY-SA.
- Ineval (Ser Estudiante), con todos los derechos reservados.
- INEC (Censo 2022 y clasificador DPA), cuya licencia no está declarada en los archivos.
