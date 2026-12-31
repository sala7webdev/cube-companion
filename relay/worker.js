// Cube friends relay: a Cloudflare Worker with one Durable Object.
// Stored: accounts (unique username, look, a hash of the sign-in token), who is friends with whom, friend requests, invite codes.
// Never stored: messages and game moves. They wait in memory until the friend's Cube collects them (30 minutes at most).

const LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"; // the same as in cube_guests.py
const STYLE_KEYS = ["color", "shape", "glasses", "clothes", "hat", "antenna", "antstem", "antcolor", "cheeks", "extra", "shoes"];
const MAX_TEXT = 80, MAX_NAME = 20, MAX_FRIENDS = 30, MAX_USERS = 2000, MAX_WAITING = 30;
const MESSAGE_MS = 30 * 60e3, CODE_MS = 24 * 3600e3, ONLINE_MS = 40e3;

// 3 to 20 characters: small English letters, digits and _, starting with a letter; no spaces, no "__", no _ at the end
const USERNAME = /^(?!.*__)[a-z][a-z0-9_]{1,18}[a-z0-9]$/;
const RESERVED = ["admin", "administrator", "support", "cube", "cubes", "root", "system", "moderator", "official"];

const clean = (v, limit) => [...String(v ?? "").replace(/(?!\u200d)[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}]/gu, "").split(/\s+/).filter(Boolean).join(" ")].slice(0, limit).join("");
const look = (s) => Object.fromEntries(STYLE_KEYS.filter((k) => typeof s?.[k] === "string" && /^[a-z0-9_]{1,20}$/.test(s[k])).map((k) => [k, s[k]]));
const random = (n, alphabet) => {
  let out = "";
  while (out.length < n) for (const b of crypto.getRandomValues(new Uint8Array(n))) if (out.length < n && b < 256 - (256 % alphabet.length)) out += alphabet[b % alphabet.length];
  return out;
};
const sha = async (t) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)))].map((b) => b.toString(16).padStart(2, "0")).join("");
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

export class Hub {
  constructor(state) {
    this.db = state.storage;
    this.inbox = new Map(); // user id -> events not collected yet (memory only)
    this.seen = new Map();  // user id -> { at, busy }
    this.hits = new Map();  // rate limits
  }

  // Cloudflare drops an idle object's memory after about 10 seconds, and Cubes ask less often than that.
  // A running timer keeps the memory (messages, who is online) for as long as anyone is around.
  stayAwake() {
    this.timer ??= setInterval(() => {
      const now = Date.now();
      for (const [id, s] of this.seen) if (now - s.at > ONLINE_MS) this.seen.delete(id);
      for (const [id, list] of this.inbox) if (list.every((e) => now - e.at >= MESSAGE_MS)) this.inbox.delete(id);
      if (!this.seen.size && !this.inbox.size) { clearInterval(this.timer); this.timer = null; }
    }, 5000);
  }

  limited(key, max, ms) {
    const now = Date.now(), list = (this.hits.get(key) || []).filter((t) => now - t < ms);
    list.push(now); this.hits.set(key, list);
    return list.length > max;
  }

  push(to, event) {
    const list = (this.inbox.get(to) || []).filter((e) => Date.now() - e.at < MESSAGE_MS);
    list.push({ ...event, at: Date.now() });
    this.inbox.set(to, list.slice(-MAX_WAITING));
  }

  status(id) {
    const s = this.seen.get(id);
    return !s || s.hidden || Date.now() - s.at > ONLINE_MS ? "offline" : s.busy ? "busy" : "online";
  }

  async user(id) { return await this.db.get("user:" + id); }
  async friends(id) { return (await this.db.get("friends:" + id)) || []; }
  async requests(id) { return (await this.db.get("requests:" + id)) || []; }

  async card(id) {
    const u = await this.user(id);
    return u && { id, name: u.username || "", style: u.style };
  }

  async fetch(request) {
    if (request.method !== "POST") return reply({ error: "post only" }, 405);
    const path = new URL(request.url).pathname;
    const raw = await request.text();
    if (raw.length > 4000) return reply({ error: "too big" }, 413);
    let body;
    try { body = JSON.parse(raw || "{}"); } catch { return reply({ error: "bad json" }, 400); }
    const ip = request.headers.get("cf-connecting-ip") || "local";

    if (path === "/register") {
      if (this.limited("reg:" + ip, 10, 3600e3)) return reply({ error: "slow down" }, 429);
      const count = (await this.db.get("count")) || 0;
      if (count >= MAX_USERS) return reply({ error: "full" }, 403);
      const id = random(12, LETTERS), token = random(40, LETTERS);
      await this.db.put({ ["user:" + id]: { username: "", style: look(body.style), token: await sha(token) }, count: count + 1 });
      return reply({ id, token });
    }

    const [me, token] = (request.headers.get("authorization") || "").replace("Bearer ", "").split(":");
    const account = me && (await this.user(me));
    if (!account || account.token !== (await sha(token || ""))) return reply({ error: "who are you" }, 401);
    if (this.limited("all:" + me, 300, 60e3)) return reply({ error: "slow down" }, 429);
    const other = typeof body.id === "string" ? body.id : "";
    const mine = await this.friends(me);

    if (path === "/sync") {
      this.seen.set(me, { at: Date.now(), busy: !!body.busy, hidden: !!body.hidden });
      this.stayAwake();
      const style = look(body.style);
      if (JSON.stringify(style) !== JSON.stringify(account.style)) await this.db.put("user:" + me, { ...account, style });
      const friends = [];
      for (const id of mine) { const c = await this.card(id); if (c) friends.push({ ...c, status: this.status(id) }); }
      const requests = [];
      for (const id of await this.requests(me)) { const c = await this.card(id); if (c) requests.push(c); }
      const now = Date.now();
      const events = (this.inbox.get(me) || []).filter((e) => now - e.at < MESSAGE_MS && (mine.includes(e.from) || e.kind === "gone"))
        .map(({ at, ...e }) => ({ ...e, age: Math.round((now - at) / 1000) }));
      this.inbox.delete(me);
      // tell each writer that their words were picked up (and whether this Cube is too busy to show them yet)
      for (const e of events) if (e.kind === "visit" || e.kind === "reply") this.push(e.from, { kind: "got", from: me, held: !!body.held });
      return reply({ receipts: true, friends, requests, events, username: (await this.user(me)).username || "" });
    }

    if (path === "/username") {
      if (this.limited("name:" + me, 10, 3600e3)) return reply({ error: "slow" }, 429);
      const username = String(body.username ?? "").toLowerCase();
      if (!USERNAME.test(username)) return reply({ error: "format" }, 400);
      if (RESERVED.includes(username)) return reply({ error: "taken" }, 409);
      const owner = await this.db.get("name:" + username);
      if (owner && owner !== me) return reply({ error: "taken" }, 409);
      if (account.username && account.username !== username) await this.db.delete("name:" + account.username);
      await this.db.put({ ["name:" + username]: me, ["user:" + me]: { ...account, username } });
      return reply({ ok: true, username });
    }

    if (["/invite", "/redeem", "/add"].includes(path) && !account.username) return reply({ error: "noname" }, 403);

    if (path === "/invite") {
      if (this.limited("inv:" + me, 20, 3600e3)) return reply({ error: "slow down" }, 429);
      let code;
      do code = random(8, LETTERS); while (await this.db.get("code:" + code)); // every code ever made stays on record
      const old = await this.db.get("mycode:" + me);
      if (old) await this.db.put("code:" + old, { owner: me, used: true });
      await this.db.put({ ["code:" + code]: { owner: me, until: Date.now() + CODE_MS }, ["mycode:" + me]: code });
      return reply({ code });
    }

    if (path === "/redeem") {
      if (this.limited("red:" + me, 8, 60e3) || this.limited("redip:" + ip, 30, 3600e3)) return reply({ error: "slow" }, 429);
      const code = String(body.code || ""), entry = await this.db.get("code:" + code);
      if (!entry) return reply({ error: "bad" }, 404);
      if (entry.owner === me) return reply({ error: "own" }, 400);
      if (entry.used || entry.until < Date.now()) return reply({ error: "used" }, 410);
      if (mine.length >= MAX_FRIENDS) return reply({ error: "full" }, 403);
      await this.db.put("code:" + code, { ...entry, used: true });
      if (!mine.includes(entry.owner)) {
        const waiting = await this.requests(entry.owner);
        if (!waiting.includes(me)) await this.db.put("requests:" + entry.owner, [...waiting, me].slice(-MAX_WAITING));
      }
      return reply({ ok: true });
    }

    if (path === "/add") { // ask someone by their username; they still have to say yes
      if (this.limited("add:" + me, 8, 60e3) || this.limited("addh:" + me, 30, 3600e3) || this.limited("addip:" + ip, 60, 3600e3)) return reply({ error: "slow" }, 429);
      const username = String(body.username ?? "").toLowerCase();
      const them = USERNAME.test(username) && (await this.db.get("name:" + username));
      if (!them) return reply({ error: "nobody" }, 404);
      if (them === me) return reply({ error: "self" }, 400);
      if (mine.includes(them)) return reply({ error: "friend" }, 409);
      if (mine.length >= MAX_FRIENDS) return reply({ error: "full" }, 403);
      const asked = await this.requests(me);
      if (asked.includes(them)) { // they had asked first: that is a yes from both
        const theirs = await this.friends(them);
        if (theirs.length >= MAX_FRIENDS) return reply({ error: "full" }, 403);
        await this.db.put({ ["requests:" + me]: asked.filter((i) => i !== them), ["friends:" + me]: [...mine, them], ["friends:" + them]: [...new Set([...theirs, me])] });
        return reply({ ok: true });
      }
      const waiting = await this.requests(them);
      if (!waiting.includes(me)) await this.db.put("requests:" + them, [...waiting, me].slice(-MAX_WAITING));
      return reply({ ok: true });
    }

    if (path === "/answer") {
      const waiting = await this.requests(me);
      if (!waiting.includes(other)) return reply({ error: "no request" }, 404);
      await this.db.put("requests:" + me, waiting.filter((i) => i !== other));
      if (body.yes) {
        const theirs = await this.friends(other);
        if (mine.length >= MAX_FRIENDS || theirs.length >= MAX_FRIENDS) return reply({ error: "full" }, 403);
        await this.db.put({ ["friends:" + me]: [...new Set([...mine, other])], ["friends:" + other]: [...new Set([...theirs, me])] });
      }
      return reply({ ok: true });
    }

    if (!mine.includes(other)) return reply({ error: "not friends" }, 403);

    if (path === "/remove") {
      await this.db.put({ ["friends:" + me]: mine.filter((i) => i !== other), ["friends:" + other]: (await this.friends(other)).filter((i) => i !== me) });
      this.inbox.set(me, (this.inbox.get(me) || []).filter((e) => e.from !== other));
      this.inbox.set(other, (this.inbox.get(other) || []).filter((e) => e.from !== me));
      return reply({ ok: true });
    }

    if (path === "/send") {
      if (this.status(other) === "offline") return reply({ error: "offline" }, 409);
      if (body.kind === "visit" || body.kind === "reply") {
        const text = clean(body.text, MAX_TEXT);
        if (!text) return reply({ error: "empty" }, 400);
        this.push(other, { kind: body.kind, from: me, text });
      } else if (body.kind === "game" && ["invite", "accept", "move", "again", "end"].includes(body.op)) {
        const cell = Number.isInteger(body.cell) && body.cell >= 0 && body.cell < 2 ** 31 ? body.cell : null; // a square, or a domino move as one number
        this.push(other, { kind: "game", from: me, op: body.op, cell });
      } else return reply({ error: "unknown" }, 400);
      return reply({ ok: true });
    }
    return reply({ error: "unknown" }, 404);
  }
}

export default {
  fetch(request, env) {
    return env.HUB.get(env.HUB.idFromName("cube")).fetch(request);
  },
};
