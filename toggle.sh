#!/usr/bin/env bash
# Запуск/остановка одним вызовом (удобно повесить на горячую клавишу).
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if python3 "$APP_DIR/main.py" --status >/dev/null 2>&1; then
    exec "$APP_DIR/stop.sh"
else
    exec "$APP_DIR/start.sh"
fi
