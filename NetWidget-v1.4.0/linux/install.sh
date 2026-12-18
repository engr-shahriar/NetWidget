#!/usr/bin/env bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y python3-gi gir1.2-gtk-3.0
sudo install -m 0755 "$(dirname "$0")/netwidget_gtk.py" /usr/local/bin/netwidget
mkdir -p ~/.config/netwidget
echo "Installed NetWidget v1.4.0 to /usr/local/bin/netwidget"
