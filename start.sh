#!/usr/bin/env bash
# Запуск в фоне.
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${XDG_CACHE_HOME:-$HOME/.cache}"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/ascii-eye.log"

if python3 "$APP_DIR/main.py" --status >/dev/null 2>&1; then
    echo "ASCII Eye уже запущен."
    exit 0
fi

nohup python3 "$APP_DIR/main.py" "$@" >>"$LOG" 2>&1 &
echo "ASCII Eye запущен (pid $!). Лог: $LOG"
