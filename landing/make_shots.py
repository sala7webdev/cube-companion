# -*- coding: utf-8 -*-
"""Renders the screenshots used on the landing page, from the real app code (offscreen, no personal data)."""
import os, sys, time, math, datetime, random
os.environ["GDK_BACKEND"] = "x11"
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); os.chdir(os.path.dirname(HERE)); sys.argv = [sys.argv[0]]
OUT = os.path.join(HERE, "img")
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
import cube_demo as D, cube_ui as ui, cube_games as G, cube_games2 as G2, cube_art as art, cube_weather as wx
import argparse

def snap(widget, name, scale=2):
    W, H = widget.get_allocated_width(), widget.get_allocated_height()
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W * scale, H * scale); cr = cairo.Context(S); cr.scale(scale, scale); Gtk.Widget.draw(widget, cr)
    S.write_to_png(os.path.join(OUT, name + ".png")); print("saved", name, W, H)

a = argparse.Namespace(scale=0, female=False, name="", fast=1.0, seconds=0, no_reminders=True, debug=False)
app = D.App(a); app.cfg.save = lambda: None; app.tasks.save = lambda: None
app.cfg.update(name="يا هندسة", city="القاهرة", style_color="white", style_clothes="none", style_hat="none", style_antenna="ball", style_cheeks="none", style_extra="none", cube_name="كيوب", cube_female=False)
app.world.apply_settings()
now = time.time()
app.tasks.items[:] = [dict(text="أراجع الـ pull request بتاع الفريق", done=True), dict(text="أبعت الإيميل لمدير المشروع", done=False, due=now + 3600), dict(text="اجتماع الستاند أب", done=False, due=now + 5400), dict(text="أخلّص صفحة الـ landing", done=False)]
app.world.brain.stats.update(water=5, stand=3, eyes=2)
mon = Gdk.Display.get_default().get_primary_monitor(); WA = mon.get_workarea(); CEN = (WA.x + WA.width / 2, WA.y + WA.height / 2)

def desktop(name, rain=False, text=None, mood="w", kind="happy", pose="wave", style=None):
    """A mock desktop with a code editor, and Cube standing on the bottom edge."""
    W, H = 1600, 900; S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(S)       # 1x: the speech bubble resets the transform
    g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .13, .20, .42); g.add_color_stop_rgb(1, .35, .20, .55); cr.set_source(g); cr.paint()
    cr.set_source_rgb(.11, .12, .16); cr.rectangle(150, 88, 1300, 650); cr.fill(); cr.set_source_rgb(.16, .17, .22); cr.rectangle(150, 88, 1300, 42); cr.fill()
    for i, col in enumerate(((1, .37, .34), (1, .74, .18), (.16, .8, .25))): cr.set_source_rgb(*col); cr.arc(178 + i * 26, 109, 7, 0, math.tau); cr.fill()
    rnd = random.Random(4)
    for i in range(18):
        x = 200 + (i % 3) * 44; w = rnd.randint(160, 600); cr.set_source_rgba(*(.4, .75, .95, .55) if i % 4 == 0 else (.95, .75, .4, .5) if i % 4 == 1 else (.75, .8, .9, .35)); cr.rectangle(x, 160 + i * 30, w, 10); cr.fill()
    cr.set_source_rgb(.09, .1, .13); cr.rectangle(0, H - 52, W, 52); cr.fill()
    c = app.world.cube; art.set_style(app.cfg); c.sprites.cache.clear(); c.W, c.H = W, H; c.s = 1.0
    c.mode = "roam"; c.scale = 1.0; c.t = W * .74; c.action = "idle"; c.action_t = 99; c.bubble = None; c.rain = "rain" if rain else None; c.mood = mood; c.kind = kind; c.pose = pose; c.override = (1e9, dict(kind=kind, pose=pose))
    c.px, c.py, c.rot = W * .74, H - 52 + 16, 0; c.sx = c.sy = 1; c.anchor = (art.AX, art.AY)
    for _ in range(12): c.update(.05)
    c.override = (1e9, dict(kind=kind, pose=pose)); c.px, c.py, c.rot = W * .74, H - 52 + 16, 0
    if text: c.say(text, 60, mood=mood); c.bubble["t0"] = c.clock - 2; c.allow_color = True
    c.draw(cr); S.write_to_png(os.path.join(OUT, name + ".png")); print("saved", name)
    c.rain = None

steps = []
def step(fn, wait=700): steps.append((fn, wait))

# --- desktop scenes
step(lambda: desktop("desk-hello", text="صباح الفل يا هندسة! ايه الأخبار؟ الشغل هيخلص بإذن الله.", mood="g", kind="joy", pose="up"), 50)
step(lambda: desktop("desk-water", text="يا هندسة! بقالك ساعة مشربتش مية.. العضلات بتعيّط!", mood="y", kind="nag", pose="hips"), 50)
step(lambda: desktop("desk-rain", rain=True, text="السما بتشتّي برّه، شايفاني شايل سحابتي؟ خد الشمسية!", mood="w", kind="happy", pose="wave"), 50)
step(lambda: (app.cfg.update(style_color="pink", style_shape="soft", style_clothes="dress", style_hat="bow", style_cheeks="blush", style_antenna="heart"), desktop("desk-girl", text="كيوبة جاهزة! يلا نخلّص يوم مثمر.", mood="w", kind="joy", pose="up"), app.cfg.update(style_color="white", style_shape="square", style_clothes="none", style_hat="none", style_cheeks="none", style_antenna="ball"), art.set_style(app.cfg), app.world.cube.sprites.cache.clear()), 50)

# --- windows
def home(weather, name):
    app.weather.override = weather; app.cfg["weather_on"] = True; app.show_home(); app._w = app.home; app._n = name
step(lambda: home(dict(temp=24, code=0, kind="clear", wind=11, day=True, at=time.time()), "home-sunny"), 1200); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
step(lambda: home(dict(temp=14, code=63, kind="rain", wind=21, day=True, at=time.time()), "home-rain"), 1200); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
step(lambda: home(dict(temp=17, code=0, kind="clear", wind=8, day=False, at=time.time()), "home-night"), 1200); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)

def win(factory, name, wait=900):
    def mk(): app._w = factory(); app._n = name
    step(mk, wait); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
win(lambda: ui.PrayerWindow(CEN, app.prayer_data()), "prayer")
win(lambda: ui.MeetingWindow(CEN, lambda m: None), "meeting")
win(lambda: ui.FocusWindow(CEN, lambda m: None), "focus")
win(lambda: ui.FocusDone(CEN, 25, lambda: None, lambda: None), "focus-done", 1500)
win(lambda: ui.CommandWindow(CEN, lambda t: None), "command")
win(lambda: ui.TaskAlarm(app.tasks.items[1], "يا هندسة! الإيميل لمدير المشروع ميعاده جه.. اصحى!", CEN, lambda: None, lambda: None, lambda: None), "alarm", 1800)
def research():
    w = ui.ResearchWindow(CEN, "ماتش المنتخب امتى"); app._w = w; app._n = "research"
    w.fill(dict(items=[dict(title="مواعيد مباريات المنتخب القادمة والقنوات الناقلة", url="https://example.com/national-team/fixtures"), dict(title="جدول المباراة القادمة للمنتخب: التاريخ والتوقيت", url="https://example.com/football/next-match"), dict(title="أخبار المنتخب: التشكيل المتوقع وموعد المباراة", url="https://example.com/football/news")],
                       summary=["يعرض الموقع جدول مباريات المنتخب القادمة مع التاريخ والتوقيت واسم الملعب.", "تظهر القناة الناقلة للمباراة ومواعيد البث قبل صافرة البداية بوقت كافٍ.", "تتحدّث الأخبار عن التشكيل المتوقع وآخر استعدادات المنتخب قبل المباراة."]))
step(research, 900); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)

def settings(tab, name):
    w = ui.SettingsWindow(app.cfg, lambda: None); app._w = w; app._n = name
    st = [c for c in w.get_child().get_children() if isinstance(c, Gtk.Stack)][0]; w.tab_buttons[tab].set_active(True)
    for r in [c for c in w.get_child().get_children() if isinstance(c, Gtk.Box)][-0:][:0]: pass
for tab, nm in (("talk", "settings-talk"), ("day", "settings-day"), ("me", "settings-me")):
    step(lambda t=tab, n=nm: settings(t, n), 900); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)

def style():
    app.cfg.update(style_color="lavender", style_shape="round", style_clothes="dress3", style_hat="crown", style_cheeks="sparkle", style_antenna="star"); art.set_style(app.cfg)
    w = ui.StyleWindow(app.cfg, lambda: art.set_style(app.cfg)); w.resize(720, 640); app._w = w; app._n = "style"
step(style, 1200); step(lambda: (snap(app._w, app._n), app._w.destroy(), app.cfg.update(style_color="white", style_shape="square", style_clothes="none", style_hat="none", style_cheeks="none", style_antenna="ball"), art.set_style(app.cfg)), 50)

# --- games
ev = lambda k, d: None
def memory():
    w = G.MemoryGame(ev); app._w = w; app._n = "game-memory"
    try:
        b = w.board; ids = [c for c in range(len(b.cards))] if hasattr(b, "cards") else []
    except Exception: pass
step(memory, 1500); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
def xo():
    w = G2.XO(ev); w.tally.update(you=3, cube=2, draw=1); w.b = ["X", "O", "X", "", "O", "", "", "X", ""]; w.turn = "you"; w.refresh(); w.da.queue_draw(); app._w = w; app._n = "game-xo"
step(xo, 900); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
def rps():
    w = G2.RPS(ev); w.sc.update(you=3, cube=2); w.reveal = ("paper", "rock"); w.mood = "sad"; w.hint.set_text("ورقة بتكسب حجر.. نقطة ليك!"); w.refresh(); w.show_da.queue_draw(); app._w = w; app._n = "game-rps"
step(rps, 900); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
def snake():
    w = G2.Snake(ev); w.snake = [(12 - i, 10) for i in range(9)] + [(4, 10 + j) for j in range(0)]; w.food = (15, 6); w.score = 60; w.state = "play"; w.refresh(); w.da.queue_draw(); app._w = w; app._n = "game-snake"
step(snake, 700); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
def whack():
    w = G2.Whack(ev); app._w = w; app._n = "game-whack"; w.holes = [None, dict(t=.4, life=1.0), None, dict(t=.3, life=1.0), None, None, None, dict(t=.5, life=1.0), None]; w.score = 120; w.tick = lambda: True
step(whack, 300); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
def rocks():
    w = G.RocksGame(ev); app._w = w; app._n = "game-rocks"
step(rocks, 1200); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)
def race():
    w = G.RaceGame(ev); app._w = w; app._n = "game-race"
step(race, 1200); step(lambda: (snap(app._w, app._n), app._w.destroy()), 50)

# --- outfits sheet (transparent PNG)
def outfits():
    from gi.repository import Rsvg
    combos = [dict(color="pink", shape="soft", clothes="dress", hat="bow", cheeks="blush", antenna="heart"), dict(color="lavender", shape="round", clothes="dress3", hat="crown", cheeks="sparkle", antenna="star"),
              dict(color="mint", shape="soft", clothes="dress2", hat="flowers", cheeks="hearts", antenna="flower"), dict(clothes="apron", hat="bunny", cheeks="freckles", extra="pearls"),
              dict(color="peach", shape="soft", clothes="sweater", hat="catears", cheeks="blush", antenna="heart"), dict(clothes="cape", glasses="sun", antenna="star", extra="wings"),
              dict(color="sky", clothes="vest", hat="cap", glasses="round", antenna="bulb"), dict(color="night", clothes="hoodie", hat="beanie", extra="headphones", glasses="sun", antenna="bulb"),
              dict(clothes="tie", hat="grad", glasses="thick"), dict(hat="halo", extra="wings", cheeks="blush"), dict(clothes="jersey", hat="fez"), dict(color="steel", clothes="scarf", hat="party")]
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, 6 * 260, 2 * 400); cr = cairo.Context(S)
    for i, cb in enumerate(combos):
        art.STYLE.update(dict(color="white", shape="square", glasses="none", clothes="none", hat="none", antenna="ball", cheeks="none", extra="none")); art.STYLE.update(cb); art.HEAD["w"] = art.COLORS.get(art.STYLE["color"], art.COLORS["white"])
        h = Rsvg.Handle.new_from_data(art.svg("w", "happy", 0, random.Random(i).choice(["wave", "idle", "up"])).encode()); r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = art.VBW; r.height = art.VBH
        cr.save(); cr.translate((i % 6) * 260 + 10, (i // 6) * 400 + 20); cr.scale(.62, .62); h.render_document(cr, r); cr.restore()
    S.write_to_png(os.path.join(OUT, "outfits.png")); print("saved outfits"); art.set_style(app.cfg)
step(outfits, 50)

def run():
    if not steps: Gtk.main_quit(); return False
    fn, wait = steps.pop(0)
    try: fn()
    except Exception as e: print("step failed:", e)
    GLib.timeout_add(wait, run); return False
GLib.idle_add(run); Gtk.main()
