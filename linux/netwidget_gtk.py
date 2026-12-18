#!/usr/bin/env python3
import fcntl
import json
import os
import sys
import threading
import time
import urllib.request
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

APP_VERSION = "1.4.1"
GITHUB_REPO = "engr-shahriar/NetWidget"
CONFIG_PATH = os.path.expanduser("~/.config/netwidget/config.json")
LOCK_PATH = os.path.expanduser("~/.config/netwidget/netwidget.lock")

DEFAULT_CONFIG = {
    "opacity": 0.92,
    "pinned": True,
    "show_clock": True,
    "show_weather": True,
    "show_public_ip": True,
    "weather_city": "Dhaka",
    "weather_lat": 23.8103,
    "weather_lon": 90.4125,
    "weather_unit": "C",
    "auto_update_check": True,
}

WEATHER_CODES = {
    0: "Clear", 1: "Mainly Clear", 2: "Partly Cloudy", 3: "Overcast",
    45: "Fog", 61: "Rain", 71: "Snow", 80: "Showers", 95: "Thunderstorm",
}

def acquire_single_instance_lock():
    os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
    fp = open(LOCK_PATH, "w", encoding="utf-8")
    try:
        fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return None
    fp.write(str(os.getpid()))
    fp.flush()
    return fp

def fmt_rate(bps: float) -> str:
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.2f} MB/s"

def read_non_loopback_interfaces():
    ifaces = []
    try:
        with open("/proc/net/dev", "r", encoding="utf-8") as f:
            lines = f.readlines()[2:]
        total_rx = 0
        total_tx = 0
        for line in lines:
            if ":" not in line:
                continue
            name, rest = line.split(":", 1)
            name = name.strip()
            if name == "lo" or name.startswith("lo"):
                continue
            fields = rest.split()
            total_rx += int(fields[0])
            total_tx += int(fields[8])
            ifaces.append(name)
        return ifaces, total_rx, total_tx
    except Exception:
        return [], 0, 0

def fetch_public_ip_value():
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip", "https://icanhazip.com"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": f"NetWidget/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                ip = resp.read().decode("utf-8", errors="ignore").strip()
                if ip and len(ip) <= 45:
                    return ip
        except Exception:
            continue
    return None

class NetWidgetGTK(Gtk.Window):
    def __init__(self):
        super().__init__(title="NetWidget")
        self.cfg = self.load_config()
        self.set_decorated(False)
        self.set_keep_above(bool(self.cfg.get("pinned", True)))
        self.set_border_width(10)

        css = Gtk.CssProvider()
        opacity = float(self.cfg.get("opacity", 0.92))
        css.load_from_data(f"window {{ background-color: rgba(17, 24, 39, {opacity}); color: #f8fafc; border: 1px solid #334155; }}".encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.add(box)

        self.lbl_title = Gtk.Label(label=f"NetWidget v{APP_VERSION}", xalign=0)
        self.lbl_ifaces = Gtk.Label(label="Interfaces: ...", xalign=0)
        self.lbl_pubip = Gtk.Label(label="Public IP: syncing...", xalign=0)
        self.lbl_net = Gtk.Label(label="UP 0 B/s | DOWN 0 B/s", xalign=0)
        self.lbl_clock = Gtk.Label(label="", xalign=0)
        self.lbl_weather = Gtk.Label(label="Weather: syncing...", xalign=0)
        self.lbl_update = Gtk.Label(label="", xalign=0)

        for lbl in (self.lbl_title, self.lbl_ifaces, self.lbl_pubip, self.lbl_net, self.lbl_clock, self.lbl_weather, self.lbl_update):
            box.pack_start(lbl, False, False, 0)

        _, self.prev_rx, self.prev_tx = read_non_loopback_interfaces()
        self.prev_time = time.monotonic()

        self.show_all()
        self.apply_visibility()

        GLib.timeout_add_seconds(1, self.tick)
        threading.Thread(target=self.refresh_public_ip, daemon=True).start()
        if self.cfg.get("show_weather", True):
            threading.Thread(target=self.fetch_weather, daemon=True).start()
        if self.cfg.get("auto_update_check", True):
            threading.Thread(target=self.check_github_update, daemon=True).start()

    def load_config(self):
        cfg = dict(DEFAULT_CONFIG)
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
        return cfg

    def apply_visibility(self):
        self.lbl_pubip.set_visible(bool(self.cfg.get("show_public_ip", True)))
        self.lbl_clock.set_visible(bool(self.cfg.get("show_clock", True)))
        self.lbl_weather.set_visible(bool(self.cfg.get("show_weather", True)))

    def refresh_public_ip(self):
        while True:
            if self.cfg.get("show_public_ip", True):
                ip = fetch_public_ip_value()
                text = f"Public IP: {ip}" if ip else "Public IP: unavailable"
                GLib.idle_add(self.lbl_pubip.set_text, text)
            time.sleep(300)

    def fetch_weather(self):
        try:
            lat = self.cfg.get("weather_lat", 23.8103)
            lon = self.cfg.get("weather_lon", 90.4125)
            unit = "fahrenheit" if self.cfg.get("weather_unit", "C").upper() == "F" else "celsius"
            url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                f"&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min"
                f"&temperature_unit={unit}&forecast_days=3&timezone=auto"
            )
            req = urllib.request.Request(url, headers={"User-Agent": f"NetWidget/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cur = data.get("current", {})
            daily = data.get("daily", {})
            unit_sym = "°F" if unit == "fahrenheit" else "°C"
            desc = WEATHER_CODES.get(int(cur.get("weather_code", 0)), "Weather")
            text = f"{self.cfg.get('weather_city', 'Local')}: {cur.get('temperature_2m')}{unit_sym} ({desc}) | H:{daily.get('temperature_2m_max', [None])[0]}{unit_sym} L:{daily.get('temperature_2m_min', [None])[0]}{unit_sym}"
            GLib.idle_add(self.lbl_weather.set_text, text)
        except Exception as exc:
            GLib.idle_add(self.lbl_weather.set_text, f"Weather err: {str(exc)[:32]}")

    def check_github_update(self):
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(url, headers={"User-Agent": f"NetWidget/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            tag = (rel.get("tag_name") or "").lstrip("vV")
            if tag and tag != APP_VERSION:
                GLib.idle_add(self.lbl_update.set_text, f"Update available: v{tag}")
        except Exception:
            pass

    def tick(self):
        ifaces, rx, tx = read_non_loopback_interfaces()
        now = time.monotonic()
        dt = max(0.1, now - self.prev_time)
        rx_rate = (rx - self.prev_rx) / dt
        tx_rate = (tx - self.prev_tx) / dt
        self.prev_rx, self.prev_tx, self.prev_time = rx, tx, now

        self.lbl_ifaces.set_text("IF: " + (", ".join(ifaces) if ifaces else "none"))
        self.lbl_net.set_text(f"UP {fmt_rate(tx_rate)} | DOWN {fmt_rate(rx_rate)}")
        if self.cfg.get("show_clock", True):
            self.lbl_clock.set_text(time.strftime("%Y-%m-%d %H:%M:%S"))
        return True

if __name__ == "__main__":
    lock_fp = acquire_single_instance_lock()
    if lock_fp is None:
        sys.exit(0)
    win = NetWidgetGTK()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
