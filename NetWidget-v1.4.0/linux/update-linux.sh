#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
sudo install -m 0755 "$SCRIPT_DIR/netwidget_gtk.py" /usr/local/bin/netwidget
systemctl --user restart netwidget.service 2>/dev/null || true
echo "Updated NetWidget v1.4.0 on Linux host."
