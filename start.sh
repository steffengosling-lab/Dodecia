#!/usr/bin/env bash
# Runs on every deploy. The database lives on the Railway volume (DJANGO_DB_PATH).
set -euo pipefail
mkdir -p "$(dirname "${DJANGO_DB_PATH:-db.sqlite3}")"
python manage.py migrate --noinput
python manage.py import_content --pending
python manage.py seed --if-empty
python manage.py collectstatic --noinput
exec gunicorn mastery.wsgi --bind "0.0.0.0:${PORT:-8080}" --workers 2
