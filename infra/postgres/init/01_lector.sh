#!/bin/bash
# Se ejecuta una sola vez, al crear el volumen. Pasa la contraseña del lector (variable de entorno) al SQL sin escribirla en el código.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -v lector_pw="$LECTOR_PASSWORD" -v dbname="$POSTGRES_DB" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f /docker-entrypoint-initdb.d/sql/01_lector.sql
