# -*- coding: utf-8 -*-
"""Keyboard shortcut that opens Cube's request window from anywhere.
Wayland does not let a normal app grab global keys, so the shortcut is registered in GNOME itself
(a custom keybinding) and runs `cube_demo.py --ask`, which tells the running Cube to open the window."""
import os, sys, socket, subprocess
SOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "cube-companion.sock")
SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
KEY = "custom-keybindings"
PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/cube-companion/"
DEFAULT = "<Control><Alt>c"
WINDOWS = sys.platform == "win32"
TCP = ("127.0.0.1", 47654)          # Windows has no unix sockets here: a local-only port does the same job

def nice(accel):
    for a, b in (("<Primary>", "Ctrl+"), ("<Control>", "Ctrl+"), ("<Alt>", "Alt+"), ("<Shift>", "Shift+"), ("<Super>", "Super+"), ("<Mod1>", "Alt+")): accel = accel.replace(a, b)
    return accel[:-1] + accel[-1].upper() if accel and accel[-1].isalpha() and "+" in accel else accel

def send(msg="ask"):
    """Client side: tell a running Cube what to do. Returns False if none is running."""
    try:
        s = socket.socket(socket.AF_INET if WINDOWS else socket.AF_UNIX); s.settimeout(1); s.connect(TCP if WINDOWS else SOCK); s.sendall((msg + "\n").encode()); s.close(); return True
    except OSError: return False

def serve(on_message):
    """Server side (inside Cube): call on_message('ask') when a client connects. Returns a keep-alive object."""
    from gi.repository import GLib
    if WINDOWS:
        import threading
        srv = socket.socket(); 
        try: srv.bind(TCP); srv.listen(4)
        except OSError: return None
        def loop():
            while True:
                try:
                    conn, _a = srv.accept(); conn.settimeout(.5); data = conn.recv(64).decode(errors="ignore").strip(); conn.close()
                except OSError: continue
                if data in ("ask", "show"): GLib.idle_add(lambda: (on_message(data), False)[1])
        threading.Thread(target=loop, daemon=True).start(); return srv
    try: os.unlink(SOCK)
    except OSError: pass
    srv = socket.socket(socket.AF_UNIX); srv.bind(SOCK); os.chmod(SOCK, 0o600); srv.listen(4); srv.setblocking(False)
    def accept(*_):
        try:
            conn, _a = srv.accept(); conn.settimeout(.5); data = conn.recv(64).decode(errors="ignore").strip(); conn.close()
            if data in ("ask", "show"): on_message(data)
        except OSError: pass
        return True
    GLib.io_add_watch(srv.fileno(), GLib.IO_IN, accept); return srv

def command_line():
    return "env GDK_BACKEND=x11 python3 %s --ask" % subprocess.list2cmdline([os.path.abspath(os.path.join(os.path.dirname(__file__), "cube_demo.py"))])

def _gs(*args):
    return subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=5)

def install(accel):
    """Register accel in GNOME. Returns (ok, message)."""
    if WINDOWS: return True, "على ويندوز الاختصار Ctrl+Alt+C بيتعمل مع التثبيت"      # the installer puts it on the Start menu entry
    try:
        cur = _gs("get", SCHEMA, KEY).stdout.strip()
        paths = eval(cur[4:] if cur.startswith("@as ") else cur) if cur else []      # a plain list of strings from gsettings
        if PATH not in paths: _gs("set", SCHEMA, KEY, str(paths + [PATH]))
        base = "%s.custom-keybinding:%s" % (SCHEMA, PATH)
        for k, v in (("name", "Cube - اطلب من كيوب"), ("command", command_line()), ("binding", accel)):
            r = _gs("set", base, k, v)
            if r.returncode: return False, r.stderr.strip() or "gsettings failed"
        return True, "اتسجّل ✓"
    except Exception as e: return False, "مش شغّال على النظام ده (%s)" % e
