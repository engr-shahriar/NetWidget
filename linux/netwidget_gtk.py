#!/usr/bin/env python3
import fcntl
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

APP_VERSION = "1.4.4"
GITHUB_REPO = "engr-shahriar/NetWidget"
CONFIG_PATH = os.path.expanduser("~/.config/netwidget/config.json")
LOCK_PATH = os.path.expanduser("~/.config/netwidget/netwidget.lock")

DEFAULT_CONFIG = {
    "opacity": 0.94,
    "bg_color": "#111827",
    "pinned": True,
    "show_interfaces": True,
    "show_public_ip": True,
    "show_clock": True,
    "show_date": True,
    "show_time": True,
    "show_temperature": True,
    "show_forecast": True,
    "auto_update_check": True,
    "update_check_interval_sec": 300,
    "weather_city": "Dhaka",
    "weather_lat": 23.8103,
    "weather_lon": 90.4125,
    "weather_unit": "C",
    "last_seen_commit": "",
}

WEATHER_CODES = {
    0: "Clear", 1: "Mainly Clear", 2: "Partly Cloudy", 3: "Overcast",
    45: "Fog", 61: "Rain", 71: "Snow", 80: "Showers", 95: "Thunderstorm",
}

def hex_to_rgb(hex_color: str):
    h = (hex_color or "#111827").lstrip("#")
    if len(h) != 6:
        return (17, 24, 39)
    try:
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    except ValueError:
        return (17, 24, 39)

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
        self.set_resizable(False)
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)

        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            screen,
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        self.apply_css()

        event_box = Gtk.EventBox()
        event_box.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        event_box.connect("button-press-event", self.on_button_press)
        self.add(event_box)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        card.set_name("nw-card")
        card.set_margin_top(10)
        card.set_margin_bottom(10)
        card.set_margin_start(12)
        card.set_margin_end(12)
        event_box.add(card)

        self.lbl_title = Gtk.Label(xalign=0)
        self.lbl_title.set_markup(f"<span foreground='#38bdf8' weight='bold'>NetWidget v{APP_VERSION}</span>")

        self.lbl_ifaces = Gtk.Label(label="Interfaces: ...", xalign=0)
        self.lbl_pubip = Gtk.Label(label="Public IP: syncing...", xalign=0)
        self.lbl_net = Gtk.Label(label="UP 0 B/s  |  DOWN 0 B/s", xalign=0)
        self.lbl_clock = Gtk.Label(label="", xalign=0)
        self.lbl_weather = Gtk.Label(label="Weather: syncing...", xalign=0)
        self.lbl_update = Gtk.Label(label="", xalign=0)

        for lbl in (
            self.lbl_title, self.lbl_ifaces, self.lbl_pubip,
            self.lbl_net, self.lbl_clock, self.lbl_weather, self.lbl_update,
        ):
            card.pack_start(lbl, False, False, 0)

        self.weather_data = None
        _, self.prev_rx, self.prev_tx = read_non_loopback_interfaces()
        self.prev_time = time.monotonic()

        self.show_all()
        self.apply_visibility()

        GLib.timeout_add_seconds(1, self.tick)
        threading.Thread(target=self.refresh_public_ip_loop, daemon=True).start()
        if self.cfg.get("show_temperature", True) or self.cfg.get("show_forecast", True):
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
        r, g, b = hex_to_rgb(self.cfg.get("bg_color", "#111827"))
        opacity = max(0.2, min(1.0, float(self.cfg.get("opacity", 0.94))))
        css = (
            "window, .background { background-color: transparent; }
"
            f"#nw-card {{ background-color: rgba({r}, {g}, {b}, {opacity}); "
            "color: #f8fafc; border-radius: 10px; "
            "border-top: 1px solid #64748b; border-left: 1px solid #475569; "
            "border-right: 1px solid #0f172a; border-bottom: 2px solid #020617; "
            "padding: 10px 12px; box-shadow: 0 8px 20px rgba(0, 0, 0, 0.55); }
"
            "label { color: #e2e8f0; font-family: "DejaVu Sans Mono", "Consolas", monospace; font-size: 10px; }
"
        )
        self.css_provider.load_from_data(css.encode("utf-8"))

    def apply_visibility(self):
        self.set_keep_above(bool(self.cfg.get("pinned", True)))
        self.apply_css()
        self.lbl_ifaces.set_visible(bool(self.cfg.get("show_interfaces", True)))
        self.lbl_pubip.set_visible(bool(self.cfg.get("show_public_ip", True)))
        clock_visible = bool(self.cfg.get("show_clock", True)) and (
            bool(self.cfg.get("show_date", True)) or bool(self.cfg.get("show_time", True))
        )
        self.lbl_clock.set_visible(clock_visible)
        wx_visible = bool(self.cfg.get("show_temperature", True)) or bool(self.cfg.get("show_forecast", True))
        self.lbl_weather.set_visible(wx_visible)
        self.render_weather_label()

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
        item_settings = Gtk.MenuItem(label="Settings...")
        item_settings.connect("activate", self.open_settings_dialog)
        menu.append(item_settings)

        item_upd = Gtk.MenuItem(label="Check GitHub Updates")
        item_upd.connect("activate", lambda _w: threading.Thread(target=self.check_github_update, args=(True,), daemon=True).start())
        menu.append(item_upd)

        menu.append(Gtk.SeparatorMenuItem())
        item_quit = Gtk.MenuItem(label="Quit")
        item_quit.connect("activate", lambda _w: Gtk.main_quit())
        menu.append(item_quit)

        menu.show_all()
        menu.popup_at_pointer(event)

    def open_settings_dialog(self, _widget):
        dlg = Gtk.Dialog(title="NetWidget Settings", transient_for=self, flags=0)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(6)
        box.set_border_width(12)

        def add_row(label_text, widget):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.pack_start(Gtk.Label(label=label_text, xalign=0), False, False, 0)
            row.pack_end(widget, False, False, 0)
            box.add(row)
            return widget

        adj = Gtk.Adjustment(value=float(self.cfg.get("opacity", 0.94)) * 100, lower=20, upper=100, step_increment=5)
        scale_opacity = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
        scale_opacity.set_digits(0)
        scale_opacity.set_size_request(180, -1)
        add_row("Transparency / Opacity (%)", scale_opacity)

        combo_bg = Gtk.ComboBoxText()
        bg_presets = [
            ("#111827", "Slate Dark"),
            ("#1f2937", "Charcoal"),
            ("#0f172a", "Midnight Blue"),
            ("#000000", "Black"),
            ("#052e16", "Forest Dark"),
        ]
        current_bg = self.cfg.get("bg_color", "#111827")
        active_idx = 0
        for i, (col, name) in enumerate(bg_presets):
            combo_bg.append_text(f"{name} ({col})")
            if col.lower() == current_bg.lower():
                active_idx = i
        combo_bg.set_active(active_idx)
        add_row("Background Color", combo_bg)

        checks = {}
        for key, title in (
            ("show_clock", "Clock"),
            ("show_interfaces", "Interfaces"),
            ("show_public_ip", "Public IP"),
            ("show_date", "Date"),
            ("show_time", "Time"),
            ("show_temperature", "Temperature"),
            ("show_forecast", "Weather Forecast"),
            ("auto_update_check", "Update Check"),
        ):
            chk = Gtk.CheckButton(label=title)
            chk.set_active(bool(self.cfg.get(key, True)))
            box.add(chk)
            checks[key] = chk

        entry_city = Gtk.Entry(text=str(self.cfg.get("weather_city", "Dhaka")))
        add_row("Weather City", entry_city)

        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            self.cfg["opacity"] = round(scale_opacity.get_value() / 100.0, 2)
            sel = combo_bg.get_active()
            if 0 <= sel < len(bg_presets):
                self.cfg["bg_color"] = bg_presets[sel][0]
            for key, chk in checks.items():
                self.cfg[key] = bool(chk.get_active())
            self.cfg["weather_city"] = entry_city.get_text().strip() or "Local"
            self.save_config()
            self.apply_visibility()
            if self.cfg.get("show_public_ip", True):
                threading.Thread(target=self.fetch_public_ip_once, daemon=True).start()
            if self.cfg.get("show_temperature", True) or self.cfg.get("show_forecast", True):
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

    def render_weather_label(self):
        if not self.weather_data:
            return
        d = self.weather_data
        parts = [f"{self.cfg.get('weather_city', 'Local')}"]
        if self.cfg.get("show_temperature", True):
            parts.append(f"{d['temp']}{d['unit_sym']} ({d['desc']})")
        if self.cfg.get("show_forecast", True):
            parts.append(f"H:{d['tmax']}{d['unit_sym']} L:{d['tmin']}{d['unit_sym']}")
        self.lbl_weather.set_text(" | ".join(parts))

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
            self.weather_data = {
                "temp": cur.get("temperature_2m"),
                "desc": WEATHER_CODES.get(int(cur.get("weather_code", 0)), "Weather"),
                "tmax": daily.get("temperature_2m_max", [None])[0],
                "tmin": daily.get("temperature_2m_min", [None])[0],
                "unit_sym": "°F" if unit == "fahrenheit" else "°C",
            }
            GLib.idle_add(self.render_weather_label)
        except Exception as exc:
            GLib.idle_add(self.lbl_weather.set_text, f"Weather err: {str(exc)[:32]}")

    def _fetch_json(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": f"NetWidget/{APP_VERSION}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def check_github_update(self, interactive=False):
        try:
            release_tag = None
            release_url = ""
            try:
                rel = self._fetch_json(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest")
                release_tag = (rel.get("tag_name") or "").lstrip("vV")
                release_url = rel.get("html_url", "")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise

            if release_tag and parse_version(release_tag) > parse_version(APP_VERSION):
                msg = f"Update available: v{release_tag}"
                GLib.idle_add(self.lbl_update.set_text, msg)
                if interactive:
                    GLib.idle_add(self.show_info_dialog, "NetWidget Update", f"{msg}
{release_url}")
                return

            commit_data = self._fetch_json(f"https://api.github.com/repos/{GITHUB_REPO}/commits/main")
            sha = (commit_data.get("sha") or "")[:7]
            seen = self.cfg.get("last_seen_commit", "")
            if sha and not seen:
                self.cfg["last_seen_commit"] = sha
                self.save_config()
            elif sha and sha != seen:
                msg = f"Repo update: {sha}"
                GLib.idle_add(self.lbl_update.set_text, msg)
                if interactive:
                    GLib.idle_add(self.show_info_dialog, "NetWidget Update", f"New commit on main: {sha}")
            elif interactive:
                GLib.idle_add(self.show_info_dialog, "NetWidget Update", f"Up to date (v{APP_VERSION}).")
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
            if self.cfg.get("auto_update_check", True):
                self.check_github_update(interactive=False)
            time.sleep(interval)

    def tick(self):
        ifaces, rx, tx = read_non_loopback_interfaces()
        now = time.monotonic()
        dt = max(0.1, now - self.prev_time)
        rx_rate = (rx - self.prev_rx) / dt
        tx_rate = (tx - self.prev_tx) / dt
        self.prev_rx, self.prev_tx, self.prev_time = rx, tx, now

        if self.cfg.get("show_interfaces", True):
            self.lbl_ifaces.set_text("IF: " + (", ".join(ifaces) if ifaces else "none"))
        self.lbl_net.set_text(f"UP {fmt_rate(tx_rate)}  |  DOWN {fmt_rate(rx_rate)}")

        if self.cfg.get("show_clock", True):
            parts = []
            if self.cfg.get("show_date", True):
                parts.append(time.strftime("%Y-%m-%d"))
            if self.cfg.get("show_time", True):
                parts.append(time.strftime("%H:%M:%S"))
            self.lbl_clock.set_text("  ".join(parts))
        return True

if __name__ == "__main__":
    lock_fp = acquire_single_instance_lock()
    if lock_fp is None:
        sys.exit(0)
    win = NetWidgetGTK()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
