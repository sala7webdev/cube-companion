# -*- coding: utf-8 -*-
"""Two Cubes through a relay running on this computer. Start it first:  cd relay && wrangler dev --port 8799
Opens no window and puts nothing on the screen."""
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
boxes = []
class Win:
    def __init__(self, center, title, message, on_answer, on_typing, on_closed, **k): self.message, self.answer, self.closed = message, on_answer, on_closed; boxes.append(self)
    def set_left(self, s): pass
    def shut(self): pass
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
def turn(seconds=1.0):
    """Both talk to the relay and draw a few frames."""
    for _ in range(3):
        for p in (ali, mona): p.r.step()
        for p in (ali, mona):
            for _ in range(int(seconds * 7)): p.app.world.update(1 / 20)
def frames(p, seconds):
    for _ in range(int(seconds * 20)): p.app.world.update(1 / 20); time.sleep(0)

ali, mona = Person("ali"), Person("mona"); turn()
# off until switched on
ali.g.open_friends(); ok(not ali.r.account.data.get("token") and not ali.r.connected, "nothing is sent before friends are switched on")
for p in (ali, mona):
    p.g.open_friends(); p.g.enable_button.clicked()
turn()
ok(ali.r.connected and mona.r.connected and ali.r.account.data["token"] != mona.r.account.data["token"], "both sign in, each with their own key")
ok(oct(os.stat(ali.r.account.path).st_mode)[-3:] == "600", "the key file is private")
# usernames
def pumped(): 
    turn(.3)
    while D.Gtk.events_pending(): D.Gtk.main_iteration()
for good in ("ali", "mona_99", "Ab3"): assert G.username(good)
ok(not any(G.username(x) for x in ("ab", "a b", " ali", "1ali", "_ali", "ali_", "a__b", "علي", "ali!", "a" * 21)), "spaces and non-standard names are refused")
ali.g.open_friends(); w = ali.g.friends_win; ali.g.open_invite()
ok(ali.g.invite_win is None and w.name_entry, "a username comes before inviting")
w.name_entry.set_text("ali smith"); w.name_entry.emit("activate"); ok(w.name_note.get_text() == G.NAME_ERRORS["format"], "a space is refused with the rules")
w.name_entry.set_text("admin"); w.name_entry.emit("activate"); pumped(); ok(w.name_note.get_text() == G.NAME_ERRORS["taken"], "reserved names are refused")
w.name_entry.set_text(ali.name.upper()); w.name_entry.emit("activate"); pumped()
ok(w.name_label and w.name_label.get_text() == "\u200e@" + ali.name, "a free name is saved in small letters and shown as a label")
mona.g.open_friends(); m = mona.g.friends_win; m.name_entry.set_text(ali.name); m.name_entry.emit("activate"); pumped()
ok(m.name_note.get_text() == G.NAME_ERRORS["taken"] and not mona.r.account.data.get("name"), "nobody else can take it, in any letter case")
m.name_entry.set_text(mona.name); m.name_entry.emit("activate"); pumped(); ok(m.name_label, "the other picks their own")
copied = []; ali.g.copy = copied.append; w.name_copy.clicked(); ok(copied == [ali.name], "the copy icon copies it")
old = ali.name; w.name_edit.clicked(); w.name_entry.set_text(old + "x"); w.name_entry.emit("activate"); pumped()
m.destroy(); mona.g.open_friends(); m = mona.g.friends_win; m.name_edit.clicked(); m.name_entry.set_text(old); m.name_entry.emit("activate"); pumped()
ok(mona.r.account.data["name"] == old, "a name that was given up is free again")
w.name_edit.clicked(); w.name_entry.set_text(mona.name); w.name_entry.emit("activate"); pumped(); ali.name, mona.name = mona.name, old
ok(ali.r.account.data["name"] == ali.name, "and can be swapped")
ali.r.connected = False; w.get_visible = lambda: True; w.follow(); was = w.off.get_visible()
ali.r.connected = True; w.follow(); ok(was and not w.off.get_visible(), "the not-connected line goes once connected"); w.destroy(); m.destroy()
# becoming friends
ali.g.open_friends(); ali.g.open_invite(); turn(); code = ali.g.invite_win and ali.g.invite_win.code
ok(code and G.normal_code(code) == code, "a code comes from the relay")
ok(ali.g.redeem(code) is None, "(own code goes to the relay)"); turn()
mona.g.open_code(); mona.g.code_win.entry.set_text("2222-2222"); mona.g.code_win.go.clicked(); turn()
ok(mona.g.code_win.note.get_text() == G.CODE_ERRORS["bad"], "a made-up code is refused")
mona.calm(); mona.g.code_win.entry.set_text(G.pretty_code(code)); mona.g.code_win.go.clicked(); turn()
ok(ali.g.requests == [mona.name] and ali.r.friends.names() == [] and mona.r.friends.names() == [], "a request arrives; nobody is added yet")
mona.g.open_code(); mona.g.code_win.entry.set_text(code); mona.g.code_win.go.clicked(); turn()
ok(mona.g.code_win.note.get_text() == G.CODE_ERRORS["used"], "a code works once")
ali.g.approve(mona.name); turn()
ok(ali.r.friends.names() == [mona.name] and mona.r.friends.names() == [ali.name], "approved: each is on the other's list")
ok(ali.r.status(mona.name) == "online" and ali.r.friends.style(mona.name) == dict(color="mint"), "with their look and status")
# a message and its answer
ali.calm(); mona.calm(); turn()
ok(ali.g.visits.send("نشرب شاي؟", time.time(), mona.name), "Ali writes"); ali.g.start_trip(); turn(); frames(mona, 4)
ok(mona.g.visits.msg and mona.g.visits.msg.text == "نشرب شاي؟" and mona.g.cube and mona.g.cube.name == ali.name, "Ali's Cube visits Mona with it")
ok(boxes and boxes[-1].message == "نشرب شاي؟", "her answer box opens")
turn(); ok(not ali.g.trip and any("وصلت لـ %s" % mona.name in t for t in ali.g.news + [(ali.c.bubble or {}).get("text", "")]), "Ali is told it was really picked up")
boxes[-1].answer("يلا بينا"); turn(); frames(ali, 3)
ok(mona.g.visits.msg is None, "answered: gone on her side")
ok(ali.g.visits.reply and ali.g.visits.reply.text == "يلا بينا", "the answer reaches Ali")
ali.g.open_reply(); ok(boxes[-1].message == "يلا بينا", "he opens it"); boxes[-1].answer("تمام"); turn(); frames(mona, 4)
ok(mona.g.visits.msg and mona.g.visits.msg.text == "تمام", "answering back arrives as a new visit")
mona.g.visits.drop("expired"); frames(mona, 3)
# X-O
ali.calm(); mona.calm(); turn()
ali.g.play_with(mona.name); turn()
ok(mona.g.challenge == ali.name and mona.c.bubble and mona.c.bubble.get("buttons"), "Mona is asked to play")
mona.g.press("guest:play"); turn()
ok(ali.g.game_win and mona.g.game_win and ali.g.match.playing, "she accepts: both boards open")
ok(ali.g.match.turn == "you" and mona.g.match.turn == "them" and mona.g.match.mine == "O", "Ali is X and starts")
for p, cell in ((ali, 0), (mona, 3), (ali, 1), (mona, 4), (ali, 2)): p.g.move(cell); turn(.3)
ok(ali.g.match.board == mona.g.match.board and ali.g.match.result == "you" and mona.g.match.result == "them", "the same board on both, one winner")
ali.g.again(); turn()
ok(not any(mona.g.match.board) and mona.g.match.turn == "you" and ali.g.match.turn == "them", "a new round starts on both")
ali.g.game_win.destroy(); turn()
ok(ali.g.match is None and mona.g.match is None, "closing on one side ends it on both")
# removing
ali.g.remove_friend(mona.name); turn()
ok(ali.r.friends.names() == [] and mona.r.friends.names() == [], "removed on both sides")
mona.r.deliver(ali.name, kind="visit", text="x"); turn(); ok(ali.g.visits.msg is None, "and nothing more gets through")
# a status the user chooses
def pick(p, key):
    p.g.open_friends(); p.g.friends_win.status_buttons[key].clicked(); turn()
ali.g.add_by_name(mona.name); turn(); mona.g.approve(ali.name); turn(); ali.calm(); mona.calm()
for key, seen in (("busy", "busy"), ("offline", "offline"), ("online", "online")):
    pick(mona, key); ok(ali.r.status(mona.name) == seen, "chosen %s is what the friend sees" % key)
mona.g.held = lambda: True; turn(); ok(ali.r.status(mona.name) == "online", "a chosen status wins over what Cube notices")
pick(mona, "auto"); ok(ali.r.status(mona.name) == "busy", "automatic follows it again")
del mona.g.held; turn(); ok(ali.r.status(mona.name) == "online" and mona.r.account.data["status"] == "auto", "and is remembered")
ali.g.remove_friend(mona.name); turn()

# adding by username
def add(p, text):
    p.g.open_friends(); w = p.g.friends_win; w.add_entry.set_text(text); w.add_button.clicked(); pumped(); return w
ok(add(ali, "nobody_here").add_note.get_text() == G.ADD_ERRORS["nobody"], "an unknown username is refused")
ok(add(ali, ali.name).add_note.get_text() == G.ADD_ERRORS["self"], "and your own")
w = add(ali, " @" + mona.name.upper() + " "); turn()
ok("مستني" in w.add_note.get_text() and mona.g.requests == [ali.name] and not ali.r.friends.names(), "adding by name sends a request, nothing more")
mona.g.approve(ali.name); turn()
ok(ali.r.friends.names() == [mona.name] and mona.r.friends.names() == [ali.name], "approved: friends")
ok(add(ali, mona.name).add_note.get_text() == G.ADD_ERRORS["friend"], "already friends")
ali.g.remove_friend(mona.name); turn(); add(mona, ali.name); turn(); add(ali, mona.name); turn()
ok(ali.r.friends.names() == [mona.name] and mona.r.friends.names() == [ali.name], "both asking is a yes from both")

# nothing of a message is kept
kept = b""
for base in (os.environ["HOME"], os.path.dirname(ali.r.account.path), os.path.dirname(mona.r.account.path), os.environ.get("RELAY_STATE", "")):
    for root, _d, files in os.walk(base) if base else []:
        for f in files: kept += open(os.path.join(root, f), "rb").read()
log = open(os.path.join(os.path.dirname(ali.r.account.path), "friends.log"), encoding="utf-8").read()
ok("send visit -> 200" in log, "the friends log records what was sent")
ok(not any(t in log for t in ("نشرب شاي", "يلا بينا", "تمام\n")), "and never the words")
ok(not any(t.encode() in kept for t in ("نشرب شاي", "يلا بينا", "تمام\"")), "no message text on any disk, the relay's included")
print("\nFAILED:", ", ".join(bad) or "nothing"); sys.exit(1 if bad else 0)
