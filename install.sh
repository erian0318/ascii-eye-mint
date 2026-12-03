#!/usr/bin/env bash
# Установка ASCII Eye в ~/.local/share/ascii-eye + автозапуск Cinnamon.
#   ./install.sh              установить и запустить
#   ./install.sh --no-start   только установить
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/ascii-eye"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

say() { printf '%s\n' "$*"; }

say "== ASCII Eye: установка =="

# ---- зависимости ----
MISSING=""
for mod in gi cairo numpy PIL; do
    python3 -c "import $mod" >/dev/null 2>&1 || MISSING="$MISSING $mod"
done
python3 -c "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk" \
    >/dev/null 2>&1 || MISSING="$MISSING gtk3"
python3 -c "import tomllib" >/dev/null 2>&1 || \
    python3 -c "import tomli" >/dev/null 2>&1 || MISSING="$MISSING tomli"

if [ -n "$MISSING" ]; then
    say "Не хватает Python-модулей:$MISSING"
    say ""
    say "Установи пакеты (Linux Mint / Ubuntu):"
    say "  sudo apt update"
    say "  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 \\"
    say "                   python3-cairo python3-numpy python3-pil python3-tomli"
    exit 1
fi

if [ "${XDG_SESSION_TYPE:-x11}" != "x11" ]; then
    say "Внимание: сессия не X11 (${XDG_SESSION_TYPE:-?})."
    say "ASCII Eye рассчитан на Cinnamon/X11. При проблемах выйди и войди"
    say "в сессию «Cinnamon (X11)»."
fi

# ---- копирование ----
# старый экземпляр держит в памяти старый код — останавливаем его
if [ -x "$DEST/stop.sh" ]; then
    "$DEST/stop.sh" >/dev/null 2>&1 || true
fi
mkdir -p "$DEST"
FILES=(main.py renderer_ink.py eye_model.py glyphs.py pointer.py config.py
       x11desk.py config.toml run.sh start.sh stop.sh toggle.sh uninstall.sh
       ascii-eye.desktop README.md)
for f in "${FILES[@]}"; do
    [ -f "$SRC/$f" ] || continue
    if [ "$f" = "config.toml" ] && [ -f "$DEST/config.toml" ]; then
        cp -f "$SRC/config.toml" "$DEST/config.toml.new"
    else
        cp -f "$SRC/$f" "$DEST/$f"
    fi
done
chmod +x "$DEST"/*.sh

# ---- автозапуск ----
mkdir -p "$AUTOSTART"
sed "s|__APP_DIR__|$DEST|g" "$SRC/ascii-eye.desktop" > "$AUTOSTART/ascii-eye.desktop"

# ---- меню приложений ----
mkdir -p "$APPS"
cat > "$APPS/ascii-eye.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ASCII Eye — запустить обои
Comment=Багровый ASCII-глаз на рабочем столе
Exec="$DEST/start.sh"
Icon=preferences-desktop-wallpaper
Terminal=false
Categories=Utility;
EOF
chmod +x "$APPS/ascii-eye.desktop"

say ""
say "Установлено в: $DEST"
say "Автозапуск:    $AUTOSTART/ascii-eye.desktop"
say "Конфиг:        $DEST/config.toml"
if [ -f "$DEST/config.toml.new" ]; then
    say "Старый конфиг сохранён; новый лежит рядом: config.toml.new"
fi

if [ "${1:-}" != "--no-start" ]; then
    "$DEST/start.sh"
    sleep 2
    if ! python3 "$DEST/main.py" --status >/dev/null 2>&1; then
        say "Похоже, обои не запустились. Смотри лог: ${XDG_CACHE_HOME:-$HOME/.cache}/ascii-eye.log"
    fi
fi

say ""
say "Готово. Управление:"
say "  $DEST/start.sh   — запустить"
say "  $DEST/stop.sh    — остановить"
say "  $DEST/toggle.sh  — вкл/выкл"
