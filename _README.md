# NetWidget v1.4.4

Cross-platform desktop network monitoring widget for **Linux (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## Features
- **Interface Monitoring:** Shows all active interfaces except loopback (`lo` / `127.0.0.1`), with IPv4 addresses on Windows.
- **Public IP Lookup:** Fetches external IP asynchronously using fallback endpoints (`api.ipify.org`, `ifconfig.me/ip`, `icanhazip.com`).
- **Upload / Download Meter:** Real-time `UP` and `DOWN` transfer rates.
- **System Clock (Date & Time):** Displays local date and time with seconds after the upload/download meter; date and time can be toggled independently.
- **Weather & Forecast:** Current temperature and 3-day high/low forecast from **Open-Meteo** (`api.open-meteo.com`).
- **GitHub Update Monitoring:** Checks `releases/latest` (gracefully handling 404 when no release is published yet) and falls back to monitoring `commits/main`.
- **Unified Settings Dialog:** Right-click menu exposes **Settings...**, **Check GitHub Updates**, and **Quit**. Inside **Settings...**, you can configure and enable/disable:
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

## Version History
- **v1.4.4 (Current):**
  - Replaced scattered right-click toggles with a unified **Settings...** dialog covering transparency, background color, clock, interfaces, public IP, date, time, temperature, weather forecast, and update check.
  - Upgraded the Linux GTK 3 widget to a 3D-framed dark card matching the Windows 11 aesthetic (RGBA visual, rounded corners, subtle border/shadow).
  - Restored complete `README.md`.
- **v1.4.3:**
  - Fixed GitHub update check `HTTP Error 404: Not Found` when no GitHub Release exists yet.
  - Updated `windows/install-windows11.bat` to install `pyinstaller` and build `NetWidget.exe`.
- **v1.4.2:**
  - Automated Linux `install.sh` and `update-linux.sh`, added `Gtk.EventBox` right-click menu, added `windows/build-exe.ps1`.
- **v1.4.1:**
  - Added public IP lookup, CSS `rgba()` opacity, single-instance lock via `fcntl`.
- **v1.4.0 & Earlier:**
  - Fixed Windows 11 `psutil.net_io_counters().bytes_sent`, Python 3.14 path detection, non-loopback filtering, clock with seconds, and Open-Meteo weather.

## Flattening ZIP Into Git Repo & Pushing
```bash
REPO="/home/shahriar/Downloads/Untitled Folder/netwidget"
TMP_DIR="$(mktemp -d)"
unzip -o ~/Downloads/NetWidget-v1.4.4.zip -d "$TMP_DIR"
rsync -a --exclude='.git/' "$TMP_DIR/NetWidget-v1.4.4/" "$REPO/"
rm -rf "$TMP_DIR"

cd "$REPO"
git add -A
git commit -m "Release v1.4.4: unified Settings dialog, 3D Linux widget styling, full README"
git tag -a v1.4.4 -m "NetWidget v1.4.4"
git push -u origin main --tags
```
