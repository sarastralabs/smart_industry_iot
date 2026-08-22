#!/usr/bin/env python3
"""
Vision Service — Smart Industry IoT Safety System

Uses the DroidCam phone stream only (never a laptop/USB webcam).

Usage:
  python vision_service.py
  python vision_service.py --model path/to/best.pt
  python vision_service.py --conf 0.45
  python vision_service.py --backend http://127.0.0.1:8000
"""

import argparse
import subprocess
import sys
import time
import threading
from datetime import datetime
from pathlib import Path

import requests

# ── Paths ──────────────────────────────────────────────────────────────────
VISION_DIR      = Path(__file__).resolve().parent
BEST_WEIGHTS    = VISION_DIR / "runs" / "detect" / "safety_detection" / "ppe_fall_run1-4" / "weights" / "best.pt"
FALLBACK_WEIGHTS= VISION_DIR / "yolo26n.pt"
CAPTURES_DIR    = VISION_DIR.parent / "backend" / "captures"

BACKEND_URL = "http://127.0.0.1:8000"

# ── YOLO class name → backend violation_type ──────────────────────────────
VIOLATION_TYPE_MAP = {
    "Fall-Detected":  "fall",
    "NO-Hardhat":     "no_helmet",
    "NO-Safety Vest": "no_vest",
    "NO-Mask":        "no_mask",
}

# ── Detection settings ─────────────────────────────────────────────────────
CONF_THRESHOLD   = 0.45   # minimum confidence to report
POST_COOLDOWN    = 2.0    # seconds between consecutive POSTs (avoid spam)
FRAME_PROCESS_N  = 15     # process every Nth frame (~2fps on a 30fps stream)


# ══════════════════════════════════════════════════════════════════════════
# Backend helpers
# ══════════════════════════════════════════════════════════════════════════

def post_detection(violation_type: str, confidence: float, image_url: str | None = None) -> bool:
    try:
        r = requests.post(
            f"{BACKEND_URL}/detections",
            json={
                "violation_type": violation_type,
                "confidence": round(confidence, 3),
                "image_url": image_url,
            },
            timeout=3,
        )
        return r.status_code == 200
    except requests.RequestException as exc:
        print(f"  [vision] POST failed: {exc}")
        return False


def save_snapshot(annotated_frame, violation_type: str) -> str | None:
    """Write an annotated JPEG and return the public /captures/... URL."""
    try:
        import cv2
        CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        fname = f"{stamp}_{violation_type}.jpg"
        path = CAPTURES_DIR / fname
        ok = cv2.imwrite(str(path), annotated_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            return None
        return f"/captures/{fname}"
    except Exception as exc:
        print(f"  [vision] snapshot save failed: {exc}")
        return None


def post_heartbeat() -> None:
    try:
        requests.post(f"{BACKEND_URL}/vision/heartbeat", json={}, timeout=2)
    except requests.RequestException:
        pass


def wait_for_backend(timeout: int = 60) -> bool:
    deadline = time.time() + timeout
    print(f"[vision] Waiting for backend at {BACKEND_URL}", end="", flush=True)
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
# DroidCam only — never open a laptop / generic webcam
# ══════════════════════════════════════════════════════════════════════════

def _silence_opencv():
    try:
        import cv2
        cv2.setLogLevel(0)
    except Exception:
        pass


def _valid_frame(frame) -> bool:
    if frame is None:
        return False
    try:
        h, w = frame.shape[:2]
    except Exception:
        return False
    return w >= 160 and h >= 120


def _is_droidcam_video_device(name: str) -> bool:
    n = (name or "").lower()
    if "droidcam" not in n:
        return False
    if any(tok in n for tok in ("audio", "microphone", "mic")):
        return False
    return True


def _droidcam_priority(name: str) -> int:
    n = (name or "").lower()
    if "video" in n:
        return 0
    if "source 3" in n:
        return 1
    return 2


def _open_index(idx: int, backend: int, wait_s: float = 6.0):
    import cv2
    try:
        cap = cv2.VideoCapture(idx, backend)
    except Exception:
        return None, None
    if not cap.isOpened():
        try:
            cap.release()
        except Exception:
            pass
        return None, None

    deadline = time.time() + wait_s
    consecutive = 0
    last = None
    while time.time() < deadline:
        try:
            ret, frame = cap.read()
        except Exception:
            ret, frame = False, None
        if ret and _valid_frame(frame):
            consecutive += 1
            last = frame
            if consecutive >= 2:
                return cap, last
        else:
            consecutive = 0
        time.sleep(0.08)

    cap.release()
    return None, None


def _list_droidcam_devices():
    import cv2
    try:
        from cv2_enumerate_cameras import enumerate_cameras
    except ImportError:
        print("[vision] Installing cv2-enumerate-cameras...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "cv2-enumerate-cameras"])
        from cv2_enumerate_cameras import enumerate_cameras

    found = []
    for backend, label in ((cv2.CAP_MSMF, "MSMF"), (cv2.CAP_DSHOW, "DSHOW")):
        try:
            cams = list(enumerate_cameras(backend))
        except Exception:
            continue
        for cam in cams:
            if not _is_droidcam_video_device(cam.name):
                continue
            found.append((cam.index, cam.name, backend, label))
    found.sort(key=lambda x: (_droidcam_priority(x[1]), x[3] != "MSMF", x[0]))
    return found


def find_camera(preferred_index: int | None = None):
    """
    Open only the DroidCam virtual webcam (DroidCam Video / DroidCam Source 3).
    Matches by device name, then opens by index (OpenCV 5 cannot open DSHOW by name).
    """
    import cv2
    _silence_opencv()

    devices = _list_droidcam_devices()
    if not devices:
        print("[vision] No DroidCam video device in Windows camera list.")
        print("  Keep DroidCam Client open with the phone picture visible.")
        return None, None

    print("[vision] DroidCam devices:")
    for idx, name, backend, label in devices:
        print(f"  - {name}  index={idx}  {label}")

    tried = set()
    for idx, name, backend, label in devices:
        key = (idx, backend)
        if key in tried:
            continue
        tried.add(key)
        print(f"[vision] Opening '{name}' index {idx} ({label}) ...", end="", flush=True)
        cap, frame = _open_index(idx, backend, wait_s=6.0)
        if cap is not None:
            h, w = frame.shape[:2]
            print(f" opened ({w}x{h})")
            print(f"[vision] Using DroidCam: {name}")
            return cap, f"{name}#{idx}"
        print(" no frames yet")

    print("[vision] DroidCam device found but is not sending frames yet.")
    return None, None


# ══════════════════════════════════════════════════════════════════════════
# Real detection engine (YOLO + DroidCam)
# ══════════════════════════════════════════════════════════════════════════

class DetectionEngine:
    """
    Loads YOLOv8 model and processes frames from DroidCam (phone camera).
    Posts violations to backend REST API.
    """

    def __init__(self, model_path: Path | None, conf: float):
        self.model_path   = model_path or self._find_weights()
        self.conf         = conf
        self._stop        = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_post   = 0.0

    @staticmethod
    def _find_weights() -> Path | None:
        for w in [BEST_WEIGHTS, FALLBACK_WEIGHTS]:
            if w.exists():
                print(f"[vision] Found YOLO weights: {w}")
                return w
        return None

    def _load_model(self):
        if self.model_path is None:
            raise FileNotFoundError(
                "No YOLO weights found.\n"
                "  Options:\n"
                "  1. Train the model: cd vision && python train_yolo.py\n"
                "  2. Download yolov8s.pt: pip install ultralytics && yolo export\n"
                "  3. Pass --model path/to/weights.pt"
            )
        from ultralytics import YOLO
        print(f"[vision] Loading YOLO model: {self.model_path.name}")
        model = YOLO(str(self.model_path))
        print(f"[vision] Model loaded — {len(model.names)} classes")
        return model

    def _run(self):
        import cv2

        # Load YOLO model
        try:
            model = self._load_model()
        except Exception as exc:
            print(f"[vision] ERROR loading model: {exc}")
            return

        # Open DroidCam / camera
        cap, source = find_camera()
        while cap is None and not self._stop.is_set():
            print("[vision] Waiting for DroidCam... connect the phone in the Windows client.")
            time.sleep(4)
            cap, source = find_camera()
        if cap is None:
            return

        print(f"[vision] Detection started on {source}")
        print(f"[vision] Confidence threshold: {self.conf}")
        print(f"[vision] Processing every {FRAME_PROCESS_N}th frame")
        print("[vision] Press Ctrl-C to stop\n")

        post_heartbeat()

        frame_n   = 0
        fps_time  = time.time()
        fps_count = 0
        last_hb   = time.time()

        fail = 0
        try:
            while not self._stop.is_set():
                try:
                    ret, frame = cap.read()
                except Exception:
                    ret, frame = False, None

                if not ret or not _valid_frame(frame):
                    fail += 1
                    if fail < 20:
                        time.sleep(0.05)
                        continue
                    print("[vision] Lost camera frames — reconnecting...")
                    try:
                        cap.release()
                    except Exception:
                        pass
                    time.sleep(2)
                    cap = None
                    while cap is None and not self._stop.is_set():
                        print("[vision] Waiting for DroidCam...")
                        time.sleep(4)
                        cap, source = find_camera()
                    if cap is None:
                        break
                    fail = 0
                    post_heartbeat()
                    continue

                fail = 0

                frame_n   += 1
                fps_count += 1
                now_ts    = time.time()

                if now_ts - last_hb >= 5:
                    post_heartbeat()
                    last_hb = now_ts

                # Log FPS every 30 seconds
                if fps_count == 90:
                    elapsed   = time.time() - fps_time
                    fps       = fps_count / elapsed
                    fps_time  = time.time()
                    fps_count = 0
                    print(f"[vision] Camera FPS: {fps:.1f}")

                # Only process every Nth frame to reduce CPU load
                if frame_n % FRAME_PROCESS_N != 0:
                    continue

                # Run YOLO inference
                results = model.predict(frame, conf=self.conf, verbose=False)
                now     = time.time()

                hits = []
                for box in results[0].boxes:
                    cls_name   = model.names[int(box.cls[0])]
                    confidence = float(box.conf[0])
                    vtype      = VIOLATION_TYPE_MAP.get(cls_name)
                    if vtype is not None:
                        hits.append((vtype, confidence, cls_name))

                if not hits or now - self._last_post < POST_COOLDOWN:
                    continue

                annotated = results[0].plot()
                image_url = save_snapshot(annotated, hits[0][0])

                for vtype, confidence, cls_name in hits:
                    ok   = post_detection(vtype, confidence, image_url)
                    icon = "✓" if ok else "✗"
                    shot = " +snap" if image_url else ""
                    print(f"  [vision] {icon} {cls_name:<22} conf={confidence:.2f}  → {vtype}{shot}")

                self._last_post = now

        except Exception as exc:
            print(f"[vision] Unexpected error: {exc}")
        finally:
            cap.release()
            print("[vision] Camera released.")

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        print("[vision] Detection engine stopped.")


# ══════════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════════

def main():
    global BACKEND_URL

    parser = argparse.ArgumentParser(
        description="Vision service — YOLO safety detection using DroidCam"
    )
    parser.add_argument(
        "--camera", type=int, default=None,
        help=argparse.SUPPRESS,  # ignored — DroidCam stream only
    )
    parser.add_argument(
        "--model", default=None,
        help="Path to YOLO .pt weights file"
    )
    parser.add_argument(
        "--conf", type=float, default=CONF_THRESHOLD,
        help=f"Confidence threshold (default: {CONF_THRESHOLD})"
    )
    parser.add_argument(
        "--backend", default=BACKEND_URL,
        help="Backend URL (default: http://127.0.0.1:8000)"
    )
    args = parser.parse_args()

    BACKEND_URL = args.backend

    print("[vision] Smart Industry IoT — Vision Service")
    print(f"[vision] Backend:     {BACKEND_URL}")
    print("[vision] Camera:      DroidCam only")
    print(f"[vision] Confidence:  {args.conf}")
    print()

    if not wait_for_backend(timeout=90):
        print("[vision] Backend not reachable — make sure 'python run.py' is running first.")
        sys.exit(1)

    engine = DetectionEngine(
        model_path = Path(args.model) if args.model else None,
        conf       = args.conf,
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
