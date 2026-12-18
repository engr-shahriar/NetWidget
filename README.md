# NetWidget v1.4.2

Cross-platform desktop network monitoring widget for **Linux (GTK 3)** and **Windows 11 (`tkinter` + `psutil`)**.

## What's New in v1.4.2
- **Automated Linux setup:** `linux/install.sh` and `linux/update-linux.sh` now install `/usr/local/bin/netwidget`, `netwidget.service` (systemd user unit), and `~/.config/autostart/netwidget.desktop` automatically.
- **Linux right-click menu & settings:** Added `Gtk.EventBox` right-click context menu (Pin on Top, Show Public IP, Show Clock, Show Weather, Refresh IP/Weather, Check GitHub Updates, Settings dialog for city/lat/lon/unit/opacity, and Quit).
- **GitHub release + commit monitoring:** Checks `releases/latest` for newer versions and also monitors `commits/main` for new commits so updates are surfaced even before a new tag is cut.
- **Windows standalone `.exe` builder:** Added `windows/build-exe.ps1` (PyInstaller `--onefile --windowed` -> `NetWidget.exe`) and updated `install-windows11.bat` / `update-windows11.ps1` to launch `NetWidget.exe` (or `pythonw.exe`) with no CMD window and without deleting installed files.
- **Public IP & non-loopback interfaces:** Included on both Linux and Windows with toggleable visibility.
