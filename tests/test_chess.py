# -*- coding: utf-8 -*-
"""Chess with a friend: the rules, two boards that must agree, unfinished games, and the whole thing through a relay (see test_relay.py)."""
import random, json
from two_cubes import *
import two_cubes, cube_chess as C
M = C.ChessMatch
def sq(n): return (8 - int(n[1])) * 8 + "abcdefgh".index(n[0])
def mv(text): return sq(text[:2]), sq(text[2:4]), text[4:].upper()
def after(fen, *moves):
    b = C.Board(fen)
    for m in moves: assert mv(m) in b.legal(), m; b.push(mv(m))
    return b
# ---- the rules
def count(fen, depth):
    def go(b, d):
        ms = b.legal()
        if d == 1: return len(ms)
        total = 0
        for m in ms:
            n = C.Board.__new__(C.Board); n.__dict__.update(b.__dict__); n.sq = b.sq[:]; n.castle = set(b.castle); n.note = lambda: None; n.push(m); total += go(n, d - 1)
        return total
    return go(C.Board(fen), depth)
# published counts of all positions after so many moves; they cover castling, taking in passing, promotion and pins
for name, fen, depth, want in (("the start", C.START, 3, 8902), ("a crowded middle", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -", 2, 2039), ("an endgame", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -", 3, 2812),
                               ("promotions", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq -", 2, 264), ("one more", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ -", 2, 1486)):
    ok(count(fen, depth) == want, "rules: %s, every possible game of %d moves" % (name, depth))
ok(after(C.START, "f2f3", "e7e5", "g2g4", "d8h4").end() == (False, "mate"), "checkmate")
ok(C.Board("7k/5Q2/6K1/8/8/8/8/8 b - -").end() == (None, "stalemate"), "stalemate is a draw")
ok(C.Board("7k/8/6K1/8/8/8/8/6B1 w - -").end() == (None, "pieces") and C.Board("7k/8/6K1/8/8/8/P7/8 w - -").end() is None, "too few pieces is a draw, a pawn is enough")
b = after(C.START, *["g1f3", "g8f6", "f3g1", "f6g8"] * 2); ok(b.end() == (None, "repeat"), "the same position three times is a draw")
b = after(C.START, *["g1f3", "g8f6", "f3g1", "f6g8"]); ok(b.end() is None, "twice is not")
b = C.Board("7k/8/6K1/8/8/8/8/R7 w - -"); b.quiet = 100; ok(b.end() == (None, "fifty"), "fifty quiet moves is a draw")
b = after("4k3/8/8/8/8/8/8/R3K2R w KQ -", "h1h2", "e8e7", "h2h1", "e7e8"); ok({m[1] for m in b.legal(sq("e1"))} & {sq("g1"), sq("c1")} == {sq("c1")}, "no castling with a rook that has moved")
b = after("4k3/4p3/8/3P4/8/8/8/4K3 b - -", "e7e5", "d5e6"); ok(not b.sq[sq("e5")] and b.sq[sq("e6")] == "P", "taking in passing removes the pawn")
# ---- two boards
def shelf(): return C.Shelf(os.path.join(tempfile.mkdtemp(), "chess.json"))
def pair(sa, sb, go_on=True):
    a = M("b", shelf=sa, key="b", go_on=go_on); b = M("a", a.code, host=False, shelf=sb, key="a"); out = b.begin(b.theirs), a.begin(b.yes() // 4)
    for v in out[0]: assert a.theirs_in(v) == "done"
    for v in out[1]: assert b.theirs_in(v) == "done"
    return a, b
def same(a, b): return a.board.sq == b.board.sq and a.board.white == b.board.white and a.moves == b.moves and a.white != b.white and bool(a.over) == bool(b.over) and (a.over is not None or {a.turn, b.turn} == {"you", "them"}) and (a.score["you"], a.score["them"], a.score["draw"]) == (b.score["them"], b.score["you"], b.score["draw"])
def step(a, b, pick):
    me, other = (a, b) if a.turn == "you" else (b, a); v = me.mine_out(C.pack(pick.choice(me.board.legal()))); return other.theirs_in(v) == "done" and other.theirs_in(v) == "old"
wrong = []; ends = set()
for seed in range(8):
    pick = random.Random(seed); sa, sb = shelf(), shelf(); a, b = pair(sa, sb)
    for n in range(130):
        if a.over: ends.add(a.over["why"]); break
        if not step(a, b, pick) or not same(a, b): wrong.append((seed, n)); break
        if n % 40 == 39: a, b = pair(C.Shelf(sa.path), C.Shelf(sb.path)); wrong += [] if same(a, b) and len(a.moves) == n + 1 else [(seed, n, "go on")]        # both Cubes restarted
    if a.over: wrong += [] if not C.Shelf(sa.path).games and not C.Shelf(sb.path).games else [(seed, "kept a finished game")]
ok(not wrong, "8 random games, restarted on the way: both boards always agree %s" % wrong[:3])
ok(all(C.unpack(C.pack((f, t, p))) == (f, t, p) for f in range(64) for t in range(64) for p in ("", "Q", "R", "B", "N")), "a move survives being a number")
sa, sb = shelf(), shelf(); a, b = pair(sa, sb); pick = random.Random(3)
for _ in range(6): step(a, b, pick)
me, other = (a, b) if a.turn == "you" else (b, a); me.mine_out(C.pack(me.board.legal()[0]))              # played, but it never arrived
a, b = pair(C.Shelf(sa.path), C.Shelf(sb.path)); ok(same(a, b) and len(a.moves) == 7, "a move lost with the connection is caught up when they go on")
sb.drop("a"); a, b = pair(C.Shelf(sa.path), C.Shelf(sb.path)); ok(same(a, b) and len(b.moves) == 7, "one lost the short game: it comes back from the other")
for _ in range(24): step(a, b, pick) if not a.over else None
a, b = pair(C.Shelf(sa.path), shelf()); ok(same(a, b) and not a.moves, "a long one that only one side has starts again on both")
kept = shelf(); kept.put("b", dict(id=1, white=True, moves=[C.pack(mv("e2e4")), 5])); ok(M("b", shelf=kept, key="b").moves == [], "a damaged file starts again")
def play(x, y, *codes):
    for who, c in codes: s, r = (x, y) if who == "x" else (y, x); assert r.theirs_in(s.mine_out(c)) in ("done", "old")
a, b = pair(shelf(), shelf()); play(a, b, ("x", M.OFFER)); ok(b.offer == "them" and a.mine_out(M.ACCEPT) is None and a.mine_out(M.OFFER) is None, "a draw is offered; nobody accepts their own")
play(a, b, ("y", M.DECLINE)); ok(not a.offer and not b.offer and not a.over, "refused"); play(a, b, ("x", M.OFFER), ("y", M.ACCEPT)); ok(same(a, b) and a.over["why"] == "agreed", "accepted")
colour = a.white; va, vb = a.mine_out(M.AGAIN), b.mine_out(M.AGAIN); ok(a.theirs_in(vb) == "old" and b.theirs_in(va) == "old" and same(a, b) and a.white != colour, "both press another game: one starts, with the colours changed")
play(a, b, ("x", M.RESIGN)); ok(same(a, b) and b.over == dict(winner="you", why="resign"), "giving up")
a, b = pair(shelf(), shelf()); me = a if a.turn == "you" else b; ok(me.mine_out(C.pack(mv("a1a5"))) is None and (b if me is a else a).mine_out(C.pack(mv("e7e5"))) is None, "no illegal move, none out of turn")
ok(b.theirs_in(3 * M.STRIDE) == "broken", "a gap is noticed")
# ---- through the relay
def turn(seconds=.3): two_cubes.turn(ali, mona, seconds)
ali, mona = Person("ali"), Person("mona"); turn()
for p in (ali, mona): p.r.switch_on()
turn()
for p in (ali, mona): p.r.set_name(p.name)
turn(); ali.r.add(mona.name); turn(); mona.g.approve(ali.name); turn()
def fresh():
    for p in (ali, mona): p.g.end_game(); p.g.challenge = None; p.g.close_ask()
    turn()
    for p in (ali, mona): p.g.news = []; p.calm()
def said(p): return " ".join(p.g.news + [(p.c.bubble or {}).get("text", "")])
def yes(p): p.g.ask_win.yes.clicked() if p.g.ask_win else p.g.press("guest:play")
def table(what): ok(all(p.g.match and p.g.match.kind == "chess" and p.g.match.playing and isinstance(p.g.game_win, C.FriendChess) for p in (ali, mona)) and same(ali.g.match, mona.g.match), what)
class At: pass
def tap(p, n): e = At(); e.x, e.y = p.g.game_win.place(sq(n)); p.g.game_win.click(None, e)
def go(*moves):
    for m in moves: p = ali if ali.g.match.turn == "you" else mona; tap(p, m[:2]); tap(p, m[2:]); turn()
fresh(); ali.g.choose_game(mona.name); ok(ali.g.games_win.anew is None, "nothing to go on with yet"); ali.g.games_win.games["chess"].clicked(); turn()
ok("شطرنج" in said(mona), "she is asked for chess"); yes(mona); turn(); table("yes: the same board on both")
# nothing the computer does may take an open board away
board, hidden = ali.g.game_win, []; board.hide = lambda: hidden.append("hide"); brain, watch = ali.app.world.brain, ali.app.watch
real_full = ali.app.own_full_screen; ali.app.own_full_screen = lambda: True; watch.full = True
for _ in range(3): ali.app.screen_tick(); turn(.3)
ok(not brain.screen, "our own game filling the screen is not a reason to hide")
ali.app.own_full_screen = lambda: False; ali.app.screen_tick(); ok(not brain.screen, "nor right after it is small again")
ali.app.own_full_at = -1e9; ali.app.screen_tick(); turn(.3); ok(brain.screen and not hidden and ali.g.game_win is board, "a full-screen film hides Cube, never the open board")
watch.full = False; ali.app.screen_tick(); turn(.3); brain.in_meeting = lambda: True; turn(.3); del brain.in_meeting; turn(.3)
ok(not brain.screen and not hidden and ali.g.game_win is board, "a meeting leaves the board too"); ali.app.own_full_screen = real_full; del board.hide; ali.calm()
go("e2e4", "e7e5", "g1f3"); ok(len(mona.g.match.moves) == 3 and same(ali.g.match, mona.g.match), "clicks on one board move the other")
ali.g.game_win.destroy(); turn(); ok(mona.g.match is None and "محفوظة" in said(mona), "closing it says the game is kept")
fresh(); mona.g.choose_game(ali.name); ok(mona.g.games_win.anew is not None, "now it can be gone on with, from either side"); mona.g.games_win.games["chess"].clicked(); turn()
ok("يكمّل" in said(ali), "he is asked to go on"); yes(ali); turn(); table("they go on"); ok(len(ali.g.match.moves) == 3, "from where they stopped")
go("b8c6"); fresh(); ali.g.play_with(mona.name, "chess"); mona.g.play_with(ali.name, "chess"); turn(); turn(); table("both ask at the same moment"); ok(len(ali.g.match.moves) == 4, "and go on with it")
fresh(); ali.g.choose_game(mona.name); ali.g.games_win.anew.clicked(); turn(); yes(mona); turn(); table("starting again instead"); ok(not ali.g.match.moves, "from the first move")
go("f2f3", "e7e5", "g2g4", "d8h4"); ok(ali.g.match.over and ali.g.match.over["why"] == "mate" and same(ali.g.match, mona.g.match) and not ali.g.shelf.games and not mona.g.shelf.games, "checkmate on both, and nothing is kept")
fresh(); ali.g.play_with(mona.name, "chess"); mona.g.play_with(ali.name, "domino"); turn(); turn(); ok(ali.g.match and mona.g.match and ali.g.match.playing and mona.g.match.playing and ali.g.match.kind == mona.g.match.kind, "they ask for different games: both get the same one")
fresh(); ali.g.play_with(mona.name, "chess"); turn(); ali.g.play_with(mona.name, "chess"); yes(mona); turn(); table("asked twice")
fresh(); ali.g.play_with(mona.name, "chess"); turn(); mona.r.deliver(ali.name, kind="game", op="accept", cell=1); turn(); ok(ali.g.match is None and "يحدّث" in said(ali), "a Cube without chess: he is told she must update")
print("\nFAILED:", ", ".join(bad) or "nothing"); sys.exit(1 if bad else 0)
