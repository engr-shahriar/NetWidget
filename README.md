# NetWidget v1.4.1

Cross-platform desktop network monitoring widget for **Linux (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## What's New in v1.4.1
- **Public IP lookup:** Fetches external IPv4/IPv6 with fallback endpoints (`api.ipify.org`, `ifconfig.me/ip`, `icanhazip.com`) and supports toggling via `show_public_ip` / right-click menu.
- **Non-loopback interfaces:** Lists active interfaces excluding `lo` / loopback adapters.
- **System clock with seconds:** Displayed after the upload/download meter, with a disable/toggle option.
- **Weather & forecast:** Current temperature and 3-day high/low forecast from Open-Meteo.
- **GitHub release monitor:** Checks `engr-shahriar/NetWidget` latest release and notifies on updates.
- **Linux reliability fixes:** Replaced deprecated `Gtk.Window.set_opacity` with CSS `rgba()`, added single-instance lock (`~/.config/netwidget/netwidget.lock`), and bundled `linux/netwidget.service` for `systemctl --user`.
