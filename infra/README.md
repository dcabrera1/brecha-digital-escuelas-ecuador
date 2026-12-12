# Infraestructura opcional (pasos 7b-7d)

Postgres 16 (copia de **solo lectura** de oro, ADR-001), pgweb y Airflow 3. Delta sigue siendo la fuente de verdad.
Puertos: Postgres 25433, pgweb http://localhost:25081, Airflow http://localhost:25080 (distintos de PR7 y plataforma-lite).

## Regla de entorno (8 GB)
Un solo stack a la vez: PR7 y plataforma-lite apagados (`docker compose down` en su carpeta) antes de empezar.
Cerrar programas pesados; no ejecutar `run.py` en Windows mientras Airflow arranca.

## Levantar
1. `cp infra/.env.example infra/.env` y reemplazar los marcadores (el archivo está en `.gitignore`).
2. `docker compose -f infra/compose.yaml up -d` (la primera vez construye la imagen de Airflow).
3. Esperar unos 4 min (Airflow tarda ~3,5 min). Comprobar: `curl http://localhost:25080/api/v2/monitor/health`
   y `docker compose -f infra/compose.yaml ps` (servicio en `healthy`).
4. Contraseña de Airflow (usuario `admin`):
   `docker compose -f infra/compose.yaml exec airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated`

## Publicar oro en Postgres
Necesita `data/oro` ya construido (`python run.py --completa`). Desde Windows, con las URL en el entorno
(`PF_POSTGRES_URL` con el escritor y `PF_POSTGRES_LECTOR_URL` con el lector, host `localhost:25433`):
`python scripts/publicar_postgres.py` y luego `python scripts/publicar_postgres.py --cs01` (control CS01).
Es idempotente y atómico: una transacción; si falla, `oro` queda como estaba.

## Disparar el DAG
UI: `brecha_digital` → Trigger. O por terminal:
`docker compose -f infra/compose.yaml exec airflow airflow dags trigger brecha_digital`
Tareas: incremental → controles → publicar_postgres → control_cs01. Una tarea en rojo detiene las siguientes.

## Apagar
`docker compose -f infra/compose.yaml down` (**sin `-v`**: `-v` borra el volumen de Postgres y pide permiso).

## Más
Great Expectations: `python calidad/gx_suite.py`. MCP de solo lectura: `infra/mcp/README.md`.
