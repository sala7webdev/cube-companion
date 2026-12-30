# -*- coding: utf-8 -*-
"""Cube UI: persistent settings, the right-click menu and the settings window (GTK3, Arabic / RTL)."""
import sys, os, re, json, math, time, datetime, random, threading, urllib.parse
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("Rsvg", "2.0")
gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gio, Gtk, Gdk, GLib, Rsvg, Pango, PangoCairo
import cairo
import cube_art as art
import cube_family as family
import cube_google as google

PATH = os.path.join(os.path.expanduser("~"), ".config", "cube-companion", "settings.json")
DEFAULT_ADHAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "adhan", "أذان القاهرة (أول ١١ ثانية).mp3")      # the short adhan that ships with Cube
DEFAULTS = dict(task_dark=True, ramadan_mode="auto", suhoor_min=45, season_on=True, late_on=True, late_hour=23, quran_on=True, hide_share_on=True, hide_full_on=True, call_on=True, battery_on=True, net_on=True, chat_on=True, chat_min=3, water_on=True, water_min=45, stand_on=True, stand_min=60,
                eyes_on=True, eyes_min=30, nag_min=2, scale=0.42, female=False, name="يا باشا",
                style_color="white", style_shape="square", style_glasses="none", style_clothes="none", style_hat="none", shortcut="<Control><Alt>c", prayer_on=True, prayer_before=5, city="auto", hijri_adjust=0, weather_on=True, prayer_at_on=True, adhan_file=DEFAULT_ADHAN, update_on=True, style_antenna="ball", style_antstem="spring", style_antcolor="auto", style_cheeks="none", style_extra="none", style_shoes="none", bro_big={}, bro_small={}, cube_name="Cube", bro_big_name="Cube-1", bro_small_name="Cube-2", holidays=[4, 5], holiday_quiet=False, cube_female=False, menu_bg="")
MENU_BG_DIR = os.path.dirname(PATH)
CUBE = "Cube"      # Cube's own name, set from the settings at start-up
BRO_NAMES = dict(big="Cube-1", small="Cube-2")

def import_menu_bg(src):
    """Keep our own shrunk copy of the user's picture, so moving or deleting the original changes nothing."""
    from gi.repository import GdkPixbuf
    pb = GdkPixbuf.Pixbuf.new_from_file_at_size(src, 1600, 1600).apply_embedded_orientation()
    os.makedirs(MENU_BG_DIR, exist_ok=True)
    kind = "png" if pb.get_has_alpha() else "jpeg"
    out = os.path.join(MENU_BG_DIR, "menu-bg-%d.%s" % (int(time.time() * 1000), "png" if kind == "png" else "jpg"))
    pb.savev(out, kind, ["quality"] if kind == "jpeg" else [], ["90"] if kind == "jpeg" else [])
    for old in os.listdir(MENU_BG_DIR):
        if old.startswith("menu-bg-") and os.path.join(MENU_BG_DIR, old) != out: os.remove(os.path.join(MENU_BG_DIR, old))
    return out

class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        for path in (PATH, PATH + ".bak"):                 # the spare copy, if the main file was cut off or lost
            try:
                with open(path, encoding="utf-8") as f: saved = json.load(f)
                self.update({k: v for k, v in saved.items() if k in DEFAULTS})
                if "bro_big_name" not in saved and saved.get("cube_name") == "كيوب": self["cube_name"] = "Cube"      # the old default name
                break
            except Exception: pass
    def save(self):
        """Write a new file, then swap it in, so switching the computer off never leaves half a file."""
        try:
            os.makedirs(os.path.dirname(PATH), exist_ok=True)
            for path in (PATH + ".bak", PATH):
                with open(path + ".new", "w", encoding="utf-8") as f:
                    json.dump(dict(self), f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
                os.replace(path + ".new", path)
        except Exception as e: print("could not save settings:", e)
    def reset(self): self.clear(); self.update(DEFAULTS)

AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
def ar(n): return str(n).translate(AR)
def dur(n, prefix="كل "):
    n = int(n)
    if n < 60:
        t = "دقيقة" if n == 1 else "دقيقتين" if n == 2 else ar(n) + (" دقايق" if n <= 10 else " دقيقة")
    else:
        h, m = divmod(n, 60)
        t = "ساعة" if h == 1 else "ساعتين" if h == 2 else ar(h) + " ساعات"
        if m == 30: t += " ونص"
        elif m: t += " و" + ar(m) + " دقيقة"
    return prefix + t

CSS = b"""
.cube-win { background-image: linear-gradient(#f3f7fd, #e6eef9); }
.card { background: #ffffff; border-radius: 16px; padding: 14px 14px 12px 14px; box-shadow: none; border: 1px solid #dde6f3; }
.setrow { padding: 7px 8px; border-radius: 10px; }
.setrow:hover { background: #f4f8fe; }
.card .setrow + .setrow { border-top: 1px solid #edf2f9; }
.side { background-image: linear-gradient(#17203f, #123a58); padding: 10px 12px 14px 12px; }
.side button.tab { border-radius: 12px; padding: 10px 12px; border: none; background: transparent; background-image: none; box-shadow: none; }
.side button.tab label { color: #c3d0ee; font-weight: 800; font-size: 14px; }
.side button.tab:hover { background: rgba(255,255,255,.09); }
.side button.tab:checked { background-image: linear-gradient(135deg, #19c3d8, #2fb985); }
.side button.tab:checked label { color: #ffffff; }
.side button.side-reset { background: transparent; background-image: none; border: 1px solid rgba(255,255,255,.18); border-radius: 12px; box-shadow: none; }
.side button.side-reset label { color: #b9c8ea; font-size: 12px; font-weight: 800; }
.page-title { font-size: 22px; font-weight: 900; color: #1d2a44; }
.page-sub { font-size: 12px; color: #7b8aa3; margin-top: -10px; }
.tile-set { background: #f4f8fe; border: 1px solid #e0e9f6; border-radius: 14px; padding: 4px; }
.side-saved { color: #7ee2a8; font-weight: 800; font-size: 12px; }
.footer { background: #ffffff; border-top: 1px solid #dfe7f3; box-shadow: 0 -4px 14px rgba(30,50,90,.07); }
scrollbar { background: #dfe5f0; border: none; }
scrollbar slider { min-width: 9px; min-height: 40px; border-radius: 5px; background: #4a5875; border: none; margin: 2px; }
scrollbar slider:hover { background: #25304a; }
combobox button.combo { border-radius: 12px; padding: 6px 12px; border: 2px solid #dbe4f0; background: #f7f9fc; background-image: none; box-shadow: none; font-weight: 600; color: #34425f; }
combobox button.combo:hover { border-color: #19c3d8; }
.card-title { font-weight: 900; font-size: 15px; color: #1d2a44; }
.badge-l { border-radius: 11px; font-size: 16px; box-shadow: none; }
separator { background: #edf1f8; min-height: 2px; }
button.try { border-radius: 12px; padding: 6px 16px; background-image: linear-gradient(to right, #e6fbff, #e8fff1); border: 2px solid #b8eaf1; color: #0a8fa3; font-weight: 800; box-shadow: none; }
button.try:hover { background-image: linear-gradient(to right, #d2f7fd, #d3fde3); }
button.edit { border-radius: 10px; padding: 2px 8px; background: transparent; background-image: none; border: none; color: #8ea3c4; box-shadow: none; font-weight: 900; }
button.edit:hover { background: #dff7fb; color: #0a8fa3; }
.card-sub { font-size: 11px; color: #7b8aa3; }
.row-label { font-size: 14px; color: #26334f; font-weight: 700; }
.val { font-size: 12px; font-weight: 800; color: #0a8fa3; background: #dff7fb; border-radius: 11px; padding: 3px 12px; }
.val-off { color: #98a4b8; background: #edf0f5; }
scale trough { min-height: 10px; border-radius: 5px; background: #dbe4f0; border: none; }
scale highlight { background-image: linear-gradient(to right, #19c3d8, #4fd67f); border-radius: 4px; border: none; }
scale slider { min-width: 22px; min-height: 22px; border-radius: 50%; background: #ffffff; border: 3px solid #19c3d8; box-shadow: 0 2px 6px rgba(0,0,0,.25); margin: -9px; }
scale:disabled highlight { background-image: none; background-color: #c4cddb; }
scale:disabled slider { border-color: #c4cddb; }
switch { min-width: 50px; min-height: 26px; border-radius: 13px; background: #cfd8e6; border: none; }
switch:checked { background-image: linear-gradient(to right, #19c3d8, #4fd67f); }
switch slider { min-width: 22px; min-height: 22px; margin: 2px; border-radius: 50%; background: #fff; border: none; box-shadow: 0 1px 3px rgba(0,0,0,.3); }
entry { border-radius: 12px; padding: 7px 12px; border: 2px solid #dbe4f0; background: #f7f9fc; font-size: 14px; min-height: 22px; color: #000000; caret-color: #000000; }
spinbutton entry, combobox button.combo label { color: #000000; caret-color: #000000; }
@define-color placeholder_text_color #6b7280;
entry:focus { border-color: #19c3d8; }
button.chip { border-radius: 14px; padding: 7px 18px; border: 2px solid #dbe4f0; background: #f7f9fc; background-image: none; font-weight: 700; color: #51617d; box-shadow: none; }
button.chip:checked { background-image: linear-gradient(to right, #19c3d8, #4fd67f); color: #fff; border-color: transparent; }
button.ok { border-radius: 16px; padding: 10px 34px; background-image: linear-gradient(to right, #ffc933, #ff9f43); color: #3b2a00; font-weight: 800; font-size: 15px; border: none; box-shadow: 0 3px 8px rgba(255,159,67,.45); }
button.ok:hover { background-image: linear-gradient(to right, #ffd65c, #ffae5e); }
button.ghost { border-radius: 16px; padding: 10px 18px; background: transparent; background-image: none; border: 2px solid #cdd7e6; color: #5a6a86; font-weight: 700; box-shadow: none; }
button.ghost:hover { background: #e3eaf5; }
.task-row { background: #f7f9fc; border-radius: 14px; padding: 8px 12px; border: 1px solid #e3eaf5; }
.task-row:hover { background: #eef6ff; }
.task-text { font-size: 14px; font-weight: 700; color: #26334f; }
.task-done { color: #9aa7bd; }
checkbutton check { min-width: 24px; min-height: 24px; border-radius: 50%; border: 2px solid #b9c6da; background: #fff; background-image: none; box-shadow: none; }
checkbutton check:checked { background-image: linear-gradient(135deg, #19c3d8, #4fd67f); border-color: transparent; color: #fff; }
button.del { border-radius: 10px; padding: 2px 8px; background: transparent; background-image: none; border: none; color: #b0bbd0; box-shadow: none; font-weight: 900; }
button.del:hover { background: #ffe3e3; color: #e5483a; }
progressbar trough { min-height: 10px; border-radius: 5px; background: #dbe4f0; border: none; }
progressbar progress { min-height: 10px; border-radius: 5px; background-image: linear-gradient(to right, #19c3d8, #4fd67f); border: none; }
.due-chip { font-size: 11px; font-weight: 800; color: #0a8fa3; background: #dff7fb; border-radius: 9px; padding: 1px 8px; }
.due-late { color: #c0392b; background: #ffe3e0; }
button.arrow { border-radius: 10px; min-width: 56px; min-height: 22px; padding: 0; background: #eef3fa; background-image: none; border: none; color: #6f7f9b; box-shadow: none; font-size: 11px; }
button.arrow:hover { background: #d9f3f8; color: #0a8fa3; }
.tnum { font-size: 34px; font-weight: 800; color: #1d2a44; background: #f3f7fc; border-radius: 14px; padding: 2px 6px; min-width: 70px; }
.tnum-off, .tcolon-off { color: #b5c0d3; }
.tcolon { font-size: 30px; font-weight: 800; color: #19c3d8; }
.tbox { background: #ffffff; border-radius: 18px; border: 1px solid #e1e9f4; padding: 8px 14px; }
button.ampm { border-radius: 12px; padding: 6px 14px; min-width: 40px; background: #f3f7fc; background-image: none; border: 2px solid #dbe4f0; color: #6f7f9b; font-weight: 800; box-shadow: none; }
button.ampm:checked { background-image: linear-gradient(to right, #ffc933, #ff9f43); color: #3b2a00; border-color: transparent; }
button.chip-s { padding: 4px 12px; min-height: 0; }
spinbutton { border-radius: 10px; min-height: 22px; background: #f7f9fc; border: 2px solid #dbe4f0; font-weight: 800; color: #000000; }
.empty { color: #98a4b8; font-size: 13px; font-weight: 700; }
.task-title { font-weight: 900; font-size: 22px; color: #1d2a44; }
.add-card { background: #ffffff; border-radius: 18px; border: 1px solid #e1e9f4; padding: 12px; box-shadow: 0 3px 10px rgba(29,42,68,.08); }
button.ok-s { padding: 6px 22px; }
.seg { background: #dfe7f3; border-radius: 14px; padding: 3px; }
button.seg-b { border-radius: 11px; padding: 5px 8px; min-height: 0; background: transparent; background-image: none; border: none; color: #51617d; font-weight: 800; box-shadow: none; }
button.seg-b:checked { background: #ffffff; color: #0a8fa3; box-shadow: 0 1px 4px rgba(29,42,68,.18); }
.section { font-size: 12px; font-weight: 900; color: #6f7f9b; padding: 4px 4px 0 4px; }
.section-late { color: #c0392b; }
.task-row-late { border-color: #ffc9c3; }
.tbox-s { border: none; padding: 0; }
.tbox-s .tnum { font-size: 24px; min-width: 54px; }
.tbox-s .tcolon { font-size: 22px; }
.tbox-s button.arrow { min-height: 16px; }
.tbox-s button.ampm { padding: 3px 12px; }
.cube-win.tk-dark { background-image: none; background-color: #151d3b; }
.tk-dark label { color: #e9eefc; }
.tk-dark .card-sub, .tk-dark .empty, .tk-dark .section, .tk-dark expander title label { color: #8fa3d0; }
.tk-dark .section-late { color: #ff9fb6; }
.tk-dark .tk-count { color: #ffe08a; font-weight: 900; font-size: 16px; }
.tk-dark button.theme-b { border-radius: 12px; min-width: 34px; min-height: 30px; padding: 0 4px; background: #222c52; background-image: none; border: 1px solid #2c375e; box-shadow: none; }
.tk-dark progressbar trough { min-height: 6px; background: #2c375e; }
.tk-dark progressbar progress { min-height: 6px; background-image: none; background-color: #ffc933; }
.tk-dark .seg { background: #1c2548; }
.tk-dark button.seg-b label { color: #8fa3d0; }
.tk-dark button.seg-b:checked { background: #303c6b; }
.tk-dark button.seg-b:checked label { color: #e9eefc; }
.tk-dark .tk-next { background: #322f22; border: 1px solid #8a7426; border-radius: 14px; padding: 10px 14px; color: #ffe08a; font-weight: 800; }
.tk-dark .task-row { background: #222c52; border-color: #2c375e; }
.tk-dark .task-row:hover { border-color: #8fa3d0; }
.tk-dark .task-row-late { border-color: #ff9fb6; }
.tk-dark .task-done { color: #8fa3d0; }
.tk-dark .due-chip { background: #2c375e; color: #8fa3d0; }
.tk-dark .due-late { color: #ff9fb6; }
.tk-dark checkbutton check { min-width: 20px; min-height: 20px; background: transparent; }
.tk-dark checkbutton.ring-late check { border-color: #ff7aa0; }
.tk-dark checkbutton.ring-timed check { border-color: #19c3d8; }
.tk-dark checkbutton.ring-plain check { border-color: #4fd67f; }
.tk-dark checkbutton check:checked { background-image: linear-gradient(135deg, #19c3d8, #4fd67f); border-color: transparent; }
.tk-dark .task-row button.edit, .tk-dark .task-row button.del { padding: 2px 4px; min-width: 0; }
.tk-dark button.edit label, .tk-dark button.del label { color: #8fa3d0; }
.tk-dark button.edit:hover, .tk-dark button.del:hover { background: #2c375e; }
.tk-dark button.chip { background: #222c52; border-color: #2c375e; }
.tk-dark button.chip:checked { background-image: linear-gradient(to right, #19c3d8, #4fd67f); border-color: transparent; }
.tk-dark button.chip:checked label { color: #ffffff; }
.tk-dark .add-card { background: #222c52; border-color: #2c375e; padding: 8px; box-shadow: none; }
.tk-dark button.ok label { color: #3b2a00; }
.tk-dark entry { background: #ffffff; color: #000000; border-color: #2c375e; }
.tk-dark entry:focus { border-color: #19c3d8; }
.tk-dark .tbox { background: #222c52; }
.tk-dark .tnum, .tk-dark button.arrow, .tk-dark button.ampm { background: #2c375e; border-color: #2c375e; }
.tk-dark button.arrow label, .tk-dark button.ampm label { color: #8fa3d0; }
.tk-dark .tnum-off, .tk-dark .tcolon-off { color: #8fa3d0; }
.tk-dark button.ampm:checked { background-image: linear-gradient(to right, #ffc933, #ff9f43); }
.tk-dark button.ampm:checked label { color: #3b2a00; }
.tk-dark popover, .tk-dark calendar { background: #222c52; color: #e9eefc; }
.tk-dark calendar:selected { background: #19c3d8; color: #ffffff; border-radius: 6px; }
.tk-dark button.ghost label { color: #8fa3d0; }
.tk-dark scrollbar, .tk-dark scrollbar trough { background: transparent; border: none; }
.tk-dark scrollbar slider { background: #8fa3d0; min-width: 6px; border-radius: 4px; }

.cube-win.tk-light { background-image: none; background-color: #eef3fb; }
.tk-light label { color: #1d2a44; }
.tk-light .card-sub, .tk-light .empty, .tk-light .section, .tk-light expander title label { color: #6f7f9b; }
.tk-light .section-late { color: #c0392b; }
.tk-light .tk-count { color: #b7791f; font-weight: 900; font-size: 16px; }
.tk-light button.theme-b { border-radius: 12px; min-width: 34px; min-height: 30px; padding: 0 4px; background: #ffffff; background-image: none; border: 1px solid #dbe4f0; box-shadow: none; }
.tk-light progressbar trough { min-height: 6px; background: #dbe4f0; }
.tk-light progressbar progress { min-height: 6px; background-image: none; background-color: #ffc933; }
.tk-light .seg { background: #dfe7f3; }
.tk-light button.seg-b label { color: #51617d; }
.tk-light button.seg-b:checked { background: #ffffff; }
.tk-light button.seg-b:checked label { color: #1d2a44; }
.tk-light .tk-next { background: #fff4d6; border: 1px solid #f0c14b; border-radius: 14px; padding: 10px 14px; color: #7a5200; font-weight: 800; }
.tk-light .task-row { background: #ffffff; border-color: #dbe4f0; }
.tk-light .task-row:hover { border-color: #6f7f9b; }
.tk-light .task-row-late { border-color: #c0392b; }
.tk-light .task-done { color: #6f7f9b; }
.tk-light .due-chip { background: #eef3fa; color: #6f7f9b; }
.tk-light .due-late { color: #c0392b; }
.tk-light checkbutton check { min-width: 20px; min-height: 20px; background: transparent; }
.tk-light checkbutton.ring-late check { border-color: #ff7aa0; }
.tk-light checkbutton.ring-timed check { border-color: #19c3d8; }
.tk-light checkbutton.ring-plain check { border-color: #4fd67f; }
.tk-light checkbutton check:checked { background-image: linear-gradient(135deg, #19c3d8, #4fd67f); border-color: transparent; }
.tk-light .task-row button.edit, .tk-light .task-row button.del { padding: 2px 4px; min-width: 0; }
.tk-light button.edit label, .tk-light button.del label { color: #6f7f9b; }
.tk-light button.edit:hover, .tk-light button.del:hover { background: #dbe4f0; }
.tk-light button.chip { background: #ffffff; border-color: #dbe4f0; }
.tk-light button.chip:checked { background-image: linear-gradient(to right, #19c3d8, #4fd67f); border-color: transparent; }
.tk-light button.chip:checked label { color: #ffffff; }
.tk-light .add-card { background: #ffffff; border-color: #dbe4f0; padding: 8px; box-shadow: none; }
.tk-light button.ok label { color: #3b2a00; }
.tk-light entry { background: #ffffff; color: #000000; border-color: #dbe4f0; }
.tk-light entry:focus { border-color: #19c3d8; }
.tk-light .tbox { background: #ffffff; }
.tk-light .tnum, .tk-light button.arrow, .tk-light button.ampm { background: #eef3fa; border-color: #dbe4f0; }
.tk-light button.arrow label, .tk-light button.ampm label { color: #6f7f9b; }
.tk-light .tnum-off, .tk-light .tcolon-off { color: #6f7f9b; }
.tk-light button.ampm:checked { background-image: linear-gradient(to right, #ffc933, #ff9f43); }
.tk-light button.ampm:checked label { color: #3b2a00; }
.tk-light popover, .tk-light calendar { background: #ffffff; color: #1d2a44; }
.tk-light calendar:selected { background: #19c3d8; color: #ffffff; border-radius: 6px; }
.tk-light button.ghost label { color: #6f7f9b; }
.tk-light scrollbar, .tk-light scrollbar trough { background: transparent; border: none; }
.tk-light scrollbar slider { background: #6f7f9b; min-width: 6px; border-radius: 4px; }

.home-title { font-size: 26px; font-weight: 900; color: #ffffff; }
.home-sub { font-size: 13px; font-weight: 600; color: #a9bbe0; }
.home-clock { font-size: 46px; font-weight: 900; color: #ffe08a; padding: 8px 24px; background: rgba(10,16,38,.38); border-radius: 24px; border: 1px solid rgba(255,255,255,.16); }
.pill { background: rgba(255,255,255,.09); border-radius: 14px; padding: 6px 14px; color: #e9eefc; font-weight: 800; font-size: 13px; border: 1px solid rgba(255,255,255,.12); }
.next-task { background: linear-gradient(to right, rgba(255,201,51,.22), rgba(255,159,67,.10)); border: 1px solid rgba(255,201,51,.45); border-radius: 16px; padding: 10px 16px; color: #ffe08a; font-weight: 800; font-size: 14px; }
.menu-card { background: rgba(8,13,34,.42); border: 1px solid rgba(255,255,255,.10); border-radius: 18px; padding: 10px 8px; }
.menu-now { background: rgba(255,201,51,.14); border: 1px solid rgba(255,201,51,.45); border-radius: 16px; padding: 4px; }
button.menu-row { border-radius: 12px; padding: 6px 8px; border: none; background: transparent; background-image: none; box-shadow: none; min-height: 34px; }
button.menu-row label { color: #eef2ff; font-weight: 800; font-size: 13px; }
button.menu-row:hover, button.menu-row:focus { background: rgba(255,255,255,.11); }
button.menu-row:active { background: rgba(255,255,255,.18); }
button.menu-row .badge { font-size: 15px; font-weight: 900; border-radius: 10px; }
button.menu-row .badge.b-yellow { color: #3b2a00; }
button.menu-foot { border-radius: 12px; padding: 6px 8px; background: rgba(8,13,34,.30); background-image: none; border: 1px solid rgba(255,255,255,.10); box-shadow: none; }
button.menu-foot label { color: #b9c8ea; font-weight: 800; font-size: 12px; }
button.menu-foot:hover { background: rgba(255,255,255,.12); }
button.menu-leave label { color: #ffb3b3; }
button.menu-leave:hover { background: rgba(255,107,107,.28); }
button.home-x { border-radius: 14px; padding: 4px 10px; background: rgba(255,255,255,.10); background-image: none; border: none; color: #d6def5; box-shadow: none; font-weight: 900; }
button.home-x:hover { background: rgba(255,107,107,.45); color: #fff; }
menuitem:disabled { background: transparent; }
menuitem:disabled label { color: #8ea3c4; font-size: 11px; font-weight: 900; letter-spacing: 1px; }
.sec-title { font-size: 12px; font-weight: 900; color: #8fb0e8; padding: 0 8px 4px 8px; }
.bro-card { background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.16); border-radius: 18px; padding: 10px; }
.bro-name { font-size: 14px; font-weight: 900; color: #ffffff; }
button.sw { min-width: 38px; min-height: 38px; border-radius: 50%; padding: 0; border: 3px solid #fff; box-shadow: 0 2px 6px rgba(0,0,0,.25); background-image: none; }
button.sw:checked { border-color: #19c3d8; box-shadow: 0 0 0 3px rgba(25,195,216,.35); }
button.sw-white { background: #f6f9fc; } button.sw-sky { background: #8fd3ff; } button.sw-pink { background: #ffb3cf; } button.sw-lavender { background: #c9b6ff; }
button.sw-mint { background: #a8f0cf; } button.sw-peach { background: #ffcba4; } button.sw-steel { background: #b5bcc8; } button.sw-night { background: #4a5166; }
.alarm-card { background-image: linear-gradient(135deg, #1b2450, #123a58); border-radius: 30px; border: 3px solid rgba(255,201,51,.75); padding: 26px 34px 24px 34px; }
.alarm-pill { background-image: linear-gradient(to right, #ffd23f, #ff9f43); color: #3b2a00; font-weight: 900; font-size: 13px; border-radius: 12px; padding: 3px 16px; }
.alarm-name { font-size: 38px; font-weight: 900; color: #ffffff; }
.alarm-time { font-size: 16px; font-weight: 800; color: #ffe08a; }
.alarm-line { font-size: 14px; font-weight: 600; color: #a9bbe0; }
button.a-done { border-radius: 16px; padding: 12px 28px; background-image: linear-gradient(135deg, #4fd67f, #1fa65c); border: none; color: #fff; font-weight: 900; font-size: 15px; box-shadow: 0 4px 12px rgba(0,0,0,.35); }
button.a-snooze { border-radius: 16px; padding: 12px 24px; background-image: linear-gradient(135deg, #ffd23f, #ff9f43); border: none; color: #3b2a00; font-weight: 900; font-size: 15px; box-shadow: 0 4px 12px rgba(0,0,0,.35); }
button.a-ok { border-radius: 16px; padding: 12px 22px; background: rgba(255,255,255,.08); background-image: none; border: 2px solid rgba(255,255,255,.25); color: #d6def5; font-weight: 800; font-size: 14px; box-shadow: none; }
button.a-ok:hover { background: rgba(255,255,255,.18); }
.cmd-entry { border-radius: 16px; padding: 10px 16px; border: 2px solid #dbe4f0; background: #ffffff; color: #000000; caret-color: #000000; font-size: 15px; font-weight: 700; min-height: 26px; }
.cmd-entry:focus { border-color: #ffd23f; background: #ffffff; }
button.cmd-go { border-radius: 16px; padding: 10px 22px; background-image: linear-gradient(to right, #ffd23f, #ff9f43); border: none; color: #3b2a00; font-weight: 900; font-size: 15px; box-shadow: 0 3px 8px rgba(0,0,0,.35); }
button.cmd-go:disabled { background-image: none; background-color: #34415f; color: #7f8cab; box-shadow: none; }
button.cmd-go:disabled label { color: #7f8cab; }
button.cmd-mini { border-radius: 11px; padding: 3px 12px; font-size: 13px; min-height: 24px; box-shadow: none; }
.friend-name { font-size: 15px; font-weight: 900; color: #fff; }
.friend-state { font-size: 12px; }
progressbar.cmd-bar trough { min-height: 14px; border-radius: 8px; background: rgba(255,255,255,.14); background-image: none; border: none; }
progressbar.cmd-bar progress { min-height: 14px; border-radius: 8px; background-image: linear-gradient(to right, #ffd23f, #ff9f43); border: none; }
progressbar.cmd-bar text { color: #fff; font-size: 14px; font-weight: 900; }
separator.cmd-sep { background: rgba(255,255,255,.18); min-height: 1px; }
scrolledwindow.friends scrollbar { background: transparent; border: none; }
scrolledwindow.friends scrollbar slider { min-width: 6px; border-radius: 4px; background: rgba(255,255,255,.28); }
button.cmd-chip { border-radius: 14px; padding: 4px 12px; background: rgba(255,255,255,.09); background-image: none; border: 1px solid rgba(255,255,255,.16); color: #c9d6f2; font-size: 12px; font-weight: 700; box-shadow: none; }
button.cmd-chip:hover { background: rgba(255,255,255,.2); color: #fff; }
.res-point { color: #eaf1ff; font-size: 14px; font-weight: 600; }
.pill-sky { background: rgba(0,0,30,.38); border: 1px solid rgba(255,255,255,.25); }
.pray-row { color: #dfe8ff; font-size: 17px; font-weight: 700; }
.pray-next { color: #ffd23f; font-size: 19px; font-weight: 900; }
menu, .cube-menu { background: #1c2540; border-radius: 16px; padding: 8px; border: 2px solid #2f3d66; color: #fff; }
menuitem { border-radius: 11px; padding: 7px 10px; color: #e9eefc; }
menuitem:hover { background-image: linear-gradient(to right, #2b3a66, #34508a); }
menuitem label { color: #e9eefc; font-weight: 700; font-size: 14px; }
menu separator { background: #35446e; min-height: 2px; margin: 6px 10px; }
.badge { border-radius: 9px; min-width: 26px; min-height: 26px; color: #fff; font-weight: 900; font-size: 13px; }
.b-cyan { background-image: linear-gradient(135deg, #19c3d8, #1a8fd8); }
.b-blue { background-image: linear-gradient(135deg, #4b8bff, #7a5cff); }
.b-green { background-image: linear-gradient(135deg, #4fd67f, #1fa65c); }
.b-yellow { background-image: linear-gradient(135deg, #ffd23f, #ff9f43); color: #3b2a00; }
.b-pink { background-image: linear-gradient(135deg, #ff7aa0, #e5483a); }
.b-gray { background-image: linear-gradient(135deg, #8e9bb5, #5a6a86); }
.b-red { background-image: linear-gradient(135deg, #ff6b6b, #c0392b); }

.cube-win.settings { background-image: none; background-color: #111935; }
.settings .page-title, .settings .card-title, .settings .row-label { color: #eef2ff; }
.settings .page-sub, .settings .card-sub { color: #93a5d1; }
.settings .card { background: #1b2548; border-color: #2b3866; }
.settings .hour { background: #151e3e; border: 1px solid #2b3866; border-radius: 12px; padding: 8px 2px; }
.settings .hour-now { border-color: #19c3d8; background: rgba(25,195,216,.14); }
.settings .hour-time { color: #93a5d1; font-size: 12px; font-weight: 800; }
.settings .hour-sign { color: #ffe08a; font-size: 20px; }
.settings .hour-temp { color: #ffffff; font-size: 17px; font-weight: 900; }
.settings .hour-rain { color: #7ee8f5; font-size: 11px; font-weight: 700; }
.settings .bro-title { color: #ffffff; font-size: 19px; font-weight: 900; }
.settings .tile-set { background: #151e3e; border-color: #2b3866; }
.settings .setrow:hover { background: #222d56; }
.settings .card .setrow + .setrow { border-top-color: #2b3866; }
.settings entry { background: #0e1531; border-color: #34437a; color: #ffffff; caret-color: #ffffff; }
.settings entry:focus { border-color: #19c3d8; }
.settings combobox button.combo { background: #0e1531; border-color: #34437a; color: #ffffff; }
.settings combobox button.combo label, .settings combobox button.combo arrow { color: #ffffff; }
.settings button.chip { background: #232f5b; border-color: #34437a; color: #dbe4ff; }
.settings button.chip label { color: #dbe4ff; }
.settings button.chip:hover { border-color: #19c3d8; }
.settings button.chip:checked { background-image: linear-gradient(to right, #19c3d8, #2fb985); border-color: transparent; }
.settings button.chip:checked label { color: #ffffff; }
.settings button.try { background-image: none; background-color: rgba(25,195,216,.14); border-color: #1f7f96; }
.settings button.try label { color: #7ee8f5; }
.settings button.try:hover { background-color: rgba(25,195,216,.28); }
.settings button.ghost { border-color: #34437a; }
.settings button.ghost label { color: #b9c8ea; }
.settings button.ghost:hover { background: #232f5b; }
.settings .val { background: rgba(25,195,216,.16); color: #7ee8f5; }
.settings .val-off { background: #232f5b; color: #6f7fae; }
.settings scale trough { background: #34437a; }
.settings scale:disabled highlight { background-color: #56648f; }
.settings scale:disabled slider { border-color: #56648f; }
.settings switch { background: #34437a; }
.settings switch:checked { background-image: linear-gradient(to right, #19c3d8, #4fd67f); }
.settings scrollbar, .settings scrollbar trough { background: transparent; }
.settings scrollbar slider { background: #4b5a8f; }
"""
_css_done = False
def install_css():
    global _css_done
    if _css_done: return
    p = Gtk.CssProvider(); p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    _css_done = True

def rtl():
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)

# ------------------------------------------------------------------ right-click menu
# icons that no font has: drawn here, white on the badge's colour, the same on every computer
ICONS = dict(mosque='<path d="M12 1.6l.9 1.6-.9 1.2-.9-1.2z"/><path d="M11.6 4h.8v2.2h-.8z"/><path d="M12 5.6c3.6 1.8 5.6 3.7 5.6 6.1 0 .8-.2 1.4-.5 2H6.9c-.3-.6-.5-1.2-.5-2 0-2.4 2-4.3 5.6-6.1z"/>'
                    '<path d="M6 14.4h12V22h-3.9v-3.2a2.1 2.3 0 0 0-4.2 0V22H6z"/><path d="M2 9.2l1.4-2.6 1.4 2.6V22H2z"/><path d="M19.2 9.2l1.4-2.6L22 9.2V22h-2.8z"/>')

def menu_badge(glyph, color, size):
    """The little coloured square before a menu entry: a letter-like sign, or one of the drawn ICONS."""
    if glyph not in ICONS:
        b = Gtk.Label(label=glyph)
    else:
        handle = Rsvg.Handle.new_from_data(('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="#ffffff">%s</svg>' % ICONS[glyph]).encode())
        def draw(w, cr):
            side = size * .66; r = Rsvg.Rectangle(); r.x = (w.get_allocated_width() - side) / 2; r.y = (w.get_allocated_height() - side) / 2; r.width = r.height = side
            style = w.get_style_context(); W, H = w.get_allocated_width(), w.get_allocated_height()
            Gtk.render_background(style, cr, 0, 0, W, H); handle.render_document(cr, r)
        b = Gtk.DrawingArea(); b.connect("draw", draw)
    b.get_style_context().add_class("badge"); b.get_style_context().add_class("b-" + color); b.set_size_request(size, size)
    return b

def build_menu(items):
    """items: list of (glyph, color, label, callback) or None for a separator."""
    install_css()
    m = Gtk.Menu(); m.get_style_context().add_class("cube-menu")
    for it in items:
        if it is None: m.append(Gtk.SeparatorMenuItem()); continue
        if it[0] == "§":
            h = Gtk.MenuItem(label=it[1]) if it[1] else Gtk.SeparatorMenuItem(); h.set_sensitive(False); m.append(h); continue
        glyph, color, label, fn = it
        row = Gtk.Box(spacing=10)
        b = menu_badge(glyph, color, 28)
        t = Gtk.Label(label=label); t.set_xalign(0)
        row.pack_start(b, False, False, 0); row.pack_start(t, True, True, 0)
        mi = Gtk.MenuItem(); mi.add(row); mi.set_size_request(250, -1); mi.connect("activate", lambda _w, f=fn: f())
        m.append(mi)
    m.show_all(); return m

# ------------------------------------------------------------------ settings window
def pass_scroll(widget, ev):
    """Sliders and drop-downs must not change their value when the mouse wheel passes over them: scroll the page instead."""
    sw = widget.get_ancestor(Gtk.ScrolledWindow)
    if sw:
        ok, dx, dy = ev.get_scroll_deltas()
        if not ok: dy = 1 if ev.direction == Gdk.ScrollDirection.DOWN else -1 if ev.direction == Gdk.ScrollDirection.UP else 0
        adj = sw.get_vadjustment(); adj.set_value(max(adj.get_lower(), min(adj.get_upper() - adj.get_page_size(), adj.get_value() + dy * 60)))
    return True
class Banner(Gtk.DrawingArea):
    """The top of the settings' side menu: Cube waving, with the title under him."""
    def __init__(self, cfg=None):
        super().__init__(); self.set_size_request(200, 180); self.cfg = cfg
        self.h = Rsvg.Handle.new_from_data(art.svg("w", "happy", 0, "wave").encode())
        self.rect = Rsvg.Rectangle(); self.rect.x = self.rect.y = 0; self.rect.width = art.VBW; self.rect.height = art.VBH
        self.t = 0.0; GLib.timeout_add(40, self.tick)
    def tick(self):
        self.t += .04
        if not self.get_mapped(): return self.get_realized()
        self.queue_draw(); return True
    def do_draw(self, cr):
        w = self.get_allocated_width()
        s = .27; bob = math.sin(self.t * 2.2) * 2
        cr.save(); cr.translate(w / 2, 112 + bob); cr.scale(s, s); cr.translate(-art.AX, -art.AY); self.h.render_document(cr, self.rect); cr.restore()
        def txt(s_, size, y, alpha=1.0, bold=True):
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic %s %d" % ("Bold" if bold else "", size)))
            lay.set_text(s_, -1); tw, th = lay.get_pixel_size(); cr.set_source_rgba(1, 1, 1, alpha); cr.move_to((w - tw) / 2, y); PangoCairo.show_layout(cr, lay)
        txt("إعدادات " + CUBE, 15, 122); txt("كل تغيير بيتحفظ لوحده", 9, 154, .6, False)

def right_to_left(w):
    """Arabic pages: every row runs from the right. (GTK mirrors a label's alignment with its direction.)"""
    w.set_direction(Gtk.TextDirection.RTL)
    if isinstance(w, Gtk.Label) and w.get_xalign() in (0.0, 1.0): w.set_xalign(0.0)
    if isinstance(w, Gtk.Container): w.forall(lambda child, *_: right_to_left(child), None)

def card(title, sub=None, glyph=None, color="cyan"):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); box.get_style_context().add_class("card"); box.get_style_context().add_class("card-" + color); box.title = title
    hd = Gtk.Box(spacing=14); box.pack_start(hd, False, False, 0)
    if glyph:
        b = Gtk.Label(label=glyph); b.get_style_context().add_class("badge"); b.get_style_context().add_class("b-" + color); b.get_style_context().add_class("badge-l")
        b.set_size_request(34, 34); b.set_valign(Gtk.Align.CENTER); hd.pack_start(b, False, False, 0)
    tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); hd.pack_start(tb, True, True, 0)
    t = Gtk.Label(label=title); t.set_xalign(0); t.get_style_context().add_class("card-title"); tb.pack_start(t, False, False, 0)
    if sub:
        s = Gtk.Label(label=sub); s.set_xalign(0); s.set_line_wrap(True); s.get_style_context().add_class("card-sub"); tb.pack_start(s, False, False, 0)
    return box

# the settings pages: (key, label, sign, line under the title, rows). A row is one card across the page,
# or two columns of cards; the first column is the right one.
LAYOUT = (("talk", "التذكير والكلام", "❝", "بفكّرك بإيه، وكل قد إيه.",
           ("التذكيرات", (("الرغي",), ("إجازتي",)))),
          ("day", "الصلاة", "☪", "المواقيت والأذان ورمضان.",
           ((("مواقيت الصلاة", "رمضان والمناسبات"), ("صوت الأذان",)),)),
          ("weather", "الطقس", "☀", "الجو بره عامل إيه.", ("الطقس", "كل ساعتين")),
          ("me", "الشكل والاسم", "✦", "أنا وانت.",
           ((("إنت وحجمي",), ("اسمي",)), (("شكلي",), ("خلفية القايمة",)))),
          ("family", "عيلة كيوب", "☻", "إخواتي: أساميهم وشكلهم.", ((("أخويا الكبير",), ("أخويا الصغير",)),)),
          ("system", "الجهاز", "◉", "إزاي أتصرّف مع الكمبيوتر.",
           ((("القرآن ومشاركة الشاشة",), ("بحس بالكمبيوتر",)), (("اختصار الكيبورد",), ("التحديثات",)))))

class WeatherView(Gtk.DrawingArea):
    """The sky as the menu shows it now, with the temperature in words."""
    def __init__(self, weather):
        super().__init__(); self.weather = weather; self.t = 0.0; self.set_size_request(-1, 150); GLib.timeout_add(60, self.tick)
    def tick(self):
        self.t += .06
        if not self.get_mapped(): return self.get_realized()
        self.queue_draw(); return True
    def do_draw(self, cr):
        import cube_weather as wx
        W, H = self.get_allocated_width(), self.get_allocated_height(); w = self.weather(); r = 16
        cr.new_sub_path(); cr.arc(W - r, r, r, -math.pi / 2, 0); cr.arc(W - r, H - r, r, 0, math.pi / 2); cr.arc(r, H - r, r, math.pi / 2, math.pi); cr.arc(r, r, r, math.pi, 1.5 * math.pi); cr.close_path(); cr.clip()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .09, .12, .25); g.add_color_stop_rgb(1, .08, .36, .48); cr.set_source(g); cr.paint()
        cr.save(); wx.scene(cr, W, H, w, self.t); cr.restore()
        lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 20"))
        lay.set_text("%s° · %s" % (ar(w["temp"]), wx.TEXT[w["kind"]]) if w else "الطقس لسه ماوصلش", -1); tw, th = lay.get_pixel_size()
        cr.set_source_rgba(0, 0, 0, .35); cr.rectangle(0, H - th - 24, W, th + 24); cr.fill()
        cr.set_source_rgb(1, 1, 1); cr.move_to(W - tw - 18, H - th - 12); PangoCairo.show_layout(cr, lay)

HOUR_SIGNS = dict(clear="☀", partly="⛅", cloudy="☁", fog="≋", drizzle="☂", rain="☂", snow="❄", storm="⚡")

class HourGrid(Gtk.Grid):
    """The next 24 hours in steps of two, six to a line, read from the right. Filled again when a newer reading arrives."""
    def __init__(self, weather):
        super().__init__(column_spacing=8, row_spacing=8, column_homogeneous=True); self.weather = weather; self.stamp = -1
        self.set_direction(Gtk.TextDirection.RTL); self.fill(); GLib.timeout_add_seconds(2, self.tick)
    def tick(self):
        if self.get_toplevel() is self: return False             # the window has gone
        self.fill(); return True
    def fill(self):
        w = self.weather(); hours = (w or {}).get("hours") or []; stamp = (w or {}).get("at", 0) if hours else 0
        if stamp == self.stamp: return
        self.stamp = stamp
        for child in self.get_children(): child.destroy()
        def label(text, style):
            l = Gtk.Label(label=text); l.get_style_context().add_class(style); return l
        if not hours: self.attach(label("لسه بجيب التوقعات.. (لازم «اعرض الطقس» والنت)", "card-sub"), 0, 0, 1, 1)
        for i, h in enumerate(hours[::2]):
            rain = max(x["rain"] for x in hours[i * 2:i * 2 + 2])        # the wetter of the two hours
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); box.get_style_context().add_class("hour")
            if i == 0: box.get_style_context().add_class("hour-now")
            sign = "☾" if h["kind"] == "clear" and not h["day"] else HOUR_SIGNS[h["kind"]]
            box.pack_start(label("دلوقتي" if i == 0 else "%s %s" % (ar(h["hour"] % 12 or 12), "ص" if h["hour"] < 12 else "م"), "hour-time"), False, False, 0)
            box.pack_start(label(sign, "hour-sign"), False, False, 0)
            box.pack_start(label(ar(h["temp"]) + "°", "hour-temp"), False, False, 0)
            box.pack_start(label("مطر %s٪" % ar(rain) if rain >= 10 else " ", "hour-rain"), False, False, 0)
            box.set_direction(Gtk.TextDirection.RTL); self.attach(box, i % 6, i // 6, 1, 1)
        self.show_all()

class StylePortrait(Gtk.DrawingArea):
    """A still picture of one of the family in his current look; drawn again when the look changes."""
    def __init__(self, style, size=1.0):
        super().__init__(); self.style, self.size = style, size; self.cache = None
        self.set_size_request(170, 190); GLib.timeout_add(500, self.tick)
    def tick(self):
        if not self.get_mapped(): return self.get_realized()
        self.queue_draw(); return True
    def picture(self):
        look = tuple(sorted(self.style().items()))
        if not self.cache or self.cache[0] != look:
            saved = dict(art.STYLE), art.HEAD["w"]
            art.STYLE.update({k: v for k, v in look if k in art.STYLE}); art.HEAD["w"] = art.COLORS.get(art.STYLE["color"], art.COLORS["white"])
            try: svg = art.svg("w", "happy", 0, "wave")
            finally: art.STYLE.update(saved[0]); art.HEAD["w"] = saved[1]
            handle = Rsvg.Handle.new_from_data(svg.encode()); r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = art.VBW; r.height = art.VBH
            # the drawing has wide empty margins: find the robot in it, so he fills the picture
            w, h = int(art.VBW), int(art.VBH); probe = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); handle.render_document(cairo.Context(probe), r); probe.flush()
            data = bytes(probe.get_data()); stride = probe.get_stride(); alpha = 3 if sys.byteorder == "little" else 0
            rows = [y for y in range(h) if any(data[y * stride + alpha:y * stride + w * 4:4])]
            cols = [x for x in range(w) if any(data[x * 4 + alpha::stride])]
            box = (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1) if rows else (0, 0, w, h)
            self.cache = look, handle, r, box
        return self.cache[1:]
    def do_draw(self, cr):
        handle, r, (x0, y0, x1, y1) = self.picture(); W, H = self.get_allocated_width(), self.get_allocated_height()
        k = min(W / (x1 - x0), (H - 8) / (y1 - y0)) * self.size
        cr.set_source_rgba(0, 0, 0, .25); cr.save(); cr.translate(W / 2, H - 6); cr.scale(1, .16); cr.arc(0, 0, 48 * self.size, 0, math.tau); cr.fill(); cr.restore()
        cr.translate((W - (x1 - x0) * k) / 2 - x0 * k, H - 6 - y1 * k); cr.scale(k, k); handle.render_document(cr, r)

class SettingsWindow(Gtk.Window):
    def __init__(self, cfg, on_change, on_preview=None, on_style=None, weather=None):
        install_css()
        super().__init__(title="إعدادات " + CUBE); self.cfg, self.on_change, self.on_preview = cfg, on_change, on_preview
        self.set_default_size(980, 660); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("cube-win"); self.get_style_context().add_class("settings")
        self._save_id = 0; self.widgets = {}
        outer = Gtk.Box(); self.add(outer)                                   # the pages, and the side menu on the right
        stack = Gtk.Stack(); stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); stack.set_transition_duration(150); outer.pack_start(stack, True, True, 0)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); side.get_style_context().add_class("side"); outer.pack_start(side, False, False, 0)
        side.pack_start(Banner(cfg), False, False, 0)
        tab0 = [None]; self.tab_buttons = {}
        def page(key, label, glyph):
            sc_ = Gtk.ScrolledWindow(); sc_.set_overlay_scrolling(False); sc_.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            bd = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); bd.set_border_width(18); sc_.add(bd); stack.add_named(sc_, key)
            rb = Gtk.RadioButton.new_from_widget(tab0[0]); tab0[0] = tab0[0] or rb
            rb.set_mode(False); rb.get_style_context().add_class("tab")
            row = Gtk.Box(spacing=10); row.set_direction(Gtk.TextDirection.RTL)
            g = Gtk.Label(label=glyph); g.set_size_request(22, -1); l = Gtk.Label(label=label); l.set_direction(Gtk.TextDirection.RTL); l.set_xalign(1.0)
            row.pack_start(g, False, False, 0); row.pack_start(l, True, True, 0); rb.add(row)
            rb.connect("toggled", lambda w, k=key: w.get_active() and stack.set_visible_child_name(k)); side.pack_start(rb, False, False, 0); self.tab_buttons[key] = rb
            return bd
        body = Gtk.Box()                      # the cards wait here until they are placed in their tabs (LAYOUT)

        c = card("الرغي", "كل شوية هكلمك بكلمتين، ومابينهم هلف وأجري وأتنطط.", "❝", "cyan"); body.pack_start(c, False, False, 0)
        self.switch_row(c, "أرغي معاك", "chat_on")
        self.slider_row(c, "أرغي", "chat_min", 1, 30, 1, lambda v: dur(v), dep="chat_on")
        h = Gtk.Label(label="كل ما الرقم يكبر.. بسكت أكتر."); h.set_xalign(0); h.get_style_context().add_class("card-sub")
        tb_ = Gtk.Button(label="جرّب كلامي دلوقتي"); tb_.get_style_context().add_class("try"); tb_.connect("clicked", lambda *_: self.on_preview and self.on_preview("talk"))
        rw = Gtk.Box(spacing=10); rw.pack_start(h, True, True, 0); rw.pack_start(tb_, False, False, 0); c.pack_start(rw, False, False, 0)

        c = card("التذكيرات", "كل واحد بيتذكّر لوحده، وأنا اللي بزعّق.", "◆", "blue"); body.pack_start(c, False, False, 0)
        tiles = Gtk.Box(spacing=10, homogeneous=True); tiles.set_direction(Gtk.TextDirection.RTL); c.pack_start(tiles, False, False, 0)
        for key, label in (("water", "أشربك مية"), ("stand", "أقوّمك من الكرسي"), ("eyes", "أريّحلك عينيك")):
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); tile.get_style_context().add_class("tile-set"); tiles.pack_start(tile, True, True, 0)
            self.switch_row(tile, label, key + "_on")
            self.slider_row(tile, "كل", key + "_min", 5, 180, 5, lambda v: dur(v), dep=key + "_on")
        tb2 = Gtk.Button(label="جرّب تذكير المية"); tb2.get_style_context().add_class("try"); tb2.connect("clicked", lambda *_: self.on_preview and self.on_preview("water")); tb2.set_halign(Gtk.Align.START)
        c.pack_start(tb2, False, False, 0)

        c = card("إنت وحجمي", "حجمي واسمك وبكلّمك إزاي.", "✦", "pink"); body.pack_start(c, False, False, 0)
        self.slider_row(c, "حجمي", "scale", 0.30, 0.80, 0.02, lambda v: ar(int(round(v / 0.42 * 100))) + "٪", digits=2)
        row = Gtk.Box(spacing=10); l = Gtk.Label(label="اسمك"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        e = Gtk.Entry(); e.set_text(cfg["name"]); e.connect("changed", lambda w: self.set("name", w.get_text() or "يا باشا")); row.pack_start(e, True, True, 0)
        c.pack_start(row, False, False, 0)
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="بكلّمك ك"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        r1 = Gtk.RadioButton.new_with_label(None, "راجل"); r2 = Gtk.RadioButton.new_with_label_from_widget(r1, "ست")
        for r in (r1, r2): r.set_mode(False); r.get_style_context().add_class("chip"); row.pack_start(r, False, False, 0)
        (r2 if cfg["female"] else r1).set_active(True); r2.connect("toggled", lambda w: self.set("female", w.get_active()))
        c.pack_start(row, False, False, 0)

        import cube_prayer as pr_
        c = card("مواقيت الصلاة", "بحسبها من مدينتك (من توقيت جهازك) وبفكّرك قبل الصلاة.", "☪", "green"); body.pack_start(c, False, False, 0)
        self.switch_row(c, "فكّرني بالصلاة", "prayer_on")
        self.slider_row(c, "قبلها بـ", "prayer_before", 1, 30, 1, lambda v: ar(v) + " دقيقة", dep="prayer_on")
        self.switch_row(c, "نبّهني وقت الأذان نفسه كمان", "prayer_at_on")
        times = c
        c = card("صوت الأذان", "اختار المؤذّن، أو ضيف ملف من عندك.", "♫", "green"); body.pack_start(c, False, False, 0)
        import cube_sound as snd_
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="صوت الأذان"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        ac = Gtk.ComboBoxText(); ac.connect("scroll-event", pass_scroll); row.pack_start(ac, True, True, 0)
        def fill_adhans(select=None):
            ac.remove_all(); ac.append("", "جرس هادي (من غير أذان)")
            for nm, p in snd_.list_adhans(): ac.append(p, nm)
            cur = select if select is not None else cfg["adhan_file"]
            if cur and not ac.set_active_id(cur): ac.append(cur, os.path.basename(cur)); ac.set_active_id(cur)
            elif not cur: ac.set_active_id("")
        fill_adhans(); ac.connect("changed", lambda w: self.set("adhan_file", w.get_active_id() or ""))
        tr = Gtk.Button(label="جرّبه"); tr.get_style_context().add_class("try"); tr.connect("clicked", lambda *_: self.on_preview and self.on_preview("adhan")); row.pack_start(tr, False, False, 0)
        c.pack_start(row, False, False, 0)
        row = Gtk.Box(spacing=8)
        def add_file(*_):
            dlg = Gtk.FileChooserDialog(title="اختار ملف الأذان", parent=self, action=Gtk.FileChooserAction.OPEN)
            dlg.add_buttons("إلغاء", Gtk.ResponseType.CANCEL, "ضيف", Gtk.ResponseType.OK)
            flt = Gtk.FileFilter(); flt.set_name("ملفات صوت"); [flt.add_mime_type(m) for m in ("audio/mpeg", "audio/x-wav", "audio/ogg", "audio/mp4", "audio/flac")]; dlg.add_filter(flt)
            if dlg.run() == Gtk.ResponseType.OK:
                try: p = snd_.import_adhan(dlg.get_filename()); fill_adhans(p); self.set("adhan_file", p)
                except OSError as e: self.sc_msg.set_text("معرفتش أنسخ الملف: %s" % e)
            dlg.destroy()
        ab = Gtk.Button(label="ضيف ملف أذان من جهازك"); ab.get_style_context().add_class("chip"); ab.connect("clicked", add_file); row.pack_start(ab, True, True, 0)
        fo = Gtk.Button(label="افتح فولدر الأذان"); fo.get_style_context().add_class("ghost"); os.makedirs(snd_.ADHAN_DIR, exist_ok=True)
        fo.connect("clicked", lambda *_: Gio.AppInfo.launch_default_for_uri("file://" + snd_.ADHAN_DIR, None)); row.pack_start(fo, False, False, 0)
        c.pack_start(row, False, False, 0)
        hl = Gtk.Label(label="دوّر على المؤذّن اللي عايزه، نزّل الملف من مصدر مسموح، وضيفه هنا:"); hl.set_xalign(0); hl.set_line_wrap(True); hl.get_style_context().add_class("card-sub"); c.pack_start(hl, False, False, 0)
        rf = Gtk.FlowBox(); rf.set_selection_mode(Gtk.SelectionMode.NONE); rf.set_max_children_per_line(2); rf.set_homogeneous(True); rf.set_column_spacing(6); rf.set_row_spacing(6); c.pack_start(rf, False, False, 0)
        for nm in ("الشيخ محمد رفعت", "نصر الدين طوبار", "عبد الباسط عبد الصمد", "الشيخ النقشبندي", "الشيخ الحصري", "أذان الحرم المكي", "أذان المسجد النبوي", "مشاري العفاسي", "أذان الأزهر"):
            cb_ = Gtk.Button(label=nm); cb_.get_style_context().add_class("chip"); cb_.get_style_context().add_class("chip-s")
            cb_.connect("clicked", lambda _w, n=nm: Gio.AppInfo.launch_default_for_uri("https://www.google.com/search?q=" + __import__("urllib.parse").parse.quote_plus("أذان " + n + " mp3"), None)); rf.add(cb_)
        c = times
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="المدينة"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        cb = Gtk.ComboBoxText(); cb.connect("scroll-event", pass_scroll); cb.append("auto", "تلقائي (من توقيت الجهاز: %s)" % (pr_.TZ_CITY.get(pr_.system_timezone()) or "مش معروف"))
        for nm in pr_.CITIES: cb.append(nm, nm)
        cb.set_active_id(cfg["city"] if cfg["city"] in pr_.CITIES else "auto"); cb.connect("changed", lambda w: self.set("city", w.get_active_id() or "auto")); row.pack_start(cb, True, True, 0); c.pack_start(row, False, False, 0)
        self.slider_row(c, "تعديل التاريخ الهجري", "hijri_adjust", -2, 2, 1, lambda v: ("+" if v > 0 else "") + ar(v) + " يوم")
        n_ = Gtk.Label(label="الحساب بالمعادلات الفلكية (طريقة الهيئة المصرية للمصريين) ودقته تقريباً ±٢ دقيقة، والتقويم الرسمي هو المرجع."); n_.set_xalign(0); n_.set_line_wrap(True); n_.get_style_context().add_class("card-sub"); c.pack_start(n_, False, False, 0)
        c = card("الطقس", "خلفية متحرّكة في القايمة، وسحابة مطر فوق راسي لو بتمطّر.", "☀", "cyan"); body.pack_start(c, False, False, 0)
        self.switch_row(c, "اعرض الطقس", "weather_on")
        n_ = Gtk.Label(label="بيتبعت لخدمة Open-Meteo المجانية إحداثيات مدينتك بس (من غير اسمك أو أي بيانات)."); n_.set_xalign(0); n_.set_line_wrap(True); n_.get_style_context().add_class("card-sub"); c.pack_start(n_, False, False, 0)
        c.pack_start(WeatherView(weather or (lambda: None)), False, False, 0)
        go_ = Gtk.Button(label="غيّر المدينة (من صفحة الصلاة)"); go_.get_style_context().add_class("chip"); go_.set_halign(Gtk.Align.END)
        go_.connect("clicked", lambda *_: self.tab_buttons["day"].set_active(True)); c.pack_start(go_, False, False, 0)
        c = card("كل ساعتين", "الـ٢٤ ساعة الجاية: الحرارة، ونسبة المطر لو فيه.", "◔", "cyan"); body.pack_start(c, False, False, 0)
        c.pack_start(HourGrid(weather or (lambda: None)), False, False, 0)
        c = card("رمضان والمناسبات", "في رمضان مفيش تذكير مية وإنت صايم، وبعدّ معاك للإفطار وأصحّيك للسحور.", "☪", "green"); body.pack_start(c, False, False, 0)
        row = Gtk.Box(spacing=8); row.get_style_context().add_class("setrow"); l = Gtk.Label(label="وضع رمضان"); l.set_xalign(0); l.get_style_context().add_class("row-label"); row.pack_start(l, True, True, 0)
        first = None
        for value, label in (("auto", "لوحده"), ("on", "شغّال"), ("off", "مقفول")):
            rb = Gtk.RadioButton.new_with_label_from_widget(first, label); first = first or rb
            rb.set_mode(False); rb.get_style_context().add_class("chip"); rb.get_style_context().add_class("chip-s"); rb.set_active(self.cfg["ramadan_mode"] == value)
            rb.connect("toggled", lambda w, v=value: w.get_active() and self.set("ramadan_mode", v)); row.pack_start(rb, False, False, 0)
        c.pack_start(row, False, False, 0)
        self.slider_row(c, "منبّه السحور قبل الفجر بـ", "suhoor_min", 0, 90, 5, lambda v: "مقفول" if not v else ar(v) + " دقيقة")
        self.switch_row(c, "ألبس للمناسبات (رمضان والعيد)", "season_on")
        self.switch_row(c, "أنعس لما تسهر", "late_on")
        self.slider_row(c, "السهر يبدأ الساعة", "late_hour", 20, 23, 1, lambda v: ar(v - 12) + " بالليل", dep="late_on")
        c = card("القرآن ومشاركة الشاشة", "ألبس السماعة وأقعد في الركن وإنت بتسمع قرآن، وأختفي وإنت بتعرض شاشتك.", "♫", "cyan"); body.pack_start(c, False, False, 0)
        self.switch_row(c, "السماعة لما تسمع قرآن", "quran_on")
        self.switch_row(c, "أختفي وإنت بتشارك الشاشة", "hide_share_on")
        self.switch_row(c, "أختفي لما حاجة تملا الشاشة", "hide_full_on")
        c = card("بحس بالكمبيوتر", "بعرف إن المايك أو الكاميرا شغالين من غير ما أسمع ولا أشوف حاجة.", "◉", "blue"); body.pack_start(c, False, False, 0)
        self.switch_row(c, "أسكت لما المايك أو الكاميرا يشتغلوا", "call_on")
        self.switch_row(c, "أنبّهك لما البطارية تقرب تخلص", "battery_on")
        self.switch_row(c, "أقولك لو النت فصل", "net_on")
        c = card("خلفية القايمة", "حط صورتك المفضّلة ورا القايمة.", "▣", "blue"); body.pack_start(c, False, False, 0)
        bg_msg = Gtk.Label(); bg_msg.set_xalign(0); bg_msg.set_line_wrap(True); bg_msg.get_style_context().add_class("card-sub")
        def bg_state(): bg_msg.set_text("فيه صورة محطوطة. افتح القايمة تشوفها." if cfg["menu_bg"] and os.path.exists(cfg["menu_bg"]) else "دلوقتي الخلفية الأصلية.")
        def pick_bg(*_):
            dlg = Gtk.FileChooserDialog(title="اختار صورة الخلفية", parent=self, action=Gtk.FileChooserAction.OPEN)
            dlg.add_buttons("إلغاء", Gtk.ResponseType.CANCEL, "اختار", Gtk.ResponseType.OK)
            flt = Gtk.FileFilter(); flt.set_name("صور"); flt.add_pixbuf_formats(); dlg.add_filter(flt)
            chosen = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK else None
            dlg.destroy()
            if not chosen: return
            try: self.set("menu_bg", import_menu_bg(chosen)); bg_state()
            except (GLib.Error, OSError): bg_msg.set_text("معرفتش أفتح الصورة دي. جرّب صورة تانية.")
        row = Gtk.Box(spacing=8)
        b1 = Gtk.Button(label="اختار صورة من جهازك"); b1.get_style_context().add_class("chip"); b1.connect("clicked", pick_bg); row.pack_start(b1, True, True, 0)
        b2 = Gtk.Button(label="الخلفية الأصلية"); b2.get_style_context().add_class("ghost"); b2.connect("clicked", lambda *_: (self.set("menu_bg", ""), bg_state())); row.pack_start(b2, False, False, 0)
        c.pack_start(row, False, False, 0); bg_state(); c.pack_start(bg_msg, False, False, 0)
        c = card("اسمي", "غيّر اسمي وأنا ولد ولا بنت.", "☺", "yellow"); body.pack_start(c, False, False, 0)
        row = Gtk.Box(spacing=10); l = Gtk.Label(label="اسمي"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        en = Gtk.Entry(); en.set_text(cfg["cube_name"]); en.set_max_length(14); en.connect("changed", lambda w: self.set("cube_name", w.get_text().strip() or "Cube")); row.pack_start(en, True, True, 0); c.pack_start(row, False, False, 0)
        nf = Gtk.FlowBox(); nf.set_selection_mode(Gtk.SelectionMode.NONE); nf.set_max_children_per_line(4); nf.set_homogeneous(True); nf.set_column_spacing(6); nf.set_row_spacing(6); c.pack_start(nf, False, False, 0)
        for nm in ("Cube", "كيوب", "كيوبة", "لولو", "بيبو", "ميمي", "زيزو", "فوفو", "نونو", "توتو", "سوسو"):
            nb_ = Gtk.Button(label=nm); nb_.get_style_context().add_class("chip"); nb_.get_style_context().add_class("chip-s"); nb_.connect("clicked", lambda _w, n=nm: en.set_text(n)); nf.add(nb_)
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="أنا"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        g1 = Gtk.RadioButton.new_with_label(None, "ولد"); g2 = Gtk.RadioButton.new_with_label_from_widget(g1, "بنت")
        for r in (g1, g2): r.set_mode(False); r.get_style_context().add_class("chip"); row.pack_start(r, False, False, 0)
        (g2 if cfg["cube_female"] else g1).set_active(True)
        def gender(w):
            self.set("cube_female", w.get_active())
            if w.get_active() and cfg["cube_name"] in ("Cube", "كيوب"): en.set_text("كيوبة")
            elif not w.get_active() and cfg["cube_name"] == "كيوبة": en.set_text("Cube")
        g2.connect("toggled", gender); c.pack_start(row, False, False, 0)
        h_ = Gtk.Label(label="الجنس بيغيّر طريقة كلامي عن نفسي (جاهزة، فخورة..). واللبس تختاره من «شكلي»."); h_.set_xalign(0); h_.set_line_wrap(True); h_.get_style_context().add_class("card-sub"); c.pack_start(h_, False, False, 0)
        if on_style:
            c = card("شكلي", "اللون واللبس والنضارة والأنتنة.", "✦", "pink"); body.pack_start(c, False, False, 0)
            b = Gtk.Button(label="غيّر شكلي"); b.get_style_context().add_class("chip"); b.connect("clicked", lambda *_: on_style("main")); c.pack_start(b, False, False, 0)
        for key, title, default, size in (("big", "أخويا الكبير", "Cube-1", 1.0), ("small", "أخويا الصغير", "Cube-2", .78)):
            c = card(title, None, "☻", "cyan"); body.pack_start(c, False, False, 0)
            face = StylePortrait(lambda k=key: family.brother_style(k, cfg), size); face.set_halign(Gtk.Align.CENTER); c.pack_start(face, False, False, 0)
            name = Gtk.Label(label=cfg["bro_%s_name" % key]); name.get_style_context().add_class("bro-title"); c.pack_start(name, False, False, 0)
            row = Gtk.Box(spacing=10); l = Gtk.Label(label="الاسم"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
            e_ = Gtk.Entry(); e_.set_text(cfg["bro_%s_name" % key]); e_.set_max_length(14)
            def renamed(w, k=key, d=default, shown=name): value = w.get_text().strip() or d; shown.set_text(value); self.set("bro_%s_name" % k, value)
            e_.connect("changed", renamed); row.pack_start(e_, True, True, 0); c.pack_start(row, False, False, 0)
            if on_style:
                b = Gtk.Button(label="غيّر شكله"); b.get_style_context().add_class("chip"); b.connect("clicked", lambda _w, k=key: on_style(k)); c.pack_start(b, False, False, 0)
            face.name_label, face.entry = name, e_
        c = card("إجازتي", "في أيام الإجازة مهام الروتين مش بتتضاف.", "☼", "green"); body.pack_start(c, False, False, 0)
        week = Gtk.FlowBox(); week.set_selection_mode(Gtk.SelectionMode.NONE); week.set_max_children_per_line(4); week.set_homogeneous(True); week.set_column_spacing(6); week.set_row_spacing(6); c.pack_start(week, False, False, 0)
        def day_toggled(w, d):
            days = set(cfg["holidays"]); (days.add if w.get_active() else days.discard)(d); self.set("holidays", sorted(days))
        for d, nm in ((5, "السبت"), (6, "الأحد"), (0, "الاتنين"), (1, "التلات"), (2, "الأربع"), (3, "الخميس"), (4, "الجمعة")):
            b = Gtk.ToggleButton(label=nm); b.get_style_context().add_class("chip"); b.get_style_context().add_class("chip-s"); b.set_active(d in cfg["holidays"]); b.connect("toggled", day_toggled, d); week.add(b)
        self.switch_row(c, "ريّحني من «قوم» و«ريّح عينك» في الإجازة", "holiday_quiet")
        import cube_update
        c = card("التحديثات", "نسختك %s. مرة في اليوم بسأل GitHub لو فيه أحدث، ومابنزّلش حاجة لوحدي." % ar(cube_update.VERSION), "⬇", "blue"); body.pack_start(c, False, False, 0)
        self.switch_row(c, "قولّي لما تنزل نسخة جديدة", "update_on")
        c = card("اختصار الكيبورد", "دوس الاختصار من أي مكان وتفتحلك شباك «اطلب من %s»." % CUBE, "⌨", "green"); body.pack_start(c, False, False, 0)
        import cube_shortcut as sc_
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="الاختصار"); l.get_style_context().add_class("row-label"); row.pack_start(l, False, False, 0)
        self.sc_btn = Gtk.Button(label=sc_.nice(cfg["shortcut"])); self.sc_btn.get_style_context().add_class("chip"); row.pack_start(self.sc_btn, True, True, 0)
        c.pack_start(row, False, False, 0)
        self.sc_msg = Gtk.Label(label="دوس على الزرار وبعدين الاختصار الجديد (لازم Ctrl أو Alt أو Super)."); self.sc_msg.set_xalign(0); self.sc_msg.set_line_wrap(True); self.sc_msg.get_style_context().add_class("row-label"); c.pack_start(self.sc_msg, False, False, 0)
        ap_ = Gtk.Button(label="فعّل الاختصار على الجهاز"); ap_.get_style_context().add_class("ok"); c.pack_start(ap_, False, False, 0)
        self.capturing = False
        def start_cap(*_):
            self.capturing = True; self.sc_btn.set_label("دوس الاختصار دلوقتي.."); self.grab_focus(); self.sc_btn.grab_focus()
        def on_key(w, e):
            if not self.capturing: return False
            if e.keyval == Gdk.KEY_Escape: self.capturing = False; self.sc_btn.set_label(sc_.nice(cfg["shortcut"])); return True
            if e.keyval in (Gdk.KEY_Control_L, Gdk.KEY_Control_R, Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Shift_L, Gdk.KEY_Shift_R, Gdk.KEY_Super_L, Gdk.KEY_Super_R, Gdk.KEY_ISO_Level3_Shift): return True
            mods = e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.SHIFT_MASK)
            if not mods & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK):
                self.sc_msg.set_text("لازم تضغط Ctrl أو Alt أو Super مع الحرف."); return True
            name = Gtk.accelerator_name(Gdk.keyval_to_lower(e.keyval), mods).replace("<Primary>", "<Control>")
            self.capturing = False; self.set("shortcut", name); self.sc_btn.set_label(sc_.nice(name)); self.sc_msg.set_text("اتغيّر. دوس «فعّل الاختصار على الجهاز» عشان يشتغل."); return True
        def apply_(*_):
            ok_, msg = sc_.install(cfg["shortcut"]); self.sc_msg.set_text(msg + (" — جرّب %s دلوقتي." % sc_.nice(cfg["shortcut"]) if ok_ else ""))
        self.sc_btn.connect("clicked", start_cap); self.connect("key-press-event", on_key); ap_.connect("clicked", apply_)

        cards = {w.title: w for w in body.get_children()}
        def take(title): w = cards.pop(title); body.remove(w); return w
        for key, label, glyph, sub, rows in LAYOUT:
            bd = page(key, label, glyph)
            for text, style in ((label, "page-title"), (sub, "page-sub")):
                l = Gtk.Label(label=text); l.set_halign(Gtk.Align.START); l.get_style_context().add_class(style); bd.pack_start(l, False, False, 0)
            for row in rows:
                if isinstance(row, str): bd.pack_start(take(row), False, False, 0); continue
                pair = Gtk.Box(spacing=14, homogeneous=True); pair.set_direction(Gtk.TextDirection.RTL); bd.pack_start(pair, False, False, 0)
                for titles in row:
                    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); pair.pack_start(col, True, True, 0)
                    for title in titles: col.pack_start(take(title), title == titles[-1], True, 0)        # the last card fills up
        for w in cards.values(): body.remove(w); bd.pack_start(w, False, False, 0)      # never lose one that is not in the table
        for sc_ in stack.get_children(): right_to_left(sc_.get_child())
        ok = Gtk.Button(label="تمام كده"); ok.get_style_context().add_class("ok"); ok.connect("clicked", lambda *_: self.close())
        rs = Gtk.Button(label="رجّعها زي الأول"); rs.get_style_context().add_class("side-reset"); rs.connect("clicked", self.do_reset)
        self.saved = Gtk.Label(label="اتحفظ ✓"); self.saved.get_style_context().add_class("side-saved"); self.saved.set_opacity(0)
        side.pack_end(rs, False, False, 0); side.pack_end(ok, False, False, 0); side.pack_end(self.saved, False, False, 0)
        self.connect("delete-event", self.closing)
        self.show_all(); self.refresh()

    def set(self, k, v):
        self.cfg[k] = v; self.on_change()
        if self._save_id: GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(500, self._save)
    def _save(self):
        self._save_id = 0; self.cfg.save()
        if hasattr(self, "saved"):
            self.saved.set_opacity(1); GLib.timeout_add(1800, lambda: (self.saved.set_opacity(0), False)[1])
        return False
    def closing(self, *_):
        if self._save_id: GLib.source_remove(self._save_id); self._save()
        return False
    def switch_row(self, parent, label, key):
        row = Gtk.Box(spacing=10); row.set_direction(Gtk.TextDirection.RTL); row.get_style_context().add_class("setrow"); l = Gtk.Label(label=label); l.set_xalign(1.0); l.set_line_wrap(True); l.get_style_context().add_class("row-label")
        sw = Gtk.Switch(); sw.set_active(bool(self.cfg[key])); sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", lambda w, _p: (self.set(key, w.get_active()), self.refresh()))
        row.pack_start(l, True, True, 0); row.pack_start(sw, False, False, 0); parent.pack_start(row, False, False, 0)
        self.widgets[key] = sw
    def slider_row(self, parent, label, key, lo, hi, step, fmt, dep=None, digits=0):
        """Name and value on one line, the bar underneath."""
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); row.get_style_context().add_class("setrow")
        top = Gtk.Box(spacing=10); top.set_direction(Gtk.TextDirection.RTL); row.pack_start(top, False, False, 0)
        l = Gtk.Label(label=label); l.set_xalign(1.0); l.get_style_context().add_class("row-label"); top.pack_start(l, True, True, 0)
        v = Gtk.Label(label=fmt(self.cfg[key])); v.get_style_context().add_class("val"); top.pack_start(v, False, False, 0)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step); sc.set_draw_value(False); sc.set_digits(digits)
        row.pack_start(sc, False, False, 0)
        sc.set_value(self.cfg[key]); sc.set_size_request(-1, 26); sc.connect("scroll-event", pass_scroll)
        def ch(w): val = round(w.get_value(), 2) if digits else int(round(w.get_value())); v.set_text(fmt(val)); self.set(key, val)
        sc.connect("value-changed", ch)
        parent.pack_start(row, False, False, 0)
        self.widgets[key] = (sc, v, dep)
    def refresh(self):
        for k, w in self.widgets.items():
            if isinstance(w, tuple):
                sc, v, dep = w; on = True if dep is None else bool(self.cfg[dep])
                sc.set_sensitive(on); ctx = v.get_style_context()
                (ctx.remove_class if on else ctx.add_class)("val-off")
    def do_reset(self, *_):
        self.cfg.reset(); self.on_change(); self.cfg.save(); self.destroy()
    def present_again(self): self.refresh(); self.present()


# ------------------------------------------------------------------ tasks
def fmt_day(day):
    today = datetime.date.today(); one = datetime.timedelta(days=1)
    if day == today: return "النهاردة"
    if day == today + one: return "بكرة"
    if day == today - one: return "امبارح"
    return ar(day.day) + "/" + ar(day.month) + ("" if day.year == today.year else "/" + ar(day.year))
def task_day(t):
    """The day a task belongs to: its due time, else its date. None for an old finished task that never had one."""
    if t.get("due"): return datetime.date.fromtimestamp(t["due"])
    d = t.get("date") or t.get("day")
    return datetime.date.fromisoformat(d) if d else None
def for_today(t, today=None):
    """Today's list: today's tasks, unfinished ones left from earlier days, and whatever was finished today."""
    today = today or datetime.date.today(); day = task_day(t)
    if t["done"]: return day == today or t.get("done_on") == today.isoformat()
    return day is None or day <= today
# -- meetings also go to Google Calendar: a filled-in event page, nothing to sign up for or store
MEETING = re.compile(r"اجتماع|ميتينج|ميتنج|مقابل[ةه]|انترفيو|إنترفيو|meeting|interview", re.I)
def calendar_url(item, holidays=None):
    """holidays is given for a daily routine task: the event then repeats on the working days."""
    q = dict(action="TEMPLATE", text=item["text"])
    if item.get("due"):
        start = datetime.datetime.fromtimestamp(item["due"]); end = start + datetime.timedelta(hours=1)
        q["dates"] = start.strftime("%Y%m%dT%H%M%S") + "/" + end.strftime("%Y%m%dT%H%M%S")      # the calendar's own time zone
    else:
        day = task_day(item) or datetime.date.today()
        q["dates"] = day.strftime("%Y%m%d") + "/" + (day + datetime.timedelta(days=1)).strftime("%Y%m%d")
    if holidays is not None:
        days = [n for i, n in enumerate(("MO", "TU", "WE", "TH", "FR", "SA", "SU")) if i not in holidays]
        if days: q["recur"] = "RRULE:FREQ=WEEKLY;BYDAY=" + ",".join(days)
    return "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(q)
CALENDAR_SAY = None          # set by the app, so Cube can say how the automatic saving ended
OPEN_PAGE = "فتحتلك تقويم جوجل.. دوس «حفظ» عشان الاجتماع يتسجّل."
def _open(url):
    try: Gio.AppInfo.launch_default_for_uri(url, None); return True
    except Exception as e: print("could not open the browser:", e); return False
def _say(line):
    if CALENDAR_SAY: CALENDAR_SAY(line)
    return False
def add_to_calendar(item, holidays=None):
    """For a meeting task: what Cube should say, or "" for any other task.
    Saved by itself once Google sign-in is set up; otherwise the filled-in event page opens."""
    if not MEETING.search(item["text"]): return ""
    link = calendar_url(item, holidays)
    if not google.configured(): return OPEN_PAGE if _open(link) else ""
    first = not os.path.exists(google.TOKEN_PATH); item = dict(item)
    def work():
        try:
            google.save(item, holidays, lambda u: GLib.idle_add(lambda: (_open(u), False)[1]))
            GLib.idle_add(_say, "اتسجّل في تقويم جوجل.. هتلاقيه في تقويم «كيوب».")
        except Exception as e:
            print("google calendar:", e)
            GLib.idle_add(lambda: (_open(link), _say("معرفتش أسجّله لوحدي.. " + OPEN_PAGE), False)[2])
    threading.Thread(target=work, daemon=True).start()
    return "سجّل دخولك في جوجل من المتصفح.. مرة واحدة بس." if first else "بسجّله في تقويم جوجل.."
def fmt_due(ts):
    d = datetime.datetime.fromtimestamp(ts); day = fmt_day(d.date())
    h = d.hour % 12 or 12
    return "%s %s:%s %s" % (day, ar(h), ar("%02d" % d.minute), "ص" if d.hour < 12 else "م")
TASKS_PATH = os.path.join(os.path.expanduser("~"), ".config", "cube-companion", "tasks.json")
ROUTINE_PATH = os.path.join(os.path.dirname(PATH), "routine.json")
class Tasks:
    def __init__(self):
        try: self.routine = json.load(open(ROUTINE_PATH, encoding="utf-8"))
        except Exception: self.routine = dict(last="", items=[])
        try: self.items = json.load(open(TASKS_PATH, encoding="utf-8"))
        except Exception: self.items = []
        for t in self.items:            # tasks saved by older versions have no date
            if t["done"]: t.setdefault("done_on", None)
            elif not (t.get("due") or t.get("date") or t.get("day")): t["date"] = datetime.date.today().isoformat()
    def save(self):
        for t in self.items:
            if not t["done"]: t.pop("done_on", None)
            elif "done_on" not in t: t["done_on"] = datetime.date.today().isoformat()
        try:
            os.makedirs(os.path.dirname(TASKS_PATH), exist_ok=True)
            json.dump(self.items, open(TASKS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as e: print("could not save tasks:", e)
    def open_count(self): return sum(1 for t in self.items if not t["done"] and for_today(t))
    # -- the daily routine: saved once, added to the tasks every working day
    def save_routine(self):
        try:
            os.makedirs(os.path.dirname(ROUTINE_PATH), exist_ok=True)
            json.dump(self.routine, open(ROUTINE_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as e: print("could not save the routine:", e)
    def add_routine(self, text, at=None, holidays=(), item=None, now=None):
        """at = 'HH:MM' or None. `item` = an existing task that becomes today's copy."""
        now = now or datetime.datetime.now()
        r = dict(id="r%d" % int(time.time() * 1000), text=text, at=at, in_holidays=False); self.routine["items"].append(r)
        if item is not None: item["routine"] = r["id"]; item["day"] = now.date().isoformat()
        elif now.weekday() not in holidays: self.items.append(self.routine_copy(r, now))
        self.save_routine(); self.save()
        return r
    def remove_routine(self, rid):
        self.routine["items"] = [r for r in self.routine["items"] if r["id"] != rid]
        self.items[:] = [t for t in self.items if t.get("routine") != rid or t["done"]]
        for t in self.items:
            if t.get("routine") == rid: del t["routine"]
        self.save_routine(); self.save()
    def routine_copy(self, r, now):
        item = dict(text=r["text"], done=False, routine=r["id"], day=now.date().isoformat())
        if r["at"]:
            h, m = map(int, r["at"].split(":")); due = now.replace(hour=h, minute=m, second=0, microsecond=0)
            item["due"] = due.timestamp()
            if (now - due).total_seconds() > 3600: item["notified"] = True      # long past: show it late, don't raise the alarm
        return item
    def roll(self, holidays, now=None):
        """Once a day: yesterday's routine copies go, today's arrive (not on holidays). True when the day changed."""
        now = now or datetime.datetime.now(); today = now.date().isoformat()
        if self.routine.get("last") == today: return False
        self.routine["last"] = today
        self.items[:] = [t for t in self.items if not t.get("routine") or t.get("day") == today]
        have = {t.get("routine") for t in self.items}
        for r in self.routine["items"]:
            if r["id"] not in have and (now.weekday() not in holidays or r.get("in_holidays")): self.items.append(self.routine_copy(r, now))
        self.save_routine(); self.save()
        return True

class TimePicker(Gtk.Box):
    """Pick the time with big numbers and arrows (hour 1-12, minutes in steps of 5, scroll wheel works too)."""
    def __init__(self, dt):
        super().__init__(spacing=14); self.set_direction(Gtk.TextDirection.LTR); self.get_style_context().add_class("tbox")
        self.hour12 = dt.hour % 12 or 12; self.minute = dt.minute // 5 * 5; self.is_pm = dt.hour >= 12
        self.hl, self.ml = Gtk.Label(), Gtk.Label()
        def col(lbl, up, down):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); lbl.get_style_context().add_class("tnum")
            a = Gtk.Button(label="▲"); b = Gtk.Button(label="▼")
            for x, f in ((a, up), (b, down)): x.get_style_context().add_class("arrow"); x.connect("clicked", lambda _w, f=f: f()); x.set_halign(Gtk.Align.CENTER)
            v.pack_start(a, False, False, 0); v.pack_start(lbl, False, False, 0); v.pack_start(b, False, False, 0)
            ev = Gtk.EventBox(); ev.add(v); ev.add_events(Gdk.EventMask.SCROLL_MASK)
            ev.connect("scroll-event", lambda _w, e: (up() if e.direction == Gdk.ScrollDirection.UP else down() if e.direction == Gdk.ScrollDirection.DOWN else None, True)[1])
            return ev
        self.pack_start(col(self.hl, lambda: self.bump_h(1), lambda: self.bump_h(-1)), False, False, 0)
        self.colon = Gtk.Label(label=":"); self.colon.get_style_context().add_class("tcolon"); self.pack_start(self.colon, False, False, 0)
        self.pack_start(col(self.ml, lambda: self.bump_m(5), lambda: self.bump_m(-5)), False, False, 0)
        ap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); ap.set_valign(Gtk.Align.CENTER)
        self.am_b = Gtk.ToggleButton(label="ص"); self.pm_b = Gtk.ToggleButton(label="م")
        for x in (self.am_b, self.pm_b): x.get_style_context().add_class("ampm"); ap.pack_start(x, False, False, 0)
        self._lock = False
        self.am_b.connect("toggled", lambda _w: self.pick(False)); self.pm_b.connect("toggled", lambda _w: self.pick(True))
        self.pack_start(ap, False, False, 0); self._lock = False; self.refresh()
    def bump_h(self, d): self.hour12 = (self.hour12 - 1 + d) % 12 + 1; self.refresh()
    def bump_m(self, d): self.minute = (self.minute + d) % 60; self.refresh()
    def pick(self, v):
        if self._lock: return
        self.is_pm = v; self.refresh()
    def set_pm(self, v): self.is_pm = v; self.refresh()
    def refresh(self):
        self.hl.set_text(ar("%02d" % self.hour12)); self.ml.set_text(ar("%02d" % self.minute))
        self._lock = True
        for b, on in ((self.am_b, not self.is_pm), (self.pm_b, self.is_pm)): b.set_active(on)
        self._lock = False
    def set_enabled(self, on):
        self.set_sensitive(on)
        for w in (self.hl, self.ml): (w.get_style_context().remove_class if on else w.get_style_context().add_class)("tnum-off")
        (self.colon.get_style_context().remove_class if on else self.colon.get_style_context().add_class)("tcolon-off")

class DayPicker(Gtk.Box):
    """The task's date: today, tomorrow, or any day from a small calendar."""
    def __init__(self, day, inline=False):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL if inline else Gtk.Orientation.VERTICAL, spacing=6 if inline else 8); self.set_valign(Gtk.Align.CENTER)
        self.date = day; self._lock = True
        self.today_b = Gtk.ToggleButton(label="النهاردة"); self.tom_b = Gtk.ToggleButton(label="بكرة")
        self.other_b = Gtk.MenuButton()
        for b in (self.today_b, self.tom_b, self.other_b): b.get_style_context().add_class("chip"); b.get_style_context().add_class("chip-s"); self.pack_start(b, False, False, 0)
        self.today_b.connect("clicked", lambda *_: self.pick(0)); self.tom_b.connect("clicked", lambda *_: self.pick(1))
        self.pop = Gtk.Popover(); self.cal = Gtk.Calendar(); self.cal.set_margin_top(8); self.cal.set_margin_bottom(8); self.cal.set_margin_start(8); self.cal.set_margin_end(8)
        self.pop.add(self.cal); self.cal.show(); self.other_b.set_popover(self.pop)
        self.cal.connect("day-selected", self.picked); self.cal.connect("day-selected-double-click", lambda *_: self.pop.popdown())
        self._lock = False; self.set_date(day)
    def pick(self, days):
        if not self._lock: self.set_date(datetime.date.today() + datetime.timedelta(days=days))
    def picked(self, cal):
        if not self._lock: y, m, d = cal.get_date(); self.set_date(datetime.date(y, m + 1, d))
    def set_date(self, day):
        self.date = day; self._lock = True; today = datetime.date.today(); tom = today + datetime.timedelta(days=1)
        self.today_b.set_active(day == today); self.tom_b.set_active(day == tom)
        self.cal.select_day(1); self.cal.select_month(day.month - 1, day.year); self.cal.select_day(day.day)
        self.other_b.set_label(("📅" if self.get_orientation() == Gtk.Orientation.HORIZONTAL else "📅 تاريخ تاني") if day in (today, tom) else "📅 " + fmt_day(day))
        self._lock = False

class TaskEditWindow(Gtk.Window):
    """Change a task's text, due time and day after it was added."""
    def __init__(self, item, on_save, parent=None):
        install_css(); super().__init__(title="تعديل المهمة"); self.item, self.on_save = item, on_save
        self.get_style_context().add_class("cube-win"); self.set_keep_above(True); self.set_resizable(False)
        for c in ("tk", "tk-dark", "tk-light"):                  # same colours as the tasks window
            if parent and parent.get_style_context().has_class(c): self.get_style_context().add_class(c)
        if parent: self.set_transient_for(parent); self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); box.set_border_width(20); self.add(box)
        t = Gtk.Label(label="تعديل المهمة"); t.set_xalign(0); t.get_style_context().add_class("card-title"); box.pack_start(t, False, False, 0)
        self.entry = Gtk.Entry(); self.entry.set_text(item["text"]); self.entry.set_size_request(380, -1); box.pack_start(self.entry, False, False, 0)
        due = datetime.datetime.fromtimestamp(item["due"]) if item.get("due") else datetime.datetime.now() + datetime.timedelta(hours=1)
        self.sw = Gtk.Switch(); self.sw.set_active(bool(item.get("due"))); self.sw.set_valign(Gtk.Align.CENTER)
        l = Gtk.Label(label="ليها ميعاد"); l.get_style_context().add_class("row-label")
        top = Gtk.Box(spacing=8); top.pack_start(self.sw, False, False, 0); top.pack_start(l, False, False, 0); box.pack_start(top, False, False, 0)
        self.tp = TimePicker(due)
        self.day = DayPicker(task_day(item) or datetime.date.today())
        row = Gtk.Box(spacing=12); row.pack_start(self.tp, False, False, 0); row.pack_start(self.day, False, False, 0); box.pack_start(row, False, False, 0)
        def en(*_): self.tp.set_enabled(self.sw.get_active())
        self.sw.connect("notify::active", en); en()
        bar = Gtk.Box(spacing=10); ok = Gtk.Button(label="احفظ التعديل"); ok.get_style_context().add_class("ok"); ok.connect("clicked", self.save)
        cn = Gtk.Button(label="إلغاء"); cn.get_style_context().add_class("ghost"); cn.connect("clicked", lambda *_: self.destroy())
        bar.pack_start(ok, False, False, 0); bar.pack_start(cn, False, False, 0); box.pack_start(bar, False, False, 0)
        self.entry.connect("activate", self.save); self.show_all(); self.entry.grab_focus()
    def save(self, *_):
        text = self.entry.get_text().strip()
        if not text: return
        old = self.item.get("due"); new = None; day = self.day.date
        self.item["date"] = day.isoformat()
        if not self.item.get("routine"): self.item.pop("day", None)
        if self.sw.get_active():
            h = self.tp.hour12 % 12 + (12 if self.tp.is_pm else 0)
            dt = datetime.datetime.combine(day, datetime.time(h, self.tp.minute))
            new = dt.timestamp()
        self.item["text"] = text
        if new: self.item["due"] = new
        else: self.item.pop("due", None)
        self.destroy(); self.on_save(self.item, old != new)

class TaskWindow(Gtk.Window):
    view = "today"         # every time the window opens it shows today
    def __init__(self, tasks, on_event, holidays=(4, 5), cfg=None):
        install_css()
        super().__init__(title="مهامي"); self.tasks, self.on_event = tasks, on_event; self.holidays = holidays
        self.cfg = cfg if cfg is not None else dict(task_dark=True)
        self.set_default_size(540, 700); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("cube-win")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); outer.set_border_width(16); self.add(outer)
        def styled(w, *names):
            for n in names: w.get_style_context().add_class(n)
            return w
        # -- title, count, light/dark and progress
        top = Gtk.Box(spacing=10)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.heading = styled(Gtk.Label(), "task-title"); self.heading.set_xalign(0)
        self.when = styled(Gtk.Label(), "card-sub"); self.when.set_xalign(0)
        titles.pack_start(self.heading, False, False, 0); titles.pack_start(self.when, False, False, 0)
        self.theme_b = styled(Gtk.Button(), "theme-b"); self.theme_b.set_valign(Gtk.Align.CENTER); self.theme_b.connect("clicked", self.switch_theme)
        self.count = styled(Gtk.Label(), "tk-count"); self.count.set_valign(Gtk.Align.CENTER)
        top.pack_start(titles, False, False, 0); top.pack_end(self.theme_b, False, False, 0); top.pack_end(self.count, False, False, 0)
        self.bar = Gtk.ProgressBar(); outer.pack_start(top, False, False, 0); outer.pack_start(self.bar, False, False, 0)
        # -- which tasks to show
        fr = styled(Gtk.Box(), "seg"); fr.set_homogeneous(True)
        today_r = Gtk.RadioButton.new_with_label(None, "النهاردة"); every = Gtk.RadioButton.new_with_label_from_widget(today_r, "الكل"); left = Gtk.RadioButton.new_with_label_from_widget(today_r, "اللي لسه ماخلصش")
        for r in (today_r, every, left): r.set_mode(False); styled(r, "seg-b"); fr.pack_start(r, True, True, 0)
        self.filter_btns = dict(today=today_r, all=every, open=left)
        def pick(w, name):
            if w.get_active(): self.view = name; self.render()
        outer.pack_start(fr, False, False, 0)
        # -- what comes next
        self.next_card = styled(Gtk.Label(), "tk-next"); self.next_card.set_xalign(0); self.next_card.set_line_wrap(True); self.next_card.set_no_show_all(True)
        outer.pack_start(self.next_card, False, False, 0)
        sc = Gtk.ScrolledWindow(); sc.set_overlay_scrolling(False); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); outer.pack_start(sc, True, True, 0)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); sc.add(self.box)
        # -- add a task, at the bottom: when, then what
        opts = Gtk.Box(spacing=6)
        self.day = DayPicker(datetime.date.today(), inline=True); opts.pack_start(self.day, False, False, 0)
        self.due_sw = styled(Gtk.ToggleButton(label="⏰ وقت"), "chip", "chip-s"); self.due_sw.set_tooltip_text("ليها ميعاد وأنبّهك")
        self.daily_sw = styled(Gtk.ToggleButton(label="↻ كل يوم"), "chip", "chip-s"); self.daily_sw.set_tooltip_text("تتضاف لوحدها كل يوم شغل")
        opts.pack_end(self.daily_sw, False, False, 0); opts.pack_end(self.due_sw, False, False, 0); outer.pack_start(opts, False, False, 0)
        self.tp = TimePicker(datetime.datetime.now() + datetime.timedelta(hours=1)); styled(self.tp, "tbox-s"); self.tp.set_halign(Gtk.Align.CENTER)
        self.time_box = Gtk.Revealer(); self.time_box.add(self.tp); outer.pack_start(self.time_box, False, False, 0)
        self.due_sw.connect("toggled", lambda *_: self.time_box.set_reveal_child(self.due_sw.get_active()))
        add = styled(Gtk.Box(spacing=8), "add-card")
        self.entry = Gtk.Entry(); self.entry.set_placeholder_text("مهمة جديدة.. اكتبها واضغط Enter"); self.entry.connect("activate", self.add_task)
        b = styled(Gtk.Button(label="ضيف"), "ok", "ok-s"); b.connect("clicked", self.add_task)
        add.pack_start(self.entry, True, True, 0); add.pack_start(b, False, False, 0); outer.pack_start(add, False, False, 0)
        styled(self, "tk"); self.paint()
        self.routine_open = False
        for name, r in self.filter_btns.items(): r.connect("toggled", pick, name)
        self.render(); self.show_all(); self.entry.grab_focus()
    def paint(self):
        dark = bool(self.cfg["task_dark"]); c = self.get_style_context()
        c.remove_class("tk-light" if dark else "tk-dark"); c.add_class("tk-dark" if dark else "tk-light")
        self.theme_b.set_label("☀" if dark else "🌙"); self.theme_b.set_tooltip_text("الشكل الفاتح" if dark else "الشكل الغامق")
    def switch_theme(self, *_):
        self.cfg["task_dark"] = not self.cfg["task_dark"]; self.paint()
        if hasattr(self.cfg, "save"): self.cfg.save()          # remembered for next time
    def add_task(self, *_):
        t = self.entry.get_text().strip()
        if not t: return
        item = dict(text=t, done=False)
        if self.daily_sw.get_active():
            at = "%02d:%02d" % (self.tp.hour12 % 12 + (12 if self.tp.is_pm else 0), self.tp.minute) if self.due_sw.get_active() else None
            r = self.tasks.add_routine(t, at, self.holidays); self.entry.set_text(""); self.daily_sw.set_active(False); self.render(); self.on_event("added", t)
            self.to_calendar(self.tasks.routine_copy(r, datetime.datetime.now()), self.holidays)
            return
        day = self.day.date
        if self.due_sw.get_active():
            h = self.tp.hour12 % 12 + (12 if self.tp.is_pm else 0)
            due = datetime.datetime.combine(day, datetime.time(h, self.tp.minute))
            if due < datetime.datetime.now() and day == datetime.date.today(): due += datetime.timedelta(days=1)   # time already passed today: means tomorrow
            item["due"] = due.timestamp(); day = due.date()
        item["date"] = day.isoformat()
        self.tasks.items.append(item); self.entry.set_text(""); self.day.set_date(datetime.date.today()); self.tasks.save()
        if self.view == "today" and not for_today(item): self.filter_btns["all"].set_active(True)      # so the new task is not out of sight
        self.render(); self.on_event("added", t); self.to_calendar(item)
    def to_calendar(self, item, holidays=None):
        line = add_to_calendar(item, holidays)
        if line:
            self.set_keep_above(False); self.on_event("meeting", line)          # let the browser come in front
    def toggle(self, item, w):
        item["done"] = w.get_active(); self.tasks.save(); self.render()
        if item["done"]: self.on_event("all_done" if self.tasks.open_count() == 0 else "done", item["text"])
    def edit_task(self, item):
        TaskEditWindow(item, self.after_edit, self)
    def after_edit(self, item, changed_due):
        if changed_due: item["notified"] = False; item.pop("warned", None)
        self.tasks.save(); self.render(); self.on_event("edited", item["text"])
    def delete_task(self, item):
        self.tasks.items.remove(item); self.tasks.save(); self.render()
        if not item["done"]: self.on_event("deleted", item["text"])
    def render(self):
        for ch in self.box.get_children(): self.box.remove(ch)
        today = datetime.date.today(); now = time.time()
        items = sorted(self.tasks.items, key=lambda t: (task_day(t) or datetime.date.min, t.get("due", 1e18)))
        total = len(items)
        if self.view == "today": items = [t for t in items if for_today(t)]
        n, d = len(items), sum(1 for t in items if t["done"])
        self.heading.set_text("مهام النهاردة" if self.view == "today" else "كل المهام" if self.view == "all" else "اللي لسه عليك")
        self.count.set_text(ar(d) + " / " + ar(n)); self.count.set_no_show_all(not n); self.count.set_visible(bool(n))
        coming = sorted((t for t in self.tasks.items if not t["done"] and t.get("due") and t["due"] >= now and for_today(t)), key=lambda t: t["due"])
        self.next_card.set_text("التالي: " + coming[0]["text"] + "\n" + fmt_due(coming[0]["due"]) if coming else ""); self.next_card.set_visible(bool(coming))
        self.when.set_text(["الاتنين", "التلات", "الأربع", "الخميس", "الجمعة", "السبت", "الحد"][today.weekday()] + " " + ar(today.day) + "/" + ar(today.month))
        self.bar.set_fraction(d / n if n else 0)
        def empty(text):
            l = Gtk.Label(label=text); l.set_line_wrap(True); l.get_style_context().add_class("empty"); l.set_margin_top(40); l.set_margin_bottom(20); self.box.pack_start(l, False, False, 0)
        if not n: empty("مفيش مهام للنهاردة.. الباقي تحت «الكل»." if total else "مفيش مهام.. يا بخت اللي ماعندوش شغل!")
        def late(t): return not t["done"] and ((t.get("due") and t["due"] < now) or (task_day(t) or today) < today)
        groups = [("متأخرة", [t for t in items if late(t)]),
                  ("النهاردة", [t for t in items if not t["done"] and not late(t) and (task_day(t) or today) == today]),
                  ("جاية", [t for t in items if not t["done"] and not late(t) and (task_day(t) or today) > today]),
                  ("خلصت", [t for t in items if t["done"]] if self.view != "open" else [])]
        if self.view == "open" and n and n == d: empty("خلّصت كل اللي وراك.. عاش!")
        for name, group in groups:
            if not group: continue
            h = Gtk.Label(label=name + "  " + ar(len(group))); h.set_xalign(0); h.get_style_context().add_class("section")
            if name == "متأخرة": h.get_style_context().add_class("section-late")
            self.box.pack_start(h, False, False, 0)
            for it in group: self.box.pack_start(self.task_row(it, late(it)), False, False, 0)
        if self.tasks.routine["items"]:
            ex = Gtk.Expander(label="↻ الروتين اليومي  " + ar(len(self.tasks.routine["items"]))); ex.get_style_context().add_class("section")
            ex.set_expanded(self.routine_open); ex.set_margin_top(10); ex.connect("notify::expanded", lambda w, _p: setattr(self, "routine_open", w.get_expanded()))
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); v.set_margin_top(8); ex.add(v)
            for r in self.tasks.routine["items"]: v.pack_start(self.routine_row(r), False, False, 0)
            self.box.pack_start(ex, False, False, 0)
        self.box.show_all()
    def small(self, label, style, tip, action=None):
        b = Gtk.Button(label=label); b.get_style_context().add_class(style); b.set_tooltip_text(tip); b.set_valign(Gtk.Align.CENTER)
        if action: b.connect("clicked", lambda _w: action())
        return b
    def text_column(self, text, done=False, chip=None, late=False):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); v.set_valign(Gtk.Align.CENTER)
        l = Gtk.Label(label=text); l.set_xalign(0); l.set_line_wrap(True); l.get_style_context().add_class("task-text")
        if done: l.get_style_context().add_class("task-done"); l.set_markup("<s>%s</s>" % GLib.markup_escape_text(text))
        v.pack_start(l, False, False, 0)
        if chip:
            c = Gtk.Label(label=chip); c.get_style_context().add_class("due-chip"); c.set_halign(Gtk.Align.START)
            if late: c.get_style_context().add_class("due-late")
            v.pack_start(c, False, False, 0)
        return v
    def task_row(self, it, late):
        row = Gtk.Box(spacing=8); row.get_style_context().add_class("task-row"); row.text = it["text"]
        if late: row.get_style_context().add_class("task-row-late")
        cb = Gtk.CheckButton(); cb.set_valign(Gtk.Align.CENTER); cb.set_active(it["done"]); cb.connect("toggled", lambda w: self.toggle(it, w))
        cb.get_style_context().add_class("ring-late" if late else "ring-timed" if it.get("due") else "ring-plain")
        day = task_day(it); today = datetime.date.today(); chip = None
        if it.get("due"):
            chip = fmt_due(it["due"])
            if day == today: chip = chip.split(" ", 1)[1]              # only the time: the day is already clear
        elif day and day != today: chip = fmt_day(day)
        row.pack_start(cb, False, False, 0); row.pack_start(self.text_column(it["text"], it["done"]), True, True, 0)
        if chip:
            c = Gtk.Label(label=chip); c.set_valign(Gtk.Align.CENTER); c.get_style_context().add_class("due-chip")
            if late: c.get_style_context().add_class("due-late")
            row.pack_start(c, False, False, 0)
        acts = Gtk.Box()
        rp = self.small("↻", "edit", "في الروتين اليومي" if it.get("routine") else "ضيفها للروتين اليومي", None if it.get("routine") else lambda: self.make_routine(it))
        rp.set_sensitive(not it.get("routine"))
        for x in (rp, self.small("✎", "edit", "عدّل", lambda: self.edit_task(it)), self.small("✖", "del", "امسح", lambda: self.delete_task(it))): acts.pack_start(x, False, False, 0)
        row.pack_start(acts, False, False, 0)
        return row
    def routine_row(self, r):
        row = Gtk.Box(spacing=10); row.get_style_context().add_class("task-row")
        chip = None
        if r["at"]:
            h, m = map(int, r["at"].split(":")); chip = "⏰ " + ar("%d:%02d " % (h % 12 or 12, m)) + ("م" if h >= 12 else "ص")
        row.pack_start(self.text_column(r["text"], chip=chip), True, True, 0)
        hb = Gtk.ToggleButton(label="حتى في الإجازة"); hb.get_style_context().add_class("chip"); hb.get_style_context().add_class("chip-s"); hb.set_valign(Gtk.Align.CENTER); hb.set_active(r.get("in_holidays", False))
        hb.connect("toggled", lambda w: (r.__setitem__("in_holidays", w.get_active()), self.tasks.save_routine())); row.pack_start(hb, False, False, 0)
        row.pack_start(self.small("✖", "del", "شيلها من الروتين", lambda: (self.tasks.remove_routine(r["id"]), self.render())), False, False, 0)
        return row
    def make_routine(self, it):
        at = datetime.datetime.fromtimestamp(it["due"]).strftime("%H:%M") if it.get("due") else None
        self.tasks.add_routine(it["text"], at, self.holidays, item=it); self.render()


# ------------------------------------------------------------------ the big home popup (left click)
# --------------------------------------------------------------------------- menus: above Cube's screen layer, at the top, movable
OVERLAY = None        # the transparent window Cube and the games are drawn on (set by the app)
TOP = 0               # top of the screen Cube is on
MOVED = {}            # where the user dragged each kind of menu, kept until Cube is closed

def keep_over_cube(win):
    """A window that belongs to another is always stacked above it, so the score can never cover the menu."""
    if OVERLAY: win.set_transient_for(OVERLAY)

def movable(win):
    """Drag the window from any empty part of it (buttons and boxes still work as usual)."""
    kind = type(win).__name__; win.was_dragged = False
    def press(w, e):
        if e.button != 1 or e.type != Gdk.EventType.BUTTON_PRESS: return False
        w.was_dragged = True; w.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time); return True
    def moved(w, e):
        if w.was_dragged: MOVED[kind] = w.get_position()
        return False
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); win.connect("button-press-event", press); win.connect("configure-event", moved)

def place(win, cx):
    """Where the user last left it, else centred at the top of the screen."""
    w, h = win.get_size()
    win.move(*MOVED.get(type(win).__name__, (int(cx - w / 2), int(TOP + 16))))

NOW_GROUPS = ("المهمة دلوقتي", "تحديث")

class HomePopup(Gtk.Window):
    def __init__(self, items, info, center):
        install_css()
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False)
        self.set_app_paintable(True); self.set_default_size(800, 10)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.cx, self.cy = center; self.t = 0.0; self.weather = info.get("weather"); self.sky_h = 200
        self.bg = self.load_bg(info.get("bg")); self.bg_fit = None
        self.connect("draw", self.on_draw); self.connect("key-press-event", lambda w, e: (self.close(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); root.set_border_width(24); self.add(root)
        # header: Cube + greeting + close
        hd = Gtk.Box(spacing=16)
        self.cube_area = Gtk.DrawingArea(); self.cube_area.set_size_request(96, 110); self.cube_area.connect("draw", self.draw_cube)
        self.h = info.get("handle") or Rsvg.Handle.new_from_data(art.svg("w", "happy", 0, "wave").encode())
        self.rect = Rsvg.Rectangle(); self.rect.x = self.rect.y = 0; self.rect.width = art.VBW; self.rect.height = art.VBH
        tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); tb.set_valign(Gtk.Align.CENTER)
        t = Gtk.Label(label=info["title"]); t.set_xalign(0); t.get_style_context().add_class("home-title")
        sub = Gtk.Label(label=info["sub"]); sub.set_xalign(0); sub.get_style_context().add_class("home-sub")
        tb.pack_start(t, False, False, 0); tb.pack_start(sub, False, False, 0)
        x = Gtk.Button(label="✖"); x.get_style_context().add_class("home-x"); x.set_valign(Gtk.Align.START); x.connect("clicked", lambda *_: self.close())
        hd.pack_start(self.cube_area, False, False, 0); hd.pack_start(tb, True, True, 0)
        self.clock_label = Gtk.Label(); self.clock_label.get_style_context().add_class("home-clock"); self.clock_label.set_valign(Gtk.Align.CENTER); self.show_clock()
        hd.pack_start(self.clock_label, False, False, 0); hd.pack_start(x, False, False, 0)
        root.pack_start(hd, False, False, 0)
        pills = Gtk.Box(spacing=10)
        for txt in info["pills"]:
            p = Gtk.Label(label=txt); p.get_style_context().add_class("pill"); pills.pack_start(p, False, False, 0)
        if info["pills"]: root.pack_start(pills, False, False, 0)
        if info.get("sky"):
            sk = Gtk.Box(spacing=10)
            for txt in info["sky"]:
                p = Gtk.Label(label=txt); p.get_style_context().add_class("pill"); p.get_style_context().add_class("pill-sky"); sk.pack_start(p, False, False, 0)
            root.pack_start(sk, False, False, 0)
        if info.get("on_command"):
            cmd = Gtk.Box(spacing=8); self.entry = Gtk.Entry(); self.entry.get_style_context().add_class("cmd-entry")
            self.entry.set_placeholder_text("اطلب من " + info.get("who", CUBE) + ".. مثلاً: ماتش المنتخب امتى؟")
            go = Gtk.Button(label="يلا"); go.get_style_context().add_class("cmd-go")
            def submit(*_):
                t = self.entry.get_text().strip()
                if t: self.close(); GLib.idle_add(lambda: (info["on_command"](t), False)[1])
            self.entry.connect("activate", submit); go.connect("clicked", submit)
            cmd.pack_start(self.entry, True, True, 0); cmd.pack_start(go, False, False, 0); root.pack_start(cmd, False, False, 0)
        if info.get("next"):
            n = Gtk.Label(label=info["next"]); n.set_xalign(0); n.set_line_wrap(True); n.get_style_context().add_class("next-task"); root.pack_start(n, False, False, 0)
        self.menu_rows(root, items)
        self.show_all()
        keep_over_cube(self); movable(self); place(self, self.cx)
        GLib.timeout_add(40, self.tick)
        # clicking elsewhere closes it, unless the user has moved it: then it stays until closed
        GLib.timeout_add(500, lambda: (self.connect("focus-out-event", lambda *_: (self.was_dragged or self.close(), False)[1]), False)[1])
        self.present()
        if hasattr(self, "entry"): self.entry.grab_focus()
    def menu_rows(self, root, items):
        """What can be asked of him: one column per group, plain rows, and the program's own buttons along the bottom.
        A ("§", title) starts a group (an empty title: the bottom bar); None splits a menu that has no titles."""
        groups = [["", []]]
        for it in items:
            if it is None:
                if not groups[-1][0] and groups[-1][1]: groups.append(["", []])
            elif it[0] == "§": groups.append([it[1] or "-", []])
            else: groups[-1][1].append(it)
        groups = [g for g in groups if g[1]]
        foot = [it for t, rows in groups if t == "-" for it in rows]
        now = [(t, rows) for t, rows in groups if t in NOW_GROUPS]
        for title, rows in now:                                    # a task that is due, or an update: across the top
            bar = Gtk.Box(spacing=8, homogeneous=True); bar.set_direction(Gtk.TextDirection.RTL); bar.get_style_context().add_class("menu-now")
            for it in rows: bar.pack_start(self.menu_row(it), True, True, 0)
            root.pack_start(bar, False, False, 0)
        columns = Gtk.Box(spacing=12, homogeneous=True); columns.set_direction(Gtk.TextDirection.RTL); root.pack_start(columns, False, False, 0)
        for title, rows in groups:
            if title == "-" or title in NOW_GROUPS: continue
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); col.set_direction(Gtk.TextDirection.RTL); col.get_style_context().add_class("menu-card")
            if title:
                head = Gtk.Label(label=title); head.set_halign(Gtk.Align.START); head.set_direction(Gtk.TextDirection.RTL); head.get_style_context().add_class("sec-title"); col.pack_start(head, False, False, 0)
            for it in rows: col.pack_start(self.menu_row(it), False, False, 0)
            columns.pack_start(col, True, True, 0)
        if foot:
            bar = Gtk.Box(spacing=4, homogeneous=True); bar.set_direction(Gtk.TextDirection.RTL)
            for glyph, color, label, fn in foot:
                b = Gtk.Button(label=label); b.get_style_context().add_class("menu-foot")
                if color == "red": b.get_style_context().add_class("menu-leave")
                b.connect("clicked", lambda _w, f=fn: self.act(f)); bar.pack_start(b, True, True, 0)
            root.pack_start(bar, False, False, 0)
    def menu_row(self, it):
        glyph, color, label, fn = it
        b = Gtk.Button(); b.get_style_context().add_class("menu-row")
        row = Gtk.Box(spacing=10); row.set_direction(Gtk.TextDirection.RTL)
        g = menu_badge(glyph, color, 30); g.set_valign(Gtk.Align.CENTER)
        l = Gtk.Label(label=label); l.set_halign(Gtk.Align.START); l.set_direction(Gtk.TextDirection.RTL); l.set_line_wrap(True); l.set_max_width_chars(18)
        row.pack_start(g, False, False, 0); row.pack_start(l, True, True, 0) ; l.set_xalign(1.0); l.set_halign(Gtk.Align.FILL); b.add(row)
        b.connect("clicked", lambda _w, f=fn: self.act(f))
        return b
    def act(self, fn):
        self.close(); GLib.idle_add(lambda: (fn(), False)[1])
    def tick(self):
        self.t += .04
        if not self.get_mapped(): return False
        self.cube_area.queue_draw(); self.show_clock()
        if self.weather: self.queue_draw_area(0, 0, self.get_allocated_width(), self.sky_h + 4)
        return True
    def load_bg(self, path):
        if not path: return None
        from gi.repository import GdkPixbuf
        try: return GdkPixbuf.Pixbuf.new_from_file(path)
        except GLib.Error: return None
    def paint_bg(self, cr, W, H):
        """The user's picture, filling the whole menu (cropped, never stretched), dimmed so the text stays readable."""
        from gi.repository import GdkPixbuf
        if not self.bg_fit or self.bg_fit[0] != (W, H):
            k = max(W / self.bg.get_width(), H / self.bg.get_height())
            pb = self.bg.scale_simple(max(W, int(self.bg.get_width() * k + .5)), max(H, int(self.bg.get_height() * k + .5)), GdkPixbuf.InterpType.BILINEAR)
            self.bg_fit = ((W, H), pb)
        pb = self.bg_fit[1]
        Gdk.cairo_set_source_pixbuf(cr, pb, (W - pb.get_width()) / 2, (H - pb.get_height()) / 2); cr.fill_preserve()
        cr.set_source_rgba(.04, .06, .16, .60); cr.fill_preserve()
    def show_clock(self):
        now = time.localtime(); text = ar("%d:%02d" % (now.tm_hour % 12 or 12, now.tm_min)) + (" ص" if now.tm_hour < 12 else " م")
        if self.clock_label.get_text() != text: self.clock_label.set_text(text)
    def draw_cube(self, w, cr):
        s = .26; bob = math.sin(self.t * 2.4) * 3
        cr.translate(48, 104 + bob); cr.scale(s, s); cr.translate(-art.AX, -art.AY); self.h.render_document(cr, self.rect)
    def on_draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height(); r = 30
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        def rr(x, y, w_, h_, r_):
            cr.new_sub_path(); cr.arc(x + w_ - r_, y + r_, r_, -math.pi / 2, 0); cr.arc(x + w_ - r_, y + h_ - r_, r_, 0, math.pi / 2)
            cr.arc(x + r_, y + h_ - r_, r_, math.pi / 2, math.pi); cr.arc(x + r_, y + r_, r_, math.pi, 1.5 * math.pi); cr.close_path()
        rr(1.5, 1.5, W - 3, H - 3, r)
        if self.bg:
            self.paint_bg(cr, W, H); cr.set_source_rgba(1, 1, 1, .22); cr.set_line_width(3); cr.stroke(); return False
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .09, .12, .25); g.add_color_stop_rgb(.55, .12, .18, .36); g.add_color_stop_rgb(1, .06, .36, .45)
        cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .22); cr.set_line_width(3); cr.stroke()
        if self.weather is not None or True:
            import cube_weather as wx_
            cr.save(); rr(1.5, 1.5, W - 3, H - 3, r); cr.clip(); cr.rectangle(0, 0, W, self.sky_h); cr.clip()
            cr.push_group(); wx_.scene(cr, W, self.sky_h, self.weather, self.t)
            fade = cairo.LinearGradient(0, self.sky_h * .45, 0, self.sky_h); fade.add_color_stop_rgba(0, 0, 0, 0, 1); fade.add_color_stop_rgba(1, 0, 0, 0, 0)
            cr.pop_group_to_source(); cr.mask(fade)
            sh = cairo.LinearGradient(0, 0, 0, self.sky_h); sh.add_color_stop_rgba(0, 0, 0, .1, .30); sh.add_color_stop_rgba(1, 0, 0, .1, 0); cr.set_source(sh); cr.rectangle(0, 0, W, self.sky_h); cr.fill()
            cr.restore()
        cr.save(); rr(1.5, 1.5, W - 3, H - 3, r); cr.clip()
        for i, (bx, by, br, a) in enumerate(((W * .85, -20, 150, .10), (W * .1, H * .95, 130, .07), (W * .6, H * .5, 90, .04))):
            cr.set_source_rgba(1, 1, 1, a); cr.arc(bx + math.sin(self.t + i) * 8, by + math.cos(self.t * .8 + i) * 6, br, 0, math.tau); cr.fill()
        cr.restore()
        return False


# ------------------------------------------------------------------ Cube's style: color, shape, glasses, clothes, hat
PRESETS = [("بنوتي", dict(color="pink", shape="soft", clothes="dress", hat="bow", cheeks="blush", antenna="heart")), ("أميرة", dict(color="lavender", shape="round", clothes="dress3", hat="crown", cheeks="sparkle", antenna="star")),
           ("جنينة", dict(color="mint", shape="soft", clothes="dress2", hat="flowers", cheeks="hearts", antenna="flower")), ("أرنوبة", dict(color="white", shape="round", clothes="apron", hat="bunny", cheeks="freckles", extra="pearls")),
           ("قطة", dict(color="peach", shape="soft", clothes="sweater", hat="catears", cheeks="blush", antenna="heart")), ("سوبر هيرو", dict(clothes="cape", hat="none", glasses="sun", antenna="star", extra="wings")),
           ("مهندس", dict(color="sky", clothes="vest", hat="cap", glasses="round", antenna="bulb")), ("مدرّج", dict(clothes="tie", hat="grad", glasses="thick")),
           ("جيمر", dict(color="night", clothes="hoodie", hat="beanie", extra="headphones", glasses="sun", antenna="bulb")), ("ملاك", dict(color="white", clothes="none", hat="halo", extra="wings", cheeks="blush")),
           ("الكابتن", family.OUTFITS["captain"]), ("الرياضي", family.OUTFITS["sporty"])]
OPTIONS = {
    "color": ("اللون", [("white", "أبيض"), ("sky", "سماوي"), ("pink", "وردي"), ("lavender", "بنفسجي"), ("mint", "نعناع"), ("peach", "خوخي"), ("steel", "رمادي"), ("night", "ليلي")]),
    "shape": ("الشكل", [("sharp", "حاد"), ("square", "مربع"), ("soft", "ناعم"), ("round", "دايرة")]),
    "glasses": ("النضارة", [("none", "من غير"), ("round", "دايرة"), ("square", "مربعة"), ("sun", "شمس"), ("thick", "تخينة"), ("goggles", "نضارة سباحة")]),
    "clothes": ("اللبس", [("none", "من غير"), ("dress", "فستان وردي"), ("dress2", "فستان سماوي"), ("dress3", "فستان أميرة"), ("hoodie", "هودي"), ("sweater", "سويتر مقلّم"), ("apron", "مريلة"),
                          ("cape", "كاب سوبر"), ("tie", "كرافتة"), ("bow", "فيونكة"), ("scarf", "وشاح"), ("vest", "جاكيت"), ("jersey", "تيشيرت"), ("stripes", "فانلة الكابتن"), ("bigvest", "فانلة سلة واسعة")]),
    "hat": ("الطاقية والراس", [("none", "من غير"), ("bow", "فيونكة"), ("crown", "تاج"), ("flowers", "ورد"), ("catears", "ودان قطة"), ("bunny", "ودان أرنب"), ("beanie", "بيريه صوف"),
                               ("halo", "هالة"), ("grad", "تخرّج"), ("cap", "كاب"), ("party", "حفلة"), ("fez", "طربوش"), ("sweatband", "عصابة راس"), ("capback", "كاب بالمقلوب")]),
    "antenna": ("راس الأنتينا", [("none", "من غير أنتينا"), ("ball", "كورة"), ("heart", "قلب"), ("star", "نجمة"), ("flower", "وردة"), ("bulb", "لمبة"), ("ring", "حلقة"), ("bolt", "برق"), ("moon", "هلال")]),
    "antstem": ("شكل الأنتينا", [("spring", "سوستة"), ("rod", "عصاية"), ("bent", "معووجة"), ("curl", "ملفوفة"), ("twin", "أنتينتين")]),
    "antcolor": ("لون الأنتينا", [("auto", "على حسب مزاجه"), ("red", "أحمر"), ("yellow", "أصفر"), ("green", "أخضر"), ("blue", "أزرق"), ("pink", "وردي"), ("purple", "بنفسجي"), ("white", "أبيض"), ("black", "أسود")]),
    "cheeks": ("الخدود", [("none", "من غير"), ("blush", "إحمرار"), ("hearts", "قلوب"), ("freckles", "نمش"), ("sparkle", "لمعة")]),
    "extra": ("إكسسوار", [("none", "من غير"), ("headphones", "سماعات"), ("wings", "أجنحة"), ("pearls", "عقد لؤلؤ"), ("scarfmini", "كوفية صغيرة"), ("coach", "شنب وصفّارة"), ("bandage", "لزقة جروح")]),
    "shoes": ("الجزمة", [("none", "من غير"), ("boots", "جزمة كورة"), ("sneakers", "كوتشي")]),
}
class StyleWindow(Gtk.Window):
    def __init__(self, cfg, on_change, who="main"):
        install_css(); super().__init__(title="شكل " + CUBE); self.cfg, self.on_change = cfg, on_change; self.who = who; self._loading = True
        self.set_default_size(720, 560); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.get_style_context().add_class("cube-win")
        self._save_id = 0; self.t = 0.0
        root = Gtk.Box(spacing=0); self.add(root)
        # preview side
        self.prev = Gtk.DrawingArea(); self.prev.set_size_request(260, -1); self.prev.connect("draw", self.draw_preview); root.pack_start(self.prev, False, False, 0)
        sc = Gtk.ScrolledWindow(); sc.set_overlay_scrolling(False); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); root.pack_start(sc, True, True, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); body.set_border_width(16); sc.add(body)
        glyphs = {"color": ("◐", "pink"), "shape": ("▣", "blue"), "glasses": ("◎", "yellow"), "clothes": ("❖", "green"), "hat": ("▲", "cyan"), "antenna": ("●", "pink"), "antstem": ("⌇", "blue"), "antcolor": ("◐", "green"), "cheeks": ("☺", "yellow"), "extra": ("✧", "blue"), "shoes": ("▬", "green")}
        self.radios = {}
        wc = card("مين هتلبّسه؟", "إخواته بيطلعوا زيه بلون مختلف، وتقدر تغيّر كل واحد لوحده.", "☺", "cyan"); body.pack_start(wc, False, False, 0)
        wr = Gtk.Box(spacing=8); wr.set_homogeneous(True); wc.pack_start(wr, False, False, 0)
        self.who_btns = {}; lead = None
        for key in ("main", "big", "small"):
            b = Gtk.RadioButton.new_with_label_from_widget(lead, self.who_name(key)); lead = lead or b; b.set_mode(False); b.get_style_context().add_class("chip")
            b.connect("toggled", lambda w, k=key: w.get_active() and not self._loading and self.show_who(k)); self.who_btns[key] = b; wr.pack_start(b, True, True, 0)
        pc = card("ستايلات جاهزة", "دوس على واحد وهيلبس كله مرة واحدة.", "★", "yellow"); body.pack_start(pc, False, False, 0)
        pf = Gtk.FlowBox(); pf.set_selection_mode(Gtk.SelectionMode.NONE); pf.set_max_children_per_line(5); pf.set_column_spacing(8); pf.set_row_spacing(8); pc.pack_start(pf, False, False, 0)
        for nm, preset in PRESETS:
            pb = Gtk.Button(label=nm); pb.get_style_context().add_class("try"); pb.connect("clicked", lambda _w, p=preset: self.apply_preset(p)); pf.add(pb)
        rb = Gtk.Button(label="🎲 عشوائي".replace("🎲 ", "")); rb.get_style_context().add_class("ok"); rb.connect("clicked", lambda *_: self.apply_preset({k: random.choice(v[1])[0] for k, v in OPTIONS.items() if k != "shape"})); pf.add(rb)
        for key, (title, opts) in OPTIONS.items():
            c = card(title, None, glyphs[key][0], glyphs[key][1]); body.pack_start(c, False, False, 0)
            fl = Gtk.FlowBox(); fl.set_selection_mode(Gtk.SelectionMode.NONE); fl.set_max_children_per_line(6); fl.set_column_spacing(8); fl.set_row_spacing(8); fl.set_homogeneous(False)
            first = None
            for val, label in opts:
                b = Gtk.RadioButton.new(None) if first is None else Gtk.RadioButton.new_from_widget(first); first = first or b
                b.set_mode(False)
                if key == "color": b.get_style_context().add_class("sw"); b.get_style_context().add_class("sw-" + val); b.set_tooltip_text(label); b.set_size_request(40, 40); b.set_halign(Gtk.Align.CENTER)
                else: b.set_label(label); b.get_style_context().add_class("chip"); b.get_style_context().add_class("chip-s")
                self.radios[(key, val)] = b
                b.connect("toggled", lambda w, k=key, v=val: w.get_active() and self.pick(k, v)); fl.add(b)
            c.pack_start(fl, False, False, 0)
        bar = Gtk.Box(spacing=10); ok = Gtk.Button(label="تمام كده"); ok.get_style_context().add_class("ok"); ok.connect("clicked", lambda *_: self.close())
        rs = self.reset_btn = Gtk.Button(label="رجّعني زي الأول"); rs.get_style_context().add_class("ghost"); rs.connect("clicked", self.reset)
        bar.pack_start(ok, False, False, 0); bar.pack_start(rs, False, False, 0); body.pack_start(bar, False, False, 0)
        self.connect("delete-event", lambda *_: (self.flush(), False)[1]); GLib.timeout_add(40, self.tick); self.show_all(); self.show_who(who)
    def who_name(self, key): return CUBE if key == "main" else BRO_NAMES[key]
    def look(self):
        if self.who == "main": return {k: self.cfg["style_" + k] for k in family.STYLE_KEYS}
        return family.brother_style(self.who, self.cfg)
    def show_who(self, who):
        """Point every choice at the cube being dressed."""
        self.who = who; self._loading = True; self.who_btns[who].set_active(True)
        for k, v in self.look().items():
            if (k, v) in self.radios: self.radios[(k, v)].set_active(True)
        self.reset_btn.set_label("رجّعني زي الأول" if who == "main" else "رجّعه زي الأول"); self._loading = False
    def tick(self):
        self.t += .04
        if not self.get_mapped(): return self.get_realized()
        self.prev.queue_draw(); return True
    def apply_preset(self, p):
        now = self.look()
        full = dict(color="white" if self.who == "main" else now["color"], shape=now["shape"], glasses="none", clothes="none", hat="none", antenna="ball", antstem="spring", antcolor="auto", cheeks="none", extra="none", shoes="none"); full.update(p)
        for k, v in full.items():
            if (k, v) in self.radios: self.radios[(k, v)].set_active(True)
    def pick(self, k, v):
        if self._loading: return
        if self.who == "main": self.cfg["style_" + k] = v
        else: self.cfg["bro_" + self.who] = dict(self.cfg["bro_" + self.who], **{k: v})      # a new dict: the default one is shared
        self.on_change()
        if self._save_id: GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(400, self.flush)
    def flush(self):
        if self._save_id: GLib.source_remove(self._save_id)
        self._save_id = 0; self.cfg.save(); return False
    def reset(self, *_):
        if self.who != "main":
            self.cfg["bro_" + self.who] = {}; self.on_change(); self.cfg.save(); self.show_who(self.who); return
        for k in OPTIONS: self.cfg["style_" + k] = DEFAULTS["style_" + k]
        self.on_change(); self.cfg.save(); self.destroy()
    def draw_preview(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .1, .15, .3); g.add_color_stop_rgb(1, .1, .55, .65); cr.set_source(g); cr.paint()
        for i in range(6):
            cr.set_source_rgba(1, 1, 1, .06); cr.arc((i * 83 + 30) % W, H - ((self.t * 18 + i * 61) % (H + 30)) + 10, 14 + (i % 3) * 8, 0, math.tau); cr.fill()
        saved = dict(art.STYLE), art.HEAD["w"]
        art.STYLE.update(self.look()); art.HEAD["w"] = art.COLORS.get(art.STYLE["color"], art.COLORS["white"])
        try: svg = art.svg("w", "happy", 0, "wave")
        finally: art.STYLE.update(saved[0]); art.HEAD["w"] = saved[1]
        h = Rsvg.Handle.new_from_data(svg.encode()); r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = art.VBW; r.height = art.VBH
        s = .78; bob = math.sin(self.t * 2.2) * 4
        cr.save(); cr.translate(W / 2, H * .82 + bob); cr.scale(s, s); cr.translate(-art.AX, -art.AY); h.render_document(cr, r); cr.restore()
        lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 20")); lay.set_text("شكل " + self.who_name(self.who), -1)
        tw, th = lay.get_pixel_size(); cr.set_source_rgb(1, 1, 1); cr.move_to((W - tw) / 2, 18); PangoCairo.show_layout(cr, lay)


# ------------------------------------------------------------------ the loud task alarm
SHOUTS = ["يلا!", "دلوقتي!", "ميعادها جه!", "اصحى!", "يا باشا!!", "خلّص!"]
class TaskAlarm(Gtk.Window):
    """Big popup in the middle of the screen: the task name, with Cube standing on top of it, shouting."""
    TOP = 215
    def __init__(self, item, line, center, on_done, on_snooze, on_ok):
        install_css(); super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.cx, self.cy = center; self.t = 0.0; self.words = []; self.next_word = 0.2; self.closing = False
        self.connect("draw", self.on_draw); self.connect("key-press-event", lambda w, e: (self.leave(on_ok), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.add(root)
        self.stage = Gtk.DrawingArea(); self.stage.set_size_request(620, self.TOP); self.stage.connect("draw", self.draw_stage); root.pack_start(self.stage, False, False, 0)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); card.get_style_context().add_class("alarm-card"); root.pack_start(card, False, False, 0)
        pill = Gtk.Label(label="ميعاد مهمة!"); pill.get_style_context().add_class("alarm-pill"); pill.set_halign(Gtk.Align.CENTER); card.pack_start(pill, False, False, 0)
        nm = Gtk.Label(label=item["text"]); nm.get_style_context().add_class("alarm-name"); nm.set_line_wrap(True); nm.set_justify(Gtk.Justification.CENTER); nm.set_max_width_chars(26); card.pack_start(nm, False, False, 0)
        if item.get("due"):
            tm = Gtk.Label(label=fmt_due(item["due"])); tm.get_style_context().add_class("alarm-time"); card.pack_start(tm, False, False, 0)
        ln = Gtk.Label(label=line); ln.get_style_context().add_class("alarm-line"); ln.set_line_wrap(True); ln.set_justify(Gtk.Justification.CENTER); card.pack_start(ln, False, False, 4)
        bar = Gtk.Box(spacing=12); bar.set_halign(Gtk.Align.CENTER); card.pack_start(bar, False, False, 6)
        for cls, txt, fn in (("a-done", "خلّصتها ✓", on_done), ("a-snooze", "أجّلها ١٠ دقايق", on_snooze), ("a-ok", "تمام", on_ok)):
            b = Gtk.Button(label=txt); b.get_style_context().add_class(cls); b.connect("clicked", lambda _w, f=fn: self.leave(f)); bar.pack_start(b, False, False, 0)
        self.show_all(); w, h = self.get_size(); self.move(int(self.cx - w / 2), int(self.cy - h / 2 + 40))
        GLib.timeout_add(33, self.tick); self.present()
    def leave(self, fn):
        if self.closing: return
        self.closing = True; self.destroy(); GLib.idle_add(lambda: (fn(), False)[1])
    def tick(self):
        if self.closing or not self.get_mapped(): return not self.closing
        self.t += .033; self.next_word -= .033
        if self.next_word <= 0:
            self.next_word = random.uniform(.35, .7); side = random.choice((-1, 1))
            self.words.append(dict(txt=random.choice(SHOUTS), x=310 + side * random.uniform(110, 190), y=random.uniform(60, 120), rot=random.uniform(-.35, .35) * side, age=0.0))
        for w in self.words: w["age"] += .033
        self.words = [w for w in self.words if w["age"] < 1.4]
        self.stage.queue_draw(); return True
    def on_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER); return False
    def draw_stage(self, w, cr):
        W = w.get_allocated_width(); top = self.TOP; t = self.t
        phase = int(t * 5) % 2
        h = Rsvg.Handle.new_from_data(art.svg("y", "ouch" if phase == 0 else "oh", 0, "up" if phase == 0 else "out").encode())
        rect = Rsvg.Rectangle(); rect.x = rect.y = 0; rect.width = art.VBW; rect.height = art.VBH
        s = .62; hop = abs(math.sin(t * 7)) * 16; shake = math.sin(t * 38) * 2.2
        cx, base = W / 2 + shake, top + 6 - hop
        # shout burst: radiating strokes around the head
        head_y = base - 187 * s * 1.0
        cr.save(); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(14):
            a = i * math.tau / 14 + t * 1.5; r0 = 112 + 8 * math.sin(t * 9 + i); r1 = r0 + 22 + 10 * math.sin(t * 9 + i * 2)
            cr.set_source_rgba(1, .82, .25, .85); cr.set_line_width(5); cr.move_to(cx + math.cos(a) * r0 * 1.15, head_y + math.sin(a) * r0 * .85); cr.line_to(cx + math.cos(a) * r1 * 1.15, head_y + math.sin(a) * r1 * .85); cr.stroke()
        cr.restore()
        cr.save(); cr.translate(cx, base); cr.rotate(math.radians(math.sin(t * 20) * 3)); cr.scale(s, s); cr.translate(-art.AX, -art.AY); h.render_document(cr, rect); cr.restore()
        # shout words flying out
        for wd in self.words:
            u = wd["age"] / 1.4; alpha = 1 - u * u
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 24")); lay.set_text(wd["txt"], -1); tw, th = lay.get_pixel_size()
            cr.save(); cr.translate(max(80, min(W - 80, wd["x"])), wd["y"] - u * 40); cr.rotate(wd["rot"]); cr.scale(.7 + .5 * min(1, u * 4), .7 + .5 * min(1, u * 4)); cr.translate(-tw / 2, -th / 2)
            cr.move_to(0, 0); PangoCairo.layout_path(cr, lay); cr.set_source_rgba(.1, .08, .15, alpha); cr.set_line_width(7); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke_preserve(); cr.set_source_rgba(1, .85, .25, alpha); cr.fill(); cr.restore()


class PrayerAlarm(TaskAlarm):
    """The adhan: the same big popup as a task, but Cube is calm and himself, waving under a crescent."""
    def __init__(self, name, line, when, center, on_done, on_ok, pill="ميعاد الصلاة", title=None, done="صلّيت ✓"):
        install_css(); Gtk.Window.__init__(self, type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.cx, self.cy = center; self.t = 0.0; self.closing = False
        self.connect("draw", self.on_draw); self.connect("key-press-event", lambda w, e: (self.leave(on_ok), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        root = self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.add(root)
        self.stage = Gtk.DrawingArea(); self.stage.set_size_request(620, self.TOP); self.stage.connect("draw", self.draw_stage); root.pack_start(self.stage, False, False, 0)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); card.get_style_context().add_class("alarm-card"); root.pack_start(card, False, False, 0)
        pill = Gtk.Label(label=pill); pill.get_style_context().add_class("alarm-pill"); pill.set_halign(Gtk.Align.CENTER); card.pack_start(pill, False, False, 0)
        for cls, text in (("alarm-name", title or "أذان " + name), ("alarm-time", when), ("alarm-line", line)):
            lb = Gtk.Label(label=text); lb.get_style_context().add_class(cls); lb.set_line_wrap(True); lb.set_justify(Gtk.Justification.CENTER); lb.set_max_width_chars(34); card.pack_start(lb, False, False, 2)
        bar = Gtk.Box(spacing=12); bar.set_halign(Gtk.Align.CENTER); card.pack_start(bar, False, False, 6)
        for cls, txt, fn in (("a-done", done, on_done), ("a-ok", "تمام", on_ok)):
            b = Gtk.Button(label=txt); b.get_style_context().add_class(cls); b.connect("clicked", lambda _w, f=fn: self.leave(f)); bar.pack_start(b, False, False, 0)
        self.show_all(); w, h = self.get_size(); self.move(int(self.cx - w / 2), int(self.cy - h / 2 + 40))
        GLib.timeout_add(33, self.tick); self.present()
    def tick(self):
        if self.closing or not self.get_mapped(): return not self.closing
        self.t += .033; self.stage.queue_draw(); return True
    def draw_stage(self, w, cr):
        W = w.get_allocated_width(); t = self.t
        blink = (t % 3.5) > 3.35
        h = Rsvg.Handle.new_from_data(art.svg("w", "blink" if blink else "happy", 0, "wave" if int(t * 2) % 2 == 0 else "wave2").encode())
        rect = Rsvg.Rectangle(); rect.x = rect.y = 0; rect.width = art.VBW; rect.height = art.VBH
        cx, base, s = W / 2, self.TOP + 6 - abs(math.sin(t * 1.6)) * 5, .62
        cr.save(); cr.translate(cx, base); cr.scale(s, s); cr.translate(-art.AX, -art.AY); h.render_document(cr, rect); cr.restore()
        def moon(dx, dy, r):
            cr.push_group(); cr.arc(dx, dy, r, 0, math.tau); cr.set_source_rgb(1, .82, .25); cr.fill()
            cr.set_operator(cairo.OPERATOR_CLEAR); cr.arc(dx + r * .45, dy - r * .25, r * .82, 0, math.tau); cr.fill()
            cr.pop_group_to_source(); cr.paint()
        moon(cx + 150, 78, 34)
        for i, (dx, dy, r) in enumerate(((-165, 66, 9), (-118, 132, 6), (196, 130, 7), (112, 34, 5))):
            a = .55 + .45 * math.sin(t * 2 + i * 1.7); x, y = cx + dx, dy
            for k in range(10):
                an = k * math.pi / 5 - math.pi / 2; rr = r * (1 if k % 2 == 0 else .45)
                (cr.move_to if k == 0 else cr.line_to)(x + math.cos(an) * rr, y + math.sin(an) * rr)
            cr.close_path(); cr.set_source_rgba(1, .82, .25, a); cr.fill()


# ------------------------------------------------------------------ a small window just for typing requests
EXAMPLES = ["ماتش المنتخب امتى؟", "دور على أحسن مطعم كشري", "ضيف مهمة أراجع الكود الساعة ٥ م", "ذكرني أشرب مية بعد ٢٠ دقيقة", "قولي نكتة", "العب كروت الذاكرة"]
class CommandWindow(Gtk.Window):
    def __init__(self, center, on_command, name=None):
        install_css(); super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.on_command = on_command; self.cx, self.cy = center
        self.connect("draw", self.on_draw); self.connect("key-press-event", lambda w, e: (self.close(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); box.set_border_width(24); self.add(box)
        top = Gtk.Box(); t = Gtk.Label(label="اطلب من " + (name or CUBE)); t.set_xalign(0); t.get_style_context().add_class("home-title"); top.pack_start(t, True, True, 0)
        x = Gtk.Button(label="✖"); x.get_style_context().add_class("home-x"); x.connect("clicked", lambda *_: self.close()); top.pack_start(x, False, False, 0); box.pack_start(top, False, False, 0)
        s = Gtk.Label(label="اكتب اللي عايزه بالمصري أو بالإنجليزي: يفتح مواقع، يدوّر، يضيف مهام، يلعب معاك.."); s.set_xalign(0); s.get_style_context().add_class("home-sub"); s.set_line_wrap(True); box.pack_start(s, False, False, 0)
        row = Gtk.Box(spacing=8); self.entry = Gtk.Entry(); self.entry.get_style_context().add_class("cmd-entry"); self.entry.set_size_request(560, -1); self.entry.set_placeholder_text("اكتب طلبك هنا واضغط Enter..")
        go = Gtk.Button(label="يلا"); go.get_style_context().add_class("cmd-go")
        self.entry.connect("activate", self.submit); go.connect("clicked", self.submit)
        row.pack_start(self.entry, True, True, 0); row.pack_start(go, False, False, 0); box.pack_start(row, False, False, 0)
        lab = Gtk.Label(label="جرّب:"); lab.set_xalign(0); lab.get_style_context().add_class("sec-title"); box.pack_start(lab, False, False, 0)
        fl = Gtk.FlowBox(); fl.set_selection_mode(Gtk.SelectionMode.NONE); fl.set_column_spacing(8); fl.set_row_spacing(8); fl.set_max_children_per_line(3); box.pack_start(fl, False, False, 0)
        for ex in EXAMPLES:
            b = Gtk.Button(label=ex); b.get_style_context().add_class("cmd-chip"); b.connect("clicked", lambda _w, e=ex: (self.entry.set_text(e), self.entry.grab_focus(), self.entry.set_position(-1))); fl.add(b)
        self.show_all(); w, h = self.get_size(); self.move(int(self.cx - w / 2), int(self.cy - h / 2))
        GLib.timeout_add(500, lambda: (self.connect("focus-out-event", lambda *_: (self.close(), False)[1]), False)[1]); self.present(); self.entry.grab_focus()
    def submit(self, *_):
        t = self.entry.get_text().strip()
        if t: self.close(); GLib.idle_add(lambda: (self.on_command(t), False)[1])
    def on_draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height(); r = 26
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.new_sub_path(); cr.arc(W - 1.5 - r, 1.5 + r, r, -math.pi / 2, 0); cr.arc(W - 1.5 - r, H - 1.5 - r, r, 0, math.pi / 2); cr.arc(1.5 + r, H - 1.5 - r, r, math.pi / 2, math.pi); cr.arc(1.5 + r, 1.5 + r, r, math.pi, 1.5 * math.pi); cr.close_path()
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .09, .12, .25); g.add_color_stop_rgb(1, .06, .36, .45); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .22); cr.set_line_width(3); cr.stroke(); return False


# ------------------------------------------------------------------ the summary of a web search
class ResearchWindow(Gtk.Window):
    def __init__(self, center, query, on_open=None):
        install_css(); super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.cx, self.cy = center; self.on_open = on_open
        self.connect("draw", self.on_draw); self.connect("key-press-event", lambda w, e: (self.destroy(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.box.set_border_width(24); self.add(self.box)
        top = Gtk.Box(); t = Gtk.Label(label="ملخّص: " + query); t.set_xalign(0); t.set_line_wrap(True); t.set_max_width_chars(46); t.get_style_context().add_class("home-title"); top.pack_start(t, True, True, 0)
        x = Gtk.Button(label="✖"); x.get_style_context().add_class("home-x"); x.set_valign(Gtk.Align.START); x.connect("clicked", lambda *_: self.destroy()); top.pack_start(x, False, False, 0); self.box.pack_start(top, False, False, 0)
        self.status = Gtk.Label(label="بدوّر.. ثواني"); self.status.set_xalign(0); self.status.get_style_context().add_class("home-sub"); self.box.pack_start(self.status, False, False, 0)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); self.box.pack_start(self.body, False, False, 0)
        self.show_all(); self.place()
    def place(self):
        w, h = self.get_size(); self.move(int(self.cx - w / 2), int(max(20, self.cy - h / 2)))
    def progress(self, text): self.status.set_text(text)
    def add_overview(self, text, card=False):
        """Google's AI Overview, shown on top (sent by the Cube browser extension)."""
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); card.set_border_width(12); card.get_style_context().add_class("cmd-chip")
        t = Gtk.Label(label="أول نتيجة من جوجل" if card else "ملخّص جوجل (AI Overview)"); t.set_xalign(0); t.get_style_context().add_class("sec-title"); card.pack_start(t, False, False, 0)
        l = Gtk.Label(label=text); l.set_xalign(0); l.set_line_wrap(True); l.set_max_width_chars(60); l.set_selectable(True); l.get_style_context().add_class("res-point"); card.pack_start(l, False, False, 0)
        n = Gtk.Label(label="ده كلام جوجل مش كلامي.. راجعه قبل ما تعتمد عليه."); n.set_xalign(0); n.get_style_context().add_class("home-sub"); card.pack_start(n, False, False, 0)
        self.box.pack_start(card, False, False, 0); self.box.reorder_child(card, 2); card.show_all(); self.resize(1, 1); GLib.idle_add(lambda: (self.place(), False)[1])
    def sources(self, items):
        """Numbered links with the site and the page's date."""
        if not items: return
        lab = Gtk.Label(label="المصادر:"); lab.set_xalign(0); lab.get_style_context().add_class("sec-title"); self.body.pack_start(lab, False, False, 0)
        for i, it in enumerate(items, 1):
            site = __import__("urllib.parse").parse.urlparse(it["url"]).hostname or ""
            b = Gtk.Button(); b.get_style_context().add_class("cmd-chip"); b.set_halign(Gtk.Align.FILL)
            l = Gtk.Label(label="[%d] %s\n%s · %s" % (i, (it["title"] or it["url"])[:60], site.replace("www.", ""), it.get("date") or "من غير تاريخ")); l.set_xalign(0); l.set_line_wrap(True); l.set_max_width_chars(54); b.add(l); b.set_tooltip_text(it["url"])
            b.connect("clicked", lambda _w, u=it["url"]: self.on_open and self.on_open(u)); self.body.pack_start(b, False, False, 0)
    def google_button(self, query):
        b = Gtk.Button(label="دوّر في جوجل"); b.get_style_context().add_class("cmd-go")
        u = "https://www.google.com/search?q=" + __import__("urllib.parse").parse.quote_plus(query)
        b.connect("clicked", lambda *_: self.on_open and self.on_open(u)); self.body.pack_start(b, False, False, 0)
    def fill(self, res):
        text = res.get("direct") or res.get("ai")
        if text:
            self.status.set_text("من المصدر نفسه:" if res.get("direct") else "إجابة ذكاء اصطناعي من غير مصادر.. راجعها." if res.get("unsourced") else "إجابة ذكاء اصطناعي من الصفحات دي.. ممكن تغلط.")
            l = Gtk.Label(label=text); l.set_xalign(0); l.set_yalign(0); l.set_line_wrap(True); l.set_max_width_chars(58); l.set_width_chars(46); l.set_selectable(True); l.get_style_context().add_class("res-point")
            sw = Gtk.ScrolledWindow(); sw.set_overlay_scrolling(False); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.set_propagate_natural_height(True); sw.set_max_content_height(380); sw.add(l)
            self.body.pack_start(sw, False, False, 0); self.sources(res["items"]); self.google_button(res.get("query", ""))
            self.body.show_all(); l.select_region(0, 0); sw.set_min_content_height(min(380, l.get_preferred_height_for_width(sw.get_preferred_width()[1] or 480)[1])); self.resize(1, 1); GLib.idle_add(lambda: (self.place(), False)[1]); return
        if res.get("error") or not res["items"]:
            self.status.set_text(res.get("error") or "ملقيتش حاجة.")
            self.google_button(res.get("query", ""))
            self.body.show_all(); self.resize(1, 1); self.place(); return
        self.status.set_text("الذكاء الاصطناعي مردّش.. دي جمل من الصفحات نفسها:")
        def label(txt, cls, wrap=60):
            l = Gtk.Label(label=txt); l.set_xalign(0); l.set_line_wrap(True); l.set_max_width_chars(wrap); l.set_selectable(True); l.get_style_context().add_class(cls); return l
        for s in res["summary"]:
            row = Gtk.Box(spacing=8); dot = Gtk.Label(label="●"); dot.get_style_context().add_class("sec-title"); dot.set_valign(Gtk.Align.START)
            row.pack_start(dot, False, False, 0); row.pack_start(label(s if len(s) < 260 else s[:257] + "…", "res-point"), True, True, 0); self.body.pack_start(row, False, False, 0)
        if not res["summary"]: self.body.pack_start(label("مفيش جمل واضحة في الصفحات، افتح المصادر تحت.", "res-point"), False, False, 0)
        self.sources(res["items"])
        self.body.show_all(); self.resize(1, 1); GLib.idle_add(lambda: (self.place(), False)[1])
    def on_draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height(); r = 26
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.new_sub_path(); cr.arc(W - 1.5 - r, 1.5 + r, r, -math.pi / 2, 0); cr.arc(W - 1.5 - r, H - 1.5 - r, r, 0, math.pi / 2); cr.arc(1.5 + r, H - 1.5 - r, r, math.pi / 2, math.pi); cr.arc(1.5 + r, 1.5 + r, r, math.pi, 1.5 * math.pi); cr.close_path()
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .09, .12, .25); g.add_color_stop_rgb(1, .10, .30, .35); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .22); cr.set_line_width(3); cr.stroke(); return False


# ------------------------------------------------------------------ prayer times and meeting mode windows
class PopWindow(Gtk.Window):
    """Borderless rounded dark window centred on the screen, Esc closes it. Subclasses fill self.box."""
    def __init__(self, center, title, sub=None, close_on_blur=True):
        install_css(); super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.cx, self.cy = center; self.connect("draw", self.on_draw)
        self.connect("key-press-event", lambda w, e: (self.destroy(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); self.box.set_border_width(24); self.add(self.box)
        top = Gtk.Box(); t = Gtk.Label(label=title); t.set_xalign(0); t.get_style_context().add_class("home-title"); top.pack_start(t, True, True, 0)
        x = Gtk.Button(label="✖"); x.get_style_context().add_class("home-x"); x.connect("clicked", lambda *_: self.destroy()); top.pack_start(x, False, False, 0); self.box.pack_start(top, False, False, 0)
        if sub:
            s = Gtk.Label(label=sub); s.set_xalign(0); s.set_line_wrap(True); s.get_style_context().add_class("home-sub"); self.box.pack_start(s, False, False, 0)
        self.close_on_blur = close_on_blur
        keep_over_cube(self); movable(self)
    def finish(self):
        self.show_all(); place(self, self.cx); self.present()
    def on_draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height(); r = 26
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.new_sub_path(); cr.arc(W - 1.5 - r, 1.5 + r, r, -math.pi / 2, 0); cr.arc(W - 1.5 - r, H - 1.5 - r, r, 0, math.pi / 2); cr.arc(1.5 + r, H - 1.5 - r, r, math.pi / 2, math.pi); cr.arc(1.5 + r, 1.5 + r, r, math.pi, 1.5 * math.pi); cr.close_path()
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .09, .12, .25); g.add_color_stop_rgb(1, .06, .36, .45); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .22); cr.set_line_width(3); cr.stroke(); return False

class AnswerWindow(PopWindow):
    """The text of Google's top result, read by the browser extension."""
    def __init__(self, center, query, text, max_h):
        super().__init__(center, "من جوجل: " + (query if len(query) < 40 else query[:38] + "…"))
        l = Gtk.Label(label=text); l.set_xalign(0); l.set_yalign(0); l.set_line_wrap(True); l.set_max_width_chars(56); l.set_width_chars(46); l.set_selectable(True); l.get_style_context().add_class("res-point")
        sw = Gtk.ScrolledWindow(); sw.set_overlay_scrolling(False); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.set_propagate_natural_height(True); sw.set_max_content_height(int(max_h)); sw.add(l)
        self.box.pack_start(sw, False, False, 0); self.finish(); l.select_region(0, 0)

class PrayerWindow(PopWindow):
    def __init__(self, center, data):
        """data: dict(city, hijri, date, rows=[(arabic name, 'h:mm ص', is_next)], next_text) or dict(error=...)"""
        super().__init__(center, "مواقيت الصلاة", data.get("city"))
        if data.get("error"):
            l = Gtk.Label(label=data["error"]); l.set_line_wrap(True); l.set_xalign(0); l.get_style_context().add_class("row-label"); self.box.pack_start(l, False, False, 0); self.finish(); return
        for txt in (data["date"], data["hijri"]):
            p = Gtk.Label(label=txt); p.set_xalign(0); p.get_style_context().add_class("pill"); p.set_halign(Gtk.Align.START); self.box.pack_start(p, False, False, 0)
        grid = Gtk.Grid(column_spacing=14, row_spacing=8); grid.set_size_request(420, -1); self.box.pack_start(grid, False, False, 0)
        for i, (nm, tm, nxt) in enumerate(data["rows"]):
            a = Gtk.Label(label=nm); a.set_xalign(0); b = Gtk.Label(label=tm); b.set_xalign(1)
            for l in (a, b):
                l.get_style_context().add_class("pray-next" if nxt else "pray-row"); l.set_hexpand(True)
            grid.attach(a, 0, i, 1, 1); grid.attach(b, 1, i, 1, 1)
        n = Gtk.Label(label=data["next_text"]); n.set_xalign(0); n.get_style_context().add_class("next-task"); self.box.pack_start(n, False, False, 0)
        self.finish()

class UpdateWindow(PopWindow):
    """What an update is doing, so nobody closes Cube in the middle of it."""
    def __init__(self, center, version, on_page):
        super().__init__(center, "تحديث كيوب" + (" " + ar(version) if version else ""), close_on_blur=False)
        self.status = Gtk.Label(label="بحمّل التحديث.. ماتقفلش كيوب."); self.status.set_xalign(0); self.status.set_line_wrap(True); self.status.set_max_width_chars(40); self.status.get_style_context().add_class("home-sub")
        self.bar = Gtk.ProgressBar(); self.bar.get_style_context().add_class("cmd-bar"); self.bar.set_show_text(True); self.bar.set_text(ar("0%")); self.bar.set_size_request(340, -1); self.shown = -1
        self.page = Gtk.Button(label="نزّلها من الموقع"); self.page.get_style_context().add_class("cmd-go"); self.page.connect("clicked", lambda *_: on_page()); self.page.set_no_show_all(True)
        for w in (self.status, self.bar, self.page): self.box.pack_start(w, False, False, 0)
        self.finish()
    def progress(self, done, total):
        if not total: self.bar.pulse(); return
        pc = min(100, int(done * 100 / total))
        if pc != self.shown: self.shown = pc; self.bar.set_fraction(pc / 100.0); self.bar.set_text(ar("%d%%" % pc))
    def installing(self): self.bar.set_fraction(1); self.status.set_text("اتحمّل.. بركّبه وأرجعلك. ممكن تظهر نافذة التركيب.")
    def failed(self): self.status.set_text("التحديث مانفعش. نزّل النسخة الجديدة من الموقع وركّبها."); self.bar.hide(); self.page.show()

class RenameWindow(PopWindow):
    def __init__(self, center, current, on_done):
        super().__init__(center, "اسمه الجديد", "اكتب الاسم واضغط Enter.", close_on_blur=False)
        row = Gtk.Box(spacing=8); e = Gtk.Entry(); e.set_text(current); e.set_max_length(14); e.get_style_context().add_class("cmd-entry"); e.set_size_request(300, -1)
        def ok(*_): text = e.get_text().strip(); self.destroy(); on_done(text)
        b = Gtk.Button(label="تمام"); b.get_style_context().add_class("cmd-go"); b.connect("clicked", ok); e.connect("activate", ok)
        row.pack_start(e, True, True, 0); row.pack_start(b, False, False, 0); self.box.pack_start(row, False, False, 0); self.finish(); e.grab_focus()

class SleepWindow(PopWindow):
    """Who sleeps (Cube or a brother) and for how long; or wake a sleeper."""
    def __init__(self, center, who, on_sleep, on_wake, first=None):
        """who: [(key, name, minutes of sleep left or 0), ...]"""
        super().__init__(center, "نوم " + CUBE, "هيطلّع سريره من الشنطة وينام. طول ما %s نايم مفيش تذكيرات ولا أذان، ولو كانوا بيلعبوا الصاحيين يكمّلوا." % CUBE)
        def done(fn, *a): self.destroy(); GLib.idle_add(lambda: (fn(*a), False)[1])
        def button(label, fn):
            b = Gtk.Button(label=label); b.get_style_context().add_class("cmd-go"); b.connect("clicked", lambda *_: fn()); return b
        for key, name, left in who:
            if left: self.box.pack_start(button("صحّي %s (باقي %s د)" % (name, ar(left)), lambda k=key: done(on_wake, k)), False, False, 0)
        pick = Gtk.ComboBoxText(); pick.connect("scroll-event", pass_scroll)
        for key, name, left in who: pick.append(key, "ينيّم: " + name)
        if not (first and pick.set_active_id(first)): pick.set_active(0)
        if len(who) > 1: self.box.pack_start(pick, False, False, 0)
        fl = Gtk.FlowBox(); fl.set_selection_mode(Gtk.SelectionMode.NONE); fl.set_column_spacing(8); fl.set_row_spacing(8); fl.set_max_children_per_line(3); fl.set_size_request(400, -1); self.box.pack_start(fl, False, False, 0)
        for mins, label in ((10, "١٠ دقايق"), (20, "٢٠ دقيقة"), (30, "نص ساعة"), (60, "ساعة"), (120, "ساعتين"), (240, "٤ ساعات")):
            fl.add(button(label, lambda m=mins: done(on_sleep, m, pick.get_active_id())))
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="أو اكتب بنفسك:"); l.get_style_context().add_class("home-sub"); row.pack_start(l, False, False, 0)
        sp = Gtk.SpinButton.new_with_range(1, 720, 5); sp.set_value(45); sp.connect("scroll-event", pass_scroll); row.pack_start(sp, False, False, 0)
        l = Gtk.Label(label="دقيقة"); l.get_style_context().add_class("home-sub"); row.pack_start(l, False, False, 0)
        row.pack_end(button("نام", lambda: (sp.update(), done(on_sleep, sp.get_value_as_int(), pick.get_active_id()))), False, False, 0)
        self.box.pack_start(row, False, False, 0); self.finish()

def cube_picture(style, height=132):
    """A small still picture of a cube wearing this style."""
    saved = dict(art.STYLE), art.HEAD["w"]
    art.STYLE.update(style); art.HEAD["w"] = art.COLORS.get(art.STYLE["color"], art.COLORS["white"])
    try: svg = art.svg("w", "happy", 0, "wave")
    finally: art.STYLE.update(saved[0]); art.HEAD["w"] = saved[1]
    w = int(height * 234 / 352); surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, height); cr = cairo.Context(surf)
    k = height / 352; cr.scale(k, k); cr.translate(art.VBX - 18, art.VBY - 40)
    r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = art.VBW; r.height = art.VBH
    Rsvg.Handle.new_from_data(svg.encode()).render_document(cr, r)
    return Gtk.Image.new_from_surface(surf)

class FamilyWindow(PopWindow):
    """Call the big and little brother, and start a game between them."""
    def __init__(self, center, data, act):
        super().__init__(center, "عيلة " + CUBE, "نادي على إخواته واتفرج عليهم وهما بيلعبوا.", close_on_blur=False)
        here, names = data["members"], data["names"]
        def button(label, fn, cls="cmd-go", on=True):
            b = Gtk.Button(label=label); b.get_style_context().add_class(cls); b.set_sensitive(on); b.connect("clicked", lambda *_: fn()); return b
        def row(*widgets):
            r = Gtk.Box(spacing=8); r.set_homogeneous(True)
            for w in widgets: r.pack_start(w, True, True, 0)
            self.box.pack_start(r, False, False, 0)
        def heading(s):
            l = Gtk.Label(label=s); l.set_xalign(0); l.get_style_context().add_class("sec-title"); self.box.pack_start(l, False, False, 0)
        def again(*what):
            act(*what); self.destroy()
            if what[0] != "play": GLib.idle_add(lambda: (FamilyWindow(center, dict(data, members=members_after(what), playing=False), act), False)[1])
        def members_after(what):
            if what[0] == "call": return sorted(set(here) | set(what[1:]))
            if what[0] == "home": return [k for k in here if len(what) > 1 and k != what[1]]
            return here
        cards = []; self.pictures = {}; self.buttons = {}
        for k in ("big", "small"):
            shown = k in here
            card_ = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); card_.get_style_context().add_class("bro-card")
            pic = self.pictures[k] = cube_picture(data["styles"][k]); pic.set_opacity(1.0 if shown else .5); card_.pack_start(pic, False, False, 0)
            nm = Gtk.Label(label=names[k]); nm.get_style_context().add_class("bro-name"); card_.pack_start(nm, False, False, 0)
            pair = Gtk.Box(spacing=6); pair.set_homogeneous(True)
            self.buttons[("call", k)] = button("نادي", lambda k=k: again("call", k), on=not shown)
            self.buttons[("home", k)] = button("خبّيه", lambda k=k: again("home", k), on=shown)
            for what in ("call", "home"): pair.pack_start(self.buttons[(what, k)], True, True, 0)
            card_.pack_start(pair, False, False, 0); cards.append(card_)
        row(*cards)
        row(button("نادي الاتنين", lambda: again("call", "big", "small"), on=len(here) < 2), button("روّحهم كلهم", lambda: again("home"), on=bool(here)))
        heading("واحد ضد واحد")
        cast = ["main"] + [k for k in ("big", "small") if k in here]
        pairs = [(a, b) for i, a in enumerate(cast) for b in cast[i + 1:]]
        pick = Gtk.ComboBoxText(); pick.connect("scroll-event", pass_scroll)
        for a, b in pairs: pick.append(a + "," + b, "%s  ضد  %s" % (names[a], names[b]))
        if pairs: pick.set_active(0); self.box.pack_start(pick, False, False, 0)
        two = [(g, v) for g, v in data["games"].items() if v[1] == 2]; three = [(g, v) for g, v in data["games"].items() if v[1] == 3]
        def play2(g): again("play", g, pick.get_active_id().split(","))
        for chunk in [two[i:i + 4] if len(two) - i == 4 else two[i:i + 3] for i in (0, 3)]:
            made = [button(v[2] + " " + v[0], lambda g=g: play2(g), on=bool(pairs)) for g, v in chunk]
            self.buttons.update({("play", g): b for (g, v), b in zip(chunk, made)}); row(*made)
        heading("التلاتة مع بعض" if len(here) == 2 else "التلاتة مع بعض (نادي الاتنين الأول)")
        for chunk in (three[:2], three[2:]):
            made = [button(v[2] + " " + v[0], lambda g=g: again("play", g, ["big", "main", "small"]), on=len(here) == 2) for g, v in chunk]
            self.buttons.update({("play", g): b for (g, v), b in zip(chunk, made)}); row(*made)
        if data["playing"]: row(button("وقّف اللعب", lambda: again("stop")))
        dm = button("⚅ دومينو: العب إنت معاهم", lambda: (self.destroy(), act("domino"))); self.buttons["domino"] = dm; self.box.pack_start(dm, False, False, 0)
        row(button("غيّر شكل إخواته", lambda: (act("style"), self.destroy())))
        self.box.set_size_request(440, -1); self.finish()

class MeetingWindow(PopWindow):
    def __init__(self, center, on_pick):
        super().__init__(center, "وضع الاجتماع", "هسكت وأقعد هادي ومش هزعّقلك بأي تذكير لحد ما الاجتماع يخلص.")
        fl = Gtk.FlowBox(); fl.set_selection_mode(Gtk.SelectionMode.NONE); fl.set_column_spacing(8); fl.set_row_spacing(8); fl.set_max_children_per_line(3); fl.set_size_request(400, -1); self.box.pack_start(fl, False, False, 0)
        for mins, label in ((15, "١٥ دقيقة"), (30, "نص ساعة"), (45, "٤٥ دقيقة"), (60, "ساعة"), (90, "ساعة ونص"), (120, "ساعتين")):
            b = Gtk.Button(label=label); b.get_style_context().add_class("cmd-go"); b.connect("clicked", lambda _w, m=mins: (self.destroy(), GLib.idle_add(lambda: (on_pick(m), False)[1]))); fl.add(b)
        self.finish()


# ------------------------------------------------------------------ focus timer
class FocusWindow(PopWindow):
    """Pick how long you want to focus (chips or any number of minutes)."""
    def __init__(self, center, on_pick):
        super().__init__(center, "وقت التركيز", "اختار هتركّز قد إيه، وأنا هسكت وماحدّش هيزعّقلك لحد ما الوقت يخلص.")
        fl = Gtk.FlowBox(); fl.set_selection_mode(Gtk.SelectionMode.NONE); fl.set_column_spacing(8); fl.set_row_spacing(8); fl.set_max_children_per_line(3); fl.set_size_request(420, -1); self.box.pack_start(fl, False, False, 0)
        pick = lambda m: (self.destroy(), GLib.idle_add(lambda: (on_pick(m), False)[1]))
        for mins, label in ((15, "١٥ دقيقة"), (25, "٢٥ دقيقة (بومودورو)"), (45, "٤٥ دقيقة"), (60, "ساعة"), (90, "ساعة ونص"), (120, "ساعتين")):
            b = Gtk.Button(label=label); b.get_style_context().add_class("cmd-go"); b.connect("clicked", lambda _w, m=mins: pick(m)); fl.add(b)
        row = Gtk.Box(spacing=8); l = Gtk.Label(label="أو اكتب مدّة بنفسك:"); l.get_style_context().add_class("home-sub"); row.pack_start(l, False, False, 0)
        sp = Gtk.SpinButton.new_with_range(1, 480, 1); sp.set_value(30); sp.get_style_context().add_class("cmd-entry"); row.pack_start(sp, False, False, 0)
        lm = Gtk.Label(label="دقيقة"); lm.get_style_context().add_class("home-sub"); row.pack_start(lm, False, False, 0)
        go = Gtk.Button(label="ابدأ"); go.get_style_context().add_class("cmd-go"); go.connect("clicked", lambda *_: pick(int(sp.get_value()))); row.pack_end(go, False, False, 0)
        sp.connect("activate", lambda *_: pick(int(sp.get_value()))); self.box.pack_start(row, False, False, 0)
        self.finish()

class FocusDone(Gtk.Window):
    """The alarm when the focus time is over: two buttons, +10 minutes or take a break."""
    def __init__(self, center, minutes, on_more, on_break):
        install_css(); super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_resizable(False); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.cx, self.cy = center; self.t = 0.0; self.closing = False
        self.connect("draw", self.on_draw)
        self.h = Rsvg.Handle.new_from_data(art.svg("g", "joy", 0, "up").encode()); self.rect = Rsvg.Rectangle(); self.rect.x = self.rect.y = 0; self.rect.width = art.VBW; self.rect.height = art.VBH
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); root.set_border_width(26); self.add(root)
        self.stage = Gtk.DrawingArea(); self.stage.set_size_request(440, 190); self.stage.connect("draw", self.draw_stage); root.pack_start(self.stage, False, False, 0)
        t = Gtk.Label(label="وقت التركيز خلّص!"); t.get_style_context().add_class("home-title"); root.pack_start(t, False, False, 0)
        s = Gtk.Label(label="ركّزت %s دقيقة من غير ما تقوم.. برافو عليك! دلوقتي تكمّل ولا تاخد بريك؟" % ar(minutes)); s.set_line_wrap(True); s.set_justify(Gtk.Justification.CENTER); s.get_style_context().add_class("home-sub"); root.pack_start(s, False, False, 0)
        bar = Gtk.Box(spacing=10); bar.set_homogeneous(True); root.pack_start(bar, False, False, 0)
        def leave(fn): self.closing = True; self.destroy(); GLib.idle_add(lambda: (fn(), False)[1])
        b1 = Gtk.Button(label="زوّد ١٠ دقايق"); b1.get_style_context().add_class("cmd-go"); b1.connect("clicked", lambda *_: leave(on_more))
        b2 = Gtk.Button(label="تمام، هاخد بريك"); b2.get_style_context().add_class("a-done"); b2.connect("clicked", lambda *_: leave(on_break))
        bar.pack_start(b1, True, True, 0); bar.pack_start(b2, True, True, 0)
        self.connect("key-press-event", lambda w, e: (leave(on_break), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        self.show_all(); w, h = self.get_size(); self.move(int(self.cx - w / 2), int(self.cy - h / 2)); self.present(); GLib.timeout_add(40, self.tick)
    def tick(self):
        self.t += .04
        if not self.get_mapped(): return self.get_realized()
        self.stage.queue_draw(); return True
    def draw_stage(self, w, cr):
        W, H_ = w.get_allocated_width(), w.get_allocated_height()
        for i in range(18):                         # confetti
            x = (i * 53 + math.sin(self.t * 2 + i) * 16) % W; y = (self.t * 70 + i * 37) % (H_ + 20) - 10
            cr.set_source_rgba(*[(1, .82, .25), (1, .48, .62), (.4, .85, 1), (.5, .9, .6)][i % 4], .9); cr.rectangle(x, y, 7, 4); cr.fill()
        s = .27; bob = math.sin(self.t * 4) * 5
        cr.save(); cr.translate(W / 2, H_ - 4 + bob); cr.scale(s, s); cr.translate(-art.AX, -art.AY); self.h.render_document(cr, self.rect); cr.restore()
    def on_draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height(); r = 26
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.new_sub_path(); cr.arc(W - 1.5 - r, 1.5 + r, r, -math.pi / 2, 0); cr.arc(W - 1.5 - r, H - 1.5 - r, r, 0, math.pi / 2); cr.arc(1.5 + r, H - 1.5 - r, r, math.pi / 2, math.pi); cr.arc(1.5 + r, 1.5 + r, r, math.pi, 1.5 * math.pi); cr.close_path()
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .10, .22, .30); g.add_color_stop_rgb(1, .10, .50, .42); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .25); cr.set_line_width(3); cr.stroke(); return False
