#!/usr/bin/env bash
# User-local installation; no root privileges or audio changes.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
root="${XDG_DATA_HOME:-$HOME/.local/share}/quietwatch"
bin="$HOME/.local/bin"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
icons="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
python -c 'import PyQt6, numpy'
command -v parec >/dev/null
command -v pactl >/dev/null
if test -e "$root" || test -e "$bin/quietwatch" || test -L "$bin/quietwatch" || test -e "$apps/quietwatch.desktop" || test -e "$icons/quietwatch.svg"; then
  echo "QuietWatch or a launcher already exists. To avoid replacing files, installation stopped." >&2
  exit 1
fi
mkdir -p "$root/quietwatch" "$root/assets" "$bin" "$apps" "$icons"
install -m644 quietwatch/*.py "$root/quietwatch/"
install -m644 assets/quietwatch.svg "$root/assets/"
install -m755 run-quietwatch "$root/run-quietwatch"
ln -s "$root/run-quietwatch" "$bin/quietwatch"
sed "s|^Exec=.*|Exec=\"$bin/quietwatch\"|" quietwatch.desktop > "$apps/quietwatch.desktop"
install -m644 assets/quietwatch.svg "$icons/quietwatch.svg"
echo "Installed: $bin/quietwatch"
