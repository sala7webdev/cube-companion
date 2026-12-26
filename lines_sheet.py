#!/usr/bin/env python3
"""Edit Cube's lines in a spreadsheet.

  python3 lines_sheet.py export            -> writes lines_sheet.csv   (open in Excel / Google Sheets / LibreOffice)
  python3 lines_sheet.py import [file.csv] -> checks the sheet, backs up lines.json, writes the new lines.json

Sheet columns: group | category_id | category | when | mood | text
 - one row = one line. Add a row to add a line, delete a row to remove one, edit the text cell to change it.
 - to add a line to an existing category, copy its category_id (and the other cells) into the new row.
 - category_id decides where a line goes; group/category/when/mood of the first row of each category are kept.
Tokens you can use in text: {addr} {name} {n} {task} {min} {hours} {time}
Gender: {ي} adds ي for a girl user, {a|b} = a for a boy, b for a girl, {|ي} = nothing / ي.
"""
import csv, json, os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, "lines.json"); SHEET = os.path.join(HERE, "lines_sheet.csv")
COLS = ["group", "category_id", "category", "when", "mood", "text"]
TOKENS = {"addr", "name", "n", "task", "min", "hours", "time"}

def export():
    j = json.load(open(JSON, encoding="utf-8")); n = 0
    with open(SHEET, "w", encoding="utf-8-sig", newline="") as f:      # utf-8-sig so Excel reads Arabic correctly
        w = csv.writer(f); w.writerow(COLS)
        for c in j["categories"]:
            for t in c["lines"]:
                w.writerow([c.get("group", ""), c["id"], c.get("ar", ""), c.get("en", ""), c.get("mood", ""), t]); n += 1
    print("wrote %s  (%d lines in %d categories)" % (SHEET, n, len(j["categories"])))

def check(text):
    errs = []
    if text.count("{") != text.count("}"): errs.append("unbalanced { }")
    for tok in re.findall(r"\{([^{}|]*)\}", text):
        if tok and tok not in TOKENS and not re.fullmatch(r"[\u0600-\u06FF]{1,3}", tok): errs.append("unknown token {%s}" % tok)
    if len(text) > 160: errs.append("longer than 160 characters (won't fit in the bubble)")
    return errs

def import_(path):
    j = json.load(open(JSON, encoding="utf-8")); cats = {c["id"]: c for c in j["categories"]}
    new = {}; order = []; problems = []; seen = set()
    with open(path, encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            cid = (r.get("category_id") or "").strip(); text = (r.get("text") or "").strip()
            if not cid and not text: continue
            if not cid: problems.append("row %d: category_id is empty" % i); continue
            if not text: continue                                      # empty text = line deleted
            for e in check(text): problems.append("row %d (%s): %s" % (i, cid, e))
            if (cid, text) in seen: problems.append("row %d (%s): duplicate line, skipped" % (i, cid)); continue
            seen.add((cid, text))
            if cid not in new:
                base = cats.get(cid) or {"group": r.get("group", "") or "جديد | New", "id": cid, "ar": r.get("category", "") or cid, "en": r.get("when", ""), "mood": r.get("mood", "") or "w", "optional": True}
                new[cid] = dict(base, lines=[]); order.append(cid)
            new[cid]["lines"].append(text)
    hard = [p for p in problems if "skipped" not in p]
    if hard:
        print("NOT imported. Fix these rows first:"); [print("  -", p) for p in hard]; sys.exit(1)
    missing = [c for c in cats if c not in new]
    if missing:
        print("NOT imported. These categories have no lines in the sheet (Cube needs at least one in each):", ", ".join(missing)); sys.exit(1)
    bak = JSON + ".bak-" + time.strftime("%Y%m%d-%H%M%S"); shutil.copy2(JSON, bak)
    j["categories"] = [new[c] for c in [c["id"] for c in j["categories"]] + [c for c in order if c not in cats]]
    json.dump(j, open(JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    old = sum(len(c["lines"]) for c in cats.values()); cur = sum(len(c["lines"]) for c in new.values())
    print("lines.json updated: %d -> %d lines in %d categories. Backup: %s" % (old, cur, len(new), os.path.basename(bak)))
    for p in problems: print("  note:", p)
    print("Restart Cube to use the new lines.")

if __name__ == "__main__":
    a = sys.argv[1:] or ["help"]
    if a[0] == "export": export()
    elif a[0] == "import": import_(a[1] if len(a) > 1 else SHEET)
    else: print(__doc__)
