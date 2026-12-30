# -*- coding: utf-8 -*-
"""Understands what the user types to Cube (Egyptian Arabic or English) and turns it into an action.
Pure Python, works offline: it matches keywords and patterns, it is not an AI model."""
import os, re, time, datetime
from urllib.parse import quote_plus

_DIAC = re.compile("[\u064B-\u065F\u0670\u0640]")
_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
                      "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9", "؟": "?", "،": ","})
def clean(text):
    orig = _DIAC.sub("", text).strip()
    return orig, orig.translate(_MAP).lower()          # same length, so spans of the normalised text cut the original

# name -> (keywords, home url, search url or None, display name)
SITES = {
    "youtube": (["يوتيوب", "اليوتيوب", "youtube", "يوتوب"], "https://www.youtube.com", "https://www.youtube.com/results?search_query=%s", "يوتيوب"),
    "google": (["جوجل", "جووجل", "google"], "https://www.google.com", "https://www.google.com/search?q=%s", "جوجل"),
    "github": (["جيتهاب", "جت هاب", "github"], "https://github.com", "https://github.com/search?q=%s", "جيتهاب"),
    "stackoverflow": (["ستاك اوفر فلو", "ستاك اوفرفلو", "ستاك", "stackoverflow", "stack overflow"], "https://stackoverflow.com", "https://stackoverflow.com/search?q=%s", "ستاك أوفرفلو"),
    "gmail": (["جيميل", "gmail", "الايميل", "الميل"], "https://mail.google.com", None, "الجيميل"),
    "calendar": (["كاليندر", "التقويم", "calendar"], "https://calendar.google.com", None, "التقويم"),
    "drive": (["درايف", "drive"], "https://drive.google.com", None, "درايف"),
    "facebook": (["فيسبوك", "فيس بوك", "فيسبك", "facebook"], "https://www.facebook.com", "https://www.facebook.com/search/top?q=%s", "فيسبوك"),
    "twitter": (["تويتر", "twitter"], "https://x.com", "https://x.com/search?q=%s", "تويتر"),
    "linkedin": (["لينكد", "لينكدان", "linkedin"], "https://www.linkedin.com", "https://www.linkedin.com/search/results/all/?keywords=%s", "لينكد إن"),
    "whatsapp": (["واتساب", "واتس اب", "واتس", "whatsapp"], "https://web.whatsapp.com", None, "واتساب"),
    "maps": (["خرايط", "خريطه", "خرائط", "maps", "الخريطه"], "https://www.google.com/maps", "https://www.google.com/maps/search/%s", "الخرائط"),
    "translate": (["ترجمه", "ترجم", "translate"], "https://translate.google.com", "https://translate.google.com/?sl=auto&tl=ar&text=%s&op=translate", "الترجمة"),
    "wikipedia": (["ويكيبيديا", "wikipedia", "ويكي"], "https://ar.wikipedia.org", "https://ar.wikipedia.org/w/index.php?search=%s", "ويكيبيديا"),
    "chatgpt": (["شات جي بي تي", "chatgpt"], "https://chatgpt.com", None, "شات جي بي تي"),
    "claude": (["كلود", "claude"], "https://claude.ai", None, "كلود"),
    "netflix": (["نتفليكس", "netflix"], "https://www.netflix.com", "https://www.netflix.com/search?q=%s", "نتفليكس"),
    "outlook": (["اوتلوك", "outlook", "ايميل الشغل"], "https://outlook.office.com/mail", None, "أوتلوك"),
    "teams": (["تيمز", "teams"], "https://teams.microsoft.com", None, "تيمز"),
    "slack": (["سلاك", "slack"], "https://app.slack.com", None, "سلاك"),
    "zoom": (["زوم", "zoom"], "https://zoom.us/join", None, "زوم"),
    "meet": (["جوجل ميت", "ميت", "google meet"], "https://meet.google.com", None, "جوجل ميت"),
    "notion": (["نوشن", "notion"], "https://www.notion.so", None, "نوشن"),
    "trello": (["تريلو", "trello"], "https://trello.com", None, "تريلو"),
    "jira": (["جيرا", "jira"], "https://www.atlassian.com/software/jira", None, "جيرا"),
    "docs": (["جوجل دوكس", "google docs", "دوكس"], "https://docs.google.com/document/u/0/", None, "جوجل دوكس"),
    "sheets": (["جوجل شيتس", "google sheets", "شيتس"], "https://docs.google.com/spreadsheets/u/0/", None, "جوجل شيتس"),
    "reddit": (["ريديت", "reddit"], "https://www.reddit.com", "https://www.reddit.com/search/?q=%s", "ريديت"),
    "instagram": (["انستجرام", "انستغرام", "instagram"], "https://www.instagram.com", None, "إنستجرام"),
    "tiktok": (["تيك توك", "تيكتوك", "tiktok"], "https://www.tiktok.com", "https://www.tiktok.com/search?q=%s", "تيك توك"),
    "spotify": (["سبوتيفاي", "spotify"], "https://open.spotify.com", "https://open.spotify.com/search/%s", "سبوتيفاي"),
    "anghami": (["انغامي", "أنغامي", "anghami"], "https://play.anghami.com", None, "أنغامي"),
    "npm": (["npm", "ان بي ام"], "https://www.npmjs.com", "https://www.npmjs.com/search?q=%s", "npm"),
    "mdn": (["mdn"], "https://developer.mozilla.org", "https://developer.mozilla.org/en-US/search?q=%s", "MDN"),
    "vuedocs": (["vue docs", "توثيق vue", "دوكس vue"], "https://vuejs.org/guide/introduction.html", "https://vuejs.org/search/?q=%s", "توثيق Vue"),
    "codepen": (["كودبن", "codepen"], "https://codepen.io", None, "كودبن"),
    "news": (["الاخبار", "اخبار", "news"], "https://news.google.com", "https://news.google.com/search?q=%s", "الأخبار"),
    "images": (["صور", "images", "pictures"], "https://www.google.com/imghp", "https://www.google.com/search?tbm=isch&q=%s", "صور جوجل"),
    "amazon": (["امازون", "amazon"], "https://www.amazon.eg", "https://www.amazon.eg/s?k=%s", "أمازون"),
}
OPEN_VERBS = r"(?:افتح(?:لي|لى|لي)?|فتح(?:لي)?|شغل(?:لي)?|روح(?:لي)?|رح|وديني|وديني على|هات(?:لي)?|ادخل(?: على| علي)?|عايز(?:ه)? (?:افتح|ادخل على|اشوف)|عاوز(?:ه)? (?:افتح|ادخل على|اشوف)|وريني|اعرضلي|open|launch|go to|take me to|show me|start|run)"
SEARCH_VERBS = r"(?:دور(?:لي| لي| ليا)?|ادور|لاقيلي|هاتلي معلومات|ابحث(?:لي| لي)?|بحث|سيرش|فتش(?: لي)?|عايز(?:ه)? ادور|عاوز(?:ه)? ادور|search(?: for)?|find(?: me)?|look up|lookup|google)"
CONNECT = re.compile(r"^(?:و|ثم|وبعدين|وبعد كده|بعدين|ل|لل|لـ|عن|على|علي|في|فيه|for|about|and then|and|then|to|of|لي|ليا|لو سمحت|plz|please|بقي|بقى)\s+")
TRAIL = re.compile(r"\s*(?:لو سمحت|please|plz|يا كيوب|يا باشا|يا معلم)\s*$")
DOMAIN = re.compile(r"^(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?$")

LOCAL = {"calc": (["الالة الحاسبه", "حاسبه", "calculator", "calc"], ["gnome-calculator", "kcalc", "galculator"], "الآلة الحاسبة"),
         "files": (["الملفات", "file manager", "files", "مدير الملفات"], ["nautilus", "dolphin", "thunar", "nemo"], "مدير الملفات"),
         "terminal": (["تيرمنال", "terminal", "الترمنال"], ["gnome-terminal", "konsole", "xfce4-terminal", "x-terminal-emulator"], "التيرمنال"),
         "text": (["نوت باد", "محرر النصوص", "text editor", "notepad", "gedit"], ["gnome-text-editor", "gedit", "kate", "mousepad"], "محرر النصوص"),
         "code": (["في اس كود", "vscode", "vs code", "visual studio code"], ["code"], "VS Code")}   # fixed list: nothing the user types is ever run as a command

WINDOWS = os.name == "nt"
LOCAL_WINDOWS = {"calc": ["calc"], "files": ["explorer"], "terminal": ["wt", "powershell", "cmd"], "text": ["notepad"], "code": ["code"]}

def _strip_connect(q):
    q = q.strip(" .,!?")
    while True:
        m = CONNECT.match(q)
        if not m: break
        q = q[m.end():]
    q = TRAIL.sub("", q).strip(" .,!?")
    return q

def _parse_time(norm, orig, now):
    """Pull a due time out of a task sentence. Returns (due timestamp or None, text without the time words)."""
    due = None; text = orig
    m = re.search(r"بعد\s*(\d+|ربع|نص|نصف)?\s*(دقيقه|دقايق|دقيقتين|ساعه|ساعات|ساعتين)", norm)
    if m:
        n, unit = m.group(1), m.group(2)
        n = {"ربع": .25, "نص": .5, "نصف": .5}.get(n, float(n) if n else (2 if unit in ("دقيقتين", "ساعتين") else 1))
        mins = n * (60 if unit.startswith("ساع") else 1)
        due = now + mins * 60; text = (orig[:m.start()] + " " + orig[m.end():])
    else:
        m = re.search(r"(?:الساعه|الساعة|الساعه|at|ساعه)\s*(\d{1,2})(?::(\d{2}))?\s*(ص|م|صباحا|الصبح|الفجر|الضهر|الظهر|العصر|المغرب|مساء|بالليل|الليل|am|pm)?", norm)
        if m:
            h = int(m.group(1)); mi = int(m.group(2) or 0); mk = m.group(3)
            if 0 <= h <= 23 and mi < 60:
                today = datetime.datetime.fromtimestamp(now); tomorrow = "بكره" in norm or "tomorrow" in norm
                cands = []
                if h > 12 or mk is None and h == 0: cands = [h]
                elif mk in ("ص", "صباحا", "الصبح", "الفجر", "am"): cands = [0 if h == 12 else h]
                elif mk in ("م", "مساء", "العصر", "المغرب", "بالليل", "الليل", "pm"): cands = [h if h == 12 else h + 12]
                elif mk in ("الضهر", "الظهر"): cands = [h if h >= 11 or h == 12 else h + 12]
                else: cands = [h % 12, h % 12 + 12]
                best = None
                for c in cands:
                    dt = datetime.datetime.combine(today.date() + datetime.timedelta(days=1 if tomorrow else 0), datetime.time(c, mi))
                    if dt.timestamp() <= now + 30: dt += datetime.timedelta(days=1)
                    if best is None or dt < best: best = dt
                due = best.timestamp(); text = orig[:m.start()] + " " + orig[m.end():]
    text = re.sub(r"\b(?:بكره|بكرة|tomorrow|النهارده|النهاردة|today)\b", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" .,!?-")
    return due, text

def parse(text, now=None):
    """Returns a dict: kind = url | task | app | fun | empty. Always has 'reply' (Cube's answer, may contain {addr})."""
    now = now or time.time()
    orig, norm = clean(text)
    if not orig: return dict(kind="empty", reply="")
    # --- a typed address: open it
    if DOMAIN.match(norm) and " " not in norm:
        url = orig if norm.startswith("http") else "https://" + orig
        return dict(kind="url", url=url, reply="حاضر يا {addr}، بفتحلك الموقع ده.")
    # --- add a task / reminder
    m = re.match(r"^(?:ضيف(?:لي)?|اضف|سجل(?:لي)?|اكتب(?:لي)?|add|ذكرني|فكرني|remind me)\s*(?:انا\s*)?(?:(?:بـ|ب(?=\s|ال(?!ليل)|ميعاد|موعد)|to(?![a-z]))\s*)?(?:مهمه|مهمة|task)?\s*(.*)$", norm)
    if m and (m.group(1).strip() or True) and re.match(r"^(?:ضيف|اضف|سجل|اكتب|add|ذكرني|فكرني|remind)", norm):
        body_orig = orig[m.start(1):]; body_norm = norm[m.start(1):]
        due, task = _parse_time(body_norm, body_orig, now)
        task = _strip_connect(task)
        date = None
        if not due and re.search(r"بكره|tomorrow", body_norm): date = (datetime.date.fromtimestamp(now) + datetime.timedelta(days=1)).isoformat()
        if task:
            return dict(kind="task", text=task, due=due, date=date, reply="تمام يا {addr}، ضفتها في مهامك" + (" وهفكّرك في ميعادها." if due else "."))
        return dict(kind="say", reply="ضيف إيه بالظبط يا {addr}؟ اكتب اسم المهمة.")
    # --- focus timer
    if re.search(r"(?:خلص|خلاص|كفايه|وقف|الغي|الغاء|انهي|انهاء|اقفل|stop|cancel|end).{0,10}(?:التركيز|تركيز|focus|التايمر|تايمر)", norm):
        return dict(kind="app", action="focus_end", reply="")
    if re.search(r"ركز|تركيز|focus|بومودورو|pomodoro|تايمر|timer", norm) and not re.search(r"^(?:ضيف|اضف|add)", norm):
        m = re.search(r"(\d+)\s*(?:دقيقه|دقايق|min|m\b)", norm); h = re.search(r"(\d+(?:\.\d+)?)\s*(?:ساعه|ساعات|ساعة|hour|hours|h\b)", norm); mins = 25
        if m: mins = int(m.group(1))
        elif h: mins = int(float(h.group(1)) * 60)
        elif "ساعتين" in norm: mins = 120
        elif "ساعه ونص" in norm: mins = 90
        elif re.search(r"نص ساعه|نصف ساعه", norm): mins = 30
        elif "ساعه" in norm: mins = 60
        elif re.search(r"(\d+)", norm): mins = int(re.search(r"(\d+)", norm).group(1))
        return dict(kind="app", action="focus", minutes=max(1, min(mins, 480)), reply="")
    # --- meeting mode, prayer times, weather
    if re.search(r"(?:خلص|خلصت|انهي|انهاء|وقف|اقفل|الغي|end|stop|cancel).{0,12}(?:الاجتماع|اجتماع|الميتينج|ميتينج|meeting)|(?:الاجتماع|الميتينج|meeting).{0,8}خلص", norm):
        return dict(kind="app", action="meeting_end", reply="")
    if re.search(r"اجتماع|ميتينج|meeting", norm):
        mins = 60
        m = re.search(r"(\d+)\s*(?:دقيقه|دقايق|min|m\b)", norm)
        h = re.search(r"(\d+(?:\.\d+)?)\s*(?:ساعه|ساعات|ساعة|hour|hours|h\b)", norm)
        if m: mins = int(m.group(1))
        elif h: mins = int(float(h.group(1)) * 60)
        elif "ساعه ونص" in norm or "ساعه و نص" in norm: mins = 90
        elif "ساعتين" in norm: mins = 120
        elif re.search(r"نص ساعه|نصف ساعه", norm): mins = 30
        elif "ربع ساعه" in norm: mins = 15
        return dict(kind="app", action="meeting", minutes=max(1, min(mins, 480)), reply="")
    if re.search(r"مواقيت|الاذان|اذان|الصلاه|صلاه|prayer|azan|adhan|التاريخ الهجري|هجري|hijri", norm):
        return dict(kind="app", action="prayer", reply="")
    if re.search(r"^(?:ايه |اي )?(?:ال)?(?:طقس|جو)(?: النهارده| دلوقتي| عامل ايه)?$|^weather$|^how'?s the weather", norm.strip(" ?؟")):
        return dict(kind="app", action="weather", reply="")
    # --- things inside Cube
    rules = [(r"اعدادات|settings", "settings", "فاتحلك الإعدادات."), (r"شكلك|شكل كيوب|لبسك|نضارت|طاقيت|غير(?:ي)? لونك|style|outfit", "style", "يلا نغيّر الاستايل!"),
             (r"كروت الذاكره|memory|ذاكره", "memory", "يلا نلعب كروت الذاكرة!"), (r"صخور|breaker|bricks", "rocks", "يلا نكسّر الصخور!"),
             (r"سباق|race|racing", "race", "يلا نسوق!"),
             (r"اكس او|xo|tic ?tac", "xo", "يلا إكس أو!"), (r"حجر ورقه|حجر ورقة|مقص|rock paper", "rps", "حجر ورقة مقص!"), (r"دومينو|domino", "domino", "يلا دومينو!"),
             (r"ثعبان|snake", "snake", "يلا نلعب ثعبان!"), (r"امسك كيوب|whack", "whack", "امسكني لو تقدر!"), (r"العاب|العب|لعبه|نلعب|game|play", "games", "يلا نلعب شوية!"),
             (r"^(?:افتح(?:لي)?\s*)?(?:ال)?مهام(?:ي)?$|^(?:اعرض|وريني|show)\s*(?:ال)?مهام|my tasks|task list", "tasks", "دي مهامك يا {addr}.")]
    for pat, act, rep in rules:
        if re.search(pat, norm) and not any(k in norm for ks in (v[0] for v in SITES.values()) for k in ks):
            return dict(kind="app", action=act, reply=rep)
    if re.match(r"^(?:انت\s*)?(?:يا\s*)?(?:شاطر|شاطره|برافو|عسل|حبيبي|حبيبتي|قمر|good (?:boy|job)|well done)(?:\s.{0,14})?$", norm):
        return dict(kind="praise", reply="")
    fun = [(r"نكته|نكت |joke|هزر", "jokes", None), (r"حكمه|مثل|proverb", "proverbs", None), (r"شجعني|حمسني|motivat|encourag", "motivation", None),
           (r"مدحني|قولي حاجه حلوه|compliment", "compliments", None), (r"شكرا|thanks|thank you|متشكر", "thanks", None)]
    for pat, cat, rep in fun:
        if re.search(pat, norm): return dict(kind="fun", category=cat, reply=rep or "")
    # --- a few local apps from a fixed list
    for key, (kws, cmds, name) in LOCAL.items():
        if re.match("^" + OPEN_VERBS + r"\s+", norm) and any(re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", norm) for k in kws):
            return dict(kind="local", cmds=LOCAL_WINDOWS[key] if WINDOWS else cmds, reply="حاضر يا {addr}، بفتحلك %s." % name, name=name)
    # --- sites and searches
    site = None; pos = None
    for key, (kws, home, srch, name) in SITES.items():
        for kw in sorted(kws, key=len, reverse=True):
            m = re.search(r"(?<![a-z0-9\u0621-\u064a])" + re.escape(kw) + r"(?![a-z0-9\u0621-\u064a])", norm)
            if m and (pos is None or m.start() < pos[0]): site, pos = key, (m.start(), m.end())
    query = ""
    sm = re.search(SEARCH_VERBS + r"\s+(?:ع?ن|على|علي|about|for)?\s*(.+)$", norm)
    if sm: query = orig[sm.start(1):]
    elif site:
        rest = orig[pos[1]:]; query = _strip_connect(rest)
        before = _strip_connect(re.sub("^" + OPEN_VERBS + r"\s*", "", orig[:pos[0]].strip(), flags=re.I))
        if not query and before and not re.match(r"^" + OPEN_VERBS + "$", before): query = before
    query = _strip_connect(query)
    if site:
        kws, home, srch, name = SITES[site]
        if site in ("google",) and query: pass
        # a search verb that came *before* the site word ("search youtube for X") already put the site name in the query
        for kw in kws: query = re.sub(r"^" + re.escape(kw) + r"\s*", "", query, flags=re.I)
        query = _strip_connect(query)
        if query and srch:
            return dict(kind="url", url=srch % quote_plus(query), reply="حاضر يا {addr}! بفتحلك %s وبدوّر على «%s»." % (name, query))
        return dict(kind="url", url=home, reply="حاضر يا {addr}! بفتحلك %s." % name)
    if query:
        return dict(kind="research", query=query, url=SITES["google"][2] % quote_plus(query), reply="اوك هدور كدا واقولك")
    m = re.match("^" + OPEN_VERBS + r"\s+(.+)$", norm)
    if m:       # "open something" we don't know: search for it
        q = _strip_connect(orig[m.start(1):])
        return dict(kind="research", query=q, url=SITES["google"][2] % quote_plus(q), reply="اوك هدور كدا واقولك")
    # anything else: Cube searches for it, reads the top 5 results and summarises them
    return dict(kind="research", query=orig, url=SITES["google"][2] % quote_plus(orig), reply="اوك هدور كدا واقولك")

if __name__ == "__main__":
    tests = ["افتح يوتيوب وابحث عن فيديوهات Vue", "open youtube for vue videos", "افتح يوتيوب", "دور على أحسن مطعم كشري في مصر", "search for python tutorials",
             "ابحث في يوتيوب عن حلقات المسلسل", "افتحلي جيتهاب", "خرايط ميدان التحرير", "ضيف مهمة أراجع الكود الساعة 5 م", "ذكرني اشرب مية بعد 20 دقيقة",
             "ضيف مهمة اجتماع الفريق بكرة الساعة 10 ص", "قولي نكتة", "الإعدادات", "العب كروت الذاكرة", "github.com/vuejs/core", "ترجم hello world",
             "ايه الطقس النهارده", "افتح ويكيبيديا وابحث عن الأهرامات", "youtube lofi music", "أنا زهقان"]
    for t in tests: r = parse(t); print(t, "->", {k: v for k, v in r.items() if k != "reply"}, "|", r["reply"])
