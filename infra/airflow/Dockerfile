# Airflow 3 con las librerías del pipeline fijadas a las versiones del proyecto (duckdb 2.0.1, deltalake 1.7.0).
FROM apache/airflow:3.4.0
RUN pip install --no-cache-dir duckdb==2.0.1 deltalake==1.7.0 pyarrow==26.0.1 openpyxl great_expectations==1.25.0
# Extensiones de DuckDB descargadas al construir la imagen (así las tareas no dependen de internet al correr)
RUN python -c "import duckdb; c = duckdb.connect(); c.execute('INSTALL delta'); c.execute('INSTALL postgres')"
