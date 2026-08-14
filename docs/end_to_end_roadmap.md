# End-to-End Project Roadmap

Smart Industrial Worker Safety Hazard Detection System — 5-week build plan

Team: 4 people. Track A = Vision, Track B = Hardware/IoT, Track C = Backend, Track D = Dashboard.

---

## STAGE 0 — Setup (Day 0, before anything else)

1. Create a private GitHub repo, shared by all 4
2. Folder structure: `/vision`, `/iot`, `/backend`, `/dashboard`
3. Install: Python 3.10+, Arduino IDE (or PlatformIO), Node.js (for dashboard)
4. Order hardware today (see hardware list below) — longest lead time item, don't delay this

---

## STAGE 1 — Hardware (Track B)

1. Wire ESP32 + MQ-2 gas sensor + DHT11 on breadboard
2. Flash the firmware (already written — `esp32_safety_node.ino`) after filling in WiFi credentials and MQTT broker IP
3. Confirm sensor readings print correctly over Serial Monitor
4. Wire buzzer + LED, confirm they fire on a test MQTT "ALERT" message
5. Install Mosquitto MQTT broker on the laptop that will run the backend
6. Confirm ESP32 successfully publishes JSON sensor data to the broker

**Data format this stage produces** (everything downstream depends on this shape):
```json
{"node_id":"node1","gas_raw":1024,"temperature_c":29.5,"humidity_pct":65.0,"timestamp_ms":123456}
```

---

## STAGE 2 — Backend (Track C)

1. Scaffold a FastAPI project
2. Design DB schema (SQLite): `detections` table, `sensor_readings` table, `alerts` table
3. Write an MQTT subscriber that listens to the sensor topic and writes readings into `sensor_readings`
4. Build REST endpoints:
   - `GET /sensors/latest`
   - `GET /detections/recent`
   - `GET /alerts`
   - `POST /detections` (for the vision pipeline to push detection events into)
5. Add a simple risk-check function: when new data comes in, compare against thresholds and, later, the LSTM output
6. When risk is high, publish an "ALERT" message back to the ESP32's alert topic (closes the loop to the buzzer/LED)

---

## STAGE 3 — Vision (Track A, runs in parallel with Stage 1 & 2)

1. Download the "Construction Site Safety" dataset from Roboflow Universe (YOLOv8 format) — covers Hardhat/NO-Hardhat, Safety Vest/NO-Safety Vest, Person, machinery classes
2. `pip install ultralytics`
3. Run a baseline YOLOv8n training run (even 20-30 epochs first, to confirm the pipeline works)
4. Evaluate — check mAP, tune epochs/hyperparameters
5. Write an inference script that reads a webcam feed and prints detected violations
6. Connect the inference script to the backend: on each detected violation, `POST /detections` with the violation type + confidence

---

## STAGE 4 — Dashboard (Track D)

1. Scaffold a React (or plain HTML/JS + Chart.js) app
2. Build the layout: live video panel, sensor readings chart, alert list, risk gauge — start with mock data
3. Once Stage 2's endpoints are live, swap mock data for real API calls (`GET /sensors/latest`, `GET /alerts`, etc.)
4. Get the sensor chart and alert list updating live (poll every few seconds, or use WebSockets if time allows)
5. Add color-coded risk levels (green/yellow/red) for quick visual read

---

## STAGE 5 — Risk Prediction Model (depends on Stage 2 + 3 both producing data)

1. Once detections + sensor readings are both flowing into the backend, export a combined time-series dataset (sensor values + detection counts, per time window)
2. If real accumulated data is thin, pad with synthetic sequences (simple rule-based generation: rising gas + repeated proximity violations = higher synthetic risk label) — state this openly in the report, it's standard for a prototype
3. Build and train a small LSTM/GRU (2 layers is enough) that outputs a risk score from a sequence window
4. Wire the trained model into the backend's risk-check function (replacing/augmenting the simple threshold check from Stage 2)
5. Add SHAP on top of the trained model — output a simple bar chart per alert ("gas: 40%, proximity: 35%, fatigue-proxy: 25%") — this is the differentiator, keep it lightweight

---

## STAGE 6 — Integration & Testing (Week 5)

1. Full end-to-end run: person without helmet walks into frame → detection fires → backend logs it → risk model updates → dashboard shows alert → buzzer/LED trigger on ESP32
2. Fix breakage from merging 4 people's code together (budget real time for this, it always takes longer than expected)
3. Test edge cases: bad lighting, sensor disconnection, network drop
4. Record a demo video as backup — live hardware demos fail more often than you'd like at the actual review
5. Write up the implementation chapter: what was built, what was simplified (laptop instead of Pi, synthetic data padding for LSTM, XAI/digital twin/federated learning as future work) — be upfront about all simplifications, this is normal and expected

---

## Hardware shopping list (recap)

| Item | Approx price (Rs) |
|---|---|
| ESP32 dev board | 280-400 |
| MQ-2 gas sensor module | 140-250 |
| DHT11 sensor | 150-250 |
| USB webcam | 500-1,000 |
| Buzzer module | 15-40 |
| LEDs + resistors | ~50 |
| Breadboard | 70-150 |
| Jumper wires | 100-200 |
| USB cable + 5V adapter | 250-400 |

**Total: ~Rs 1,700-3,000**

---

## What's already built (as of now)

- ESP32 firmware (`esp32_safety_node.ino`) — reads MQ-2 + DHT11, publishes JSON over MQTT, listens for alerts, drives buzzer/LED
- Dataset identified: Roboflow "Construction Site Safety" (YOLOv8 format)

## What's next

- FastAPI backend scaffold
- YOLOv8 training script
- Dashboard scaffold
