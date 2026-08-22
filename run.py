#!/usr/bin/env python3
"""
run.py — Single entry point for the Smart Industry IoT Safety System.

Real hardware mode:
  - ESP32 sends sensor data via WiFi HTTP POST to backend
  - DroidCam (phone camera) feeds YOLO for PPE detection

Usage:
  python run.py                        # start backend + vision + frontend
  python run.py --no-browser           # don't auto-open the dashboard
  python run.py --no-vision            # skip vision, ESP32 handles sensors
  python run.py --skip-train           # skip LSTM training check
  python run.py --conf 0.5             # YOLO confidence threshold

What this script does:
  1. Checks Python packages.
  2. Trains the LSTM risk model if risk_lstm.pt is missing (~20s).
  3. Starts the FastAPI backend on port 8000.
     ESP32 automatically POSTs sensor data here via WiFi.
  4. Starts vision_service.py — YOLO on DroidCam.
  5. Starts Next.js dashboard on port 3000.
  6. Opens browser.
  Ctrl-C shuts everything down cleanly.
"""

import argparse
import os
import subprocess
import sys
import time
import threading
import webbrowser
import signal
from pathlib import Path

ROOT     = Path(__file__).resolve().parent
BACKEND  = ROOT / "backend"
VISION   = ROOT / "vision"
FRONTEND = ROOT / "frontend"

BACKEND_PORT = 8000
NEXTJS_PORT  = 3000
BACKEND_URL  = f"http://127.0.0.1:{BACKEND_PORT}"

# ── Colour helpers ─────────────────────────────────────────────────────
if sys.platform == "win32":
    os.system("color")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def green(s):  return f"\033[92m{s}\033[0m"
def yellow(s): return f"\033[93m{s}\033[0m"
def red(s):    return f"\033[91m{s}\033[0m"
def bold(s):   return f"\033[1m{s}\033[0m"
def dim(s):    return f"\033[2m{s}\033[0m"


# ══════════════════════════════════════════════════════════════════════
# Dependency check
# ══════════════════════════════════════════════════════════════════════

REQUIRED = {
    "fastapi":      "fastapi",
    "uvicorn":      "uvicorn",
    "pydantic":     "pydantic",
    "requests":     "requests",
    "fastapi_mqtt": "fastapi-mqtt",
    "torch":        "torch",
    "numpy":        "numpy",
}

def check_deps():
    missing = [pkg for mod, pkg in REQUIRED.items()
               if not _can_import(mod)]
    if not missing:
        print(green("  All dependencies present."))
        return
    print(yellow(f"  Installing: {', '.join(missing)}"))
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "--quiet"] + missing
    )
    print(green("  Done."))

def _can_import(module: str) -> bool:
    try:
        __import__(module)
        return True
    except ImportError:
        return False


# ══════════════════════════════════════════════════════════════════════
# LSTM model bootstrap
# ══════════════════════════════════════════════════════════════════════

def ensure_lstm_model(skip=False):
    model_path = VISION / "risk_lstm.pt"
    if model_path.exists():
        print(green(f"  LSTM model found: {model_path.name}"))
        return
    if skip:
        print(yellow("  Skipping LSTM training (risk scoring disabled)."))
        return
    print(yellow("  LSTM model not found — training now (~20s)..."))
    result = subprocess.run(
        [sys.executable, "train_risk_lstm.py"],
        cwd=VISION,
    )
    if result.returncode == 0:
        print(green("  LSTM model trained and saved."))
    else:
        print(red("  LSTM training failed — risk scoring disabled."))


# ══════════════════════════════════════════════════════════════════════
# Process manager
# ══════════════════════════════════════════════════════════════════════

_procs: list[subprocess.Popen] = []
_stop  = threading.Event()
_dead_reported: set[int] = set()


def _listening_pids(port: int) -> list[int]:
    if sys.platform != "win32":
        return []
    try:
        out = subprocess.check_output(
            f'netstat -ano | findstr ":{port}"',
            shell=True, text=True, stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        return []
    pids = []
    for line in out.splitlines():
        if "LISTENING" not in line.upper():
            continue
        pid = line.split()[-1]
        if pid.isdigit() and int(pid) != os.getpid():
            pids.append(int(pid))
    return list(dict.fromkeys(pids))


def free_port(port: int) -> None:
    pids = _listening_pids(port)
    if not pids:
        return
    print(yellow(f"  Port {port} busy — stopping leftover process(es) {pids}"))
    for pid in pids:
        subprocess.run(
            ["taskkill", "/F", "/PID", str(pid), "/T"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    time.sleep(1)


def launch(name: str, cmd: list, cwd: Path, color_code="2") -> subprocess.Popen:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    use_shell = sys.platform == "win32" and cmd[0] in ["npm", "node"]

    proc = subprocess.Popen(
        cmd, cwd=cwd, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1, shell=use_shell,
    )
    _procs.append(proc)

    def _tail():
        prefix = f"\033[{color_code}m[{name}]\033[0m"
        for line in proc.stdout:
            print(f"{prefix} {line}", end="", flush=True)

    threading.Thread(target=_tail, daemon=True).start()
    return proc


def wait_for_backend(timeout=60) -> bool:
    import urllib.request
    deadline = time.time() + timeout
    print("  Waiting for backend", end="", flush=True)
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"{BACKEND_URL}/", timeout=2)
            print(green(" ready"))
            return True
        except Exception:
            print(".", end="", flush=True)
            time.sleep(1.5)
    print(red(" timed out"))
    return False


def shutdown(signum=None, frame=None):
    print(f"\n{yellow('Shutting down...')}")
    _stop.set()
    for p in _procs:
        try: p.terminate()
        except Exception: pass
    time.sleep(2)
    for p in _procs:
        try: p.kill()
        except Exception: pass
    print(green("Stopped. Goodbye."))
    sys.exit(0)

signal.signal(signal.SIGINT,  shutdown)
signal.signal(signal.SIGTERM, shutdown)


# ══════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Smart Industry IoT — System Launcher")
    parser.add_argument(
        "--camera", type=int, default=None,
        help="Ignored. Vision uses the DroidCam phone stream only."
    )
    parser.add_argument(
        "--conf", type=float, default=0.45,
        help="YOLO confidence threshold (default: 0.45)"
    )
    parser.add_argument(
        "--no-vision",  action="store_true",
        help="Skip vision service (use if DroidCam not connected yet)"
    )
    parser.add_argument(
        "--no-browser", action="store_true",
        help="Don't open browser automatically"
    )
    parser.add_argument(
        "--skip-train", action="store_true",
        help="Skip LSTM training check"
    )
    args = parser.parse_args()

    print()
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print(bold("   Smart Industry IoT Safety System"))
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print()

    # Step 1 — deps
    print(bold("[ 1/4 ] Checking dependencies..."))
    check_deps()

    # Step 2 — LSTM model
    print(bold("[ 2/4 ] Checking LSTM model..."))
    ensure_lstm_model(skip=args.skip_train)

    print(bold("[ 3/4 ] Starting backend..."))
    free_port(BACKEND_PORT)
    free_port(NEXTJS_PORT)
    launch(
        "backend",
        [sys.executable, "-m", "uvicorn", "backend_main:app",
         "--host", "0.0.0.0", "--port", str(BACKEND_PORT), "--log-level", "warning"],
        cwd=BACKEND,
        color_code="94",   # blue
    )
    if not wait_for_backend():
        print(red("Backend failed to start. Check for port conflicts."))
        print(yellow("  Fix: taskkill /F /IM python.exe  then try again"))
        shutdown()

    print()
    print(f"  {green('ESP32 sensor data')} → POST to {green(f'http://YOUR_PC_IP:{BACKEND_PORT}/sensors')}")
    print(f"  {dim('Replace YOUR_PC_IP with your actual IP in the ESP32 firmware')}")
    print()

    # Step 4 — Vision (DroidCam + YOLO)
    if not args.no_vision:
        print(bold("[ 4/4 ] Starting vision service (DroidCam + YOLO)..."))
        vision_cmd = [
            sys.executable, "vision_service.py",
            "--backend", BACKEND_URL,
            "--conf", str(args.conf),
        ]

        launch(
            "vision",
            vision_cmd,
            cwd=VISION,
            color_code="95",   # magenta
        )
    else:
        print(dim("  Vision skipped (--no-vision). ESP32 sensor data only."))

    # Step 5 — Next.js frontend
    print(bold("[ 5/4 ] Starting Next.js dashboard..."))
    if not (FRONTEND / "node_modules").exists():
        print(yellow("  Installing Node.js dependencies (one-time)..."))
        try:
            subprocess.run(["npm", "install"], cwd=FRONTEND, check=True, shell=True)
        except subprocess.CalledProcessError as e:
            print(red(f"  npm install failed: {e}"))
            print(yellow("  Run manually: cd frontend && npm install"))
            shutdown()

    launch(
        "nextjs",
        ["npm", "run", "dev"],
        cwd=FRONTEND,
        color_code="96",   # cyan
    )

    time.sleep(1)

    dash_url = f"http://localhost:{NEXTJS_PORT}"
    api_url  = f"http://localhost:{BACKEND_PORT}/docs"

    print()
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print(bold("   All services running"))
    print()
    print(f"  Dashboard    {green(dash_url)}")
    print(f"  API Docs     {green(api_url)}")
    print(f"  ESP32 URL    {yellow(f'http://YOUR_PC_IP:{BACKEND_PORT}/sensors')}")
    print(f"  DroidCam     {green('phone stream only')}")
    print()
    print(dim("  Ctrl-C to stop all services"))
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print()

    if not args.no_browser:
        time.sleep(2)
        webbrowser.open(dash_url)

    # Keep alive
    while not _stop.is_set():
        for p in list(_procs):
            if p.poll() is not None and id(p) not in _dead_reported:
                _dead_reported.add(id(p))
                print(yellow("  A service exited unexpectedly"))
        time.sleep(5)


if __name__ == "__main__":
    main()
