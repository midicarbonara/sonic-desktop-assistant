#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/applications"
mkdir -p "$APP_DIR"

chmod +x "$SCRIPT_DIR/run_linux.sh"

cat > "$APP_DIR/shadow-assistant.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Shadow Desktop Assistant
Name[ru]=Шэдоу — Десктопный помощник
Comment=16-bit Pixel Shadow Desktop Assistant with AI Chat & Commands
Comment[ru]=16-битный пиксельный помощник Шэдоу с ИИ-чатом и командами
Exec=$SCRIPT_DIR/run_linux.sh
Icon=$SCRIPT_DIR/assets/shadow_icon.png
Terminal=false
Categories=Utility;
StartupNotify=false
EOF

echo "Ярлык создан: $APP_DIR/shadow-assistant.desktop"
echo "Теперь «Шэдоу — Десктопный помощник» доступен в меню приложений Linux!"
