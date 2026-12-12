# Controles de aceptación (paso 6) · escritos el 2026-12-12, antes del código de transformación

Cada `NN_*.sql` es **una consulta que devuelve UNA fila** con `control`, `esperado`, `obtenido` y `ok` (booleano). Las cifras salen del
[spec](../../docs/specs/proyecto-final.spec.yaml), de la [ficha de modelado](../../docs/modelo/ficha-modelado.md) (las marcadas [M] las recalcula `verificacion`) y de
[verificacion-datos.md](../../docs/fuentes/verificacion-datos.md). Los decimales van con punto (`18.9` = 18,9 %).

**Cómo los ejecuta `run.py`:** primero `00_soporte_vistas_y_bitacora.sql` (vistas y bitácora, sin evaluar), luego todos los `NN_*.sql` en orden, con la carpeta de trabajo en la raíz del proyecto;
si algún control con severidad `error` devuelve `ok = false`, la corrida queda en rojo y **no se publica** (lo publicado queda como estaba); los de severidad `aviso` se imprimen y quedan en el reporte sin detener la corrida.
La prueba de controles (`verificacion`) ejecuta además `negativos/*.sql` y exige `ok = false` en cada uno: demuestra que los controles pueden fallar.
`negativos/*.sql` prueba el *predicado* sobre un lote en memoria. Los controles *reales* (02, 05 y 14, sin modificar) se prueban con `python run.py --negativos` (`pipeline/pruebas.py`): contra una tabla envenenada (clave repetida, «1.234», grupo de P2 con n < 30 o con < 3 escuelas) deben dar `ok = false`, y con lo publicado, `ok = true`.

| Archivo | Control | Criterio | Capa | Esperado | Severidad |
|---|---|---|---|---|---|
| `01_ca01_pct_internet.sql` | CA01 | % nacional de escuelas con internet (P1) | oro | 18,9 (2009-10); 61,1 (2024-25); 69,3 (2025-26) | error |
| `02_ca02_grano_cuarentena.sql` | CA02 | grano escuela-año y cuarentena D4 | bronce, plata, oro | 0 claves repetidas; cuarentena 4 filas y 2 claves; hecho + cuarentena = bronce = 338 817 | error |
| `03_ca03_historia_scd2.sql` | CA03 | SCD2: sin solapes, una versión por (escuela, año), sin versión inventada, 0 discrepancias de internet | oro contra plata | solapes 0; 1 088 escuelas con huecos; discrepancias 0 | error |
| `03b_ca03_dim_escuela_versiones.sql` | CA03b | tamaño de dim_escuela (cifras [M]) | oro | 51 558 versiones; 31 668 escuelas; 16 215 vigentes | aviso |
| `04_ca04_union_ineval_amie.sql` | CA04 | unión de P2 con la versión del año; «Desconocido» contados | plata, oro | con versión 39 339 / 50 475 / 50 578; sin versión 0 / 70 / 0 | error |
| `05_ca05_privacidad_p2.sql` | CA05 | sin columnas personales ni grano de persona/escuela de INEVAL; P2 con n >= 30 y >= 3 escuelas; sin totales con suprimidos | oro | 0 en cada regla | error |
| `05b_ca05_p2_conciliacion_supresion.sql` | CA05b | publicados + suprimidos + Desconocido = evaluados con inev | plata, oro | grupos 53 / 45 / 50; suprimidos 193 / 467 / 425 evaluados (actualizado 2026-12-12, CA05c) | error |
| `05c_ca05_supresion_complementaria.sql` | CA05c | ningún ciclo × subnivel con un solo grupo suprimido; lo no publicado es 0 o >= 30 | plata, oro | 0 pares; 0 restos de 1 a 29 | error |
| `06_ca06_censo_tabulado.sql` | CA06 | P2102 de 5+ = oficial y = tabulado 1.1 | oro, control externo | 10 864 274; 15 645 661; 221 de 221 | error |
| `07_ca07_p4_estudiantes_sin_internet.sql` | CA07 | P4 2025-26 cuadra con el total | oro | 4 039 650; sin internet 231 501; Censo + 337 (9006) = total | error |
| `08_ca08_control_csv_2025_2026.sql` | CA08 | histórico frente al CSV anual (no se carga) | Landing, oro | 60 solo CSV; 0 solo histórico; 947 con otro número | aviso |
| `09_ca09_cantones_sin_censo.sql` | CA09 | códigos de AMIE sin Censo, por año, con explicación | oro | 0808 2009-16; 9001/9003/9004 2011-19; 9006 2024-25 | error |
| `10_ca10_incremental_igual_a_completa.sql` | CA10 | hasta 2024-25 + incremento 2025-26 = carga completa | bronce, plata, oro | 6 tablas con filas, suma y huella iguales | error |
| `10b_ca10_segunda_corrida.sql` | CA10b | 2.ª corrida: 0 filas nuevas o modificadas | bronce, plata, oro | insertadas 0; actualizadas 0; huella igual | error |
| `11_ca11_tiempos.sql` | CA11 | RNF1: tiempos de la bitácora (los mide el notebook) | corrida | incremento <= 120 s; completa <= 1200 s | error |
| `12_ca12_metodo_controles_con_fecha.sql` | CA12 | encabezado con fecha en cada control; CA01-CA13 presentes (+ procedimiento con git, no ejecutado) | método | 18 archivos válidos; 13 CA | error |
| `13_ca13_normalizacion_amie.sql` | CA13 | `upper(trim())` en todas las fuentes; 09H02009 con una clave | plata, oro | sin normalizar 0; 50 475 y 50 578 | error |
| `14_cq01_amie_total_estudiantes_numerico.sql` | CQ01 | validez de `Total_Estudiantes` (sin «1.234») | bronce, plata | 0 no numéricas; 0 < 1 | error |
| `15_cs01_servicio_delta_postgres.sql` | CS01 | cuadre Delta ↔ Postgres de la capa de servicio | servicio | 9 tablas; filas y sumas iguales | error (solo si hay servicio) |
| `16_ci01_fragmentos.sql` | CI01 | capa oro para IA (ADR-002): fuente, fecha, versión y cifra del texto = oro (20 por pregunta); sin P2 suprimido | oro (fragmentos_ia) | 4 preguntas; 0 sin trazabilidad; 0 cifras distintas | error (se omite si no existe la capa) |
| `negativos/90_cq01_lote_con_separador_de_miles.sql` | CQ01-neg. | lote de prueba con «1.234» | lote en memoria | **ok = false a propósito** | prueba |
| `negativos/91_ca02_lote_con_clave_repetida.sql` | CA02-neg. | lote con clave repetida y total < 1 | lote en memoria | **ok = false a propósito** | prueba |

## Supuestos de nombres (también en el encabezado de cada archivo y en `00_soporte`)
- **Rutas:** la ficha no las define. Se propone `data/bronce/`, `data/plata/`, `data/oro/` (Delta con `delta_scan`, Parquet con `read_parquet`) y se exponen como vistas `bronce.*`, `plata.*`, `oro.*`; si cambian, se edita solo `00_soporte`.
- **Columnas no nombradas en la ficha:** `plata.amie_escuela_anio(anio_lectivo_id, amie, aceso_a_internet, total_estudiantes)`, `plata.amie_cuarentena(anio_lectivo_id, amie)`, `plata.ineval_estudiante(anio_lectivo_id, amie, grado, codigo, inev, fex_inev)`, `bronce.amie_historico` con los nombres de la fuente (texto).
- **CA10:** carpetas `data/ca10/completa/` y `data/ca10/incremental/`. **Huella de tabla** (skill `duckdb-lakehouse`): `count(*)` y `sum(hash(t))`.
- **Bitácora `bitacora.corridas`** (declarada en `00_soporte`): una fila por corrida y tabla, más `capa = 'total'` por corrida y `capa = 'conversion'` para el xlsx; la escribe el notebook y la leen CA10b y CA11.
- **CA02:** «filas de plata» se lee como plata + cuarentena = bronce (ficha de modelado, tabla de garantías).
- **CA06:** se compara por la cifra de internet porque bronce solo trae `CANTON`, `P03` y `P2102` y el tabulado no trae código de cantón.
- **CA12:** el orden en el tiempo se prueba con el historial de git (procedimiento descrito en el archivo; no lo ejecuta ningún control).

## Qué no se ha podido probar
Las tablas aún no existen: los controles se validaron solo en sintaxis y forma (una fila, cuatro columnas, `ok` booleano) sobre tablas vacías, donde todos dan `ok = false` salvo CA12, que lee los propios archivos.
Ninguno se ha contrastado con datos reales; eso ocurre en el paso 8 (`verificacion`).
