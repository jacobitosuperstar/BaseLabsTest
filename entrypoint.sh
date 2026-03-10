#!/bin/sh
set -e

if [ ! -f /app/data/db.db ]; then
    echo "Database not found — populating..."
    python db_populate.py
fi

exec uvicorn main:app --host 0.0.0.0 --port 8000
