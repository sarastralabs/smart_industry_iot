# ESP32 Sensor Node — Connection Diagram

Firmware: `hardware/esp32_firmware/esp32_firmware.ino`

**Board:** ESP32-WROOM-32 (38-pin NodeMCU style)  
**Power:** USB to the ESP32. Breadboard **+5V** from `VIN`, **3.3V** from `3V3`, **GND** common.

---

## Pin map

| Part | ESP32 pin | Breadboard notes |
|------|-----------|------------------|
| MQ-2 **A0** (analog) | **GPIO36** (labeled **VP**) | Module **VCC → VIN (5V)**, **GND → GND** |
| DHT11 **DATA** | **GPIO4** | Module **VCC → 3V3**, **GND → GND**. Onboard pull-up is fine; if bare DHT11, add **4.7k–10kΩ** from DATA to 3V3 |
| Active buzzer **+** | **GPIO5** | **− → GND** |
| Red LED anode | **GPIO2** via **220Ω** | Cathode → GND |
| Green LED anode | **GPIO15** via **220Ω** | Cathode → GND |

Do **not** use GPIO36 for a digital output. It is input-only (ADC).

---

## Whole-system flow

```mermaid
flowchart LR
  phone[Phone DroidCam]
  pc[PC: python run.py]
  dash[Browser localhost:3000]
  esp[ESP32 breadboard]

  phone -->|virtual webcam| pc
  esp -->|WiFi HTTP POST /sensors| pc
  pc --> dash
```

---

## Breadboard wiring

```mermaid
flowchart TB
  subgraph power [Power rails]
    VIN["ESP32 VIN = +5V rail"]
    V33["ESP32 3V3 = +3.3V rail"]
    GND["ESP32 GND = GND rail"]
  end

  subgraph mq2 [MQ-2 gas module]
    MQVCC[VCC]
    MQGND[GND]
    MQA0[A0]
  end

  subgraph dht [DHT11 module]
    DVCC[VCC]
    DDATA[DATA]
    DGND[GND]
  end

  subgraph out [Outputs]
    BUZ["Active buzzer +"]
    RLED["Red LED anode"]
    GLED["Green LED anode"]
    R220["220Ω"]
    G220["220Ω"]
  end

  VIN --> MQVCC
  V33 --> DVCC
  GND --> MQGND
  GND --> DGND
  GND --> BUZminus["Buzzer −"]
  GND --> Rcathode["Red LED cathode"]
  GND --> Gcathode["Green LED cathode"]

  MQA0 --> GPIO36["GPIO36 / VP"]
  DDATA --> GPIO4["GPIO4"]
  BUZ --> GPIO5["GPIO5"]
  GPIO2["GPIO2"] --> R220 --> RLED
  GPIO15["GPIO15"] --> G220 --> GLED
```

---

## ASCII breadboard (top view)

```
                    USB ──► ESP32-WROOM-32 (NodeMCU 38-pin)
                    ┌─────────────────────────┐
                    │  EN                 VIN │──── +5V rail
                    │  VP / GPIO36        3V3 │──── +3.3V rail
                    │  GPIO4              GND │──── GND rail
                    │  GPIO5                  │
                    │  GPIO2                  │
                    │  GPIO15                 │
                    └─────────────────────────┘
                           │    │    │    │
                           │    │    │    └──────────┐
                           │    │    └─────────┐     │
                           │    └────────┐     │     │
                           │             │     │     │
         MQ-2              DHT11         │     │     │
      ┌────────┐        ┌────────┐       │     │     │
      │ VCC ───│── 5V   │ VCC ───│─ 3.3V │     │     │
      │ GND ───│── GND  │ GND ───│─ GND  │     │     │
      │ A0  ───│── VP   │ DATA ──│─ GPIO4│     │     │
      │ D0     │ (n.c.) └────────┘       │     │     │
      └────────┘                         │     │     │
                                         │     │     │
                              Active     │     │     │
                              buzzer     │     │     │
                              + ─────────┘     │     │
                              − ── GND         │     │
                                               │     │
                         GPIO2 ── 220Ω ──►|── GND    │   Red LED  (long leg = anode)
                         GPIO15 ─ 220Ω ──►|── GND        Green LED
```

LED: **long leg (anode)** toward the resistor / GPIO. **Short leg (cathode)** to GND.

---

## Parts list

| Qty | Item |
|-----|------|
| 1 | ESP32-WROOM-32 (38-pin) |
| 1 | Breadboard + jumper wires |
| 1 | MQ-2 gas sensor **module** |
| 1 | DHT11 **module** (or DHT22 — then set `DHT_TYPE` to `DHT22` in firmware) |
| 1 | Active buzzer |
| 1 | Red LED |
| 1 | Green LED |
| 2 | 220Ω resistors (LED current limit) |
| 1 | USB cable (power + Serial / upload) |

---

## Behaviour

| Signal | Meaning |
|--------|---------|
| Green LED on | Wi‑Fi connected, node healthy |
| Red LED + buzzer | Backend returned an alert (`risk` high) |
| Serial 115200 | Boot log and each sensor POST |

---

## Notes

1. **Common GND** — ESP32 GND, both sensors, both LEDs, and buzzer must share the same ground.
2. **MQ-2 analog** — ESP32 ADC max is **3.3V**. If your module’s A0 can go to 5V, use a module marked 3.3V-safe or a divider (two resistors) on A0.
3. **Passive vs active buzzer** — firmware uses `digitalWrite HIGH/LOW`. Use an **active** buzzer (2 pins, beeps on HIGH).
4. After wiring, set `BACKEND_IP` to this PC’s IPv4 (`ipconfig`) and upload the firmware.
