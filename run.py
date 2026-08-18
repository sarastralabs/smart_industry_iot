#!/usr/bin/env python3
"""
run.py — Single entry point for the Smart Industry IoT Safety System.

Usage:
  python run.py                        # start everything, auto-detect modes
  python run.py --scenario risky       # start with a risky sensor scenario
  python run.py --vision-scenario fall # start vision in fall-event mode
  python run.py --no-browser           # don't auto-open the dashboard
  python run.py --sensor-only          # backend + sensors only (no vision)
  python run.py --skip-train           # skip LSTM training check

What this script does:
  1. Checks / installs required packages (once).
  2. Trains the LSTM risk model if risk_lstm.pt is missing.
  3. Starts the FastAPI backend (uvicorn).
  4. Starts the hardware simulator (sensor data → backend via HTTP).
  5. Starts the vision service (virtual detections → backend via HTTP).
  6. Serves the dashboard on http://localhost:8080 .
  7. Opens the dashboard in your default browser.
  8. Ctrl-C shuts everything down cleanly.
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
IOT      = ROOT / "iot"
VISION   = ROOT / "vision"
FRONTEND = ROOT / "frontend"

BACKEND_PORT   = 8000
NEXTJS_PORT    = 3000
BACKEND_URL    = f"http://127.0.0.1:{BACKEND_PORT}"

# ── Colour helpers (Windows-safe) ─────────────────────────────────────
if sys.platform == "win32":
    os.system("color")   # enable ANSI on Windows terminal

def green(s):  return f"\033[92m{s}\033[0m"
def yellow(s): return f"\033[93m{s}\033[0m"
def red(s):    return f"\033[91m{s}\033[0m"
def bold(s):   return f"\033[1m{s}\033[0m"
def dim(s):    return f"\033[2m{s}\033[0m"


# ══════════════════════════════════════════════════════════════════════
# Step 1 — dependency check
# ══════════════════════════════════════════════════════════════════════

REQUIRED = {
    "fastapi":       "fastapi",
    "uvicorn":       "uvicorn",
    "pydantic":      "pydantic",
    "requests":      "requests",
    "fastapi_mqtt":  "fastapi-mqtt",
    "torch":         "torch",
    "numpy":         "numpy",
}

def check_and_install_deps():
    missing = []
    for module, pkg in REQUIRED.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(pkg)

    if not missing:
        return

    print(yellow(f"Installing missing packages: {', '.join(missing)}"))
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "--quiet"] + missing
    )
    print(green("Dependencies installed."))


# ══════════════════════════════════════════════════════════════════════
# Step 2 — LSTM model bootstrap
# ══════════════════════════════════════════════════════════════════════

def ensure_lstm_model(skip=False):
    model_path = VISION / "risk_lstm.pt"
    if model_path.exists():
        print(green(f"  LSTM model found: {model_path.name}"))
        return
    if skip:
        print(yellow("  --skip-train set; skipping LSTM training (risk scoring disabled)."))
        return
    print(yellow("  LSTM model not found — training now (takes ~10-20 s)…"))
    result = subprocess.run(
        [sys.executable, "train_risk_lstm.py"],
        cwd=VISION,
        capture_output=False,
    )
    if result.returncode == 0:
        print(green("  LSTM model trained and saved."))
    else:
        print(red("  LSTM training failed — risk scoring will be disabled."))


# ══════════════════════════════════════════════════════════════════════
# Process manager
# ══════════════════════════════════════════════════════════════════════

_procs: list[subprocess.Popen] = []
_stop  = threading.Event()

def launch(name: str, cmd: list, cwd: Path, tag_color=dim) -> subprocess.Popen:
    """Spawn a subprocess and stream its output with a [name] prefix."""
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    # On Windows, use shell=True for npm commands
    use_shell = sys.platform == "win32" and cmd[0] in ["npm", "node"]

    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        shell=use_shell,
    )
    _procs.append(proc)

    def _tail():
        prefix = tag_color(f"[{name}]")
        for line in proc.stdout:
            print(f"{prefix} {line}", end="", flush=True)

    threading.Thread(target=_tail, daemon=True).start()
    return proc


def wait_for_backend(timeout=60) -> bool:
    import urllib.request, urllib.error
    deadline = time.time() + timeout
    print(f"  Waiting for backend", end="", flush=True)
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"{BACKEND_URL}/", timeout=2)
            print(green(" ✓"))
            return True
        except Exception:
            print(".", end="", flush=True)
            time.sleep(1.5)
    print(red(" timed out"))
    return False


def shutdown(signum=None, frame=None):
    print(f"\n{yellow('Shutting down all services…')}")
    _stop.set()
    for p in _procs:
        try:
            p.terminate()
        except Exception:
            pass
    # give them a moment then force-kill
    time.sleep(2)
    for p in _procs:
        try:
            p.kill()
        except Exception:
            pass
    print(green("All services stopped. Goodbye."))
    sys.exit(0)

signal.signal(signal.SIGINT,  shutdown)
signal.signal(signal.SIGTERM, shutdown)


# ══════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Smart Industry IoT — System Launcher")
    parser.add_argument("--scenario",
        default="normal",
        choices=["normal", "risky", "gas_leak", "high_temp", "gradual_danger", "emergency"],
        help="Sensor simulation scenario (default: normal)")
    parser.add_argument("--vision-scenario",
        default="combined",
        choices=["safe", "ppe", "fall", "combined"],
        help="Vision virtual-mode scenario (default: combined)")
    parser.add_argument("--no-browser",  action="store_true", help="Don't open browser automatically")
    parser.add_argument("--sensor-only", action="store_true", help="Skip vision service")
    parser.add_argument("--skip-train",  action="store_true", help="Skip LSTM training check")
    parser.add_argument("--hardware-sim", action="store_true", help="Use real hardware simulator instead of Python data generator")
    args = parser.parse_args()

    print()
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print(bold("  🏭  Smart Industry IoT Safety System"))
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print()

    # ── 1. deps
    print(bold("[ 1/5 ] Checking dependencies…"))
    check_and_install_deps()

    # ── 2. model
    print(bold("[ 2/5 ] Checking AI model…"))
    ensure_lstm_model(skip=args.skip_train)

    # ── 3. backend
    print(bold("[ 3/5 ] Starting backend…"))
    launch(
        "backend",
        [sys.executable, "-m", "uvicorn", "backend_main:app",
         "--host", "0.0.0.0", "--port", str(BACKEND_PORT), "--log-level", "warning"],
        cwd=BACKEND,
        tag_color=lambda s: f"\033[94m{s}\033[0m",   # blue
    )

    if not wait_for_backend():
        print(red("Backend failed to start. Exiting."))
        shutdown()

    # ── 4. sensors
    if args.hardware_sim:
        print(bold("[ 4/5 ] Hardware simulation available - choose your platform:"))
        print(f"  🌐 Wokwi (online): https://wokwi.com")
        print(f"  🔧 Proteus: Load {green('hardware/proteus/esp32_safety_circuit.md')}")
        print(f"  ⚡ PlatformIO: {yellow('cd hardware && pio run')}")
        print(f"  📁 Arduino IDE: Open {green('hardware/esp32_safety_monitor.ino')}")
        print(dim("  Real ESP32 hardware will connect automatically via WiFi/MQTT"))
    else:
        print(bold("[ 4/5 ] Starting hardware simulator…"))
        launch(
            "sensors",
            [sys.executable, "hardware_simulator.py",
             "--scenario", args.scenario,
             "--interval", "3",
             "--http-only"],
            cwd=IOT,
            tag_color=lambda s: f"\033[93m{s}\033[0m",   # yellow
        )

    # ── 5. vision
    if not args.sensor_only:
        print(bold("[ 5/5 ] Starting vision service…"))
        launch(
            "vision",
            [sys.executable, "vision_service.py",
             "--virtual",
             "--scenario", args.vision_scenario,
             "--backend", BACKEND_URL],
            cwd=VISION,
            tag_color=lambda s: f"\033[95m{s}\033[0m",   # magenta
        )
    else:
        print(dim("  Vision service skipped (--sensor-only)"))

    # ── Next.js frontend
    print(bold("[ 6/6 ] Starting Next.js frontend…"))
    # Check if Next.js is set up
    if not (FRONTEND / "node_modules").exists():
        print(yellow("  Installing Next.js dependencies (one-time setup)…"))
        try:
            subprocess.run(["npm", "install"], cwd=FRONTEND, check=True, shell=True)
        except subprocess.CalledProcessError as e:
            print(red(f"  Failed to install npm dependencies: {e}"))
            print(yellow("  Please run 'npm install' manually in the frontend folder"))
            shutdown()
    
    launch(
        "nextjs",
        ["npm", "run", "dev"],
        cwd=FRONTEND,
        tag_color=lambda s: f"\033[96m{s}\033[0m",   # cyan
    )
    dash_url = f"http://localhost:{NEXTJS_PORT}"

    time.sleep(1)   # let the dashboard server bind

    api_url  = f"http://localhost:{BACKEND_PORT}/docs"

    print()
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print(bold("  ✅  All services running"))
    print()
    print(f"  🌐  Dashboard   → {green(dash_url)}")
    print(f"  📖  API docs    → {green(api_url)}")
    print(f"  📡  Scenario    → sensor={yellow(args.scenario)}  vision={yellow(args.vision_scenario)}")
    print(f"  ⚡  Frontend    → {green('Next.js (React)')}")
    print()
    print(dim("  Ctrl-C to stop"))
    print(bold("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"))
    print()

    if not args.no_browser:
        time.sleep(2)
        webbrowser.open(dash_url)

    # ── keep alive
    while not _stop.is_set():
        # restart any crashed child
        for p in list(_procs):
            ret = p.poll()
            if ret is not None:
                print(yellow(f"  ⚠  A child process exited (rc={ret})"))
        time.sleep(5)


if __name__ == "__main__":
    main()
