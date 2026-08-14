"""
Pull live backend data → build LSTM feature sequence → print risk score.

Feature order (must match train_risk_lstm.py):
  [gas_level, temperature, humidity,
   no_helmet_count, no_vest_count,
   proximity_violation_count, fall_detected]

Requires:
  - Backend at http://127.0.0.1:8000
  - risk_lstm.pt in this folder (run train_risk_lstm.py once if missing)

Usage (from vision/):
  python live_risk_score.py
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import requests
import torch

from train_risk_lstm import (
    N_FEATURES,
    SEQ_LEN,
    RiskLSTM,
    predict_risk,
)

BACKEND = "http://127.0.0.1:8000"
MODEL_PATH = Path(__file__).resolve().parent / "risk_lstm.pt"

# Defaults when sensor history is thin (same ballpark as synthetic training baselines)
DEFAULT_GAS = 300.0
DEFAULT_TEMP = 28.0
DEFAULT_HUMIDITY = 55.0


def fetch_json(path: str, params: dict | None = None):
    url = f"{BACKEND}{path}"
    r = requests.get(url, params=params or {}, timeout=5)
    r.raise_for_status()
    return r.json()


def load_model(path: Path = MODEL_PATH) -> RiskLSTM:
    if not path.exists():
        raise SystemExit(
            f"Missing {path.name}. Train first:\n"
            f"  cd {path.parent}\n"
            f"  python train_risk_lstm.py"
        )
    model = RiskLSTM()
    model.load_state_dict(torch.load(path, map_location="cpu"))
    model.eval()
    return model


def _parse_ts(value: str) -> datetime:
    # Backend stores isoformat; tolerate trailing Z
    return datetime.fromisoformat(value.replace("Z", "+00:00").replace("+00:00", ""))


def build_sequence(sensors: list[dict], detections: list[dict], seq_len: int = SEQ_LEN) -> np.ndarray:
    """
    One row per sensor time-step. Detection counts are tallied in the
    interval (previous_sensor_time, this_sensor_time].
    If fewer than seq_len sensors exist, pad at the front by repeating the earliest.
    If no sensors exist, synthesize seq_len rows from defaults + detection totals
    on the last few steps (so YOLO-only demos still produce a score).
    """
    sensors = sorted(sensors, key=lambda s: s["received_at"])
    detections = sorted(detections, key=lambda d: d["received_at"])

    if not sensors:
        no_helmet = sum(1 for d in detections if d["violation_type"] == "no_helmet")
        no_vest = sum(1 for d in detections if d["violation_type"] == "no_vest")
        proximity = sum(1 for d in detections if d["violation_type"] == "proximity")
        fall = 1.0 if any(d["violation_type"] == "fall" for d in detections) else 0.0
        rows = []
        for i in range(seq_len):
            active = i >= seq_len - 3
            rows.append(
                [
                    DEFAULT_GAS,
                    DEFAULT_TEMP,
                    DEFAULT_HUMIDITY,
                    float(no_helmet if active else 0),
                    float(no_vest if active else 0),
                    float(proximity if active else 0),
                    float(fall if active else 0),
                ]
            )
        return np.asarray(rows, dtype=np.float32)

    pad_count = max(0, seq_len - len(sensors))
    while len(sensors) < seq_len:
        sensors = [dict(sensors[0])] + sensors
    sensors = sensors[-seq_len:]

    rows = []
    for i, s in enumerate(sensors):
        # Padded prefix steps: no detection attribution (avoids dumping history into step 0)
        if i < pad_count:
            window = []
        elif i == 0:
            t_end = _parse_ts(s["received_at"])
            window = [d for d in detections if _parse_ts(d["received_at"]) <= t_end]
        else:
            t_start = _parse_ts(sensors[i - 1]["received_at"])
            t_end = _parse_ts(s["received_at"])
            if t_start == t_end:
                window = []
            else:
                window = [
                    d
                    for d in detections
                    if t_start < _parse_ts(d["received_at"]) <= t_end
                ]

        no_helmet = sum(1 for d in window if d["violation_type"] == "no_helmet")
        no_vest = sum(1 for d in window if d["violation_type"] == "no_vest")
        proximity = sum(1 for d in window if d["violation_type"] == "proximity")
        fall = 1.0 if any(d["violation_type"] == "fall" for d in window) else 0.0

        rows.append(
            [
                float(s.get("gas_raw", DEFAULT_GAS)),
                float(s.get("temperature_c", DEFAULT_TEMP)),
                float(s.get("humidity_pct", DEFAULT_HUMIDITY)),
                float(no_helmet),
                float(no_vest),
                float(proximity),
                float(fall),
            ]
        )

    arr = np.asarray(rows, dtype=np.float32)
    assert arr.shape == (seq_len, N_FEATURES), arr.shape
    return arr


def score_once() -> float:
    detections = fetch_json("/detections/recent", {"limit": 50})
    try:
        sensors = fetch_json("/sensors/recent", {"limit": SEQ_LEN})
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            # Endpoint missing or empty — fall back to latest only
            try:
                latest = fetch_json("/sensors/latest")
                sensors = [latest] if latest else []
            except requests.HTTPError:
                sensors = []
        else:
            raise

    if not isinstance(detections, list):
        detections = []
    if not isinstance(sensors, list):
        sensors = [sensors] if sensors else []

    seq = build_sequence(sensors, detections, SEQ_LEN)
    model = load_model()
    risk = predict_risk(model, seq)

    print("=" * 50)
    print(f"Sensors used : {len(sensors)} (padded to {SEQ_LEN} steps if needed)")
    print(f"Detections   : {len(detections)}")
    print(f"Sequence shape: {seq.shape}  (SEQ_LEN x N_FEATURES)")
    print("Last timestep features [gas, temp, hum, no_helm, no_vest, prox, fall]:")
    print(" ", seq[-1].tolist())
    print(f"\nRisk score   : {risk:.4f}")
    if risk > 0.7:
        print("Status       : ALERT (risk > 0.7)")
    else:
        print("Status       : OK")
    print("=" * 50)
    return risk


if __name__ == "__main__":
    try:
        score_once()
    except requests.RequestException as exc:
        print(f"Backend request failed: {exc}", file=sys.stderr)
        print("Is uvicorn running on 127.0.0.1:8000?", file=sys.stderr)
        sys.exit(1)
