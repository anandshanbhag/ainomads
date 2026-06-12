#!/bin/sh
set -e

uvicorn app.main:app --host 0.0.0.0 --port 8000 &

for _ in $(seq 1 60); do
  if python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

nginx -g "daemon off;"
