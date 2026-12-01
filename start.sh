#!/bin/bash
set -e

echo "[start] Ejecutando migraciones de base de datos..."
alembic upgrade head

echo "[start] Iniciando servidor Gunicorn..."
exec gunicorn \
    --bind 0.0.0.0:8000 \
    --workers 2 \
    --worker-class uvicorn.workers.UvicornWorker \
    --access-logfile - \
    --error-logfile - \
    --timeout 120 \
    src.main:app
