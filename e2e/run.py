"""Run A's happy path. Starts the API and the website if they are not already running, then stops what it started.

    python e2e/run.py            # one run
    python e2e/run.py --runs 2   # prove the demo runs twice without a fix
Run with the backend venv's Python (it needs playwright, see e2e/requirements.txt).
"""
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIN = os.name == "nt"
PY = str(ROOT / "backend" / ".venv" / ("Scripts/python.exe" if WIN else "bin/python"))


def up(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=2)
        return True
    except Exception:
        return False


def start(cmd, cwd, url, name):
    if up(url):
        print(f"{name}: already running")
        return None
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WIN else {"start_new_session": True}
    proc = subprocess.Popen(cmd, cwd=cwd, shell=isinstance(cmd, str), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    for _ in range(60):
        if up(url):
            print(f"{name}: started")
            return proc
        time.sleep(1)
    stop(proc)
    raise SystemExit(f"{name} did not start at {url}")


def stop(proc):
    if proc is None:
        return
    if WIN:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGTERM)


def main() -> int:
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 1
    api = start([PY, "-m", "uvicorn", "app.main:app", "--port", "8000"], ROOT / "backend", "http://localhost:8000/health", "API")
    web = start("npm run dev", ROOT / "employer-web", "http://localhost:5173", "Website")
    try:
        for i in range(1, runs + 1):
            print(f"--- run {i} of {runs}")
            code = subprocess.call([sys.executable, "-m", "pytest", str(ROOT / "e2e"), "-q", "-p", "no:cacheprovider"])
            if code != 0:
                return code
        return 0
    finally:
        stop(web)
        stop(api)


if __name__ == "__main__":
    sys.exit(main())
