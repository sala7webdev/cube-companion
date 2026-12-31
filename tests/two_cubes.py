# -*- coding: utf-8 -*-
"""What the relay tests share: two whole Cubes in one process, and a relay on this computer."""
import os, sys, tempfile, argparse, time, types, urllib.request
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(); os.environ.setdefault("GDK_BACKEND", "x11")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
URL = os.environ.get("CUBE_RELAY", "http://127.0.0.1:8799")
import cube_guests as G, cube_relay as R, cube_demo as D
try: urllib.request.urlopen(urllib.request.Request(URL + "/sync", b"{}"), timeout=3)
except urllib.error.HTTPError: pass
except OSError: sys.exit("no relay at " + URL)
D.sound.stop = lambda: None; D.sound.play = lambda *a: False; G.ui.PopWindow.finish = lambda self: None
G.FriendXO.begin = lambda self: None; G.FriendXO.get_visible = lambda self: True
G.FriendDomino.show_all = lambda self: None; G.FriendDomino.get_visible = lambda self: True
G.chess.FriendChess.begin = lambda self: None; G.chess.FriendChess.get_visible = lambda self: True
boxes = []
class Win:
    def __init__(self, center, title, message, on_answer, on_typing, on_closed, **k): self.message, self.answer, self.closed = message, on_answer, on_closed; boxes.append(self)
    def set_left(self, s): pass
    def shut(self): pass
    def show_text(self, text): self.message = text
G.MessageWindow = Win
bad = []
def ok(c, what):
    print("ok  " if c else "FAIL", what, flush=True)
    if not c: bad.append(what)

class Person:
    def __init__(self, name):
        a = argparse.Namespace(scale=0, female=False, name="", fast=1.0, seconds=0, no_reminders=True, debug=False, demo_visit=False)
        self.app = D.App(a); self.app.watch.start = lambda: None
        account = R.Account(os.path.join(tempfile.mkdtemp(), "relay.json")); account.data.update(url=URL)
        self.r = R.Relay(account, style=lambda: dict(color="mint"), busy=lambda: self.g.held(), threaded=False)
        self.g = G.Guests(self.app, self.r, self.app.world.make_guest); self.app.world.guests = self.g; self.c = self.app.world.cube
        self.calm(); self.name = name + "_" + os.urandom(3).hex()
    def calm(self):
        self.app.world.brain.active = None; self.c.bubble = None; self.c.mode = "roam"; self.c.away = False; self.c.ride = None
        for k in self.app.world.brain.due: self.app.world.brain.due[k] = self.app.world.brain.now() + 3600
def turn(ali, mona, seconds=1.0):
    """Both talk to the relay and draw a few frames."""
    for _ in range(3):
        for p in (ali, mona): p.r.step()
        for p in (ali, mona):
            for _ in range(int(seconds * 7)): p.app.world.update(1 / 20)
def frames(p, seconds):
    for _ in range(int(seconds * 20)): p.app.world.update(1 / 20); time.sleep(0)

