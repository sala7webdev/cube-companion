# -*- coding: utf-8 -*-
"""Update check: once a day ask GitHub for the newest release number. Nothing is downloaded or installed here,
and nothing about the user is sent (GitHub sees the IP address, as with any visit)."""
import json, threading, time, urllib.request

VERSION = "0.6.0"                  # raise this before every release: the build refuses a number that does not match
LATEST = "https://api.github.com/repos/sala7webdev/cube-companion/releases/latest"
DOWNLOAD = "https://sala7webdev.github.io/cube-companion/#install"
EVERY, RETRY = 24 * 3600, 3600

def numbers(v):
    try: return tuple(int(x) for x in str(v).strip().lstrip("vV").split("."))
    except ValueError: return ()

def newer(latest, current=VERSION): return numbers(latest) > numbers(current)

def fetch():
    req = urllib.request.Request(LATEST, headers={"User-Agent": "CubeCompanion", "Accept": "application/vnd.github+json"})
    return str(json.loads(urllib.request.urlopen(req, timeout=8).read().decode())["tag_name"]).lstrip("vV")

class Checker:
    """`found` is the newer version's number once there is one, else None."""
    def __init__(self): self.found = None; self.busy = False; self.next = 0.0
    def update(self, enabled=True):
        if not enabled: self.found = None; self.next = 0.0; return
        if self.busy or time.time() < self.next: return
        self.busy = True
        def work():
            try:
                v = fetch(); self.found = v if newer(v) else None; self.next = time.time() + EVERY
            except Exception: self.next = time.time() + RETRY            # offline: quietly try later
            self.busy = False
        threading.Thread(target=work, daemon=True).start()
