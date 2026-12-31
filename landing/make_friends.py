# -*- coding: utf-8 -*-
"""Pictures for the landing page, from the real app code: a friend's visit, the friends list, the games, the menu and the settings.
Run it on a spare display:  python3 landing/make_friends.py [folder]     (nothing is sent anywhere; the friends are made up)"""
import os, sys, time, math, tempfile, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "img")
os.environ["HOME"] = tempfile.mkdtemp(); os.environ["GDK_BACKEND"] = "x11"; sys.path.insert(0, os.path.dirname(HERE)); sys.argv = sys.argv[:1]
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
import cairo
from PIL import Image
import cube_demo as D, cube_ui as ui, cube_guests as G, cube_chess as C, cube_weather as wx

def wait(s):
    end = time.time() + s
    while time.time() < end:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.01)
def save(surface, name):
    im = Image.frombuffer("RGBA", (surface.get_width(), surface.get_height()), bytes(surface.get_data()), "raw", "BGRa", surface.get_stride(), 1)
    im.save(os.path.join(OUT, name + ".webp"), quality=86, method=6); print(name, *im.size)
def snap(w, name, scale=2):
    wait(1.3); W, H = w.get_allocated_width(), w.get_allocated_height()
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W * scale, H * scale); cr = cairo.Context(s); cr.scale(scale, scale); Gtk.Widget.draw(w, cr); s.flush(); save(s, name); w.destroy(); wait(.1)

a = argparse.Namespace(scale=0, female=False, name="", fast=1.0, seconds=0, no_reminders=False, debug=False, demo_visit=True)
app = D.App(a); app.cfg.save = lambda: None; app.tasks.save = lambda: None; app.watch.start = lambda: None
app.cfg.update(name="يا باشا", city="القاهرة", weather_on=True, adhan_file=""); app.world.apply_settings(); brain = app.world.brain; now = time.time()
app.tasks.items[:] = [dict(text="أبعت الإيميل لمدير المشروع", done=False, due=now + 3600)]; brain.stats.update(water=5, stand=3, eyes=2)
kinds = ["rain", "rain", "rain", "cloudy", "cloudy", "clear"]
hours = [dict(hour=(time.localtime().tm_hour + i) % 24, temp=round(17 + 5 * math.sin(i / 24 * math.tau)), kind=kinds[i // 4], rain=60 if i < 12 else 5, day=6 <= (time.localtime().tm_hour + i) % 24 < 18) for i in range(24)]
app.weather.override = dict(temp=17, code=63, kind="rain", wind=21, day=True, at=now, hours=hours)

# --- a friend's Cube brings a message
t = [5000.0]; app.start_visits(clock=lambda: t[0]); g = app.world.guests; g.source.TEXTS = ("هنشرب شاي الساعة ٤؟ ☕",)
for name, style in (("sara_dev", dict(color="pink", hat="bow")), ("ahmed_99", dict(color="mint", hat="cap")), ("nour_h", dict(color="lavender", glasses="round"))):
    g.source.friends.add(name); next(f for f in g.source.friends.items if f["name"] == name)["style"] = style
W, H = 1500, 520; app.W, app.H = W, H; app.world.resize(W, H); c = app.world.cube
def frames(s):
    for _ in range(int(s * 20)): t[0] += .05; app.world.update(.05)
def calm():
    brain.active = None; c.bubble = None; c.ride = None; c.mode = "roam"
    for k in brain.due: brain.due[k] = brain.now() + 3600
calm(); frames(4); calm(); c.t = W * .60; g.source.visit(t[0])
for _ in range(80):
    frames(.1)
    if g.window and g.cube and g.cube.scale > .95: break
v = g.cube; wait(1.3); win = g.window; k = 2                    # his message opens over his head, as it does on the screen
ww, wh = win.get_allocated_width(), win.get_allocated_height(); x0, y0, x1, y1 = v.bbox(); mx0, my0, mx1, my1 = c.bbox()
left = min(x0, mx0, (x0 + x1) / 2 - ww / 2) - 20; right = max(x1, mx1, (x0 + x1) / 2 + ww / 2) + 20; top = y0 - 60 - wh; bottom = max(y1, my1) + 8
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int((right - left) * k), int((bottom - top) * k)); cr = cairo.Context(s); cr.scale(k, k); cr.translate(-left, -top)
app.world.render(cr); cr.translate((x0 + x1) / 2 - ww / 2, top + 6); Gtk.Widget.draw(win, cr); s.flush(); save(s, "friend-visit"); g.close_window()

# --- windows
import cube_relay as R
real = R.Relay(R.Account(os.path.join(tempfile.mkdtemp(), "relay.json")), style=lambda: {}, busy=lambda: False, threaded=False)      # never switched on: only to show the list as it is
real.connected = True; real.account.data.update(token="x", id="a", name="cube_friend"); real.ids = {"sara_dev": "b", "ahmed_99": "c", "nour_h": "d"}; real.states = dict(sara_dev="online", ahmed_99="busy", nour_h="offline")
real.friends.items = list(g.source.friends.items); app.world.guests = f = G.Guests(app, real, app.world.make_guest); f.open_friends(); snap(f.friends_win, "friends-list"); app.world.guests = g
g.choose_game("sara_dev"); snap(g.games_win, "friend-games")
m = C.ChessMatch("sara_dev"); m.white = True; m.playing = True
sq = lambda n: (8 - int(n[1])) * 8 + "abcdefgh".index(n[0])
for x in "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6 d2d3 d7d6 b1d2 c8g4".split(): m.do("you" if m.turn == "you" else "them", C.pack((sq(x[:2]), sq(x[2:]), "")))
w = C.FriendChess(m, G.portrait(dict(color="pink", hat="bow"), 56, 68), lambda c: None, lambda w: None)
class E: pass
E.x, E.y = w.place(sq("c4")); w.click(None, E); snap(w, "friend-chess")
app.show_home(); snap(app.home, "home-rain")
for tab, name in (("day", "settings-day"), ("weather", "settings-weather")):
    w = ui.SettingsWindow(app.cfg, lambda: None, lambda *a: None, lambda *a: None, weather=lambda: app.weather.override); w.resize(980, 760 if tab == "weather" else 660); w.show_all(); w.tab_buttons[tab].set_active(True); snap(w, name)
