# NetWidget

Cross-platform desktop network monitoring widget for **Linux (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## Features
- **Interface Monitoring:** Shows all active interfaces except loopback (`lo` / `127.0.0.1`), with IPv4 addresses on Windows.
- **Public IP Lookup:** Fetches external IP asynchronously using fallback endpoints (`api.ipify.org`, `ifconfig.me/ip`, `icanhazip.com`) with toggleable visibility.
- **Upload / Download Meter:** Real-time `UP` and `DOWN` transfer rates.
- **System Clock:** Displays local date/time with seconds immediately after the upload/download meter; can be toggled/disabled.
- **Weather & Forecast:** Current temperature, weather condition, and 3-day high/low forecast from **Open-Meteo** (`api.open-meteo.com`).
- **GitHub Update Monitoring:** Checks `releases/latest` (gracefully handling 404 when no release is published yet) and falls back to monitoring `commits/main` / `branches/main` so updates are detected without 404 popups.
- **Appearance Options (Strictly Transparency/Opacity & Background Color):** Right-click menu and config support adjusting **Opacity / Transparency** and **Background Color** (plus Pin on Top and Quit).

## Version History
- **v1.4.3 (Current):**
  - Fixed GitHub update check `HTTP Error 404: Not Found` when no GitHub Release exists yet (falls back cleanly to `commits/main` / `branches/main` without error dialogs).
  - Simplified widget customization options to **Opacity / Transparency** and **Background Color** (no extra clutter dialogs).
  - Updated `windows/install-windows11.bat` to automatically install PyInstaller and build `NetWidget.exe` (`--onefile --windowed`) during installation/upgrade.
  - Restored complete `README.md` with full historical documentation and instructions.
- **v1.4.2:**
  - Automated Linux `install.sh` and `update-linux.sh` to install `/usr/local/bin/netwidget`, `netwidget.service` (systemd user unit), and `~/.config/autostart/netwidget.desktop`.
  - Added Linux `Gtk.EventBox` right-click menu.
  - Added `windows/build-exe.ps1` and no-CMD launch via `NetWidget.exe` / `pythonw.exe`.
- **v1.4.1:**
  - Added public IP lookup, replaced deprecated `Gtk.Window.set_opacity` with CSS `rgba()`, added single-instance lock via `fcntl` (`~/.config/netwidget/netwidget.lock`).
- **v1.4.0 & Earlier:**
  - Fixed Windows 11 `psutil.net_io_counters().bytes_sent` (`AttributeError` from `bytes_tx`), Python 3.14 path detection, non-loopback filtering, clock with seconds, and Open-Meteo weather.

## Linux Installation & Upgrade (Automated)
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
2. Run `install-windows11.bat` (installs `psutil` + `pyinstaller`, builds `NetWidget.exe` with `--onefile --windowed`, copies to `%LOCALAPPDATA%\NetWidget\NetWidget.exe`, updates Startup shortcut, and launches with no CMD window).
3. To upgrade an existing Windows 11 host: run `update-windows11.ps1` (or `install-windows11.bat`).

## Flattening ZIP Into Git Repo & Pushing
```bash
REPO="/home/shahriar/Downloads/Untitled Folder/netwidget"
TMP_DIR="$(mktemp -d)"
unzip -o ~/Downloads/NetWidget-v1.4.3.zip -d "$TMP_DIR"
rsync -a --exclude='.git/' "$TMP_DIR/NetWidget-v1.4.3/" "$REPO/"
rm -rf "$TMP_DIR"

cd "$REPO"
git add -A
git commit -m "Release v1.4.3: fix 404 update check, opacity/bg options, auto-build EXE, full README"
git tag -a v1.4.3 -m "NetWidget v1.4.3"
git push -u origin main --tags
```
