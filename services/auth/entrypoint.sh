#!/usr/bin/env bash
set -euo pipefail

# Why: containers start in parallel. Even with compose's `depends_on:
# service_healthy`, we defensively wait for the database socket before
# migrating so a first boot never races Postgres becoming ready.
if [ "${HEALTH_CHECK_DB:-true}" = "true" ]; then
  echo "[entrypoint] ${SERVICE_NAME:-service}: waiting for db ${POSTGRES_HOST}:${POSTGRES_PORT}..."
  until python -c "import socket,os; s=socket.socket(); s.settimeout(2); exit(s.connect_ex((os.environ['POSTGRES_HOST'], int(os.environ['POSTGRES_PORT']))))"; do
    sleep 1
  done
  echo "[entrypoint] database is up"
fi

# The stateless gateway owns no data and skips migrations entirely.
if [ "${SKIP_MIGRATE:-false}" != "true" ]; then
  echo "[entrypoint] applying migrations"
  python manage.py migrate --noinput
fi

echo "[entrypoint] starting: $*"
exec "$@"
