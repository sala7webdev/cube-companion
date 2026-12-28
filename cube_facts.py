# -*- coding: utf-8 -*-
"""Common questions answered straight from the place that owns the data, with no guessing:
exchange rates, latest software versions, and who / where from Wikipedia. No key and no account.

lookup(question) -> dict(text, title, url, date) or None (then the normal web search handles it)."""
import re, json, datetime, urllib.request, urllib.parse

def _get(url, timeout=8, limit=8_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": "CubeCompanion/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read(limit).decode("utf-8"))

def _norm(t): return re.sub("[\u064B-\u065F\u0670\u0640]", "", t).translate(str.maketrans("أإآىة", "ااايه")).lower().strip(" ?؟!.،,")

# ---------------------------------------------------------------- money
MONEY = [("USD", "الدولار", r"دولار|dollar|usd"), ("EUR", "اليورو", r"يورو|euro|eur"), ("SAR", "الريال السعودي", r"ريال سعودي|ريال|sar|riyal"),
         ("AED", "الدرهم الإماراتي", r"درهم|aed|dirham"), ("KWD", "الدينار الكويتي", r"دينار كويتي|دينار|kwd|dinar"), ("GBP", "الجنيه الإسترليني", r"استرليني|sterling|gbp")]
def money(q):
    if not re.search(r"سعر|بكام|يساوي|كام جنيه|exchange|rate|price|to egp|in egp", q): return None
    if re.search(r"دهب|ذهب|gold|سياره|عربيه|تذكره|اشتراك|price of (?!the )?(?!dollar|euro)", q): return None
    for code, name, pattern in MONEY:
        if re.search(r"(?<![a-z\u0621-\u064a])(?:ال)?(?:%s)(?![a-z\u0621-\u064a])" % pattern, q):
            d = _get("https://open.er-api.com/v6/latest/" + code)
            day = datetime.datetime.fromtimestamp(d["time_last_update_unix"], datetime.timezone.utc).strftime("%Y-%m-%d")
            return dict(text="%s = %.2f جنيه مصري (آخر تحديث %s).\nده سعر السوق العام، وسعر البنك ممكن يفرق شوية." % (name, d["rates"]["EGP"], day),
                        title="Rates By Exchange Rate API", url="https://www.exchangerate-api.com", date=day)

# ---------------------------------------------------------------- latest versions
NPM = dict(vue="vue", react="react", angular="@angular/core", typescript="typescript", vite="vite", nuxt="nuxt", bootstrap="bootstrap", tailwind="tailwindcss")
PYPI = dict(django="django", flask="flask")
def version(q):
    if not re.search(r"اصدار|نسخه|version|release|lts", q): return None
    if re.search(r"(?<![\d.])\d+(\.\d+)*(?![\d.])|ازاي|how|مشكله|error", q): return None      # about one certain version, or a how-to
    name = next((n for n in ["node", "php", "python"] + list(NPM) + list(PYPI) if re.search(r"(?<![a-z])%s(\.?js)?(?![a-z])" % n, q)), None)
    if not name: return None
    if name == "node":
        rel = _get("https://nodejs.org/dist/index.json")
        lts = next(r for r in rel if r["lts"]); newest = next(r for r in rel if re.fullmatch(r"v\d+\.\d+\.\d+", r["version"]))
        text = "آخر إصدار LTS من Node.js هو %s (%s) بتاريخ %s." % (lts["version"].lstrip("v"), lts["lts"], lts["date"])
        if newest["version"] != lts["version"]: text += "\nأحدث إصدار عموماً: %s بتاريخ %s." % (newest["version"].lstrip("v"), newest["date"])
        return dict(text=text,
                    title="Node.js releases", url="https://nodejs.org/en/about/previous-releases", date=lts["date"])
    if name == "php":
        d = _get("https://www.php.net/releases/index.php?json"); r = d[max(d, key=int)]
        day = datetime.datetime.strptime(r["date"], "%d %b %Y").strftime("%Y-%m-%d")
        return dict(text="آخر إصدار من PHP هو %s بتاريخ %s." % (r["version"], day), title="php.net releases", url="https://www.php.net/releases/", date=day)
    if name == "python":
        rel = [r for r in _get("https://www.python.org/api/v2/downloads/release/?is_published=true&pre_release=false") if re.fullmatch(r"Python 3\.\d+\.\d+", r["name"])]
        r = max(rel, key=lambda r: tuple(map(int, r["name"].split()[1].split("."))))
        return dict(text="آخر إصدار من %s بتاريخ %s." % (r["name"], r["release_date"][:10]), title="python.org downloads", url="https://www.python.org/downloads/", date=r["release_date"][:10])
    if name in PYPI:
        d = _get("https://pypi.org/pypi/%s/json" % PYPI[name]); v = d["info"]["version"]
        day = d["releases"][v][0]["upload_time"][:10]; url = "https://pypi.org/project/%s/" % PYPI[name]
    else:
        d = _get("https://registry.npmjs.org/" + urllib.parse.quote(NPM[name], safe="@")); v = d["dist-tags"]["latest"]
        day = d["time"][v][:10]; url = "https://www.npmjs.com/package/" + NPM[name]
    return dict(text="آخر إصدار من %s هو %s بتاريخ %s." % (name.capitalize(), v, day), title=("PyPI: " if name in PYPI else "npm: ") + name, url=url, date=day)

# ---------------------------------------------------------------- who and where
WHO = re.compile(r"^(?:مين\s+(?:هو\s+|هي\s+)?|من\s+(?:هو|هي)\s+|فين\s+(?:تقع\s+|مدينه\s+)?|اين\s+تقع\s+|who\s+(?:is|was)\s+|where\s+is\s+)(.{3,60})$")
def wiki(q, original):
    m = WHO.match(q)
    if not m: return None
    asked = original.strip(" ?؟!.،,")[-len(m.group(1)):].strip()
    lang = "ar" if re.search("[\u0600-\u06FF]", asked) else "en"
    api = "https://%s.wikipedia.org/w/api.php?format=json&action=query&list=search&srlimit=3&srsearch=" % lang
    words = lambda t: set(re.findall(r"[a-z0-9\u0621-\u064a]{2,}", _norm(t)))
    for hit in _get(api + urllib.parse.quote_plus(asked))["query"]["search"]:
        if not words(asked) <= words(hit["title"]): continue                 # not clearly the thing asked about
        d = _get("https://%s.wikipedia.org/api/rest_v1/page/summary/%s" % (lang, urllib.parse.quote(hit["title"].replace(" ", "_"), safe="")))
        if d.get("type") != "standard" or not d.get("extract"): continue
        text = d["extract"]
        if len(text) > 600: text = text[:600].rsplit(" ", 1)[0] + "…"
        day = str(d.get("timestamp", ""))[:10]
        return dict(text=text, title=d["title"] + " - ويكيبيديا", url=d["content_urls"]["desktop"]["page"], date=day)

def lookup(question):
    q = _norm(question)
    for try_ in (lambda: money(q), lambda: version(q), lambda: wiki(q, question)):
        try:
            found = try_()
            if found: return found
        except Exception: pass                                     # the service is down: search as usual
