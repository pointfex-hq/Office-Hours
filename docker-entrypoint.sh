#!/bin/sh
set -e
if [ "${AUTO_MIGRATE}" = "true" ]; then
  echo "AUTO_MIGRATE enabled: applying database migrations..."
  python manage.py migrate --noinput
  if [ -n "${ADMIN_1_EMAIL}" ] || [ -n "${ADMIN_2_EMAIL}" ]; then
    echo "Provisioning administrator accounts from environment..."
    python manage.py provision_admins
  fi
  if [ -n "${GMAIL_ACCOUNT_ID}" ]; then
    echo "Provisioning Gmail connection from environment..."
    python manage.py provision_channel gmail --user "${ADMIN_1_EMAIL:-admin@office.choto.site}"
  fi
fi
if [ "${AUTO_POLL}" = "true" ]; then
  echo "AUTO_POLL enabled: starting mailbox capture every ${POLL_INTERVAL:-120}s..."
  nohup python manage.py poll_gmail --watch --interval "${POLL_INTERVAL:-120}" > poll.log 2>&1 &
fi
exec gunicorn --bind 0.0.0.0:${PORT:-8000} office_hours.wsgi:application
