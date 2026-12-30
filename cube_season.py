"""Ramadan and the other occasions.

Ramadan's dates are read from timesprayer.com and checked against a web search. The moon sighting has the final word,
so on the evenings before the start and the end Cube asks the user. Without internet, the built-in Hijri calculation is used.
"""
import os, re, html, json, time, datetime, threading
import cube_prayer as prayer
import cube_research as research

PATH = os.path.join(os.path.expanduser("~"), ".config", "cube-companion", "ramadan.json")
PAGE = "https://timesprayer.com/en/hijricalendar-%d-ramadan.html"
DAY = datetime.timedelta(days=1)
EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
AR = ["يناير", "فبراير", "مارس", "ابريل", "مايو", "يونيو", "يوليو", "اغسطس", "سبتمبر", "اكتوبر", "نوفمبر", "ديسمبر"]
FOOD = re.compile(r"قهو|الشاي|شاي |مي[ةه]\b|ميّة|مية|ميتك|تشرب|اشرب|إشرب|عطش|كوباي|عصير|الغدا|غداء|تاكل|أكل|سناك")
EID_HAT = "party"

def next_year(today=None, adjust=0):
    """The Hijri year of the Ramadan that is running or coming next."""
    y, m, _d = prayer.hijri(today or datetime.date.today(), adjust)
    return y + 1 if m > 9 else y

def estimate(today=None, adjust=0):
    """(start, last day) from the built-in Hijri calculation."""
    today = today or datetime.date.today(); hy = next_year(today, adjust)
    days = [d for d in (today + datetime.timedelta(days=i) for i in range(-40, 420)) if prayer.hijri(d, adjust)[:2] == (hy, 9)]
    return (days[0], days[-1]) if days else (None, None)

def parse_page(text, hy):
    """(start, last day) from the website's Ramadan calendar, or (None, None)."""
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))
    found = {}
    for m in re.finditer(r"\b(\d{1,2})\s+Ramadan\s+%d\D{0,20}?(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})" % hy, t):
        name = m.group(3).lower()
        if name in EN:
            try: found[int(m.group(1))] = datetime.date(int(m.group(4)), EN.index(name) + 1, int(m.group(2)))
            except ValueError: pass
    if 1 not in found or max(found) < 29: return None, None
    return found[1], found[max(found)]

def dates_in(text, year):
    """Every full date of `year` written in a piece of text, English or Arabic."""
    t = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩أإآ", "0123456789ااا")).lower()
    names = {n: i + 1 for i, n in enumerate(EN)}; names.update({n: i + 1 for i, n in enumerate(AR)})
    alt = "|".join(names); out = []
    for d, m, y in re.findall(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:من\s+)?(%s)\s*,?\s+(?:عام\s+)?(\d{4})" % alt, t) + \
                   [(d, m, y) for m, d, y in re.findall(r"(%s)\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s+(\d{4})" % alt, t)]:
        if int(y) == year:
            try: out.append(datetime.date(year, names[m], int(d)))
            except ValueError: pass
    return out

def search_says(site_start, search=None):
    """The start date that most search results mention (near the website's), or None."""
    search = search or research.search; votes = {}
    for q in ("Ramadan %d start date Egypt" % site_start.year, "أول أيام شهر رمضان %d في مصر" % site_start.year):
        for r in search(q, 6):
            for d in set(dates_in(r.get("title", "") + " . " + r.get("snippet", ""), site_start.year)):
                if abs((d - site_start).days) <= 3: votes[d] = votes.get(d, 0) + 1
    return max(votes, key=lambda d: (votes[d], d == site_start)) if votes else None

class Ramadan:
    def __init__(self, path=PATH, fetch=None, search=None):
        self.path = path; self.fetch = fetch or research.fetch; self.search = search; self.busy = False
        try: self.data = json.load(open(path, encoding="utf-8"))
        except Exception: self.data = {}

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".new", "w", encoding="utf-8") as f: json.dump(self.data, f)
            os.replace(self.path + ".new", self.path)
        except OSError as e: print("could not save ramadan dates:", e)

    def dates(self, today=None, adjust=0):
        """(start, last day): the user's answers first, then what was read online, then the calculation."""
        today = today or datetime.date.today(); hy = next_year(today, adjust); d = self.data
        if d.get("hy") != hy: start, end = estimate(today, adjust)
        else:
            start = d.get("answer_start") or d.get("start"); end = d.get("answer_end") or d.get("end")
            if not (start and end): return estimate(today, adjust)
            start, end = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
            if d.get("answer_start") and not d.get("answer_end"): end = start + (datetime.date.fromisoformat(d["end"]) - datetime.date.fromisoformat(d["start"]))
        return start, end

    def is_ramadan(self, day, mode="auto", adjust=0):
        if mode != "auto": return mode == "on"
        start, end = self.dates(day, adjust)
        return bool(start) and start <= day <= end

    def due_for_check(self, now=None, adjust=0):
        """Look online once a week, only from two months before until the month is over."""
        now = now or time.time(); today = datetime.date.fromtimestamp(now)
        start, end = self.dates(today, adjust)
        if not start or (start - today).days > 60 or today > end: return False
        same = self.data.get("hy") == next_year(today, adjust)
        wait = 7 * 86400 if same and self.data.get("start") else 6 * 3600
        return now - self.data.get("tried", 0) >= wait

    def check(self, now=None, adjust=0):
        """Reads the website, then searches to confirm. Blocks, so call it from a worker thread."""
        now = now or time.time(); hy = next_year(datetime.date.fromtimestamp(now), adjust)
        if self.data.get("hy") != hy: self.data = dict(hy=hy)
        self.data["tried"] = now
        try:
            start, end = parse_page(self.fetch(PAGE % hy), hy)
            if start:
                said = search_says(start, self.search)
                self.data.update(start=start.isoformat(), end=end.isoformat(), confirmed=said == start, search=said.isoformat() if said else None)
        except Exception as e: print("ramadan check:", e)
        self.save()

    def check_later(self, adjust=0):
        if self.busy or not self.due_for_check(adjust=adjust): return
        self.busy = True
        def work():
            try: self.check(adjust=adjust)
            finally: self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def question(self, today, adjust=0):
        """In the evening: "start" or "end" when tomorrow may be the first of Ramadan or the feast, else None."""
        start, end = self.dates(today, adjust)
        if not start or self.data.get("asked") == today.isoformat(): return None
        if not self.data.get("answer_start") and today in (start - 2 * DAY, start - DAY): return "start"
        if not self.data.get("answer_end") and end - DAY <= today <= end and prayer.hijri(today, adjust)[2] >= 27: return "end"
        return None

    def answer(self, what, yes, today, adjust=0):
        start, end = self.dates(today, adjust)
        if self.data.get("hy") != next_year(today, adjust):
            self.data = dict(hy=next_year(today, adjust), start=start.isoformat(), end=end.isoformat())
        self.data["asked"] = today.isoformat()
        if what == "start":
            if yes: self.data["answer_start"] = (today + DAY).isoformat()
            elif today == start - DAY: self.data["answer_start"] = (today + 2 * DAY).isoformat()     # Shaaban is completed: the day after
        else:
            if yes: self.data["answer_end"] = today.isoformat()
            elif today == end: self.data["answer_end"] = (today + DAY).isoformat()
        self.save()

def occasion(day, ramadan, mode="auto", adjust=0):
    """What he dresses up for today: "ramadan", "eid" or None."""
    if ramadan.is_ramadan(day, mode, adjust): return "ramadan"
    _start, end = ramadan.dates(day - 5 * DAY, adjust)
    if end and end < day <= end + 3 * DAY: return "eid"
    _y, m, d = prayer.hijri(day, adjust)
    return "eid" if m == 12 and 10 <= d <= 13 else None

HAT = dict(eid=EID_HAT)          # in Ramadan his head stays as you dressed it: he carries the lantern
