"""
Sensor simulator -- stands in for the real ESP32 until hardware arrives.

Publishes the exact same JSON shape the real esp32_safety_node.ino firmware
sends. Prefers MQTT (same topic as the ESP32). If the broker isn't running,
use --http to POST to the backend instead — same DB + LSTM path.

Install: pip install paho-mqtt requests

Usage:
  python simulate_sensors.py --http
  python simulate_sensors.py --http --scenario risky
  python simulate_sensors.py                  # MQTT (needs Mosquitto on :1883)
  python simulate_sensors.py --scenario risky
"""

from __future__ import annotations

import argparse
import json
import random
import time

import requests

MQTT_BROKER_HOST = "127.0.0.1"
MQTT_BROKER_PORT = 1883
TOPIC_SENSOR_DATA = "factory/sensors/node1"
TOPIC_ALERT = "factory/alerts/node1"
BACKEND_SENSORS_URL = "http://127.0.0.1:8000/sensors"

PUBLISH_INTERVAL_SEC = 5


def normal_reading(step):
    gas = int(300 + random.uniform(-30, 30))
    temperature = round(28 + random.uniform(-2, 2), 1)
    humidity = round(55 + random.uniform(-5, 5), 1)
    return gas, temperature, humidity


def risky_reading(step):
    # Gas and temperature climb steadily — should push LSTM risk toward alert
    gas = int(min(300 + step * 25, 950))
    temperature = round(min(28 + step * 0.8, 48), 1)
    humidity = round(55 + random.uniform(-5, 5), 1)
    return gas, temperature, humidity


def build_payload(node_id: str, step: int, reading_fn):
    gas, temperature, humidity = reading_fn(step)
    return {
        "node_id": node_id,
        "gas_raw": gas,
        "temperature_c": temperature,
        "humidity_pct": humidity,
        "timestamp_ms": int(time.time() * 1000),
    }


def run_http(args, reading_fn):
    print(f"HTTP mode → {BACKEND_SENSORS_URL}")
    print(f"Simulating '{args.scenario}' sensor scenario. Ctrl+C to stop.\n")
    step = 0
    try:
        while True:
            payload = build_payload(args.node_id, step, reading_fn)
            r = requests.post(BACKEND_SENSORS_URL, json=payload, timeout=5)
            r.raise_for_status()
            print(f"Posted: {payload}")
            step += 1
            time.sleep(PUBLISH_INTERVAL_SEC)
    except KeyboardInterrupt:
        print("\nStopped.")
    except requests.RequestException as exc:
        print(f"\nBackend POST failed: {exc}")
        print("Is uvicorn running on 127.0.0.1:8000?")


def run_mqtt(args, reading_fn):
    import paho.mqtt.client as mqtt

    def on_connect(client, userdata, flags, rc, properties=None):
        print(f"Connected to MQTT broker (rc={rc})")
        client.subscribe(TOPIC_ALERT)

    def on_message(client, userdata, msg):
        print(f"[ALERT RECEIVED] topic={msg.topic} payload={msg.payload.decode()}")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="sensor-simulator")
    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect(MQTT_BROKER_HOST, MQTT_BROKER_PORT, keepalive=60)
    except Exception as exc:
        raise SystemExit(
            f"MQTT connect failed ({exc}).\n"
            f"Install/start Mosquitto, or run without a broker:\n"
            f"  python simulate_sensors.py --http --scenario {args.scenario}"
        ) from exc

    client.loop_start()
    print(f"Simulating '{args.scenario}' sensor scenario. Ctrl+C to stop.\n")
    step = 0
    try:
        while True:
            payload = build_payload(args.node_id, step, reading_fn)
            client.publish(TOPIC_SENSOR_DATA, json.dumps(payload))
            print(f"Published: {payload}")
            step += 1
            time.sleep(PUBLISH_INTERVAL_SEC)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        client.loop_stop()
        client.disconnect()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=["normal", "risky"], default="normal")
    parser.add_argument("--node_id", default="node1")
    parser.add_argument(
        "--http",
        action="store_true",
        help="POST to backend /sensors instead of MQTT (no Mosquitto needed)",
    )
    args, _unknown = parser.parse_known_args()

    reading_fn = risky_reading if args.scenario == "risky" else normal_reading
    if args.http:
        run_http(args, reading_fn)
    else:
        run_mqtt(args, reading_fn)


if __name__ == "__main__":
    main()
