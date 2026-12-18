# NetWidget

Cross-platform desktop network monitoring widget for **Linux Mint / Debian (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## Overview

NetWidget is a lightweight, always-on-top desktop overlay designed to keep essential network telemetry, time, weather, and release status visible without opening a terminal or browser.

### Core Features
- **Cross-platform support:** Native GTK 3 widget on Linux Mint/Debian and Tkinter + `psutil` widget on Windows 11.
- **Non-loopback interface monitoring:** Filters out `lo` / loopback adapters and displays active interfaces (with IPv4 addresses on Windows 11).
- **Live upload/download rates:** Real-time `UP` and `DOWN` throughput calculation (`B/s`, `KB/s`, `MB/s`) using `psutil.net_io_counters().bytes_sent` / `bytes_recv` on Windows and `/proc/net/dev` on Linux.
- **Public IP lookup (v1.4.1):** Asynchronous external IP lookup with fallback providers (`api.ipify.org`, `ifconfig.me/ip`, `icanhazip.com`), `show_public_ip` config option, and right-click refresh/toggle on Windows.
- **System clock with seconds (v1.4.0+):** Displays current date and time (`%Y-%m-%d %H:%M:%S`) below the upload/download meter, with a disable/toggle option (`show_clock`).
- **Weather & forecast (v1.4.0+):** Fetches current temperature, weather condition, and 3-day high/low forecast from **Open-Meteo** (`https://api.open-meteo.com/v1/forecast`, no API key required).
- **GitHub release monitoring (v1.4.0+):** Checks `https://api.github.com/repos/engr-shahriar/NetWidget/releases/latest` for newer versions and surfaces update notifications.

## Stability & Version Notes

- **v1.4.1**
  - Added public IP lookup and toggle support (`show_public_ip`).
  - Replaced deprecated `Gtk.Window.set_opacity()` with CSS `rgba()` styling in `linux/netwidget_gtk.py`.
  - Added single-instance file locking (`~/.config/netwidget/netwidget.lock`) on Linux.
  - Bundled `linux/netwidget.service` for `systemctl --user` management.
- **v1.4.0**
  - Fixed Windows `psutil` crash (`bytes_tx` -> `bytes_sent`) and improved Python 3.14 path detection (`AppData\Local\Python\pythoncore-3.14-64` and `Programs\Python\Python314`).
  - Added non-loopback interface filtering, system clock toggle, Open-Meteo weather/forecast, and GitHub release checks.

## Installation

### Linux Mint / Debian
```bash
cd linux
bash install.sh
```

### Windows 11
Run `windows\install-windows11.bat` (or `windows\update-windows11.ps1` to update in place).

## Upgrading Existing Hosts

- **Windows 11:** Copy `windows\netwidget_win.py` and `windows\update-windows11.ps1`, then run:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\update-windows11.ps1
  ```
  Existing settings in `%APPDATA%\NetWidget\config.json` are preserved.
- **Linux Mint / Debian:** Run `./linux/update-linux.sh` to update `/usr/local/bin/netwidget`, install/refresh `~/.config/systemd/user/netwidget.service`, and restart the user service. If installed via `.deb`, upgrade with `sudo dpkg -i netwidget_1.4.1_all.deb`.

## Linux Background Service (`systemd --user`)

Always manage the user unit with `--user`:

```bash
systemctl --user daemon-reload
systemctl --user enable --now netwidget.service
systemctl --user status netwidget.service --no-pager
journalctl --user -u netwidget.service -n 30 --no-pager
```

## Configuration Keys

Both platforms preserve existing `config.json` values (`~/.config/netwidget/config.json` on Linux, `%APPDATA%\NetWidget\config.json` on Windows):

- `opacity`
- `pinned`
- `show_public_ip`
- `show_clock`
- `show_weather`
- `weather_city`, `weather_lat`, `weather_lon`, `weather_unit`
- `auto_update_check`

## Syncing & Pushing to GitHub

Flatten the extracted archive directly into the repository root (avoiding a nested `NetWidget-v1.4.1/` folder), then commit, tag, and push:

```bash
REPO="/home/shahriar/Downloads/Untitled Folder/netwidget"
TMP_DIR="$(mktemp -d)"
unzip -o ~/Downloads/NetWidget-v1.4.1.zip -d "$TMP_DIR"
rsync -a --delete --exclude='.git/' "$TMP_DIR/NetWidget-v1.4.1/" "$REPO/"
rm -rf "$TMP_DIR"

cd "$REPO"
git add -A
git commit -m "Release v1.4.1: restore complete README, add public IP, GTK fixes, systemd user unit"
git tag -f v1.4.1
git push -u origin main --tags --force-with-lease
```