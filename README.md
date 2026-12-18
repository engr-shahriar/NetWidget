# NetWidget

Cross-platform desktop network monitoring widget for **Linux (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## Features
- **Interface Monitoring:** Shows all active network interfaces except loopback (`lo` / `127.0.0.1`), including IPv4 addresses on Windows.
- **Public IP Lookup:** Fetches external IP asynchronously using fallback endpoints (`api.ipify.org`, `ifconfig.me/ip`, `icanhazip.com`).
- **Upload / Download Meter:** Real-time `UP` and `DOWN` transfer rates.
- **System Clock (Date & Time):** Displays local date and time with seconds immediately after the upload/download meter; date and time can be toggled independently.
- **Weather & Forecast:** Current temperature, weather condition, and 3-day high/low forecast from **Open-Meteo** (`api.open-meteo.com`).
- **GitHub Update Monitoring:** Checks `releases/latest` (gracefully handling `HTTP Error 404` when no GitHub Release exists yet) and falls back to monitoring `commits/main` without showing error popups.
- **Unified Settings Dialog:** Right-click menu exposes **Settings...**, **Check GitHub Updates**, and **Quit** (no scattered right-click toggle menus). Inside **Settings...**, you can configure and enable/disable:
  - Transparency / Opacity
  - Background Color
  - Clock
  - Interfaces
  - Public IP
  - Date
  - Time
  - Temperature
  - Weather Forecast
  - Update Check
  - Weather City
- **3D Desktop Card Styling:**
  - **Linux (GTK 3):** RGBA visual compositing, rounded corners, directional top/left highlight borders, bottom shadow border, and drop shadow.
  - **Windows 11 (`tkinter`):** Frameless raised card with border highlight, drag-to-move, position persistence, and no CMD window.

## Version History
- **v1.4.4 (Current):**
  - Replaced scattered right-click toggles with a unified **Settings...** dialog on both Linux and Windows covering transparency, background color, clock, interfaces, public IP, date, time, temperature, weather forecast, and update check.
  - Upgraded the Linux GTK 3 widget to a 3D-framed dark card matching the Windows 11 aesthetic.
  - Restored the complete `README.md` with full documentation and instructions.
- **v1.4.3:**
  - Fixed GitHub update check `HTTP Error 404: Not Found` when no GitHub Release is published yet.
  - Updated `windows/install-windows11.bat` to install `pyinstaller` and build `NetWidget.exe` (`--onefile --windowed`).
- **v1.4.2:**
  - Automated Linux `install.sh` and `update-linux.sh` to install `/usr/local/bin/netwidget`, `netwidget.service` (systemd user unit), and `~/.config/autostart/netwidget.desktop`.
  - Added Linux `Gtk.EventBox` right-click menu and Windows `build-exe.ps1`.
- **v1.4.1:**
  - Added public IP lookup, replaced deprecated `Gtk.Window.set_opacity` with CSS `rgba()`, added single-instance lock via `fcntl` (`~/.config/netwidget/netwidget.lock`).
- **v1.4.0 & Earlier:**
  - Fixed Windows 11 `psutil.net_io_counters().bytes_sent` (`AttributeError` from `bytes_tx`), Python 3.14 path detection, non-loopback filtering, clock with seconds, and Open-Meteo weather.

## Linux Installation & Upgrade
```bash
cd /home/shahriar/Downloads/Untitled\ Folder/netwidget/linux
bash install.sh
```
To upgrade an existing Linux host:
```bash
cd /home/shahriar/Downloads/Untitled\ Folder/netwidget/linux
bash update-linux.sh
systemctl --user status netwidget.service --no-pager
```

## Windows 11 Installation, EXE Build & Upgrade
1. Extract `windows/` files to a folder on Windows 11.
2. Run `install-windows11.bat` (installs `psutil` + `pyinstaller`, builds `dist\NetWidget.exe`, copies to `%LOCALAPPDATA%\NetWidget\NetWidget.exe`, updates Startup shortcut, and launches with no CMD window).
3. To upgrade an existing Windows 11 host: run `update-windows11.ps1` (or `install-windows11.bat`).

## Flattening ZIP Into Git Repo & Pushing
```bash
REPO="/home/shahriar/Downloads/Untitled Folder/netwidget"
TMP_DIR="$(mktemp -d)"
unzip -o ~/Downloads/NetWidget-v1.4.4-complete.zip -d "$TMP_DIR"
rsync -a --exclude='.git/' "$TMP_DIR/NetWidget-v1.4.4/" "$REPO/"
rm -rf "$TMP_DIR"

cd "$REPO"
git add -A
git commit -m "Release v1.4.4: unified Settings dialog, 3D Linux widget styling, full README"
git tag -a v1.4.4 -m "NetWidget v1.4.4"
git push -u origin main --tags
```
