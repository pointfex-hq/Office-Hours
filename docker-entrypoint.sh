#!/bin/sh
set -e
if [ "${AUTO_MIGRATE}" = "true" ]; then
  echo "AUTO_MIGRATE enabled: applying database migrations..."
  python manage.py migrate --noinput
fi
exec gunicorn --bind 0.0.0.0:${PORT:-8000} office_hours.wsgi:application
