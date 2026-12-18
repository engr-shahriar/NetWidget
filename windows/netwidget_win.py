import json
import os
import socket
import threading
import time
import urllib.error
import urllib.request
import tkinter as tk
from tkinter import messagebox, ttk
import psutil

APP_VERSION = "1.4.4"
GITHUB_REPO = "engr-shahriar/NetWidget"
CONFIG_PATH = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "NetWidget", "config.json")

DEFAULT_CONFIG = {
    "x": 40,
    "y": 40,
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

def parse_version(v: str):
    parts = []
    for p in (v or "").lstrip("vV").split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)

def fmt_rate(bps: float) -> str:
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.2f} MB/s"

def get_non_loopback_interfaces():
    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()
    result = []
    for iface, st in stats.items():
        if not st.isup:
            continue
        iface_addrs = addrs.get(iface, [])
        is_loopback = any(
            getattr(a, "family", None) == socket.AF_INET and a.address.startswith("127.")
            for a in iface_addrs
        ) or "loopback" in iface.lower()
        if is_loopback:
            continue
        ipv4 = next((a.address for a in iface_addrs if getattr(a, "family", None) == socket.AF_INET), "no-ip")
        result.append((iface, ipv4))
    return result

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

class WindowsNetWidget:
    def __init__(self):
        self.cfg = self.load_config()
        self.root = tk.Tk()
        self.root.title("NetWidget")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", bool(self.cfg.get("pinned", True)))
        self.root.attributes("-alpha", max(0.2, min(1.0, float(self.cfg.get("opacity", 0.94)))))
        bg = self.cfg.get("bg_color", "#111827")
        self.root.configure(bg=bg)

        x = max(0, int(self.cfg.get("x", 40)))
        y = max(0, int(self.cfg.get("y", 40)))
        self.root.geometry(f"+{x}+{y}")

        self.drag_x = 0
        self.drag_y = 0

        self.frame = tk.Frame(self.root, bg=bg, padx=12, pady=10, highlightbackground="#475569", highlightthickness=1, relief="raised", bd=1)
        self.frame.pack(fill="both", expand=True)

        self.header_lbl = tk.Label(self.frame, text=f"NetWidget v{APP_VERSION}", fg="#38bdf8", bg=bg, font=("Segoe UI", 10, "bold"), anchor="w")
        self.header_lbl.pack(fill="x")

        self.iface_lbl = tk.Label(self.frame, text="Interfaces: loading...", fg="#cbd5e1", bg=bg, font=("Consolas", 8), justify="left", anchor="w")
        self.pubip_lbl = tk.Label(self.frame, text="Public IP: syncing...", fg="#93c5fd", bg=bg, font=("Consolas", 8, "bold"), anchor="w")
        self.net_lbl = tk.Label(self.frame, text="UP 0 B/s  |  DOWN 0 B/s", fg="#4ade80", bg=bg, font=("Consolas", 9, "bold"), anchor="w")
        self.clock_lbl = tk.Label(self.frame, text="", fg="#f8fafc", bg=bg, font=("Consolas", 11, "bold"), anchor="w")
        self.weather_lbl = tk.Label(self.frame, text="Weather: syncing...", fg="#fbbf24", bg=bg, font=("Segoe UI", 8), justify="left", anchor="w")
        self.update_lbl = tk.Label(self.frame, text="", fg="#94a3b8", bg=bg, font=("Segoe UI", 8), anchor="w")

        self.net_lbl.pack(fill="x", pady=(4, 4))
        self.update_lbl.pack(fill="x")

        self.widgets = (
            self.root, self.frame, self.header_lbl, self.iface_lbl,
            self.pubip_lbl, self.net_lbl, self.clock_lbl, self.weather_lbl, self.update_lbl,
        )
        for w in self.widgets:
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.do_drag)
            w.bind("<ButtonRelease-1>", self.save_position)
            w.bind("<Button-3>", self.show_menu)

        self.weather_data = None
        counters = psutil.net_io_counters()
        self.prev_rx = counters.bytes_recv
        self.prev_tx = counters.bytes_sent
        self.prev_time = time.monotonic()

        self.apply_style()
        self.root.after(200, self.tick)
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

    def apply_style(self):
        bg = self.cfg.get("bg_color", "#111827")
        self.root.attributes("-topmost", bool(self.cfg.get("pinned", True)))
        self.root.attributes("-alpha", max(0.2, min(1.0, float(self.cfg.get("opacity", 0.94)))))
        self.root.configure(bg=bg)
        self.frame.configure(bg=bg)
        for lbl in (self.header_lbl, self.iface_lbl, self.pubip_lbl, self.net_lbl, self.clock_lbl, self.weather_lbl, self.update_lbl):
            lbl.configure(bg=bg)

        for lbl in (self.iface_lbl, self.pubip_lbl, self.clock_lbl, self.weather_lbl):
            lbl.pack_forget()

        if self.cfg.get("show_interfaces", True):
            self.iface_lbl.pack(fill="x", pady=(4, 2), before=self.net_lbl)
        if self.cfg.get("show_public_ip", True):
            self.pubip_lbl.pack(fill="x", pady=(0, 4), before=self.net_lbl)
        if self.cfg.get("show_clock", True) and (self.cfg.get("show_date", True) or self.cfg.get("show_time", True)):
            self.clock_lbl.pack(fill="x", pady=(2, 4), before=self.update_lbl)
        if self.cfg.get("show_temperature", True) or self.cfg.get("show_forecast", True):
            self.weather_lbl.pack(fill="x", pady=(2, 2), before=self.update_lbl)
        self.render_weather_label()

        self.root.update_idletasks()
        self.root.deiconify()
        self.root.lift()

    def start_drag(self, event):
        self.drag_x = event.x_root - self.root.winfo_x()
        self.drag_y = event.y_root - self.root.winfo_y()

    def do_drag(self, event):
        x = max(0, event.x_root - self.drag_x)
        y = max(0, event.y_root - self.drag_y)
        self.root.geometry(f"+{x}+{y}")

    def save_position(self, _event=None):
        self.cfg["x"] = self.root.winfo_x()
        self.cfg["y"] = self.root.winfo_y()
        self.save_config()

    def show_menu(self, event):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Settings...", command=self.open_settings_dialog)
        menu.add_command(label="Check GitHub Updates", command=lambda: threading.Thread(target=self.check_github_update, args=(True,), daemon=True).start())
        menu.add_separator()
        menu.add_command(label="Quit", command=self.root.destroy)
        menu.tk_popup(event.x_root, event.y_root)

    def open_settings_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("NetWidget Settings")
        win.configure(bg="#111827")
        win.attributes("-topmost", True)
        win.resizable(False, False)

        pad = {"padx": 12, "pady": 4}
        tk.Label(win, text="Transparency / Opacity (%)", fg="#e2e8f0", bg="#111827").grid(row=0, column=0, sticky="w", **pad)
        op_var = tk.IntVar(value=int(round(float(self.cfg.get("opacity", 0.94)) * 100)))
        ttk.Scale(win, from_=20, to=100, variable=op_var, orient="horizontal", length=180).grid(row=0, column=1, **pad)

        tk.Label(win, text="Background Color", fg="#e2e8f0", bg="#111827").grid(row=1, column=0, sticky="w", **pad)
        bg_presets = ["#111827", "#1f2937", "#0f172a", "#000000", "#052e16"]
        bg_var = tk.StringVar(value=self.cfg.get("bg_color", "#111827"))
        ttk.Combobox(win, textvariable=bg_var, values=bg_presets, width=18, state="readonly").grid(row=1, column=1, **pad)

        keys = [
            ("show_clock", "Clock"),
            ("show_interfaces", "Interfaces"),
            ("show_public_ip", "Public IP"),
            ("show_date", "Date"),
            ("show_time", "Time"),
            ("show_temperature", "Temperature"),
            ("show_forecast", "Weather Forecast"),
            ("auto_update_check", "Update Check"),
        ]
        vars_map = {}
        row_idx = 2
        for k, label in keys:
            v = tk.BooleanVar(value=bool(self.cfg.get(k, True)))
            tk.Checkbutton(win, text=label, variable=v, fg="#e2e8f0", bg="#111827", selectcolor="#1f2937", activebackground="#111827").grid(row=row_idx, column=0, columnspan=2, sticky="w", padx=12, pady=2)
            vars_map[k] = v
            row_idx += 1

        tk.Label(win, text="Weather City", fg="#e2e8f0", bg="#111827").grid(row=row_idx, column=0, sticky="w", **pad)
        city_var = tk.StringVar(value=str(self.cfg.get("weather_city", "Dhaka")))
        tk.Entry(win, textvariable=city_var, width=20).grid(row=row_idx, column=1, **pad)
        row_idx += 1

        def on_save():
            self.cfg["opacity"] = round(op_var.get() / 100.0, 2)
            self.cfg["bg_color"] = bg_var.get()
            for k, v in vars_map.items():
                self.cfg[k] = bool(v.get())
            self.cfg["weather_city"] = city_var.get().strip() or "Local"
            self.save_config()
            self.apply_style()
            if self.cfg.get("show_public_ip", True):
                threading.Thread(target=self.fetch_public_ip_once, daemon=True).start()
            if self.cfg.get("show_temperature", True) or self.cfg.get("show_forecast", True):
                threading.Thread(target=self.fetch_weather, daemon=True).start()
            win.destroy()

        tk.Button(win, text="Save", command=on_save, bg="#2563eb", fg="white", width=10).grid(row=row_idx, column=0, pady=10)
        tk.Button(win, text="Cancel", command=win.destroy, bg="#334155", fg="white", width=10).grid(row=row_idx, column=1, pady=10)

    def fetch_public_ip_once(self):
        ip = fetch_public_ip_value()
        text = f"Public IP: {ip}" if ip else "Public IP: unavailable"
        self.root.after(0, lambda t=text: self.pubip_lbl.config(text=t))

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
        self.weather_lbl.config(text=" | ".join(parts))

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
            self.root.after(0, self.render_weather_label)
        except Exception as exc:
            self.root.after(0, lambda e=str(exc): self.weather_lbl.config(text=f"Weather unavailable: {e[:36]}"))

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
                self.root.after(0, lambda m=msg: self.update_lbl.config(text=m, fg="#f97316"))
                if interactive:
                    self.root.after(0, lambda: messagebox.showinfo("NetWidget Update", f"{msg}

{release_url}"))
                return

            commit_data = self._fetch_json(f"https://api.github.com/repos/{GITHUB_REPO}/commits/main")
            sha = (commit_data.get("sha") or "")[:7]
            seen = self.cfg.get("last_seen_commit", "")
            if sha and not seen:
                self.cfg["last_seen_commit"] = sha
                self.save_config()
            elif sha and sha != seen:
                msg = f"Repo update: {sha}"
                self.root.after(0, lambda m=msg: self.update_lbl.config(text=m, fg="#f97316"))
                if interactive:
                    self.root.after(0, lambda: messagebox.showinfo("NetWidget Update", f"New commit on main: {sha}"))
            elif interactive:
                self.root.after(0, lambda: messagebox.showinfo("NetWidget Update", f"Up to date (v{APP_VERSION})."))
        except Exception:
            if interactive:
                self.root.after(0, lambda: messagebox.showwarning("NetWidget Update", "Could not check GitHub updates right now."))

    def monitor_github_loop(self):
        interval = max(60, int(self.cfg.get("update_check_interval_sec", 300)))
        while True:
            if self.cfg.get("auto_update_check", True):
                self.check_github_update(interactive=False)
            time.sleep(interval)

    def tick(self):
        now_mono = time.monotonic()
        counters = psutil.net_io_counters()
        dt = max(0.1, now_mono - self.prev_time)
        rx_rate = (counters.bytes_recv - self.prev_rx) / dt
        tx_rate = (counters.bytes_sent - self.prev_tx) / dt
        self.prev_rx = counters.bytes_recv
        self.prev_tx = counters.bytes_sent
        self.prev_time = now_mono

        if self.cfg.get("show_interfaces", True):
            ifaces = get_non_loopback_interfaces()
            iface_text = "
".join(f"{name}: {ip}" for name, ip in ifaces[:6]) if ifaces else "No active non-loopback interfaces"
            self.iface_lbl.config(text=iface_text)

        self.lbl_net.set_text(f"UP {fmt_rate(tx_rate)}  |  DOWN {fmt_rate(rx_rate)}")
        if self.cfg.get("show_clock", True):
            parts = []
            if self.cfg.get("show_date", True):
                parts.append(time.strftime("%Y-%m-%d"))
            if self.cfg.get("show_time", True):
                parts.append(time.strftime("%H:%M:%S"))
            self.clock_lbl.config(text="  ".join(parts))
        self.root.after(1000, self.tick)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    WindowsNetWidget().run()
