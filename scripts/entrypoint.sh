#!/bin/bash
set -e

# Wait for the database when requested (compose sets WAIT_FOR_DB=true).
if [[ "$WAIT_FOR_DB" = true || "$WAIT_FOR_DB" = True ]]; then
  echo "Waiting for ${DB_HOST}:${DB_PORT} ..."
  for i in $(seq 1 60); do
    if python -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(s.connect_ex(('${DB_HOST}', int('${DB_PORT}'))))"; then
      break
    fi
    sleep 1
  done
fi

case "$1" in
  chill)
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 ${UVICORN_EXTRA_ARGS}
    ;;
  *)
    exec "$@"
    ;;
esac
