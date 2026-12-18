# NetWidget v1.4.0

Cross-platform desktop network monitoring widget for **Linux (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## What's New in v1.4.0
- **Non-loopback interfaces:** Lists active interfaces excluding `lo` / loopback adapters.
- **System clock with seconds:** Displayed after the upload/download meter, with a disable/toggle option in `config.json` and the context menu.
- **Weather & forecast:** Fetches current temperature and 3-day high/low forecast from **Open-Meteo** (`api.open-meteo.com`, no API key required).
- **GitHub release monitor:** Checks `https://api.github.com/repos/engr-shahriar/NetWidget/releases/latest` and notifies when a newer release is published.
- **Windows 11 crash fix:** Fixed `psutil.net_io_counters().bytes_sent` (replacing `bytes_tx`) and updated Python 3.14 path detection.

## Upgrading Existing Hosts
- **Windows 11:** Run `windows\update-windows11.ps1` (or `windows\install-windows11.bat`) to replace `%LOCALAPPDATA%\NetWidget\netwidget_win.py` and restart `pythonw.exe`.
- **Linux Mint / Debian:** Run `./linux/update-linux.sh` (or install the rebuilt `.deb` package with `sudo dpkg -i netwidget_1.4.0_all.deb`).
