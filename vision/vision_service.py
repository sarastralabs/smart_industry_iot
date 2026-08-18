#!/usr/bin/env python3
"""
Vision Service — Smart Industry IoT Safety System

Two operating modes selected automatically:
  REAL mode   — loads the trained YOLO model and reads from a webcam (or
                falls back to webcam index 1, 2 if 0 fails).
  VIRTUAL mode — no model, no camera required.  A scenario engine posts
                synthetic detections directly to the backend REST API on a
                realistic schedule.  Activate with --virtual or when no YOLO
                weights are found.

Usage:
  python vision_service.py                  # auto-detects mode
  python vision_service.py --virtual        # force virtual mode
  python vision_service.py --scenario fall  # virtual mode with specific scenario
  python vision_service.py --model path/to/best.pt   # custom weights

Scenarios (virtual mode):
  safe       — no violations (quiet background noise only)
  ppe        — repeated no-helmet / no-vest detections
  fall       — occasional fall events with PPE noise
  combined   — cycling through all violation types
"""

import argparse
import random
import sys
import time
import threading
from pathlib import Path

import requests

# ── paths ──────────────────────────────────────────────────────────────────
VISION_DIR = Path(__file__).resolve().parent
BEST_WEIGHTS = VISION_DIR / "runs" / "detect" / "safety_detection" / "ppe_fall_run1-4" / "weights" / "best.pt"
FALLBACK_WEIGHTS = VISION_DIR / "yolo26n.pt"

BACKEND_URL = "http://127.0.0.1:8000"

# ── YOLO class → backend violation_type mapping ────────────────────────────
VIOLATION_TYPE_MAP = {
    "Fall-Detected": "fall",
    "NO-Hardhat":    "no_helmet",
    "NO-Safety Vest":"no_vest",
    "NO-Mask":       "no_mask",
}

# ── virtual-mode scenario definitions ─────────────────────────────────────
# Each entry: (violation_type, weight, confidence_range)
SCENARIOS = {
    "safe": [
        # Very rare noise — a person is present but PPE is fine
    ],
    "ppe": [
        ("no_helmet",  0.50, (0.60, 0.92)),
        ("no_vest",    0.35, (0.55, 0.88)),
        ("no_mask",    0.15, (0.50, 0.80)),
    ],
    "fall": [
        ("fall",       0.40, (0.70, 0.98)),
        ("no_helmet",  0.35, (0.55, 0.80)),
        ("no_vest",    0.25, (0.50, 0.75)),
    ],
    "combined": [
        ("no_helmet",  0.25, (0.55, 0.92)),
        ("no_vest",    0.20, (0.50, 0.88)),
        ("no_mask",    0.15, (0.50, 0.80)),
        ("fall",       0.20, (0.65, 0.98)),
        ("proximity",  0.20, (0.55, 0.85)),
    ],
}

# How often virtual mode fires a detection event (seconds between attempts)
VIRTUAL_INTERVAL = 4.0
# Probability that any single interval produces a detection in "ppe"/"fall" modes
VIRTUAL_HIT_PROB = 0.70


# ══════════════════════════════════════════════════════════════════════════
# Backend client helpers
# ══════════════════════════════════════════════════════════════════════════

def post_detection(violation_type: str, confidence: float) -> bool:
    try:
        r = requests.post(
            f"{BACKEND_URL}/detections",
            json={"violation_type": violation_type, "confidence": round(confidence, 3)},
            timeout=3,
        )
        return r.status_code == 200
    except requests.RequestException as exc:
        print(f"  [vision] backend POST failed: {exc}")
        return False


def wait_for_backend(timeout: int = 60) -> bool:
    """Block until the backend responds or timeout expires."""
    deadline = time.time() + timeout
    print(f"[vision] Waiting for backend at {BACKEND_URL} …", end="", flush=True)
    while time.time() < deadline:
        try:
            r = requests.get(f"{BACKEND_URL}/", timeout=2)
            if r.status_code == 200:
                print(" ready.")
                return True
        except requests.RequestException:
            pass
        print(".", end="", flush=True)
        time.sleep(2)
    print(" timed out.")
    return False


# ══════════════════════════════════════════════════════════════════════════
# Virtual mode
# ══════════════════════════════════════════════════════════════════════════

class VirtualDetectionEngine:
    """
    Runs on a background thread and posts synthetic detections to the backend.
    No camera, no model — purely scenario-driven.
    """

    def __init__(self, scenario: str = "combined"):
        self.scenario = scenario if scenario in SCENARIOS else "combined"
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._cycle = 0          # counts fire events for cycling in 'combined'
        self._step  = 0          # counts intervals (for safe-mode ramping)

    # ── cycling through sub-scenarios in 'combined' ──────────────────────
    _COMBINED_CYCLE = ["ppe", "ppe", "fall", "ppe", "fall", "safe"]

    def _pick_event(self) -> tuple[str, float] | None:
        """Return (violation_type, confidence) or None (no event this tick)."""
        scenario = self.scenario

        # 'combined' cycles sub-scenarios
        if scenario == "combined":
            sub = self._COMBINED_CYCLE[self._cycle % len(self._COMBINED_CYCLE)]
            if sub == "safe":
                self._cycle += 1
                return None
            entries = SCENARIOS[sub]
        else:
            entries = SCENARIOS[scenario]

        if not entries:
            return None

        # roll for a hit
        if random.random() > VIRTUAL_HIT_PROB:
            return None

        # weighted pick
        types  = [e[0] for e in entries]
        weights= [e[1] for e in entries]
        chosen = random.choices(types, weights=weights, k=1)[0]
        conf_range = next(e[2] for e in entries if e[0] == chosen)
        confidence = random.uniform(*conf_range)

        if scenario == "combined":
            self._cycle += 1

        return chosen, confidence

    def _run(self):
        print(f"[vision] Virtual detection engine started (scenario='{self.scenario}')")
        while not self._stop_event.is_set():
            event = self._pick_event()
            if event:
                vtype, conf = event
                ok = post_detection(vtype, conf)
                icon = "✓" if ok else "✗"
                label_map = {
                    "no_helmet":  "NO-Hardhat",
                    "no_vest":    "NO-Safety Vest",
                    "no_mask":    "NO-Mask",
                    "fall":       "Fall-Detected",
                    "proximity":  "Proximity Violation",
                }
                print(f"  [vision] {icon} VIRTUAL  {label_map.get(vtype, vtype):<22} conf={conf:.2f}")
            else:
                print(f"  [vision]   (no violation this interval — scenario: {self.scenario})")

            self._stop_event.wait(VIRTUAL_INTERVAL)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        print("[vision] Virtual detection engine stopped.")


# ══════════════════════════════════════════════════════════════════════════
# Real mode (YOLO + camera)
# ══════════════════════════════════════════════════════════════════════════

class RealDetectionEngine:
    """
    Loads a YOLO model and processes webcam frames.
    Falls back to VirtualDetectionEngine if no camera/model is available.
    """

    def __init__(self, model_path: Path | None = None):
        self.model_path = model_path or self._find_weights()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_post = 0.0
        self._post_cooldown = 2.0   # seconds between consecutive posts

    @staticmethod
    def _find_weights() -> Path | None:
        for candidate in [BEST_WEIGHTS, FALLBACK_WEIGHTS]:
            if candidate.exists():
                return candidate
        return None

    def _load_model(self):
        if self.model_path is None:
            raise FileNotFoundError("No YOLO weights found")
        from ultralytics import YOLO  # imported here so service still launches without ultralytics
        print(f"[vision] Loading YOLO model: {self.model_path}")
        model = YOLO(str(self.model_path))
        print(f"[vision] Model loaded — {len(model.names)} classes")
        return model

    def _open_camera(self):
        import cv2
        for idx in range(3):   # try indices 0, 1, 2
            cap = cv2.VideoCapture(idx)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                print(f"[vision] Camera opened at index {idx}")
                return cap
            cap.release()
        return None

    def _run(self):
        import cv2

        try:
            model = self._load_model()
        except Exception as exc:
            print(f"[vision] Model load failed ({exc}) — falling back to virtual mode")
            VirtualDetectionEngine(scenario="combined").start()
            return

        cap = self._open_camera()
        if cap is None:
            print("[vision] No camera found — falling back to virtual mode")
            VirtualDetectionEngine(scenario="combined").start()
            return

        print("[vision] Real detection engine running. Press Ctrl-C to stop.")
        frame_n = 0
        try:
            while not self._stop_event.is_set():
                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.05)
                    continue

                frame_n += 1
                if frame_n % 15 != 0:   # ~2 fps processing on a 30fps stream
                    continue

                results = model.predict(frame, conf=0.45, verbose=False)
                now = time.time()

                for box in results[0].boxes:
                    cls_name   = model.names[int(box.cls[0])]
                    confidence = float(box.conf[0])
                    vtype      = VIOLATION_TYPE_MAP.get(cls_name)
                    if vtype is None:
                        continue

                    if now - self._last_post >= self._post_cooldown:
                        ok = post_detection(vtype, confidence)
                        icon = "✓" if ok else "✗"
                        print(f"  [vision] {icon} REAL  {cls_name:<22} conf={confidence:.2f}")
                        self._last_post = now
        finally:
            cap.release()
            print("[vision] Real detection engine stopped.")

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)


# ══════════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════════

def main():
    global BACKEND_URL
    parser = argparse.ArgumentParser(description="Vision service for safety detection")
    parser.add_argument("--virtual",  action="store_true",
                        help="Force virtual (software-only) mode")
    parser.add_argument("--scenario", default="combined",
                        choices=list(SCENARIOS.keys()),
                        help="Virtual-mode scenario (default: combined)")
    parser.add_argument("--model",    default=None,
                        help="Path to YOLO .pt weights file")
    parser.add_argument("--backend",  default=BACKEND_URL,
                        help="Backend URL (default: http://127.0.0.1:8000)")
    args = parser.parse_args()

    BACKEND_URL = args.backend

    # Wait for backend to come up before posting anything
    if not wait_for_backend(timeout=90):
        print("[vision] Backend not reachable — exiting.")
        sys.exit(1)

    # Choose engine
    force_virtual = args.virtual
    if not force_virtual:
        # Check if weights exist; if not, go virtual automatically
        candidate = Path(args.model) if args.model else None
        if candidate is None:
            candidate = BEST_WEIGHTS if BEST_WEIGHTS.exists() else FALLBACK_WEIGHTS
        if not candidate.exists():
            print("[vision] No YOLO weights found — switching to virtual mode automatically.")
            force_virtual = True

    if force_virtual:
        engine = VirtualDetectionEngine(scenario=args.scenario)
    else:
        engine = RealDetectionEngine(
            model_path=Path(args.model) if args.model else None
        )

    engine.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        engine.stop()
        print("[vision] Service exited.")


if __name__ == "__main__":
    main()
