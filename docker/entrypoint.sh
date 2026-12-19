#!/bin/sh
set -e

# Only the web container applies migrations (RUN_MIGRATIONS=1); the worker just waits for the DB.
python - <<'PY'
import os, sys, time
import psycopg

deadline = time.time() + 60
while True:
    try:
        psycopg.connect(
            dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"], host=os.environ.get("POSTGRES_HOST", "localhost"),
            port=os.environ.get("POSTGRES_PORT", "5432"), connect_timeout=3,
        ).close()
        break
    except Exception as exc:
        if time.time() > deadline:
            sys.exit(f"Database not reachable: {exc}")
        time.sleep(1)
PY

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
    python manage.py migrate --noinput
    python manage.py collectstatic --noinput
fi

exec "$@"
