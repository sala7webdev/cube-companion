"""Windows build only: the one-click update's command installs the new setup silently over an install and starts Cube again."""
import os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
import cube_update as u
setup = os.path.join(ROOT, "out", "CubeSetup.exe"); folder = os.path.join(tempfile.mkdtemp(), "Cube"); program = os.path.join(folder, "Cube.exe")
def running(): return "Cube.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq Cube.exe"], capture_output=True, text=True).stdout
subprocess.run([setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=" + folder], check=True, timeout=300)
assert os.path.isfile(program), "first install failed"
data = os.path.join(folder, "_internal", "lines.json")
old = subprocess.Popen([program, "--seconds", "120"]); time.sleep(8)      # the real case: Cube is open while it updates
assert old.poll() is None, "Cube did not stay open"
os.remove(data)                                                # so that only a working update can bring it back
subprocess.run(u.windows_command(setup, program), creationflags=0x08000000, timeout=300,
               env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
time.sleep(15)
ok = os.path.isfile(data) and old.poll() is not None and running()
if not ok and os.path.isfile(u.LOG): print(open(u.LOG, encoding="utf-8", errors="replace").read()[-3000:])
subprocess.run(["taskkill", "/F", "/IM", "Cube.exe"], capture_output=True)
print("one-click update on Windows:", "ok" if ok else "FAILED"); sys.exit(0 if ok else 1)
