#!/usr/bin/env python3
import json
import math
import os
import signal
import socket
import threading
import time
import urllib.request
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

CONFIG_PATH = os.path.expanduser("~/.config/netwidget/config.json")
GITHUB_URL = "https://github.com/engr-shahriar"

PUBLIC_IP_URLS = (
    "https://api.ipify.org",
    "https://ifconfig.me/ip",
    "https://checkip.amazonaws.com",
)

BG_COLORS = {
    "dark": ("Dark", (18, 22, 28)),
    "oled": ("OLED Black", (5, 7, 10)),
    "slate": ("Slate", (30, 41, 59)),
    "light": ("Light", (248, 250, 252)),
}

SIZE_PRESETS = {
    "compact": ("Compact", 0.85, 6, 10, 175),
    "normal": ("Normal", 1.0, 10, 14, 215),
    "large": ("Large", 1.22, 12, 18, 260),
    "xl": ("XL", 1.45, 16, 22, 310),
}

DEFAULT_CONFIG = {
    "bg_rgb": [18, 22, 28],
    "opacity": 0.35,
    "size_preset": "normal",
    "pin_on_top": True,
    "x": None,
    "y": None,
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                cfg.update(data)
    except Exception:
        pass
    cfg["opacity"] = max(0.0, min(1.0, float(cfg.get("opacity", 0.35))))
    rgb = cfg.get("bg_rgb", [18, 22, 28])
    if not (isinstance(rgb, list) and len(rgb) == 3):
        cfg["bg_rgb"] = [18, 22, 28]
    return cfg


def save_config(cfg: dict) -> None:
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


def read_proc_net_dev():
    rx_total = 0
    tx_total = 0
    try:
        with open("/proc/net/dev", "r", encoding="utf-8") as f:
            lines = f.readlines()[2:]
    except OSError:
        return 0, 0
    for line in lines:
        if ":" not in line:
            continue
        iface, data = line.split(":", 1)
        if iface.strip() == "lo":
            continue
        parts = data.split()
        if len(parts) >= 10:
            rx_total += int(parts[0])
            tx_total += int(parts[8])
    return rx_total, tx_total


def get_local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("1.1.1.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "Unavailable"
    finally:
        sock.close()


def fetch_public_ip() -> str:
    for url in PUBLIC_IP_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NetWidget/1.3"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                ip = resp.read().decode("utf-8", errors="ignore").strip()
                if ip:
                    return ip
        except Exception:
            continue
    return "Offline / Unresolved"


def draw_rounded_rect(cr, x, y, w, h, r):
    r = min(r, w / 2.0, h / 2.0)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_github_mark(cr, size: float, color_rgba):
    r, g, b, a = color_rgba
    cr.save()
    s = size / 24.0
    cr.scale(s, s)
    cr.set_source_rgba(r, g, b, a)
    cr.arc(12.0, 11.5, 9.5, 0, 2 * math.pi)
    cr.fill()
    cr.set_operator(1)
    for pts in (((7.5, 4.2), (9.8, 7.6), (6.2, 7.8)), ((16.5, 4.2), (14.2, 7.6), (17.8, 7.8))):
        cr.move_to(*pts[0])
        cr.line_to(*pts[1])
        cr.line_to(*pts[2])
        cr.close_path()
        cr.fill()
    cr.restore()


class NetWidget(Gtk.Window):
    def __init__(self):
        super().__init__(title="NetWidget")
        self.cfg = load_config()

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self.stick()

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)

        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            screen, self.css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.connect("draw", self.on_draw_background)

        self.grid = Gtk.Grid(column_spacing=12, row_spacing=5)
        self.add(self.grid)

        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.title_label = Gtk.Label(label="NETWORK MONITOR", xalign=0)
        self.title_label.set_hexpand(True)
        self.title_label.get_style_context().add_class("nw-title")
        header_box.pack_start(self.title_label, True, True, 0)

        self.pin_badge = Gtk.Label(label="PINNED")
        self.pin_badge.get_style_context().add_class("nw-badge")
        header_box.pack_end(self.pin_badge, False, False, 0)
        self.grid.attach(header_box, 0, 0, 2, 1)

        self.rx_label = Gtk.Label(label="↓      0 B/s", xalign=0)
        self.rx_label.get_style_context().add_class("nw-rx")
        self.grid.attach(self.rx_label, 0, 1, 1, 1)

        self.tx_label = Gtk.Label(label="↑      0 B/s", xalign=0)
        self.tx_label.get_style_context().add_class("nw-tx")
        self.grid.attach(self.tx_label, 1, 1, 1, 1)

        self.local_label = Gtk.Label(label="Local:  checking...", xalign=0)
        self.local_label.get_style_context().add_class("nw-ip")
        self.grid.attach(self.local_label, 0, 2, 2, 1)

        self.public_label = Gtk.Label(label="Public: checking...", xalign=0)
        self.public_label.get_style_context().add_class("nw-ip")
        self.grid.attach(self.public_label, 0, 3, 2, 1)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        self.grid.attach(sep, 0, 4, 2, 1)

        self.footer_event = Gtk.EventBox()
        self.footer_event.set_visible_window(False)
        footer_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

        self.dev_prefix = Gtk.Label(label="Developed by")
        self.dev_prefix.get_style_context().add_class("nw-footer")
        footer_box.pack_start(self.dev_prefix, False, False, 0)

        self.gh_icon = Gtk.DrawingArea()
        self.gh_icon.connect("draw", self.on_draw_gh_icon)
        footer_box.pack_start(self.gh_icon, False, False, 0)

        self.dev_handle = Gtk.Label(label="/engr-shahriar")
        self.dev_handle.get_style_context().add_class("nw-footer-link")
        footer_box.pack_start(self.dev_handle, False, False, 0)

        self.footer_event.add(footer_box)
        self.footer_event.connect("button-press-event", self.on_footer_click)
        self.footer_event.connect("enter-notify-event", self.on_footer_hover)
        self.footer_event.connect("leave-notify-event", self.on_footer_leave)
        self.footer_event.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        self.grid.attach(self.footer_event, 0, 5, 2, 1)

        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self.on_button_press)

        self._footer_color = (0.95, 0.97, 0.99, 0.95)
        self._fetching_public = False
        self.prev_rx, self.prev_tx = read_proc_net_dev()
        self.prev_time = time.monotonic()

        self.apply_style_and_size()
        self.apply_pin_state()

        if self.cfg["x"] is not None and self.cfg["y"] is not None:
            self.move(int(self.cfg["x"]), int(self.cfg["y"]))

        self.refresh_local_ip()
        self.trigger_public_ip_refresh()

        GLib.timeout_add(1000, self.update_stats)
        GLib.timeout_add(300_000, self.trigger_public_ip_refresh)

    def on_draw_background(self, widget, cr):
        alloc = widget.get_allocation()
        r, g, b = [x / 255.0 for x in self.cfg["bg_rgb"]]
        alpha = float(self.cfg["opacity"])

        cr.save()
        cr.set_operator(1)
        cr.paint()
        cr.restore()

        cr.save()
        cr.set_operator(2)
        draw_rounded_rect(cr, 0.5, 0.5, alloc.width - 1.0, alloc.height - 1.0, 12.0)
        cr.set_source_rgba(r, g, b, alpha)
        cr.fill_preserve()

        border_alpha = 0.25 if alpha < 0.15 else 0.18
        cr.set_source_rgba(1.0, 1.0, 1.0, border_alpha)
        cr.set_line_width(1.0)
        cr.stroke()
        cr.restore()
        return False

    def apply_style_and_size(self):
        size_key = self.cfg.get("size_preset", "normal")
        _, scale, pad_v, pad_h, min_w = SIZE_PRESETS.get(size_key, SIZE_PRESETS["normal"])
        r, g, b = self.cfg["bg_rgb"]
        alpha = float(self.cfg["opacity"])

        self.grid.set_margin_top(pad_v)
        self.grid.set_margin_bottom(pad_v)
        self.grid.set_margin_start(pad_h)
        self.grid.set_margin_end(pad_h)
        self.grid.set_size_request(min_w, -1)

        luma = 0.299 * r + 0.587 * g + 0.114 * b
        use_dark_text = alpha >= 0.45 and luma > 150

        fg = "#0f172a" if use_dark_text else "#f8fafc"
        title_fg = "#334155" if use_dark_text else "#cbd5e1"
        self._footer_color = (0.06, 0.09, 0.16, 0.95) if use_dark_text else (0.95, 0.97, 0.99, 0.95)

        icon_px = max(12, int(round(13 * scale)))
        self.gh_icon.set_size_request(icon_px, icon_px)
        self.gh_icon.queue_draw()

        title_px = max(9, int(round(10 * scale)))
        rate_px = max(11, int(round(12.5 * scale)))
        ip_px = max(10, int(round(11 * scale)))
        foot_px = max(8.5, int(round(9.5 * scale)))
        shadow = "0 1px 2px rgba(0,0,0,0.85)" if not use_dark_text else "none"

        css = f"""
        window {{ background-color: transparent; }}
        label.nw-title {{ color: {title_fg}; font-size: {title_px}px; font-weight: 700; letter-spacing: 0.8px; text-shadow: {shadow}; }}
        label.nw-badge {{ color: #fbbf24; font-size: {max(8, title_px - 1)}px; font-weight: 700; padding: 1px 5px; border-radius: 6px; background-color: rgba(251, 191, 36, 0.18); }}
        label.nw-rx {{ color: #22c55e; font-family: monospace; font-size: {rate_px}px; font-weight: 700; text-shadow: {shadow}; }}
        label.nw-tx {{ color: #38bdf8; font-family: monospace; font-size: {rate_px}px; font-weight: 700; text-shadow: {shadow}; }}
        label.nw-ip {{ color: {fg}; font-family: monospace; font-size: {ip_px}px; text-shadow: {shadow}; }}
        label.nw-footer, label.nw-footer-link {{ color: {title_fg}; font-size: {foot_px}px; text-shadow: {shadow}; }}
        label.nw-footer-link {{ text-decoration: underline; }}
        """.encode("utf-8")
        self.css_provider.load_from_data(css)
        self.queue_draw()
        self.resize(1, 1)

    def apply_pin_state(self):
        pinned = bool(self.cfg.get("pin_on_top", True))
        self.set_keep_above(pinned)
        self.set_keep_below(not pinned)
        self.pin_badge.set_label("PINNED" if pinned else "DESKTOP")
        if pinned:
            self.present()

    def on_draw_gh_icon(self, widget, cr):
        alloc = widget.get_allocation()
        draw_github_mark(cr, float(min(alloc.width, alloc.height)), self._footer_color)
        return True

    def on_footer_hover(self, widget, event):
        win = widget.get_window()
        if win:
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "pointer"))
        return False

    def on_footer_leave(self, widget, event):
        win = widget.get_window()
        if win:
            win.set_cursor(None)
        return False

    def on_footer_click(self, widget, event):
        if event.button == 1:
            Gtk.show_uri_on_window(self, GITHUB_URL, event.time)
            return True
        return False

    def on_button_press(self, widget, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            GLib.timeout_add(400, self._save_position_once)
            return True
        if event.button == 3:
            self.show_context_menu(event)
            return True
        return False

    def _save_position_once(self):
        x, y = self.get_position()
        self.cfg["x"] = x
        self.cfg["y"] = y
        save_config(self.cfg)
        return False

    def show_context_menu(self, event):
        menu = Gtk.Menu()

        pin_item = Gtk.CheckMenuItem(label="Pin Over Other Apps")
        pin_item.set_active(bool(self.cfg.get("pin_on_top", True)))
        pin_item.connect("toggled", self.on_toggle_pin)
        menu.append(pin_item)

        opacity_item = Gtk.MenuItem(label=f"Opacity / Transparency ({int(self.cfg['opacity']*100)}%)...")
        opacity_item.connect("activate", self.on_open_opacity_dialog)
        menu.append(opacity_item)

        bg_menu = Gtk.Menu()
        bg_root = Gtk.MenuItem(label="Background Color")
        bg_root.set_submenu(bg_menu)
        for _key, (label, rgb) in BG_COLORS.items():
            item = Gtk.MenuItem(label=label)
            item.connect("activate", self.on_set_bg_rgb, rgb)
            bg_menu.append(item)
        bg_menu.append(Gtk.SeparatorMenuItem())
        pick_item = Gtk.MenuItem(label="Custom Color...")
        pick_item.connect("activate", self.on_pick_color)
        bg_menu.append(pick_item)
        menu.append(bg_root)

        size_menu = Gtk.Menu()
        size_root = Gtk.MenuItem(label="Widget Size")
        size_root.set_submenu(size_menu)
        for key, (label, *_rest) in SIZE_PRESETS.items():
            item = Gtk.CheckMenuItem(label=label)
            item.set_active(self.cfg.get("size_preset") == key)
            item.set_draw_as_radio(True)
            item.connect("activate", self.on_select_size_preset, key)
            size_menu.append(item)
        menu.append(size_root)

        menu.append(Gtk.SeparatorMenuItem())

        refresh_item = Gtk.MenuItem(label="Refresh Public IP")
        refresh_item.connect("activate", lambda *_: self.trigger_public_ip_refresh())
        menu.append(refresh_item)

        quit_item = Gtk.MenuItem(label="Quit")
        quit_item.connect("activate", lambda *_: Gtk.main_quit())
        menu.append(quit_item)

        menu.show_all()
        menu.popup_at_pointer(event)

    def on_open_opacity_dialog(self, _item):
        dialog = Gtk.Dialog(title="Widget Opacity", transient_for=self, flags=0)
        dialog.add_buttons("Close", Gtk.ResponseType.CLOSE)
        box = dialog.get_content_area()
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(16)
        box.set_margin_end(16)
        box.set_spacing(8)

        lbl = Gtk.Label(label="0% = Transparent  |  100% = Solid Background", xalign=0)
        box.pack_start(lbl, False, False, 0)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_value(self.cfg["opacity"] * 100.0)
        scale.set_digits(0)
        scale.set_hexpand(True)

        def on_change(s):
            self.cfg["opacity"] = s.get_value() / 100.0
            self.apply_style_and_size()

        scale.connect("value-changed", on_change)
        box.pack_start(scale, False, False, 0)

        dialog.show_all()
        dialog.run()
        save_config(self.cfg)
        dialog.destroy()

    def on_toggle_pin(self, item):
        self.cfg["pin_on_top"] = item.get_active()
        save_config(self.cfg)
        self.apply_pin_state()

    def on_set_bg_rgb(self, _item, rgb):
        self.cfg["bg_rgb"] = list(rgb)
        save_config(self.cfg)
        self.apply_style_and_size()

    def on_pick_color(self, _item):
        dialog = Gtk.ColorChooserDialog(title="Choose Background Color", parent=self)
        dialog.set_use_alpha(False)
        r, g, b = self.cfg["bg_rgb"]
        dialog.set_rgba(Gdk.RGBA(r / 255.0, g / 255.0, b / 255.0, 1.0))
        if dialog.run() == Gtk.ResponseType.OK:
            rgba = dialog.get_rgba()
            self.cfg["bg_rgb"] = [int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255)]
            save_config(self.cfg)
            self.apply_style_and_size()
        dialog.destroy()

    def on_select_size_preset(self, item, key):
        if not item.get_active():
            return
        self.cfg["size_preset"] = key
        save_config(self.cfg)
        self.apply_style_and_size()

    def refresh_local_ip(self):
        self.local_label.set_text(f"Local:  {get_local_ip()}")

    def trigger_public_ip_refresh(self):
        if self._fetching_public:
            return True
        self._fetching_public = True

        def worker():
            ip = fetch_public_ip()
            GLib.idle_add(self._apply_public_ip, ip)

        threading.Thread(target=worker, daemon=True).start()
        return True

    def _apply_public_ip(self, ip: str):
        self._fetching_public = False
        self.public_label.set_text(f"Public: {ip}")
        return False

    def update_stats(self):
        now = time.monotonic()
        rx, tx = read_proc_net_dev()
        dt = max(now - self.prev_time, 1e-3)
        rx_rate = max(0.0, (rx - self.prev_rx) / dt)
        tx_rate = max(0.0, (tx - self.prev_tx) / dt)
        self.prev_rx, self.prev_tx, self.prev_time = rx, tx, now
        self.rx_label.set_text(f"↓ {human_rate(rx_rate)}")
        self.tx_label.set_text(f"↑ {human_rate(tx_rate)}")
        self.refresh_local_ip()
        return True


def main():
    win = NetWidget()
    win.connect("destroy", Gtk.main_quit)
    signal.signal(signal.SIGINT, lambda *_: Gtk.main_quit())
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
