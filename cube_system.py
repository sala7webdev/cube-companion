"""What the computer is doing: battery, internet, microphone and camera, what is playing, screen sharing and full screen.

Everything is read on this computer. Nothing is recorded: Cube only learns that a device is busy, never what it hears or sees.
The internet check just opens a connection to two public addresses and closes it again.
"""
import os, re, sys, glob, json, shutil, socket, subprocess, threading, time

WINDOWS = os.name == "nt"
HOSTS = (("1.1.1.1", 443), ("8.8.8.8", 443))
# sound settings and volume meters listen to the microphone without anyone being in a call
NOT_A_CALL = ("pavucontrol", "org.gnome.volumecontrol", "gnome-control-center", "org.gnome.settings", "plasmashell")

def battery(root="/sys/class/power_supply"):
    """(percent, on_charger), or None on a computer without a battery."""
    try:
        if WINDOWS:
            import ctypes
            class S(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("x", ctypes.c_byte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]
            s = S()
            if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)) or s.flag & 128 or s.percent > 100: return None
            return int(s.percent), s.ac == 1
        for d in sorted(glob.glob(os.path.join(root, "BAT*"))):
            percent = int(open(os.path.join(d, "capacity")).read())
            return percent, open(os.path.join(d, "status")).read().strip() != "Discharging"
    except Exception: pass
    return None

def online(hosts=HOSTS, timeout=2):
    """Tries the addresses at the same time: the first that answers is enough."""
    got = threading.Event(); left = [len(hosts)]; done = threading.Event(); lock = threading.Lock()
    def one(h):
        try: socket.create_connection(h, timeout).close(); got.set(); done.set()
        except OSError: pass
        with lock:
            left[0] -= 1
            if not left[0]: done.set()
    for h in hosts: threading.Thread(target=one, args=(h,), daemon=True).start()
    done.wait(timeout + .5)
    return got.is_set()

def has_route(files=("/proc/net/route", "/proc/net/ipv6_route")):
    """False when there is no way out at all (Wi-Fi off, cable pulled): known at once, without asking anyone."""
    try:
        if any(f[1] == "00000000" for f in (l.split() for l in open(files[0]).read().splitlines()[1:]) if len(f) > 1): return True
        return any(l.startswith("0" * 32 + " 00 ") and not l.endswith(" lo") for l in open(files[1]).read().splitlines())
    except OSError: return True          # can't tell (Windows): let the connection test decide

def _run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=6).stdout

def pipewire_busy(dump):
    """True when some program is recording from a microphone or camera (from `pw-dump` output)."""
    for o in json.loads(dump):
        info = o.get("info") or {}; p = info.get("props") or {}
        if p.get("media.class") not in ("Stream/Input/Audio", "Stream/Input/Video") or info.get("state") != "running": continue
        if str(p.get("stream.monitor", "")).lower() == "true" or str(p.get("stream.capture.sink", "")).lower() == "true": continue    # listens to the speakers
        who = " ".join(str(p.get(k, "")) for k in ("application.id", "application.name", "node.name", "application.process.binary")).lower()
        if not any(n in who for n in NOT_A_CALL): return True
    return False

def camera_open(proc="/proc"):
    """A program of this user holds a camera (the sound and video server itself does not count)."""
    for p in glob.glob(os.path.join(proc, "[0-9]*")):
        try:
            if open(os.path.join(p, "comm")).read().strip() in ("pipewire", "wireplumber"): continue
            for fd in os.listdir(os.path.join(p, "fd")):
                if os.readlink(os.path.join(p, "fd", fd)).startswith("/dev/video"): return True
        except OSError: continue
    return False

def in_use(start, stop, booted):
    """Times as Windows writes them (tenths of microseconds since 1601). Never stopped, but started before the
    computer was last switched on: left over from a program that crashed."""
    return bool(start) and stop == 0 and start >= booted

def windows_booted():
    import ctypes
    f = ctypes.windll.kernel32.GetTickCount64; f.restype = ctypes.c_ulonglong
    return int((time.time() + 11644473600) * 1e7) - f() * 10000

def windows_busy():
    """Windows keeps a note of who is using the microphone and camera: a stop time of 0 means right now."""
    import winreg
    booted = windows_booted()
    base = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"
    def walk(path, depth):
        try: key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except OSError: return False
        with key:
            try:
                if in_use(winreg.QueryValueEx(key, "LastUsedTimeStart")[0], winreg.QueryValueEx(key, "LastUsedTimeStop")[0], booted): return True
            except OSError: pass
            i = 0
            while depth:
                try: sub = winreg.EnumKey(key, i)
                except OSError: break
                if walk(path + "\\" + sub, depth - 1): return True
                i += 1
        return False
    return any(walk(base + "\\" + d, 2) for d in ("microphone", "webcam"))

def in_call():
    try:
        if WINDOWS: return windows_busy()
        if camera_open(): return True
        if shutil.which("pw-dump"): return pipewire_busy(_run("pw-dump"))
        if shutil.which("pactl"): return bool(_run("pactl", "list", "short", "source-outputs").strip())
        return any("RUNNING" in open(f).read() for f in glob.glob("/proc/asound/card*/pcm*c/sub*/status"))
    except Exception: return False

QURAN = re.compile(r"قر[أآا]ن|سور[ةه] |تلاو[ةه]|المصحف|المنشاوي|عبد ?الباسط|الحصري|العفاسي|quran|qur.an|koran|surah|sur[ae]t |recitation|tilaw|minshaw|husary|alafasy", re.I)

def is_quran(*texts): return any(QURAN.search(t or "") for t in texts)

def quran_playing():
    """Asks the media players (browsers too) for the title of what is playing now. Linux only."""
    if WINDOWS: return False
    try:
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        def call(name, path, face, method, args):
            return bus.call_sync(name, path, face, method, args, None, Gio.DBusCallFlags.NONE, 700, None).unpack()[0]
        for name in call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames", None):
            if not name.startswith("org.mpris.MediaPlayer2."): continue
            try:
                get = lambda prop: call(name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", prop)))
                if get("PlaybackStatus") != "Playing": continue
                m = get("Metadata")
                if is_quran(str(m.get("xesam:title", "")), " ".join(m.get("xesam:artist", [])), str(m.get("xesam:album", "")), str(m.get("xesam:url", ""))): return True
            except Exception: continue                  # one player that will not answer
    except Exception: pass
    return False

SHARERS = ("gnome-shell", "mutter", "screen-cast", "screencast", "screen_cast", "xdg-desktop-portal", "kwin")

def pipewire_sharing(dump):
    """True when the desktop is sending a picture of the screen to some program (sharing or recording)."""
    for o in json.loads(dump):
        info = o.get("info") or {}; p = info.get("props") or {}
        if p.get("media.class") not in ("Stream/Output/Video", "Video/Source") or info.get("state") != "running": continue
        who = " ".join(str(p.get(k, "")) for k in ("application.name", "node.name", "media.name", "application.process.binary")).lower()
        if any(n in who for n in SHARERS): return True
    return False

def screen_shared():
    try:
        if WINDOWS or not shutil.which("pw-dump"): return False
        return pipewire_sharing(_run("pw-dump"))
    except Exception: return False

def windows_full_screen():
    import ctypes
    state = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4)   # full screen, game, presentation

def covers(width, height, screens):
    """A window as large as a whole screen. A maximised one is shorter: the top bar stays."""
    return any(abs(width - w) <= 2 and abs(height - h) <= 2 for w, h in screens)

def x11_full_screen():
    """For programs that run through X: the window in front says it is full screen."""
    if not shutil.which("xprop"): return False
    win = _run("xprop", "-root", "_NET_ACTIVE_WINDOW").split()[-1:]
    if not win or win[0] in ("0x0", "found."): return False
    return "_NET_WM_STATE_FULLSCREEN" in _run("xprop", "-id", win[0], "_NET_WM_STATE")

def full_screen_helper():
    """Runs as its own small program (the accessibility library must not share Cube's process): prints 1 or 0."""
    import gi
    gi.require_version("Atspi", "2.0"); gi.require_version("Gdk", "3.0")
    from gi.repository import Atspi, Gdk
    Gdk.init([]); display = Gdk.Display.get_default()
    Atspi.set_timeout(500, 1000)
    def front_covers():
        screens = [(g.width, g.height) for g in (display.get_monitor(i).get_geometry() for i in range(display.get_n_monitors()))]
        desk = Atspi.get_desktop(0)
        for i in range(desk.get_child_count()):
            try:
                app = desk.get_child_at_index(i)
                if app is None or re.search("cube|gnome-shell|gjs|mutter", app.get_name() or "", re.I): continue    # the desktop itself is as big as the screen
                for j in range(app.get_child_count()):
                    w = app.get_child_at_index(j)
                    if w is None or not w.get_state_set().contains(Atspi.StateType.ACTIVE): continue
                    e = w.get_extents(Atspi.CoordType.SCREEN)
                    if covers(e.width, e.height, screens): return True
            except Exception: continue
        return False
    parent = os.getppid()
    while os.getppid() == parent:
        try: full = front_covers() or x11_full_screen()
        except Exception: full = False
        print(int(full), flush=True); time.sleep(1.5)

class FullScreen:
    def __init__(self): self.proc = None; self.value = False
    def __call__(self):
        try:
            if WINDOWS: return windows_full_screen()
            if self.proc is None:
                self.proc = subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "fullscreen"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                threading.Thread(target=self.read, daemon=True).start()
        except Exception as e: print("full screen watch:", e)
        return self.value
    def read(self):
        for line in self.proc.stdout: self.value = line.strip() == "1"
        self.value = False

class Watcher:
    """Looks every few seconds on its own thread. Two looks must agree, so a short blip changes nothing."""
    def __init__(self, wanted=lambda name: True):
        self.wanted = wanted; self.call = False; self.net = True; self.power = None; self._seen = {}; self.quran = False; self.shared = False; self.full = False; self.full_screen = FullScreen()
    def settle(self, name, value):
        if value == getattr(self, name): self._seen.pop(name, None)
        elif self._seen.get(name) == value: setattr(self, name, value); self._seen.pop(name)
        else: self._seen[name] = value
    def look(self, n):
        self.settle("call", self.wanted("call") and in_call())
        self.settle("quran", self.wanted("quran") and quran_playing())
        if n % 3 == 0:                                                  # every 12 seconds
            self.power = battery() if self.wanted("battery") else None
    def look_screen(self):
        self.settle("shared", self.wanted("hide_share") and screen_shared())
        self.settle("full", self.wanted("hide_full") and self.full_screen())
    def look_net(self, n, wait=time.sleep):
        """Once a second. No route: offline at once. Otherwise ask every 4 seconds, and ask twice before believing a no."""
        if not self.wanted("net"): self.net = True
        elif not has_route(): self.net = False
        elif n % 4 == 0 or not self.net:
            ok = online()
            if not ok and self.net: wait(1); ok = online()
            self.net = ok
    def start(self):
        def net_loop():
            n = 0
            while True:
                try: self.look_net(n)
                except Exception as e: print("internet watch:", e)
                n += 1; time.sleep(1)
        threading.Thread(target=net_loop, daemon=True).start()
        def screen_loop():
            while True:
                try: self.look_screen()
                except Exception as e: print("screen watch:", e)
                time.sleep(1.5)
        threading.Thread(target=screen_loop, daemon=True).start()
        def loop():
            n = 0
            while True:
                try: self.look(n)
                except Exception as e: print("system watch:", e)
                n += 1; time.sleep(4)
        threading.Thread(target=loop, daemon=True).start()

if __name__ == "__main__" and sys.argv[1:] == ["fullscreen"]: full_screen_helper()
