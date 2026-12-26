# -*- coding: utf-8 -*-
"""A short friendly tune for task reminders. The WAV file is generated once (no sound files shipped) and played with
whatever the system has: pw-play, paplay, aplay or ffplay."""
import sys, random, os, math, wave, struct, shutil, subprocess

PATH = os.path.join(os.path.expanduser("~"), ".cache", "cube-companion", "task-tune.wav")
RATE = 44100
NOTES = {"C5": 523.25, "D5": 587.33, "E5": 659.25, "G5": 783.99, "A5": 880.0, "C6": 1046.5, "E6": 1318.5}
# a bright little "ding-ding-ding-DING" twice
MELODY = [("E5", .16), ("G5", .16), ("C6", .16), ("E6", .42), (None, .12), ("C6", .16), ("G5", .16), ("E5", .16), ("C6", .5)]

def _tone(freq, dur, vol=.34):
    n = int(RATE * dur); out = []
    for i in range(n):
        t = i / RATE; env = min(1, t / .006) * math.exp(-3.2 * t / dur) * min(1, (dur - t) / .02)
        v = math.sin(2 * math.pi * freq * t) + .35 * math.sin(4 * math.pi * freq * t) + .12 * math.sin(6 * math.pi * freq * t)
        out.append(vol * env * v / 1.5)
    return out

def make():
    if os.path.exists(PATH): return PATH
    os.makedirs(os.path.dirname(PATH), exist_ok=True); samples = []
    for rep in range(2):
        for note, dur in MELODY: samples += _tone(NOTES[note], dur) if note else [0.0] * int(RATE * dur)
        samples += [0.0] * int(RATE * .35)
    with wave.open(PATH, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767)) for s in samples))
    return PATH

WINDOWS = sys.platform == "win32"
def _mci(cmd):
    import ctypes
    return ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None)
class _WinSound:
    """Windows has no command line player: use the system's own (plays wav and mp3). Looks enough like a Popen for stop()."""
    n = 0
    def __init__(self, path):
        _WinSound.n += 1; self.alias = "cube%d" % _WinSound.n
        if _mci('open "%s" type mpegvideo alias %s' % (path, self.alias)) or _mci("play %s" % self.alias): raise OSError("could not play " + path)
    def poll(self): return None
    def terminate(self): _mci("close %s" % self.alias)

_proc = None
def play():
    """Start the tune (does nothing if no player is installed). Returns True when a player was started."""
    global _proc
    stop()
    if WINDOWS:
        try: _proc = _WinSound(make()); return True
        except Exception: return False
    for cmd in (["pw-play"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
        if shutil.which(cmd[0]):
            try: _proc = subprocess.Popen(cmd + [make()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return True
            except Exception: continue
    return False

ADHAN_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "cube-companion", "adhan")
BUNDLED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "adhan")
AUDIO_EXT = (".mp3", ".ogg", ".wav", ".m4a", ".flac", ".opus")
def list_adhans():
    """[(display name, full path)] of the audio files in the adhan folder, sorted by name."""
    out = []
    for folder in (BUNDLED_DIR, ADHAN_DIR):                      # files shipped with Cube first, then the user's own
        try: names = sorted(f for f in os.listdir(folder) if f.lower().endswith(AUDIO_EXT))
        except OSError: continue
        out += [(os.path.splitext(f)[0], os.path.join(folder, f)) for f in names if all(os.path.splitext(f)[0] != n for n, _ in out)]
    return out
def import_adhan(path):
    """Copy a chosen file into the adhan folder so it is listed next time. Returns the new path."""
    os.makedirs(ADHAN_DIR, exist_ok=True); dst = os.path.join(ADHAN_DIR, os.path.basename(path))
    if os.path.abspath(path) != os.path.abspath(dst): shutil.copy2(path, dst)
    return dst

CHIME = os.path.join(os.path.expanduser("~"), ".cache", "cube-companion", "calm-chime.wav")
def make_chime():
    """A calm three-note bell, used for the prayer reminder when no adhan file is chosen."""
    if os.path.exists(CHIME): return CHIME
    os.makedirs(os.path.dirname(CHIME), exist_ok=True); samples = []
    for f, d in ((392.0, 1.1), (523.25, 1.1), (659.25, 2.2)):
        n = int(RATE * d)
        samples += [.3 * math.exp(-2.2 * i / n * 2) * (math.sin(2 * math.pi * f * i / RATE) + .4 * math.sin(4 * math.pi * f * i / RATE)) * min(1, i / 300) for i in range(n)]
    with wave.open(CHIME, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767)) for v in samples))
    return CHIME

SMASH = os.path.join(os.path.expanduser("~"), ".cache", "cube-companion", "glass-smash.wav")
def make_smash():
    """A loud bang and breaking glass, made from scratch: a thud, a burst of crackling noise, then shards ringing as they fall."""
    if os.path.exists(SMASH): return SMASH
    os.makedirs(os.path.dirname(SMASH), exist_ok=True); rnd = random.Random(7); out = [0.0] * int(RATE * 1.7)
    def add(start, dur, fn):
        i0 = int(RATE * start)
        for i in range(min(int(RATE * dur), len(out) - i0)): out[i0 + i] += fn(i / RATE)
    add(0, .25, lambda t: 1.1 * math.exp(-22 * t) * math.sin(2 * math.pi * (110 - 180 * t) * t))        # the bat lands
    last = [0.0]
    def crash(t):
        x = rnd.uniform(-1, 1); hi = x - last[0]; last[0] = x                                               # bright noise
        return hi * (1.0 * math.exp(-11 * t) + .35 * math.exp(-3.5 * t) * (rnd.random() < .12))
    add(0, .9, crash)
    for n in range(90):                                                                                    # shards
        start = .02 + rnd.random() ** 1.8 * 1.35; f = rnd.uniform(2200, 9000); amp = rnd.uniform(.12, .45) * (1 - start / 2); k = rnd.uniform(25, 70)
        add(start, .12, lambda t, f=f, amp=amp, k=k: amp * math.exp(-k * t) * (math.sin(2 * math.pi * f * t) + .5 * math.sin(2 * math.pi * f * 1.47 * t)))
    peak = max(abs(v) for v in out)
    with wave.open(SMASH, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, math.tanh(v / peak * 2.6))) * 32000)) for v in out))      # pushed hard so it is loud
    return SMASH

def smash():
    """Play the glass breaking (on its own player, so it does not cut off an adhan)."""
    path = make_smash()
    if WINDOWS:
        try: _WinSound(path); return True
        except Exception: return False
    for cmd in (["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["pw-play"], ["paplay"], ["mpv", "--no-video", "--really-quiet"]):
        if shutil.which(cmd[0]):
            try: subprocess.Popen(cmd + [path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return True
            except Exception: continue
    return False

def play_file(path):
    """Play any audio file the user chose (ffplay/pw-play/paplay handle mp3/ogg/wav). Returns True if a player started."""
    global _proc
    stop()
    if not path: path = make_chime()
    if not os.path.isfile(path): path = make_chime()      # the chosen file was moved or deleted: fall back to the calm chime
    if WINDOWS:
        try: _proc = _WinSound(path); return True
        except Exception: return False
    for cmd in (["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["pw-play"], ["paplay"], ["mpv", "--no-video", "--really-quiet"]):
        if shutil.which(cmd[0]):
            try: _proc = subprocess.Popen(cmd + [path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return True
            except Exception: continue
    return False

def stop():
    global _proc
    if _proc and _proc.poll() is None:
        try: _proc.terminate()
        except Exception: pass
    _proc = None
