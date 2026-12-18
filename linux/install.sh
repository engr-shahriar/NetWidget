#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "[1/4] Installing GTK 3 dependencies..."
sudo apt-get update -qq
sudo apt-get install -y -qq python3-gi gir1.2-gtk-3.0

echo "[2/4] Installing /usr/local/bin/netwidget..."
sudo install -m 0755 "$SCRIPT_DIR/netwidget_gtk.py" /usr/local/bin/netwidget

echo "[3/4] Installing config, systemd user service, and desktop autostart..."
mkdir -p ~/.config/netwidget ~/.config/systemd/user ~/.config/autostart
install -m 0644 "$SCRIPT_DIR/netwidget.service" ~/.config/systemd/user/netwidget.service
cat <<'EOF' > ~/.config/autostart/netwidget.desktop
[Desktop Entry]
Type=Application
Name=NetWidget
Exec=/usr/local/bin/netwidget
X-GNOME-Autostart-enabled=true
EOF

echo "[4/4] Enabling and starting netwidget.service..."
systemctl --user daemon-reload
systemctl --user enable netwidget.service
if systemctl --user is-active --quiet graphical-session.target 2>/dev/null || [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
    systemctl --user restart netwidget.service || /usr/local/bin/netwidget >/dev/null 2>&1 &
fi
echo "NetWidget v1.4.2 installed and configured automatically."
