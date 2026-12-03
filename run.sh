#!/usr/bin/env bash
# Запуск в терминале (для отладки). Ctrl+C — остановить.
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 main.py "$@"
