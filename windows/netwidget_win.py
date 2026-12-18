import json
import os
import socket
import threading
import time
import urllib.request
import tkinter as tk
from tkinter import messagebox
import psutil

APP_VERSION = "1.4.2"
GITHUB_REPO = "engr-shahriar/NetWidget"
CONFIG_PATH = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "NetWidget", "config.json")

DEFAULT_CONFIG = {
    "x": 40,
    "y": 40,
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
    45: "Fog", 48: "Rime Fog", 51: "Light Drizzle", 61: "Rain",
    71: "Snow", 80: "Showers", 95: "Thunderstorm",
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
        self.root.attributes("-alpha", float(self.cfg.get("opacity", 0.92)))
        self.root.configure(bg="#111827")

        x = max(0, int(self.cfg.get("x", 40)))
        y = max(0, int(self.cfg.get("y", 40)))
        self.root.geometry(f"+{x}+{y}")

        self.drag_x = 0
        self.drag_y = 0

        self.frame = tk.Frame(self.root, bg="#111827", padx=12, pady=10, highlightbackground="#334155", highlightthickness=1)
        self.frame.pack(fill="both", expand=True)

        self.header_lbl = tk.Label(self.frame, text=f"NetWidget v{APP_VERSION}", fg="#38bdf8", bg="#111827", font=("Segoe UI", 10, "bold"), anchor="w")
        self.header_lbl.pack(fill="x")

        self.iface_lbl = tk.Label(self.frame, text="Interfaces: loading...", fg="#cbd5e1", bg="#111827", font=("Consolas", 8), justify="left", anchor="w")
        self.iface_lbl.pack(fill="x", pady=(4, 2))

        self.pubip_lbl = tk.Label(self.frame, text="Public IP: syncing...", fg="#93c5fd", bg="#111827", font=("Consolas", 8, "bold"), anchor="w")
        if self.cfg.get("show_public_ip", True):
            self.pubip_lbl.pack(fill="x", pady=(0, 4))

        self.net_lbl = tk.Label(self.frame, text="UP 0 B/s  |  DOWN 0 B/s", fg="#4ade80", bg="#111827", font=("Consolas", 9, "bold"), anchor="w")
        self.net_lbl.pack(fill="x", pady=(2, 4))

        self.clock_lbl = tk.Label(self.frame, text="", fg="#f8fafc", bg="#111827", font=("Consolas", 11, "bold"), anchor="w")
        if self.cfg.get("show_clock", True):
            self.clock_lbl.pack(fill="x", pady=(2, 4))

        self.weather_lbl = tk.Label(self.frame, text="Weather: syncing...", fg="#fbbf24", bg="#111827", font=("Segoe UI", 8), justify="left", anchor="w")
        if self.cfg.get("show_weather", True):
            self.weather_lbl.pack(fill="x", pady=(2, 2))

        self.update_lbl = tk.Label(self.frame, text="", fg="#94a3b8", bg="#111827", font=("Segoe UI", 8), anchor="w")
        self.update_lbl.pack(fill="x")

        for w in (self.root, self.frame, self.header_lbl, self.iface_lbl, self.pubip_lbl, self.net_lbl, self.clock_lbl, self.weather_lbl, self.update_lbl):
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.do_drag)
            w.bind("<ButtonRelease-1>", self.save_position)
            w.bind("<Button-3>", self.show_menu)

        counters = psutil.net_io_counters()
        self.prev_rx = counters.bytes_recv
        self.prev_tx = counters.bytes_sent
        self.prev_time = time.monotonic()

        self.apply_style()
        self.root.after(200, self.tick)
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

    def apply_style(self):
        self.root.attributes("-topmost", bool(self.cfg.get("pinned", True)))
        self.root.attributes("-alpha", float(self.cfg.get("opacity", 0.92)))
        if self.cfg.get("show_public_ip", True):
            if not self.pubip_lbl.winfo_manager():
                self.pubip_lbl.pack(fill="x", pady=(0, 4), before=self.net_lbl)
        else:
            self.pubip_lbl.pack_forget()
        if self.cfg.get("show_clock", True):
            if not self.clock_lbl.winfo_manager():
                self.clock_lbl.pack(fill="x", pady=(2, 4), before=self.weather_lbl if self.weather_lbl.winfo_manager() else self.update_lbl)
        else:
            self.clock_lbl.pack_forget()
        if self.cfg.get("show_weather", True):
            if not self.weather_lbl.winfo_manager():
                self.weather_lbl.pack(fill="x", pady=(2, 2), before=self.update_lbl)
        else:
            self.weather_lbl.pack_forget()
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
        menu.add_checkbutton(label="Pin on Top", command=self.toggle_pin, variable=tk.BooleanVar(value=self.cfg.get("pinned", True)))
        menu.add_checkbutton(label="Show Public IP", command=self.toggle_public_ip, variable=tk.BooleanVar(value=self.cfg.get("show_public_ip", True)))
        menu.add_checkbutton(label="Show Clock (with seconds)", command=self.toggle_clock, variable=tk.BooleanVar(value=self.cfg.get("show_clock", True)))
        menu.add_checkbutton(label="Show Weather & Forecast", command=self.toggle_weather, variable=tk.BooleanVar(value=self.cfg.get("show_weather", True)))
        menu.add_command(label="Refresh Public IP", command=lambda: threading.Thread(target=self.fetch_public_ip_once, daemon=True).start())
        menu.add_command(label="Refresh Weather", command=lambda: threading.Thread(target=self.fetch_weather, daemon=True).start())
        menu.add_command(label="Check GitHub Updates", command=lambda: threading.Thread(target=self.check_github_update, args=(True,), daemon=True).start())
        menu.add_separator()
        menu.add_command(label="Quit", command=self.root.destroy)
        menu.tk_popup(event.x_root, event.y_root)

    def toggle_pin(self):
        self.cfg["pinned"] = not bool(self.cfg.get("pinned", True))
        self.save_config()
        self.apply_style()

    def toggle_public_ip(self):
        self.cfg["show_public_ip"] = not bool(self.cfg.get("show_public_ip", True))
        self.save_config()
        self.apply_style()
        if self.cfg["show_public_ip"]:
            threading.Thread(target=self.fetch_public_ip_once, daemon=True).start()

    def toggle_clock(self):
        self.cfg["show_clock"] = not bool(self.cfg.get("show_clock", True))
        self.save_config()
        self.apply_style()

    def toggle_weather(self):
        self.cfg["show_weather"] = not bool(self.cfg.get("show_weather", True))
        self.save_config()
        self.apply_style()
        if self.cfg["show_weather"]:
            threading.Thread(target=self.fetch_weather, daemon=True).start()

    def fetch_public_ip_once(self):
        ip = fetch_public_ip_value()
        text = f"Public IP: {ip}" if ip else "Public IP: unavailable"
        self.root.after(0, lambda t=text: self.pubip_lbl.config(text=t))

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
                f"&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,weather_code"
                f"&temperature_unit={unit}&forecast_days=3&timezone=auto"
            )
            req = urllib.request.Request(url, headers={"User-Agent": f"NetWidget/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cur = data.get("current", {})
            daily = data.get("daily", {})
            temp = cur.get("temperature_2m")
            code = int(cur.get("weather_code", 0))
            desc = WEATHER_CODES.get(code, f"Code {code}")
            unit_sym = "°F" if unit == "fahrenheit" else "°C"
            tmax = daily.get("temperature_2m_max", [None])[0]
            tmin = daily.get("temperature_2m_min", [None])[0]
            city = self.cfg.get("weather_city", "Local")
            text = f"{city}: {temp}{unit_sym} ({desc}) | H:{tmax}{unit_sym} L:{tmin}{unit_sym}"
            self.root.after(0, lambda t=text: self.weather_lbl.config(text=t))
        except Exception as exc:
            self.root.after(0, lambda e=str(exc): self.weather_lbl.config(text=f"Weather unavailable: {e[:36]}"))

    def check_github_update(self, interactive=False):
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(url, headers={"User-Agent": f"NetWidget/{APP_VERSION}", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            tag = (rel.get("tag_name") or "").lstrip("vV")
            if tag and parse_version(tag) > parse_version(APP_VERSION):
                msg = f"Update available: v{tag} (current v{APP_VERSION})"
                self.root.after(0, lambda m=msg: self.update_lbl.config(text=m, fg="#f97316"))
                if interactive:
                    self.root.after(0, lambda: messagebox.showinfo("NetWidget Update", f"{msg}\n\n{rel.get('html_url', '')}"))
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
                self.root.after(0, lambda m=msg: self.update_lbl.config(text=m, fg="#f97316"))
                if interactive:
                    self.root.after(0, lambda: messagebox.showinfo("NetWidget Repo Update", f"New commit on main: {sha}"))
            elif interactive:
                self.root.after(0, lambda: messagebox.showinfo("NetWidget Update", f"Up to date (v{APP_VERSION}, commit {sha or 'n/a'})."))
        except Exception:
            if interactive:
                self.root.after(0, lambda: messagebox.showwarning("NetWidget Update", "Could not check GitHub releases right now."))

    def monitor_github_loop(self):
        interval = max(60, int(self.cfg.get("update_check_interval_sec", 300)))
        while True:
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

        ifaces = get_non_loopback_interfaces()
        iface_text = "\n".join(f"{name}: {ip}" for name, ip in ifaces[:6]) if ifaces else "No active non-loopback interfaces"
        self.iface_lbl.config(text=iface_text)
        self.net_lbl.config(text=f"UP {fmt_rate(tx_rate)}  |  DOWN {fmt_rate(rx_rate)}")
        if self.cfg.get("show_clock", True):
            self.clock_lbl.config(text=time.strftime("%Y-%m-%d  %H:%M:%S"))
        self.root.after(1000, self.tick)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    WindowsNetWidget().run()
