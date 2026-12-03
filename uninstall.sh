#!/usr/bin/env bash
# Удаление ASCII Eye: остановка, автозапуск, файлы.
set -euo pipefail

DEST="${XDG_DATA_HOME:-$HOME/.local/share}/ascii-eye"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

if [ -x "$DEST/stop.sh" ]; then
    "$DEST/stop.sh" || true
fi

if [ -f "$DEST/config.toml" ]; then
    cp -f "$DEST/config.toml" "${XDG_CONFIG_HOME:-$HOME/.config}/ascii-eye.toml.bak"
    echo "Копия конфига: ${XDG_CONFIG_HOME:-$HOME/.config}/ascii-eye.toml.bak"
fi

rm -f "$AUTOSTART/ascii-eye.desktop"
rm -f "$APPS/ascii-eye.desktop"
rm -rf "$DEST"

echo "ASCII Eye удалён."
