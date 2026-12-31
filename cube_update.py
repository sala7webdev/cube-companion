# -*- coding: utf-8 -*-
"""Updates: once a day ask GitHub for the newest release number. Nothing is downloaded until the user presses the
button; then the release is downloaded, checked against GitHub's SHA-256 for it, and installed over this copy.
Nothing about the user is sent (GitHub sees the IP address, as with any visit)."""
import hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile, threading, time, urllib.request

VERSION = "0.9.8"                  # raise this before every release: the build refuses a number that does not match
LATEST = "https://api.github.com/repos/sala7webdev/cube-companion/releases/latest"
DOWNLOAD = "https://sala7webdev.github.io/cube-companion/#install"
EVERY, RETRY = 24 * 3600, 3600

def numbers(v):
    try: return tuple(int(x) for x in str(v).strip().lstrip("vV").split("."))
    except ValueError: return ()

def newer(latest, current=VERSION): return numbers(latest) > numbers(current)

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = os.path.join(os.path.expanduser("~"), ".config", "cube-companion", "updating")
LOG = os.path.join(os.path.dirname(MARK), "update.log")      # what the Windows installer did, for when it fails
ASSET = "CubeSetup.exe" if os.name == "nt" else "Cube-linux.tar.gz"
LIMIT = 300 * 1024 * 1024

def open_url(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "CubeCompanion", "Accept": "*/*"}), timeout=timeout)

def release():
    return json.loads(open_url(LATEST, 8).read().decode())

def fetch():
    return str(release()["tag_name"]).lstrip("vV")

def can_install():
    """True where one click can update this copy. A source checkout is left alone."""
    if getattr(sys, "frozen", False): return os.name == "nt"
    if os.name == "nt": return False
    if any(os.path.exists(os.path.join(HERE, n)) for n in (".git", ".no-selfupdate")): return False
    return os.access(HERE, os.W_OK)

def download(folder, progress=None):
    """Fetch the newest release's file for this system into folder. Returns (version, path)."""
    rel = release(); version = str(rel["tag_name"]).lstrip("vV")
    if not newer(version): raise RuntimeError("no newer version")
    asset = next(a for a in rel["assets"] if a["name"] == ASSET)
    want = str(asset.get("digest") or "")
    if not want.startswith("sha256:"): raise RuntimeError("the release has no checksum")
    path = os.path.join(folder, ASSET); digest = hashlib.sha256(); size = 0
    with open_url(asset["browser_download_url"], 60) as src, open(path, "wb") as out:
        while True:
            block = src.read(1 << 16)
            if not block: break
            size += len(block)
            if size > LIMIT: raise RuntimeError("the download is too big")
            digest.update(block); out.write(block)
            if progress: progress(size, int(asset.get("size") or 0))
    if digest.hexdigest() != want[7:].lower(): raise RuntimeError("the download does not match its checksum")
    return version, path

def unpack(package, folder, version):
    """Unpack the Linux package (only plain files under cube/) and make sure it is the program we expect."""
    with tarfile.open(package) as tar:
        for m in tar.getmembers():
            parts = m.name.split("/")
            if parts[0] != "cube" or ".." in parts or not (m.isfile() or m.isdir()): raise RuntimeError("unexpected file in the package: " + m.name)
            if m.isfile():
                to = os.path.join(folder, *parts[1:]); os.makedirs(os.path.dirname(to), exist_ok=True)
                with tar.extractfile(m) as src, open(to, "wb") as out: shutil.copyfileobj(src, out)
                os.chmod(to, 0o755 if m.mode & 0o100 else 0o644)
    for root, _d, files in os.walk(folder):
        for n in files:
            if n.endswith(".py"):
                with open(os.path.join(root, n), "rb") as f: compile(f.read(), n, "exec")
    with open(os.path.join(folder, "cube_update.py"), encoding="utf-8") as f:
        if 'VERSION = "%s"' % version not in f.read() or not os.path.isfile(os.path.join(folder, "cube_demo.py")):
            raise RuntimeError("the package is not version " + version)

def replace_files(new, target, backup):
    """Copy the new files over the program folder; put everything back if any step fails. The user's own extra files stay."""
    done = []
    try:
        for root, _d, files in os.walk(new):
            for n in files:
                src = os.path.join(root, n); rel = os.path.relpath(src, new); dst = os.path.join(target, rel)
                old = None
                if os.path.exists(dst):
                    old = os.path.join(backup, rel); os.makedirs(os.path.dirname(old), exist_ok=True); shutil.copy2(dst, old)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst + ".new"); os.replace(dst + ".new", dst); done.append((dst, old))
    except Exception:
        for dst, old in reversed(done):
            try: shutil.copy2(old, dst) if old else os.remove(dst)
            except OSError: pass
        raise

def windows_command(setup, program):
    # wait for Cube to close, install silently, then start Cube again whether or not the install worked
    # /SILENT keeps the installer's own progress window; /FORCECLOSEAPPLICATIONS in case a Cube is still holding files
    return ('cmd /s /c "ping -n 4 127.0.0.1 >nul & "%s" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /FORCECLOSEAPPLICATIONS'
            ' /LOG="%s" & start "" "%s""' % (setup, LOG, program))

def install(progress=None):
    """Download and install the newest release. Returns the function that starts Cube again; call it just before quitting."""
    work = tempfile.mkdtemp(prefix="cube-update-")
    try:
        version, package = download(work, progress)
        if os.name == "nt":
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            start = lambda: subprocess.Popen(windows_command(package, sys.executable), creationflags=0x08000000,     # no console window
                                             env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))            # the new Cube is a fresh program
        else:
            new = os.path.join(work, "new"); unpack(package, new, version)
            replace_files(new, HERE, os.path.join(work, "old"))
            shutil.rmtree(work, ignore_errors=True)
            args = [a for a in sys.argv[1:] if a != "--ask"]
            start = lambda: subprocess.Popen(                  # wait until this Cube has gone, or the new one would only wake it
                ["sh", "-c", 'while kill -0 "$0" 2>/dev/null; do sleep 0.2; done; exec "$@"', str(os.getpid()),
                 sys.executable, os.path.join(HERE, "cube_demo.py")] + args,
                env=dict(os.environ, GDK_BACKEND="x11"), start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.makedirs(os.path.dirname(MARK), exist_ok=True)
        with open(MARK, "w") as f: f.write(version)
        return start
    except Exception:
        shutil.rmtree(work, ignore_errors=True); raise

def result():
    """Once, after a restart: (version wanted, whether we have it), or None."""
    try:
        with open(MARK) as f: wanted = f.read().strip()
        os.remove(MARK)
    except OSError: return None
    return (wanted, not newer(wanted)) if numbers(wanted) else None

class Checker:
    """`found` is the newer version's number once there is one, else None."""
    def __init__(self): self.found = None; self.busy = False; self.next = 0.0; self.asked = False
    def check(self, done):
        """The user asked now: done(newer version or None, error or None). Works with the daily check switched off too."""
        self.asked = True
        def work():
            try: v = fetch()
            except Exception as e: return done(None, e)
            self.found = v if newer(v) else None; self.next = time.time() + EVERY
            done(self.found, None)
        threading.Thread(target=work, daemon=True).start()
    def update(self, enabled=True):
        if not enabled:
            if not self.asked: self.found = None          # what the user asked for stays on the menu
            self.next = 0.0; return
        if self.busy or time.time() < self.next: return
        self.busy = True
        def work():
            try:
                v = fetch(); self.found = v if newer(v) else None; self.next = time.time() + EVERY
            except Exception: self.next = time.time() + RETRY            # offline: quietly try later
            self.busy = False
        threading.Thread(target=work, daemon=True).start()
