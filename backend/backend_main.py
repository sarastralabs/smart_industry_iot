"""
Smart Industrial Worker Safety Hazard Detection System — Backend

Run with:
  python -m uvicorn backend_main:app --reload --host 0.0.0.0 --port 8000
"""

import asyncio
import json
import sqlite3
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# fastapi-mqtt is optional — system works fine without an MQTT broker
_MQTT_ENABLED = False
fast_mqtt = None
try:
    from fastapi_mqtt import FastMQTT, MQTTConfig
    _MQTT_ENABLED = True
except ImportError:
    pass

# ---------------- Config ----------------
MQTT_BROKER_HOST = "localhost"
MQTT_BROKER_PORT = 1883
TOPIC_SENSOR_DATA = "factory/sensors/node1"
TOPIC_ALERT = "factory/alerts/node1"

DB_PATH = "safety_system.db"
CAPTURES_DIR = Path(__file__).resolve().parent / "captures"

RISK_SCORE_ALERT_THRESHOLD = 0.7
GAS_ALERT_PPM = 580          # absolute MQ-2 ppm that counts as a spike
GAS_SPIKE_DELTA = 80         # ppm jump vs recent average
ALERT_COOLDOWN_SECONDS = 15  # avoid flooding the dashboard on every 3s POST
RISK_POLL_SECONDS = 15

VISION_DIR = Path(__file__).resolve().parent.parent / "vision"
LSTM_WEIGHTS = VISION_DIR / "risk_lstm.pt"
# -----------------------------------------

if str(VISION_DIR) not in sys.path:
    sys.path.insert(0, str(VISION_DIR))

if _MQTT_ENABLED:
    mqtt_config = MQTTConfig(host=MQTT_BROKER_HOST, port=MQTT_BROKER_PORT)
    fast_mqtt = FastMQTT(config=mqtt_config)

_risk_model = None
_risk_task: Optional[asyncio.Task] = None
_cleanup_task: Optional[asyncio.Task] = None
_last_vision_heartbeat = 0.0
_last_alert_at = 0.0

VISION_ONLINE_SECONDS = 12
SENSOR_ONLINE_SECONDS = 10
DATA_TTL_SECONDS = 180  # drop stored rows after 3 minutes


# ── WebSocket manager ─────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        data = json.dumps(message)
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.remove(ws)


ws_manager = ConnectionManager()


# ── DB ────────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id TEXT,
            gas_raw INTEGER,
            temperature_c REAL,
            humidity_pct REAL,
            received_at TEXT
        );
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            violation_type TEXT,
            confidence REAL,
            received_at TEXT
        );
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reason TEXT,
            risk_score REAL,
            triggered_at TEXT
        );
    """)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(detections)").fetchall()]
    if "image_url" not in cols:
        conn.execute("ALTER TABLE detections ADD COLUMN image_url TEXT")
    conn.commit()
    conn.close()


# ── Pydantic models ───────────────────────────────────────────────────────
class DetectionIn(BaseModel):
    violation_type: str
    confidence: float
    image_url: Optional[str] = None


class SensorIn(BaseModel):
    node_id: str = "node1"
    gas_raw: int
    temperature_c: float
    humidity_pct: float
    timestamp_ms: Optional[int] = None


class SensorReadingOut(BaseModel):
    node_id: str
    gas_raw: int
    temperature_c: float
    humidity_pct: float
    received_at: str


class DetectionOut(BaseModel):
    violation_type: str
    confidence: float
    received_at: str
    image_url: Optional[str] = None


class AlertOut(BaseModel):
    reason: str
    risk_score: float
    triggered_at: str


class RiskOut(BaseModel):
    risk_score: float
    alert: bool
    n_sensors: int
    n_detections: int


class VisionHeartbeatIn(BaseModel):
    camera_index: Optional[int] = None


def _sensors_online() -> bool:
    conn = get_db()
    row = conn.execute(
        "SELECT received_at FROM sensor_readings ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    if row is None:
        return False
    try:
        age = (datetime.utcnow() - datetime.fromisoformat(row["received_at"])).total_seconds()
        return age < SENSOR_ONLINE_SECONDS
    except Exception:
        return False


def _vision_online() -> bool:
    return (time.time() - _last_vision_heartbeat) < VISION_ONLINE_SECONDS


def connection_status() -> dict:
    return {
        "vision_online":  _vision_online(),
        "sensors_online": _sensors_online(),
    }


# ── LSTM helpers ──────────────────────────────────────────────────────────
def load_risk_model():
    global _risk_model
    if _risk_model is not None:
        return _risk_model
    if not LSTM_WEIGHTS.exists():
        print(f"LSTM weights not found at {LSTM_WEIGHTS} — risk scoring disabled")
        return None
    import torch
    from train_risk_lstm import RiskLSTM
    model = RiskLSTM()
    model.load_state_dict(torch.load(LSTM_WEIGHTS, map_location="cpu"))
    model.eval()
    _risk_model = model
    print(f"Loaded LSTM risk model from {LSTM_WEIGHTS}")
    return _risk_model


def _rows_to_dicts(rows):
    return [dict(r) for r in rows]


def compute_risk_score() -> tuple[float, int, int]:
    from live_risk_score import SEQ_LEN, build_sequence
    from train_risk_lstm import predict_risk

    model = load_risk_model()
    if model is None:
        raise RuntimeError("LSTM model not loaded")

    conn = get_db()
    sensors = _rows_to_dicts(conn.execute(
        "SELECT node_id, gas_raw, temperature_c, humidity_pct, received_at "
        "FROM sensor_readings ORDER BY id DESC LIMIT ?", (SEQ_LEN,)
    ).fetchall())
    detections = _rows_to_dicts(conn.execute(
        "SELECT violation_type, confidence, received_at "
        "FROM detections ORDER BY id DESC LIMIT 50"
    ).fetchall())
    conn.close()

    seq = build_sequence(sensors, detections, SEQ_LEN)
    score = float(predict_risk(model, seq))
    return score, len(sensors), len(detections)


def gas_is_elevated(gas_raw: Optional[int]) -> bool:
    """True if this reading is a high ppm level or a sudden jump vs recent air."""
    if gas_raw is None:
        return False
    if gas_raw >= GAS_ALERT_PPM:
        return True
    conn = get_db()
    rows = conn.execute(
        "SELECT gas_raw FROM sensor_readings ORDER BY id DESC LIMIT 6"
    ).fetchall()
    conn.close()
    prior = [r["gas_raw"] for r in rows[1:] if r["gas_raw"] is not None]
    if len(prior) < 3:
        return False
    avg = sum(prior) / len(prior)
    return gas_raw >= avg + GAS_SPIKE_DELTA


async def evaluate_risk_and_maybe_alert(source: str = "periodic", gas_raw: Optional[int] = None):
    score = None
    n_s = 0
    n_d = 0
    try:
        score, n_s, n_d = await asyncio.to_thread(compute_risk_score)
        print(f"LSTM risk={score:.3f} (sensors={n_s}, detections={n_d}, source={source})")
        await ws_manager.broadcast({
            "type": "risk",
            "data": {
                "risk_score":   score,
                "alert":        score > RISK_SCORE_ALERT_THRESHOLD,
                "n_sensors":    n_s,
                "n_detections": n_d,
                "source":       source,
            }
        })
    except Exception as exc:
        print(f"Risk evaluation skipped: {exc}")

    gas_alert = gas_is_elevated(gas_raw)
    risk_alert = score is not None and score > RISK_SCORE_ALERT_THRESHOLD
    should_alert = gas_alert or risk_alert

    if should_alert:
        parts = []
        if gas_alert:
            parts.append(f"gas {gas_raw} ppm")
        if risk_alert:
            parts.append(f"lstm risk {score:.2f}")
        await trigger_alert(
            reason=f"{' + '.join(parts)} ({source})",
            risk_score=float(score or 0.0),
        )

    return {
        "alert":      should_alert,
        "risk_score": score,
        "gas_alert":  gas_alert,
        "n_sensors":  n_s,
        "n_detections": n_d,
    }


async def risk_polling_loop():
    while True:
        await asyncio.sleep(RISK_POLL_SECONDS)
        await evaluate_risk_and_maybe_alert(source="periodic")


# ── Store helpers ─────────────────────────────────────────────────────────
async def store_sensor_reading(data: dict, source: str = "http_sensor"):
    """Shared path for MQTT and POST /sensors — store then broadcast."""
    received_at = datetime.utcnow().isoformat()
    conn = get_db()
    conn.execute(
        "INSERT INTO sensor_readings (node_id, gas_raw, temperature_c, humidity_pct, received_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            data.get("node_id", "node1"),
            data.get("gas_raw"),
            data.get("temperature_c"),
            data.get("humidity_pct"),
            received_at,
        ),
    )
    conn.commit()
    conn.close()

    await ws_manager.broadcast({
        "type": "sensor",
        "data": {
            "node_id":       data.get("node_id", "node1"),
            "gas_raw":       data.get("gas_raw"),
            "temperature_c": data.get("temperature_c"),
            "humidity_pct":  data.get("humidity_pct"),
            "received_at":   received_at,
        }
    })
    return await evaluate_risk_and_maybe_alert(source=source, gas_raw=data.get("gas_raw"))


async def trigger_alert(reason: str, risk_score: float):
    global _last_alert_at
    now = time.time()
    if now - _last_alert_at < ALERT_COOLDOWN_SECONDS:
        return
    _last_alert_at = now
    conn = get_db()
    conn.execute(
        "INSERT INTO alerts (reason, risk_score, triggered_at) VALUES (?, ?, ?)",
        (reason, risk_score, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()

    if fast_mqtt is not None:
        try:
            fast_mqtt.publish(TOPIC_ALERT, "ALERT")
        except Exception as exc:
            print(f"ALERT stored but MQTT publish skipped: {exc}")

    print(f"ALERT triggered: {reason} (risk={risk_score})")
    await ws_manager.broadcast({
        "type": "alert",
        "data": {
            "reason":       reason,
            "risk_score":   risk_score,
            "triggered_at": datetime.utcnow().isoformat(),
        }
    })


def _purge_old_data() -> int:
    cutoff = (datetime.utcnow() - timedelta(seconds=DATA_TTL_SECONDS)).isoformat()
    conn = get_db()
    images = [
        r["image_url"]
        for r in conn.execute(
            "SELECT image_url FROM detections WHERE received_at < ? AND image_url IS NOT NULL",
            (cutoff,),
        ).fetchall()
    ]
    cur = conn.cursor()
    cur.execute("DELETE FROM sensor_readings WHERE received_at < ?", (cutoff,))
    n_sensors = cur.rowcount
    cur.execute("DELETE FROM detections WHERE received_at < ?", (cutoff,))
    n_dets = cur.rowcount
    cur.execute("DELETE FROM alerts WHERE triggered_at < ?", (cutoff,))
    n_alerts = cur.rowcount
    conn.commit()
    conn.close()

    removed = 0
    for url in images:
        name = Path(str(url)).name
        path = CAPTURES_DIR / name
        try:
            if path.is_file():
                path.unlink()
                removed += 1
        except OSError:
            pass

    # leftover files older than TTL
    try:
        now = time.time()
        for f in CAPTURES_DIR.glob("*.jpg"):
            if now - f.stat().st_mtime > DATA_TTL_SECONDS:
                f.unlink(missing_ok=True)
    except OSError:
        pass

    total = n_sensors + n_dets + n_alerts
    if total:
        print(
            f"TTL cleanup: deleted sensors={n_sensors}, detections={n_dets}, "
            f"alerts={n_alerts}, snapshots={removed} (older than {DATA_TTL_SECONDS}s)"
        )
    return total


async def data_ttl_loop():
    while True:
        await asyncio.sleep(15)
        try:
            deleted = await asyncio.to_thread(_purge_old_data)
            if deleted:
                await ws_manager.broadcast({
                    "type": "cleanup",
                    "data": {"older_than_seconds": DATA_TTL_SECONDS},
                })
        except Exception as exc:
            print(f"TTL cleanup skipped: {exc}")


# ── App lifecycle ─────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _risk_task, _cleanup_task
    init_db()
    load_risk_model()
    app.state.mqtt_ready = False

    if fast_mqtt is not None:
        try:
            await fast_mqtt.mqtt_startup()
            app.state.mqtt_ready = True
            print("MQTT connected")
        except Exception as exc:
            print(f"MQTT unavailable ({exc}); running without MQTT")
    else:
        print("MQTT disabled — HTTP-only mode")

    _risk_task = asyncio.create_task(risk_polling_loop())
    _cleanup_task = asyncio.create_task(data_ttl_loop())
    yield

    for task in (_risk_task, _cleanup_task):
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    if getattr(app.state, "mqtt_ready", False) and fast_mqtt is not None:
        try:
            await fast_mqtt.mqtt_shutdown()
        except Exception:
            pass


app = FastAPI(title="Safety System Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/captures", StaticFiles(directory=str(CAPTURES_DIR)), name="captures")


# ── MQTT handlers (only when MQTT is available) ───────────────────────────
if fast_mqtt is not None:
    @fast_mqtt.on_connect()
    def on_mqtt_connect(client, flags, rc, properties):
        client.subscribe(TOPIC_SENSOR_DATA)
        print(f"MQTT subscribed to {TOPIC_SENSOR_DATA}")

    @fast_mqtt.on_message()
    async def on_mqtt_message(client, topic, payload, qos, properties):
        if topic != TOPIC_SENSOR_DATA:
            return
        try:
            data = json.loads(payload.decode())
        except (json.JSONDecodeError, UnicodeDecodeError):
            print("Failed to parse MQTT payload:", payload)
            return
        await store_sensor_reading(data, source="mqtt_sensor")


# ── REST endpoints ────────────────────────────────────────────────────────
@app.get("/")
async def root():
    return {"status": "ok", "service": "safety-system-backend"}


@app.post("/vision/heartbeat")
async def vision_heartbeat(body: VisionHeartbeatIn = VisionHeartbeatIn()):
    global _last_vision_heartbeat
    _last_vision_heartbeat = time.time()
    await ws_manager.broadcast({"type": "status", "data": connection_status()})
    return {"status": "ok"}


@app.post("/sensors")
async def post_sensor(reading: SensorIn):
    result = await store_sensor_reading(reading.model_dump(), source="http_sensor") or {}
    return {
        "status":     "stored",
        "alert":      bool(result.get("alert")),
        "gas_alert":  bool(result.get("gas_alert")),
        "risk_score": result.get("risk_score"),
    }


@app.post("/detections")
async def post_detection(detection: DetectionIn):
    received_at = datetime.utcnow().isoformat()
    conn = get_db()
    conn.execute(
        "INSERT INTO detections (violation_type, confidence, received_at, image_url) VALUES (?, ?, ?, ?)",
        (detection.violation_type, detection.confidence, received_at, detection.image_url),
    )
    conn.commit()
    conn.close()

    await ws_manager.broadcast({
        "type": "detection",
        "data": {
            "violation_type": detection.violation_type,
            "confidence":     detection.confidence,
            "received_at":    received_at,
            "image_url":      detection.image_url,
        }
    })

    if detection.violation_type == "fall" and detection.confidence > 0.5:
        await evaluate_risk_and_maybe_alert(source="fall_detection")

    return {"status": "stored"}


@app.get("/sensors/latest", response_model=Optional[SensorReadingOut])
async def get_latest_sensor_reading():
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="No sensor readings yet")
    return dict(row)


@app.get("/sensors/recent", response_model=list[SensorReadingOut])
async def get_recent_sensor_readings(limit: int = 10):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/detections/recent", response_model=list[DetectionOut])
async def get_recent_detections(limit: int = 20):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM detections ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/alerts", response_model=list[AlertOut])
async def get_alerts(limit: int = 20):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/risk/latest", response_model=RiskOut)
async def get_latest_risk():
    try:
        score, n_s, n_d = await asyncio.to_thread(compute_risk_score)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return RiskOut(
        risk_score=score,
        alert=score > RISK_SCORE_ALERT_THRESHOLD,
        n_sensors=n_s,
        n_detections=n_d,
    )


@app.post("/admin/clear")
async def admin_clear():
    conn = get_db()
    conn.executescript("""
        DELETE FROM sensor_readings;
        DELETE FROM detections;
        DELETE FROM alerts;
    """)
    conn.commit()
    conn.close()
    return {"status": "cleared"}


# ── WebSocket ─────────────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        conn = get_db()
        latest_sensor = conn.execute(
            "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 1"
        ).fetchone()
        conn.close()

        await websocket.send_text(json.dumps({
            "type": "snapshot",
            "data": {
                "sensor":         dict(latest_sensor) if latest_sensor else None,
                "alerts":         [],
                "detections":     [],
                **connection_status(),
            }
        }))

        while True:
            await asyncio.sleep(5)
            try:
                await websocket.send_text(json.dumps({
                    "type": "status",
                    "data": connection_status(),
                }))
            except Exception:
                break

    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket)
