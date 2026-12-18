#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [ -d "$REPO_ROOT/.git" ]; then
    echo "Pulling latest updates from GitHub..."
    git -C "$REPO_ROOT" pull --ff-only origin main || true
fi

sudo install -m 0755 "$SCRIPT_DIR/netwidget_gtk.py" /usr/local/bin/netwidget
mkdir -p ~/.config/netwidget ~/.config/systemd/user
install -m 0644 "$SCRIPT_DIR/netwidget.service" ~/.config/systemd/user/netwidget.service
systemctl --user daemon-reload
systemctl --user enable netwidget.service
systemctl --user restart netwidget.service 2>/dev/null || true
echo "Updated NetWidget v1.4.2 on Linux host."
