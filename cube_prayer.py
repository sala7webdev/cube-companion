# -*- coding: utf-8 -*-
"""Prayer times, Hijri date and the city list. All offline: times are calculated astronomically for the city
(chosen from the computer's time zone, or by hand). Accuracy is about +-2 minutes; the official local timetable wins."""
import math, os, time, datetime

# name: (lat, lon, country method)   method: egypt | makkah | mwl
CITIES = {
    "القاهرة": (30.0500, 31.2500, "egypt"), "الإسكندرية": (31.1667, 29.8833, "egypt"), "الجيزة": (30.0131, 31.2089, "egypt"), "المنصورة": (31.0409, 31.3785, "egypt"),
    "طنطا": (30.7865, 31.0004, "egypt"), "أسيوط": (27.1783, 31.1859, "egypt"), "الأقصر": (25.6872, 32.6396, "egypt"), "أسوان": (24.0875, 32.8998, "egypt"),
    "بورسعيد": (31.2167, 32.3167, "egypt"), "السويس": (29.9668, 32.5498, "egypt"), "شرم الشيخ": (27.9158, 34.3300, "egypt"), "الغردقة": (27.2579, 33.8116, "egypt"),
    "الرياض": (24.714, 46.675, "makkah"), "مكة": (21.389, 39.858, "makkah"), "جدة": (21.543, 39.173, "makkah"), "المدينة": (24.468, 39.610, "makkah"),
    "دبي": (25.205, 55.271, "mwl"), "أبوظبي": (24.454, 54.377, "mwl"), "الدوحة": (25.285, 51.531, "makkah"), "الكويت": (29.376, 47.977, "makkah"),
    "المنامة": (26.228, 50.586, "makkah"), "مسقط": (23.588, 58.383, "mwl"), "عمّان": (31.954, 35.911, "mwl"), "بيروت": (33.894, 35.502, "mwl"),
    "بغداد": (33.315, 44.366, "mwl"), "دمشق": (33.513, 36.292, "mwl"), "القدس": (31.769, 35.216, "mwl"), "الخرطوم": (15.501, 32.560, "egypt"),
    "الدار البيضاء": (33.573, -7.589, "mwl"), "تونس": (36.806, 10.182, "mwl"), "الجزائر": (36.753, 3.059, "mwl"), "طرابلس": (32.887, 13.191, "egypt"),
    "إسطنبول": (41.008, 28.978, "mwl"), "لندن": (51.507, -0.128, "mwl"),
}
# computer time zone -> city (first guess; the user can change it in the settings)
TZ_CITY = {"Africa/Cairo": "القاهرة", "Asia/Riyadh": "الرياض", "Asia/Dubai": "دبي", "Asia/Qatar": "الدوحة", "Asia/Kuwait": "الكويت", "Asia/Bahrain": "المنامة",
           "Asia/Muscat": "مسقط", "Asia/Amman": "عمّان", "Asia/Beirut": "بيروت", "Asia/Baghdad": "بغداد", "Asia/Damascus": "دمشق", "Asia/Jerusalem": "القدس",
           "Africa/Khartoum": "الخرطوم", "Africa/Casablanca": "الدار البيضاء", "Africa/Tunis": "تونس", "Africa/Algiers": "الجزائر", "Africa/Tripoli": "طرابلس",
           "Europe/Istanbul": "إسطنبول", "Europe/London": "لندن"}

WINDOWS_ZONES = {"Egypt": "Africa/Cairo", "Arab Standard Time": "Asia/Riyadh", "Arabian Standard Time": "Asia/Dubai", "Jordan": "Asia/Amman", "Morocco": "Africa/Casablanca"}
def system_timezone():
    import sys, time
    if sys.platform == "win32":
        for key, zone in WINDOWS_ZONES.items():
            if time.tzname[0].startswith(key): return zone
        return ""
    try:
        link = os.path.realpath("/etc/localtime"); i = link.find("zoneinfo/")
        if i >= 0: return link[i + 9:]
    except Exception: pass
    try: return open("/etc/timezone").read().strip()
    except Exception: return ""

def resolve_city(setting):
    """setting is 'auto' or a city name. Returns (name, lat, lon, method) or None when the time zone is unknown."""
    name = TZ_CITY.get(system_timezone()) if setting in ("auto", "", None) else setting
    if name in CITIES: lat, lon, m = CITIES[name]; return name, lat, lon, m
    return None

# ---------------------------------------------------------------- prayer times (praytimes.org style formulas)
def _d2r(x): return math.radians(x)
def _r2d(x): return math.degrees(x)
def _fix(a, m): a = a - m * math.floor(a / m); return a
def _julian(y, m, d):
    if m <= 2: y -= 1; m += 12
    A = math.floor(y / 100); B = 2 - A + math.floor(A / 4)
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + B - 1524.5
def _sun(jd):
    D = jd - 2451545.0; g = _fix(357.529 + .98560028 * D, 360); q = _fix(280.459 + .98564736 * D, 360)
    L = _fix(q + 1.915 * math.sin(_d2r(g)) + .020 * math.sin(_d2r(2 * g)), 360); e = 23.439 - 3.6e-7 * D
    ra = _r2d(math.atan2(math.cos(_d2r(e)) * math.sin(_d2r(L)), math.cos(_d2r(L)))) / 15
    return math.asin(math.sin(_d2r(e)) * math.sin(_d2r(L))), q / 15 - _fix(ra, 24)          # declination (rad), equation of time (h)

METHODS = {"egypt": (19.5, 17.5, None), "mwl": (18.0, 17.0, None), "makkah": (18.5, None, 90)}   # fajr angle, isha angle, isha = maghrib + N min

# metres above sea level, only where the sunrise / sunset times need it (the other cities are taken as sea level)
HEIGHT = {(30.0131, 31.2089): 26, (31.0409, 31.3785): 9, (27.1783, 31.1859): 61}

def prayer_times(date, lat, lon, method="egypt"):
    """Returns dict name -> datetime (local, naive) for the given date."""
    fajr_a, isha_a, isha_min = METHODS.get(method, METHODS["egypt"])
    tz = datetime.datetime.combine(date, datetime.time(12)).astimezone().utcoffset().total_seconds() / 3600
    jd0 = _julian(date.year, date.month, date.day) - lon / (15 * 24)
    def angle_time(ang, t, ccw):
        dec, eqt = _sun(jd0 + t); mid = _fix(12 - eqt, 24)
        c = (-math.sin(_d2r(ang)) - math.sin(dec) * math.sin(_d2r(lat))) / (math.cos(dec) * math.cos(_d2r(lat)))
        if abs(c) > 1: return None                                               # no sunrise/twilight at this latitude/date
        return mid + (-1 if ccw else 1) * _r2d(math.acos(c)) / 15
    horizon = .833 + .0347 * math.sqrt(HEIGHT.get((lat, lon), 0))      # higher up, the sun rises earlier and sets later
    egypt = method == "egypt"                                           # checked against timesprayer.com for all of 2027
    def asr(t):
        dec, eqt = _sun(jd0 + t); mid = _fix(12 - eqt, 24)
        a = -_r2d(math.atan(1 / (1 + math.tan(abs(_d2r(lat) - dec)))))
        c = (-math.sin(_d2r(a)) - math.sin(dec) * math.sin(_d2r(lat))) / (math.cos(dec) * math.cos(_d2r(lat)))
        return mid + _r2d(math.acos(c)) / 15 if abs(c) <= 1 else None
    t = dict(fajr=5 / 24, sunrise=6 / 24, dhuhr=12 / 24, asr=13 / 24, maghrib=18 / 24, isha=18 / 24); out = {}
    for _ in range(1 if egypt else 2):
        mid = _fix(12 - _sun(jd0 + t["dhuhr"])[1], 24)
        out = dict(fajr=angle_time(fajr_a, t["fajr"], True), sunrise=angle_time(horizon, t["sunrise"], True), dhuhr=mid + (0 if egypt else 2 / 60),
                   asr=asr(t["asr"]), maghrib=angle_time(horizon, t["maghrib"], False))
        out["isha"] = (out["maghrib"] + isha_min / 60) if (isha_min and out["maghrib"]) else angle_time(isha_a, t["isha"], False)
        t = {k: (v / 24 if v is not None else t[k]) for k, v in out.items()}
    res = {}
    for k, v in out.items():
        if v is None: continue
        v = _fix(v + tz - lon / 15, 24); res[k] = datetime.datetime.combine(date, datetime.time()) + datetime.timedelta(hours=v, seconds=30)
    for k in res: res[k] = res[k].replace(second=0, microsecond=0)               # rounded up to the minute, like printed timetables
    return res

PRAYERS = [("fajr", "الفجر"), ("dhuhr", "الظهر"), ("asr", "العصر"), ("maghrib", "المغرب"), ("isha", "العشاء")]
def next_prayer(lat, lon, method, now=None):
    """(key, arabic name, datetime) of the next of the five prayers."""
    now = now or datetime.datetime.now()
    for add in (0, 1):
        day = now.date() + datetime.timedelta(days=add); pt = prayer_times(day, lat, lon, method)
        for k, ar_ in PRAYERS:
            if k in pt and pt[k] > now: return k, ar_, pt[k]
    return None

# ---------------------------------------------------------------- Hijri date (tabular calendar, can differ by a day from the sighted one)
HMONTHS = ["محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة", "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة"]
def hijri(date=None, adjust=0):
    date = (date or datetime.date.today()) + datetime.timedelta(days=adjust)
    jd = int(_julian(date.year, date.month, date.day) + .5)
    l = jd - 1948440 + 10632; n = (l - 1) // 10631; l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    m = (24 * l) // 709; d = l - (709 * m) // 24; y = 30 * n + j - 30
    return y, m, d
def hijri_text(date=None, adjust=0, digits=None):
    y, m, d = hijri(date, adjust); f = digits or str
    return "%s %s %s هـ" % (f(d), HMONTHS[m - 1], f(y))
DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

if __name__ == "__main__":
    import sys
    print("tz:", system_timezone(), resolve_city("auto"))
    cty = resolve_city("القاهرة"); pt = prayer_times(datetime.date.today(), cty[1], cty[2], cty[3])
    for k, a in PRAYERS: print(a, pt[k].strftime("%H:%M"))
    print("sunrise", pt["sunrise"].strftime("%H:%M"), "| hijri:", hijri_text(), "| next:", next_prayer(*cty[1:]))
    print(hijri_text(datetime.date(2025, 3, 1)), "(expect ~1 Ramadan 1446)")
