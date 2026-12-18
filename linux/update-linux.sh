#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
sudo install -m 0755 "$SCRIPT_DIR/netwidget_gtk.py" /usr/local/bin/netwidget
mkdir -p ~/.config/systemd/user
install -m 0644 "$SCRIPT_DIR/netwidget.service" ~/.config/systemd/user/netwidget.service
systemctl --user daemon-reload
systemctl --user restart netwidget.service 2>/dev/null || true
echo "Updated NetWidget v1.4.1 on Linux host."
