#!/bin/sh
set -e

# INIT_DB / SEED_DB are OFF by default so this never touches a real database.
# They are explicitly enabled only for the local demo Postgres (see docker-compose.yml).
INIT_DB="${INIT_DB:-false}"
SEED_DB="${SEED_DB:-false}"

if [ "$INIT_DB" = "true" ]; then
  echo "INIT_DB=true -> creating database schema..."
  python init_db.py
else
  echo "INIT_DB=false -> skipping schema creation (using existing database schema)."
fi

if [ "$SEED_DB" = "true" ]; then
  echo "SEED_DB=true -> checking for existing data..."
  if python -c "import sys; from app.database import SessionLocal; from app.models import Clinic; db=SessionLocal(); n=db.query(Clinic).count(); db.close(); sys.exit(0 if n>0 else 1)"; then
    echo "Data already present, skipping seed."
  else
    echo "Seeding database with sample data..."
    python seed_data.py
  fi
else
  echo "SEED_DB=false -> skipping seed (never seed a real database)."
fi

echo "Starting API server..."
exec uvicorn main:app --host 0.0.0.0 --port 8000
