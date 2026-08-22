# Setup Guide — New PC

How to run the Smart Industry IoT Safety System on a fresh Windows machine.

Real hardware mode:

- **ESP32** posts gas / temperature / humidity to the backend
- **DroidCam** (phone camera) feeds YOLO for PPE detection (no helmet, no vest, no mask, fall)
- Dashboard at **http://localhost:3000**

---

## 1. Software to install

| Tool | Notes |
|------|--------|
| [Python 3.12](https://www.python.org/downloads/) | Tick **Add Python to PATH** during install |
| [Node.js 18+](https://nodejs.org/) | LTS is fine |
| [Git](https://git-scm.com/) | Optional if you copy the folder instead of cloning |
| [Arduino IDE](https://www.arduino.cc/en/software) | Only needed to flash the ESP32 |

---

## 2. Copy the project

Copy the whole `smart_industry_iot` folder to the new PC, for example:

```
D:\Projects\smart_industry_iot
```

Also copy these model files (YOLO will not run without them):

- `vision\runs\detect\safety_detection\ppe_fall_run1-4\weights\best.pt`
- `vision\risk_lstm.pt`
- `vision\yolo26n.pt` (fallback)

---

## 3. Python packages

Open **PowerShell** in the project folder:

```powershell
cd D:\Projects\smart_industry_iot
python -m pip install -r requirements.txt
python -m pip install opencv-python ultralytics Pillow cv2-enumerate-cameras
```

The first `torch` / `ultralytics` install can take several minutes.

---

## 4. Frontend (one time)

```powershell
cd D:\Projects\smart_industry_iot\frontend
npm install
cd ..
```

`python run.py` will also run `npm install` if `frontend\node_modules` is missing.

---

## 5. DroidCam (phone camera)

**Phone (Android)**  
https://play.google.com/store/apps/details?id=com.dev47apps.obsdroidcam

**iPhone**  
https://apps.apple.com/us/app/droidcam-webcam-obs-camera/id1510258102

**PC (Windows 10/11)**  
https://droidcam.app/windows/

Then:

1. Open DroidCam on the phone.
2. Open **DroidCam Client** on the PC.
3. Add the phone (same Wi‑Fi, or USB).
4. You should see the live phone picture in the client (~30 FPS).

Do **not** use `http://127.0.0.1:4747` — that URL is only the old Classic client. This project opens the **DroidCam Video** virtual webcam.

---

## 6. ESP32 (sensors)

Edit `hardware\esp32_firmware\esp32_firmware.ino` and set:

| Define | What to put |
|--------|-------------|
| `WIFI_SSID` | Your Wi‑Fi name |
| `WIFI_PASSWORD` | Your Wi‑Fi password |
| `BACKEND_IP` | **This PC’s IPv4 address** (not `127.0.0.1`) |
| `BACKEND_PORT` | `8000` (leave as-is) |

Find the PC IP:

```powershell
ipconfig
```

Use the `IPv4 Address` (example: `192.168.1.20`). The phone, ESP32, and PC must be on the **same Wi‑Fi**.

In Arduino IDE:

1. Boards Manager → install **esp32** by Espressif.
2. Install libraries: **ArduinoJson**, **DHT sensor library**.
3. Board: **ESP32 Dev Module**.
4. Upload `hardware\esp32_firmware\esp32_firmware.ino`.

**Wiring (ESP32-WROOM-32):**

| Device | GPIO |
|--------|------|
| MQ-2 gas (analog) | 36 (VP) |
| DHT11 temp/humidity | 4 |
| Buzzer | 5 |
| Red LED | 2 |
| Green LED | 15 |

Windows Firewall: allow **Python** on port **8000** (Private network), or ESP32 posts will fail.

---

## 7. Run the system

Keep DroidCam connected, then:

```powershell
cd D:\Projects\smart_industry_iot
python run.py
```

| URL | What |
|-----|------|
| http://localhost:3000 | Dashboard |
| http://localhost:8000/docs | Backend API |

You want logs like:

- `Using DroidCam: DroidCam Video`
- `Camera FPS: …`
- Header **Vision** green

**Ctrl+C** stops everything.

Optional flags:

```powershell
python run.py --no-browser    # don't auto-open the dashboard
python run.py --no-vision     # backend + dashboard only (no camera)
python run.py --skip-train    # skip LSTM check if risk_lstm.pt already exists
python run.py --conf 0.5      # YOLO confidence threshold
```

---

## 8. What you should see

| Check | Meaning |
|-------|---------|
| Header **API** green | Backend is up |
| **Vision** green | DroidCam is feeding YOLO |
| **Sensors** green | ESP32 is posting gas / temp / humidity |
| **Violations** (right column) | No helmet / vest / mask / fall + snapshot thumbnail |

Click a thumbnail in **Violations** to open the full annotated snapshot. Snapshots are saved in `backend\captures\`.

Sensor readings, detections, alerts, and snapshots are deleted after **3 minutes**.

---

## Troubleshooting

**Port 8000 or 3000 already in use**  
`run.py` tries to stop leftover processes. If it still fails, close old terminals and run again.

**No camera / Vision stays grey**  
The DroidCam Client window must show the live phone picture (not green/black). Wait for `Camera FPS` in the terminal. Vision turning green does **not** require a PPE violation.

**No gas / temperature / humidity on the dashboard**  
Wrong `BACKEND_IP` in firmware, ESP32 on a different Wi‑Fi, or Windows Firewall blocking port 8000.

**`No YOLO weights found`**  
Copy `best.pt` to:

`vision\runs\detect\safety_detection\ppe_fall_run1-4\weights\best.pt`

**OpenCV cannot open DroidCam by name**  
This project lists Windows cameras and opens **DroidCam Video** (or **DroidCam Source 3**) by index. The laptop **Integrated Camera** is ignored.
