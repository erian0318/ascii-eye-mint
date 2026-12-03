#!/usr/bin/env bash
# Остановка.
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$APP_DIR/main.py" --stop
