import json
import os
import socket
import threading
import time
import tkinter as tk
from tkinter import colorchooser, ttk
import urllib.request
import webbrowser
import ctypes

import psutil

CONFIG_PATH = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "NetWidget", "config.json")
GITHUB_URL = "https://github.com/engr-shahriar"

PUBLIC_IP_URLS = (
    "https://api.ipify.org",
    "https://ifconfig.me/ip",
    "https://checkip.amazonaws.com",
)

SIZE_PRESETS = {
    "compact": (0.85, 8, 12, 210),
    "normal": (1.0, 12, 16, 250),
    "large": (1.2, 16, 20, 300),
    "xl": (1.4, 20, 24, 350),
}

DEFAULT_CONFIG = {
    "bg_hex": "#12161c",
    "opacity": 0.85,  # 0.15 to 1.00 on Windows layered window
    "size_preset": "normal",
    "pin_on_top": True,
    "x": None,
    "y": None,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                cfg.update(data)
    except Exception:
        pass
    cfg["opacity"] = max(0.15, min(1.0, float(cfg.get("opacity", 0.85))))
    return cfg


def save_config(cfg):
    try:
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


def human_rate(bps: float) -> str:
    units = ("B/s", "KB/s", "MB/s", "GB/s")
    idx = 0
    while bps >= 1024.0 and idx < len(units) - 1:
        bps /= 1024.0
        idx += 1
    return f"{bps:6.1f} {units[idx]}" if idx > 0 else f"{bps:6.0f} {units[idx]}"


def get_local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("1.1.1.1", 80))
        return s.getsockname()[0]
    except OSError:
        return "Unavailable"
    finally:
        s.close()


def fetch_public_ip() -> str:
    for url in PUBLIC_IP_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NetWidget-Win/1.3"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                ip = resp.read().decode("utf-8", errors="ignore").strip()
                if ip:
                    return ip
        except Exception:
            continue
    return "Offline / Unresolved"


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


class WindowsNetWidget:
    def __init__(self):
        self.cfg = load_config()
        self.root = tk.Tk()
        self.root.title("NetWidget")
        self.root.overrideredirect(True)

        self._drag_x = 0
        self._drag_y = 0
        self._fetching = False

        counters = psutil.net_io_counters()
        self.prev_rx = counters.bytes_recv
        self.prev_tx = counters.bytes_sent
        self.prev_time = time.monotonic()

        self.frame = tk.Frame(self.root, bd=1, relief="solid")
        self.frame.pack(fill="both", expand=True)

        top = tk.Frame(self.frame)
        top.pack(fill="x")
        self.lbl_title = tk.Label(top, text="NETWORK MONITOR", font=("Segoe UI", 9, "bold"))
        self.lbl_title.pack(side="left")
        self.lbl_pin = tk.Label(top, text="PINNED", font=("Segoe UI", 8, "bold"), fg="#fbbf24")
        self.lbl_pin.pack(side="right")

        speeds = tk.Frame(self.frame)
        speeds.pack(fill="x", pady=(4, 2))
        self.lbl_rx = tk.Label(speeds, text="↓      0 B/s", font=("Consolas", 11, "bold"), fg="#22c55e")
        self.lbl_rx.pack(side="left")
        self.lbl_tx = tk.Label(speeds, text="↑      0 B/s", font=("Consolas", 11, "bold"), fg="#38bdf8")
        self.lbl_tx.pack(side="right")

        self.lbl_local = tk.Label(self.frame, text="Local:  checking...", font=("Consolas", 10), anchor="w")
        self.lbl_local.pack(fill="x")
        self.lbl_public = tk.Label(self.frame, text="Public: checking...", font=("Consolas", 10), anchor="w")
        self.lbl_public.pack(fill="x")

        tk.Frame(self.frame, height=1, bg="#475569").pack(fill="x", pady=(6, 4))

        footer = tk.Frame(self.frame)
        footer.pack(fill="x")
        self.lbl_dev = tk.Label(footer, text="Developed by 🐙/engr-shahriar", font=("Segoe UI", 8), cursor="hand2")
        self.lbl_dev.pack(side="left")
        self.lbl_dev.bind("<Button-1>", lambda _e: webbrowser.open(GITHUB_URL))

        for w in (self.root, self.frame, top, speeds, footer, self.lbl_title, self.lbl_rx, self.lbl_tx, self.lbl_local, self.lbl_public):
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.do_drag)
            w.bind("<ButtonRelease-1>", self.stop_drag)
            w.bind("<Button-3>", self.show_menu)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Toggle Pin Over Apps", command=self.toggle_pin)
        self.menu.add_command(label="Set Opacity (15–100%)...", command=self.open_opacity_dialog)
        self.menu.add_command(label="Background Color...", command=self.pick_color)

        size_menu = tk.Menu(self.menu, tearoff=0)
        for key in SIZE_PRESETS:
            size_menu.add_command(label=key.capitalize(), command=lambda k=key: self.set_size(k))
        self.menu.add_cascade(label="Widget Size", menu=size_menu)
        self.menu.add_separator()
        self.menu.add_command(label="Refresh Public IP", command=self.refresh_public_ip)
        self.menu.add_command(label="Quit", command=self.quit_app)

        if self.cfg["x"] is not None and self.cfg["y"] is not None:
            self.root.geometry(f"+{int(self.cfg['x'])}+{int(self.cfg['y'])}")

        self.apply_style()
        self.refresh_public_ip()
        self.tick()

    def apply_style(self):
        bg = self.cfg["bg_hex"]
        r, g, b = hex_to_rgb(bg)
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        fg = "#0f172a" if luma > 150 else "#f8fafc"
        sub = "#334155" if luma > 150 else "#cbd5e1"

        scale, pad_v, pad_h, min_w = SIZE_PRESETS.get(self.cfg["size_preset"], SIZE_PRESETS["normal"])
        self.frame.configure(bg=bg, padx=pad_h, pady=pad_v, width=min_w)
        for w in (self.frame,):
            pass
        for container in self.frame.winfo_children():
            if isinstance(container, tk.Frame):
                container.configure(bg=bg)
                for child in container.winfo_children():
                    if isinstance(child, tk.Label) and child not in (self.lbl_rx, self.lbl_tx, self.lbl_pin):
                        child.configure(bg=bg, fg=sub if child is self.lbl_dev or child is self.lbl_title else fg)
        for lbl in (self.lbl_local, self.lbl_public):
            lbl.configure(bg=bg, fg=fg, font=("Consolas", max(8, int(round(10 * scale)))))
        self.lbl_rx.configure(bg=bg, font=("Consolas", max(9, int(round(11 * scale))), "bold"))
        self.lbl_tx.configure(bg=bg, font=("Consolas", max(9, int(round(11 * scale))), "bold"))
        self.lbl_title.configure(bg=bg, fg=sub, font=("Segoe UI", max(8, int(round(9 * scale))), "bold"))
        self.lbl_pin.configure(bg=bg)
        self.lbl_dev.configure(bg=bg, fg=sub, font=("Segoe UI", max(7, int(round(8 * scale)))))

        pinned = bool(self.cfg.get("pin_on_top", True))
        self.root.attributes("-topmost", pinned)
        self.root.attributes("-alpha", float(self.cfg["opacity"]))
        self.lbl_pin.configure(text="PINNED" if pinned else "NORMAL")

    def start_drag(self, event):
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def do_drag(self, event):
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def stop_drag(self, _event):
        self.cfg["x"] = self.root.winfo_x()
        self.cfg["y"] = self.root.winfo_y()
        save_config(self.cfg)

    def show_menu(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)

    def toggle_pin(self):
        self.cfg["pin_on_top"] = not bool(self.cfg.get("pin_on_top", True))
        save_config(self.cfg)
        self.apply_style()

    def pick_color(self):
        res = colorchooser.askcolor(color=self.cfg["bg_hex"], parent=self.root, title="Background Color")
        if res and res[1]:
            self.cfg["bg_hex"] = res[1]
            save_config(self.cfg)
            self.apply_style()

    def set_size(self, key):
        self.cfg["size_preset"] = key
        save_config(self.cfg)
        self.apply_style()

    def open_opacity_dialog(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("Opacity (15%–100%)")
        dlg.geometry("300x120")
        dlg.attributes("-topmost", True)
        ttk.Label(dlg, text="Window Opacity (100% = Solid)").pack(pady=(12, 4))
        var = tk.DoubleVar(value=self.cfg["opacity"] * 100.0)

        def on_slide(val):
            self.cfg["opacity"] = max(0.15, min(1.0, float(val) / 100.0))
            self.root.attributes("-alpha", self.cfg["opacity"])

        scale = ttk.Scale(dlg, from_=15, to=100, variable=var, command=on_slide)
        scale.pack(fill="x", padx=16, pady=6)
        ttk.Button(dlg, text="Save & Close", command=lambda: (save_config(self.cfg), dlg.destroy())).pack(pady=6)

    def refresh_public_ip(self):
        if self._fetching:
            return
        self._fetching = True

        def worker():
            ip = fetch_public_ip()
            self.root.after(0, lambda: self._set_public_ip(ip))

        threading.Thread(target=worker, daemon=True).start()

    def _set_public_ip(self, ip):
        self._fetching = False
        self.lbl_public.configure(text=f"Public: {ip}")

    def tick(self):
        now = time.monotonic()
        counters = psutil.net_io_counters()
        dt = max(now - self.prev_time, 1e-3)
        rx_rate = max(0.0, (counters.bytes_recv - self.prev_rx) / dt)
        tx_rate = max(0.0, (counters.bytes_sent - self.prev_tx) / dt)
        self.prev_rx, self.prev_tx, self.prev_time = counters.bytes_recv, counters.bytes_sent, now
        self.lbl_rx.configure(text=f"↓ {human_rate(rx_rate)}")
        self.lbl_tx.configure(text=f"↑ {human_rate(tx_rate)}")
        self.lbl_local.configure(text=f"Local:  {get_local_ip()}")
        self.root.after(1000, self.tick)

    def quit_app(self):
        save_config(self.cfg)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    WindowsNetWidget().run()
