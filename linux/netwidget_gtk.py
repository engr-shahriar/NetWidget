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

APP_VERSION = "1.4.2"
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
    "update_check_interval_sec": 300,
    "last_seen_commit": "",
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

def parse_version(v: str):
    parts = []
    for p in (v or "").lstrip("vV").split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)

class NetWidgetGTK(Gtk.Window):
    def __init__(self):
        super().__init__(title="NetWidget")
        self.cfg = self.load_config()
        self.set_decorated(False)
        self.set_keep_above(bool(self.cfg.get("pinned", True)))
        self.set_border_width(10)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        self.apply_css()

        event_box = Gtk.EventBox()
        event_box.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        event_box.connect("button-press-event", self.on_button_press)
        self.add(event_box)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        event_box.add(box)

        self.lbl_title = Gtk.Label(label=f"NetWidget v{APP_VERSION}", xalign=0)
        self.lbl_ifaces = Gtk.Label(label="Interfaces: ...", xalign=0)
        self.lbl_pubip = Gtk.Label(label="Public IP: syncing...", xalign=0)
        self.lbl_net = Gtk.Label(label="UP 0 B/s | DOWN 0 B/s", xalign=0)
        self.lbl_clock = Gtk.Label(label="", xalign=0)
        self.lbl_weather = Gtk.Label(label="Weather: syncing...", xalign=0)
        self.lbl_update = Gtk.Label(label="", xalign=0)

        for lbl in (
            self.lbl_title, self.lbl_ifaces, self.lbl_pubip,
            self.lbl_net, self.lbl_clock, self.lbl_weather, self.lbl_update,
        ):
            box.pack_start(lbl, False, False, 0)

        _, self.prev_rx, self.prev_tx = read_non_loopback_interfaces()
        self.prev_time = time.monotonic()

        self.show_all()
        self.apply_visibility()

        GLib.timeout_add_seconds(1, self.tick)
        threading.Thread(target=self.refresh_public_ip_loop, daemon=True).start()
        if self.cfg.get("show_weather", True):
            threading.Thread(target=self.fetch_weather, daemon=True).start()
        if self.cfg.get("auto_update_check", True):
            threading.Thread(target=self.monitor_github_loop, daemon=True).start()

    def load_config(self):
        cfg = dict(DEFAULT_CONFIG)
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
        return cfg

    def save_config(self):
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2)

    def apply_css(self):
        opacity = float(self.cfg.get("opacity", 0.92))
        css = f"window {{ background-color: rgba(17, 24, 39, {opacity}); color: #f8fafc; border: 1px solid #334155; }}"
        self.css_provider.load_from_data(css.encode("utf-8"))

    def apply_visibility(self):
        self.set_keep_above(bool(self.cfg.get("pinned", True)))
        self.apply_css()
        self.lbl_pubip.set_visible(bool(self.cfg.get("show_public_ip", True)))
        self.lbl_clock.set_visible(bool(self.cfg.get("show_clock", True)))
        self.lbl_weather.set_visible(bool(self.cfg.get("show_weather", True)))

    def on_button_press(self, _widget, event):
        if event.type == Gdk.EventType.BUTTON_PRESS and event.button == 3:
            self.open_context_menu(event)
            return True
        if event.type == Gdk.EventType.BUTTON_PRESS and event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            return True
        return False

    def open_context_menu(self, event):
        menu = Gtk.Menu()

        item_pin = Gtk.CheckMenuItem(label="Pin on Top")
        item_pin.set_active(bool(self.cfg.get("pinned", True)))
        item_pin.connect("toggled", self.on_toggle_cfg, "pinned")
        menu.append(item_pin)

        item_ip = Gtk.CheckMenuItem(label="Show Public IP")
        item_ip.set_active(bool(self.cfg.get("show_public_ip", True)))
        item_ip.connect("toggled", self.on_toggle_cfg, "show_public_ip")
        menu.append(item_ip)

        item_clock = Gtk.CheckMenuItem(label="Show Clock (with seconds)")
        item_clock.set_active(bool(self.cfg.get("show_clock", True)))
        item_clock.connect("toggled", self.on_toggle_cfg, "show_clock")
        menu.append(item_clock)

        item_weather = Gtk.CheckMenuItem(label="Show Weather & Forecast")
        item_weather.set_active(bool(self.cfg.get("show_weather", True)))
        item_weather.connect("toggled", self.on_toggle_cfg, "show_weather")
        menu.append(item_weather)

        menu.append(Gtk.SeparatorMenuItem())

        item_ref_ip = Gtk.MenuItem(label="Refresh Public IP")
        item_ref_ip.connect("activate", lambda _w: threading.Thread(target=self.fetch_public_ip_once, daemon=True).start())
        menu.append(item_ref_ip)

        item_ref_wx = Gtk.MenuItem(label="Refresh Weather")
        item_ref_wx.connect("activate", lambda _w: threading.Thread(target=self.fetch_weather, daemon=True).start())
        menu.append(item_ref_wx)

        item_chk_upd = Gtk.MenuItem(label="Check GitHub Updates Now")
        item_chk_upd.connect("activate", lambda _w: threading.Thread(target=self.check_github_update, args=(True,), daemon=True).start())
        menu.append(item_chk_upd)

        item_settings = Gtk.MenuItem(label="Settings (City / Coordinates / Unit)")
        item_settings.connect("activate", self.open_settings_dialog)
        menu.append(item_settings)

        menu.append(Gtk.SeparatorMenuItem())

        item_quit = Gtk.MenuItem(label="Quit NetWidget")
        item_quit.connect("activate", lambda _w: Gtk.main_quit())
        menu.append(item_quit)

        menu.show_all()
        menu.popup_at_pointer(event)

    def on_toggle_cfg(self, item, key):
        self.cfg[key] = bool(item.get_active())
        self.save_config()
        self.apply_visibility()
        if key == "show_public_ip" and self.cfg[key]:
            threading.Thread(target=self.fetch_public_ip_once, daemon=True).start()
        if key == "show_weather" and self.cfg[key]:
            threading.Thread(target=self.fetch_weather, daemon=True).start()

    def open_settings_dialog(self, _widget):
        dlg = Gtk.Dialog(title="NetWidget Settings", transient_for=self, flags=0)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(6)
        box.set_border_width(10)

        entries = {}
        for label, key in (
            ("City", "weather_city"),
            ("Latitude", "weather_lat"),
            ("Longitude", "weather_lon"),
            ("Unit (C/F)", "weather_unit"),
            ("Opacity (0.3-1.0)", "opacity"),
        ):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            row.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
            ent = Gtk.Entry(text=str(self.cfg.get(key, "")))
            row.pack_end(ent, True, True, 0)
            box.add(row)
            entries[key] = ent

        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            self.cfg["weather_city"] = entries["weather_city"].get_text().strip() or "Local"
            try:
                self.cfg["weather_lat"] = float(entries["weather_lat"].get_text().strip())
                self.cfg["weather_lon"] = float(entries["weather_lon"].get_text().strip())
                self.cfg["opacity"] = max(0.3, min(1.0, float(entries["opacity"].get_text().strip())))
            except ValueError:
                pass
            unit = entries["weather_unit"].get_text().strip().upper()
            self.cfg["weather_unit"] = "F" if unit == "F" else "C"
            self.save_config()
            self.apply_visibility()
            threading.Thread(target=self.fetch_weather, daemon=True).start()
        dlg.destroy()

    def fetch_public_ip_once(self):
        ip = fetch_public_ip_value()
        text = f"Public IP: {ip}" if ip else "Public IP: unavailable"
        GLib.idle_add(self.lbl_pubip.set_text, text)

    def refresh_public_ip_loop(self):
        while True:
            if self.cfg.get("show_public_ip", True):
                self.fetch_public_ip_once()
            time.sleep(300)

    def fetch_weather(self):
        try:
            lat = self.cfg.get("weather_lat", 23.8103)
            lon = self.cfg.get("weather_lon", 90.4125)
            unit = "fahrenheit" if str(self.cfg.get("weather_unit", "C")).upper() == "F" else "celsius"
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
            tmax = daily.get("temperature_2m_max", [None])[0]
            tmin = daily.get("temperature_2m_min", [None])[0]
            text = f"{self.cfg.get('weather_city', 'Local')}: {cur.get('temperature_2m')}{unit_sym} ({desc}) | H:{tmax}{unit_sym} L:{tmin}{unit_sym}"
            GLib.idle_add(self.lbl_weather.set_text, text)
        except Exception as exc:
            GLib.idle_add(self.lbl_weather.set_text, f"Weather err: {str(exc)[:32]}")

    def check_github_update(self, interactive=False):
        try:
            rel_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(rel_url, headers={"User-Agent": f"NetWidget/{APP_VERSION}", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            tag = (rel.get("tag_name") or "").lstrip("vV")
            if tag and parse_version(tag) > parse_version(APP_VERSION):
                msg = f"Update available: v{tag} (current v{APP_VERSION})"
                GLib.idle_add(self.lbl_update.set_text, msg)
                if interactive:
                    GLib.idle_add(self.show_info_dialog, "NetWidget Update", f"{msg}\n{rel.get('html_url', '')}")
                return

            commits_url = f"https://api.github.com/repos/{GITHUB_REPO}/commits/main"
            creq = urllib.request.Request(commits_url, headers={"User-Agent": f"NetWidget/{APP_VERSION}", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(creq, timeout=10) as resp:
                commit_data = json.loads(resp.read().decode("utf-8"))
            sha = (commit_data.get("sha") or "")[:7]
            seen = self.cfg.get("last_seen_commit", "")
            if sha and not seen:
                self.cfg["last_seen_commit"] = sha
                self.save_config()
            elif sha and sha != seen:
                msg = f"Repo commit update: {sha}"
                GLib.idle_add(self.lbl_update.set_text, msg)
                if interactive:
                    GLib.idle_add(self.show_info_dialog, "NetWidget Repo Update", f"New commit on main: {sha}\nRun update-linux.sh to pull.")
            elif interactive:
                GLib.idle_add(self.show_info_dialog, "NetWidget Update", f"Up to date (v{APP_VERSION}, commit {sha or 'n/a'}).")
        except Exception as exc:
            if interactive:
                GLib.idle_add(self.show_info_dialog, "NetWidget Update", f"Check failed: {str(exc)[:60]}")

    def show_info_dialog(self, title, message):
        dlg = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.OK, text=title)
        dlg.format_secondary_text(message)
        dlg.run()
        dlg.destroy()

    def monitor_github_loop(self):
        interval = max(60, int(self.cfg.get("update_check_interval_sec", 300)))
        while True:
            self.check_github_update(interactive=False)
            time.sleep(interval)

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
