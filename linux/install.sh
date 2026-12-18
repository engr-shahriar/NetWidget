#!/usr/bin/env bash
set -euo pipefail

install_deps() {
  if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update -qq
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 python3-gi gir1.2-gtk-3.0
  elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y -q python3 python3-gobject gtk3
  elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --noconfirm --needed python python-gobject gtk3
  elif command -v zypper >/dev/null 2>&1; then
    sudo zypper --non-interactive install python3 python3-gobject typelib-1_0-Gtk-3_0
  else
    echo "Unsupported package manager. Install Python 3 + GTK 3 GI bindings manually."
    exit 1
  fi
}

install_deps

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/.config/autostart"
cp "$SCRIPT_DIR/netwidget.py" "$HOME/.local/bin/netwidget"
chmod +x "$HOME/.local/bin/netwidget"

cat > "$HOME/.config/autostart/netwidget.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=NetWidget
Comment=Network speed and IP monitor widget
Exec=/bin/sh -c 'exec "$HOME/.local/bin/netwidget"'
X-GNOME-Autostart-enabled=true
EOF

nohup "$HOME/.local/bin/netwidget" >/tmp/netwidget.log 2>&1 &
echo "NetWidget installed and started."
