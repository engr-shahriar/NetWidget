#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-gi gir1.2-gtk-3.0
sudo install -m 0755 "$SCRIPT_DIR/netwidget_gtk.py" /usr/local/bin/netwidget
mkdir -p ~/.config/netwidget ~/.config/systemd/user ~/.config/autostart
install -m 0644 "$SCRIPT_DIR/netwidget.service" ~/.config/systemd/user/netwidget.service
cat <<'EOF' > ~/.config/autostart/netwidget.desktop
[Desktop Entry]
Type=Application
Name=NetWidget
Exec=/usr/local/bin/netwidget
X-GNOME-Autostart-enabled=true
EOF
systemctl --user daemon-reload
systemctl --user enable netwidget.service
if systemctl --user is-active --quiet graphical-session.target 2>/dev/null || [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
    systemctl --user restart netwidget.service || /usr/local/bin/netwidget >/dev/null 2>&1 &
fi
echo "NetWidget v1.4.3 installed and configured automatically."
