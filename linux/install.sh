#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
sudo apt-get update
sudo apt-get install -y python3-gi gir1.2-gtk-3.0
sudo install -m 0755 "$SCRIPT_DIR/netwidget_gtk.py" /usr/local/bin/netwidget
mkdir -p ~/.config/netwidget ~/.config/systemd/user
install -m 0644 "$SCRIPT_DIR/netwidget.service" ~/.config/systemd/user/netwidget.service
if systemctl --user is-active --quiet graphical-session.target 2>/dev/null; then
    systemctl --user daemon-reload
    systemctl --user enable --now netwidget.service
else
    systemctl --user daemon-reload
    systemctl --user enable netwidget.service
fi
echo "Installed NetWidget v1.4.1 to /usr/local/bin/netwidget"
