# -*- coding: utf-8 -*-
"""Dominoes with a friend: the two tables must always agree. The first half needs no relay; the second does (see test_relay.py)."""
import random
from two_cubes import *
import two_cubes, cube_system
D2 = G.DominoMatch
def mirror(a, b):
    x, y = a.game, b.game
    return (sorted(x.hands[0]) == sorted(y.hands[1]) and sorted(x.hands[1]) == sorted(y.hands[0]) and x.chain == y.chain and x.yard == y.yard and x.scores == y.scores[::-1]
            and x.turn == 1 - y.turn and x.opening == y.opening and x.first == y.first and bool(x.over) == bool(y.over) and (a.result is not None or {a.turn, b.turn} == {"you", "them"}))
def go(m, pick):
    g = m.game
    if g.over: return D2.AGAIN if g.champion() is not None else D2.NEXT
    return D2.number(*pick.choice(g.legal(0))) if g.legal(0) else D2.DRAW if g.can_draw(0) else D2.PASS
def play(seed):
    pick = random.Random(seed); a = D2("b", seed * 4 + 1); b = D2("a", a.code, host=False); a.playing = b.playing = True; rounds = matches = 0
    if not mirror(a, b): return "deal %d" % seed
    for step in range(600):
        me, other = (a, b) if (a.turn == "you" if not a.result else pick.random() < .5) else (b, a)
        code = go(me, pick); rounds += code >= 58; matches += code == 59; value = me.mine_out(code)
        if value is None or other.theirs_in(value) != "done" or not mirror(a, b): return "seed %d step %d" % (seed, step)
        if other.theirs_in(value) != "old" or not mirror(a, b): return "repeat %d" % seed
    return None if rounds and matches is not None else "no round"
wrong = [w for w in map(play, range(200)) if w]; ok(not wrong, "200 games of 600 moves: both tables agree after every move %s" % wrong[:3])
a = D2("b", 5); b = D2("a", 5, host=False); a.playing = b.playing = True; me, other = (a, b) if a.turn == "you" else (b, a)
ok(me.mine_out(D2.PASS) is None and other.mine_out(D2.DRAW) is None and me.mine_out(D2.NEXT) is None, "no passing with a tile to play, no moving out of turn, no new round in the middle")
ok(other.theirs_in(64 + 3) == "broken" and other.theirs_in(-1) == "broken" and other.theirs_in(None) == "broken", "a lost or senseless move is noticed")
ok(cube_system.in_use(200, 0, 100) and not cube_system.in_use(50, 0, 100) and not cube_system.in_use(200, 300, 100) and not cube_system.in_use(0, 0, 100), "Windows: a microphone left 'in use' by a crash before the last start is not a call")

def turn(seconds=1.0): two_cubes.turn(ali, mona, seconds)
ali, mona = Person("ali"), Person("mona"); turn()
for p in (ali, mona): p.r.switch_on()
turn()
for p in (ali, mona): p.r.set_name(p.name)
turn(); ali.r.add(mona.name); turn(); mona.g.approve(ali.name); turn(); ok(ali.r.friends.names() == [mona.name], "two friends")
def fresh():
    for p in (ali, mona): p.g.end_game(); p.g.challenge = None; p.g.close_ask()
    turn()
    for p in (ali, mona): p.g.news = []; p.calm()
def yes(p): p.g.ask_win.yes.clicked() if p.g.ask_win else p.g.press("guest:play")
def table(what): ok(all(p.g.match and p.g.match.kind == "domino" and p.g.match.playing and isinstance(p.g.game_win, G.FriendDomino) for p in (ali, mona)) and mirror(ali.g.match, mona.g.match), what)
fresh(); ali.g.open_friends(); ali.g.friends_win.rows.get_children()[0].play.clicked(); ali.g.games_win.games["domino"].clicked(); turn()
ok("دومينو" in (mona.c.bubble or {}).get("text", ""), "the question says which game"); yes(mona); turn(); table("yes: the same table on both sides")
pick = random.Random(1)
for _ in range(9):
    p = ali if ali.g.match.turn == "you" else mona; g = p.g.match.game; w = p.g.game_win
    if g.over: break
    if g.legal(0): w.user_play(*pick.choice(g.legal(0)))
    elif g.can_draw(0): w.user_draw()
    else: w.user_pass()
    turn(.3)
ok(len(ali.g.match.game.chain) >= 3 and mirror(ali.g.match, mona.g.match), "moves made in the windows reach the other side")
for p in (ali, mona): p.g.match.game.over = dict(winner=None, points=0, blocked=True, left=[1, 1]); p.g.match.game.starter = 0 if p is ali else 1
ali.g.game_win.next_round(); mona.g.game_win.next_round(); turn(); ok(mirror(ali.g.match, mona.g.match) and not ali.g.match.result and ali.g.match.game.round == 2, "both press the next round: one round starts")
ali.g.game_win.destroy(); turn(); ok(ali.g.match is None and mona.g.match is None and mona.g.game_win is None, "closing it ends it on both")
fresh(); ali.g.play_with(mona.name, "domino"); mona.g.play_with(ali.name, "domino"); turn(); table("both ask at the same moment")
fresh(); ali.g.play_with(mona.name, "domino"); mona.g.play_with(ali.name); turn(); ok(ali.g.match and mona.g.match and ali.g.match.playing and mona.g.match.playing and ali.g.match.kind == mona.g.match.kind, "they ask for different games: both get the same one")
fresh(); ali.g.play_with(mona.name); turn(); ali.g.play_with(mona.name, "domino"); turn(); yes(mona); turn(); table("changing the invitation from X-O to dominoes")
fresh(); ali.g.play_with(mona.name, "domino"); turn(); mona.r.deliver(ali.name, kind="game", op="accept"); turn(); said = ali.g.news + [(ali.c.bubble or {}).get("text", "")]
ok(ali.g.match is None and any("يحدّث" in t for t in said), "an older Cube that does not know dominoes: he is told she must update")
# the visitor of someone who chose to be online
fresh(); mona.r.set_mode("online"); mona.app.world.brain.call = True; ali.g.visits.send("أهلا", time.time(), mona.name); turn(); frames(mona, 2)
ok(mona.g.cube and mona.g.visits.state == "greeting", "she set herself online: his Cube walks on although a microphone is in use"); mona.g.visits.drop("expired"); frames(mona, 3); fresh()
mona.app.world.brain.call = False; mona.c.mode = "out"; mona.c.away = True; ali.g.visits.send("أهلا", time.time(), mona.name); turn(); frames(mona, 2); ok(mona.g.cube, "and although her own Cube is hidden"); mona.g.visits.drop("expired"); frames(mona, 3); fresh()
mona.app.world.brain.meeting_until = time.time() + 60; ali.g.visits.send("أهلا", time.time(), mona.name); turn(); ok(not mona.g.cube and mona.g.visits.has_envelope, "a meeting still means the envelope only")
print("\nFAILED:", ", ".join(bad) or "nothing"); sys.exit(1 if bad else 0)
