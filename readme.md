# NetWidget

A lightweight, cross-platform floating network monitor widget for **Linux** (Mint, Debian, Ubuntu, Fedora, Arch, openSUSE) and **Windows 11**. It displays real-time upload and download speeds, the host's local IP, and the resolved public IP with adjustable transparency/opacity, size presets, pin-over-other-apps support, and persistent window coordinates.

Developed by [engr-shahriar](https://github.com/engr-shahriar)

---

## Features

- **Real-Time Bidirectional Speed:** Tracks download (`↓`) and upload (`↑`) throughput continuously.
- **Host IP Resolution:** Shows your active local IPv4 address and asynchronously resolves your public IP with fallback endpoints and manual refresh.
- **Transparency & Opacity Control:** Adjust background opacity from transparent up to solid color so text stays readable over any wallpaper.
- **Size Presets:** Switch between `Compact`, `Normal`, `Large`, and `XL`.
- **Pin Over Other Apps:** Toggle always-on-top / pin state and remember the last dragged window position.
- **Automatic Prerequisite Setup:** Installs OS-level dependencies automatically on supported Linux distributions and Windows 11.

---

## Repository Structure

```text
netwidget/
├── .github/
│   └── workflows/
│       └── release.yml
├── linux/
│   ├── install.sh
│   ├── netwidget.py
│   └── packaging/
│       └── deb/
│           └── DEBIAN/
│               └── control
├── windows/
│   ├── install-windows11.bat
│   ├── install-windows11.ps1
│   └── netwidget_win.py
└── README.md
```

---

## Installation

### Linux (Mint, Debian, Ubuntu, Fedora, Arch, openSUSE)

1. Open a terminal in the `linux/` directory.
2. Run the bootstrap installer (auto-detects `apt`, `dnf`, `pacman`, or `zypper`, installs prerequisites, sets up autostart, and starts the widget):

```bash
cd linux
chmod +x install.sh
./install.sh
```

#### Debian / Mint `.deb` Package (Releases)

If you download a `.deb` asset from GitHub Releases:

```bash
sudo apt install ./netwidget_*.deb
```

### Windows 11

1. Open the `windows/` folder.
2. Double-click `install-windows11.bat` (or run `install-windows11.ps1` in PowerShell).
3. The script checks for Python 3 (installing Python 3.12 via `winget` if needed), installs `psutil`, creates a Startup shortcut, and launches `netwidget_win.py` with `pythonw.exe`.

---

## Usage & Controls

- **Move:** Drag the widget anywhere on screen; position changes are saved automatically.
- **Settings Menu:** Right-click the widget to toggle **Pin Over Other Apps**, adjust **Opacity / Transparency**, change **Background Color**, switch **Widget Size**, refresh the **Public IP**, or quit.
- **Developer Link:** Click the footer link to open `https://github.com/engr-shahriar`.

---

## Configuration & Logs

- **Linux Config:** `~/.config/netwidget/config.json`
- **Linux Log:** `/tmp/netwidget.log`
- **Windows Config:** `%APPDATA%\NetWidget\config.json`

---

## Notes & Limitations

- **X11 vs. Wayland:** Floating window positioning and pin-on-top behavior work most reliably on X11 sessions (such as Linux Mint Cinnamon, MATE, and XFCE). Wayland compositors may restrict programmatic placement.
- **Public IP Lookups:** Public IP resolution requires outbound HTTPS access and falls back across multiple endpoints if one is unreachable.

---

## Releasing Packages

Pushing a version tag matching `v*` (for example, `v1.3.0`) triggers `.github/workflows/release.yml` to build and attach the `.deb` package to the GitHub Release.