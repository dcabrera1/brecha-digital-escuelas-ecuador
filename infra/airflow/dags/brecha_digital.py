"""DAG del proyecto final (opcional +4): orquesta el pipeline que ya existe; no tiene lógica de datos propia.

    incremental -> controles -> publicar_postgres -> control_cs01

Cada tarea llama por subprocess a run.py o a un script del repo (montado en /opt/project); los datos viajan por data/oro y Postgres,
no por XCom. Un código de salida distinto de 0 deja la tarea, y el DAG, en rojo; run.py y publicar_postgres.py ya garantizan que
lo publicado queda como estaba. Este archivo no toca bases ni red al importarse.
"""
import os
import subprocess
import sys
from datetime import datetime, timedelta

from airflow.sdk import dag, task

PROYECTO = os.environ.get("PF_PROYECTO", "/opt/project")


def ejecutar(*args: str) -> None:
    """Corre un comando en la raíz del proyecto, deja su salida en el log de la tarea y falla si el código de salida no es 0."""
    print("$", " ".join(args), flush=True)
    resultado = subprocess.run(args, cwd=PROYECTO, check=False)
    if resultado.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} terminó con código {resultado.returncode}")


@dag(
    dag_id="brecha_digital",
    schedule=None,                 # disparo manual (Trigger)
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,             # las corridas comparten data/ y Postgres
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["proyecto-final", "brecha-digital"],
)
def brecha_digital():

    @task
    def incremental():
        # Landing -> bronce -> plata -> oro del año nuevo; trae sus controles 01-14 y publica en data/ solo si están en verde
        ejecutar(sys.executable, "run.py", "--incremental")

    @task(retries=0)               # un control en rojo no se reintenta: reintentar no cambia los datos
    def controles():
        # Controles que deben FALLAR con su lote malo (si no fallan, el control está roto) y suite de Great Expectations sobre plata y oro
        ejecutar(sys.executable, "run.py", "--negativos")
        ejecutar(sys.executable, "calidad/gx_suite.py")

    @task
    def publicar_postgres():
        ejecutar(sys.executable, "scripts/publicar_postgres.py")

    @task(retries=0)
    def control_cs01():
        # Delta (verdad) contra Postgres (copia), con el rol de solo lectura
        ejecutar(sys.executable, "scripts/publicar_postgres.py", "--cs01")

    incremental() >> controles() >> publicar_postgres() >> control_cs01()


brecha_digital()
