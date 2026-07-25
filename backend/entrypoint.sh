#!/bin/sh
set -e

echo "Applying database migrations..."
alembic upgrade head

echo "Seeding super_admin (idempotent)..."
python -m app.seed || echo "super_admin seed skipped"

echo "Starting API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
