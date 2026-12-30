#!/bin/sh
set -e
if [ "${AUTO_MIGRATE}" = "true" ]; then
  echo "AUTO_MIGRATE enabled: applying database migrations..."
  python manage.py migrate --noinput
  if [ -n "${ADMIN_1_EMAIL}" ] || [ -n "${ADMIN_2_EMAIL}" ]; then
    echo "Provisioning administrator accounts from environment..."
    python manage.py provision_admins
  fi
fi
if [ "${AUTO_POLL}" = "true" ]; then
  echo "AUTO_POLL enabled: starting per-account Gmail sync every ${POLL_INTERVAL:-15}s..."
  nohup python manage.py poll_gmail --watch --interval "${POLL_INTERVAL:-15}" > poll.log 2>&1 &
fi
exec gunicorn --bind 0.0.0.0:${PORT:-8000} office_hours.wsgi:application
