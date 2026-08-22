# 🏭 Smart Industry IoT Safety System

A comprehensive AI-powered safety monitoring system that combines computer vision, IoT sensors, and machine learning to detect and predict workplace hazards in real-time.

## 🌟 Features

- **Real-time PPE Detection**: Computer vision monitoring for helmets, safety vests, and other protective equipment
- **Environmental Monitoring**: Gas, temperature, and humidity sensors with MQTT communication
- **AI Risk Prediction**: LSTM-based model that predicts safety risks by analyzing sensor data and violation patterns
- **Modern Web Dashboard**: Next.js-powered real-time monitoring interface with live charts and alerts
- **Real hardware**: ESP32 sensors + DroidCam phone camera

## 🚀 Quick Start

### 1. Prerequisites

- **Python 3.8+**
- **Node.js 18+**
- **Git** (to clone the repository)
- **DroidCam** (phone as webcam) + optional ESP32 sensors

### 2. Installation & Setup

```bash
# Clone the repository (if not already done)
git clone <repository-url>
cd smart_industry_iot

# Install Python dependencies
pip install -r requirements.txt

# Install Node.js dependencies (one-time)
cd frontend
npm install
cd ..
```

### 3. Start the System

```bash
# Start backend + DroidCam vision + dashboard
python run.py

# Skip LSTM training check if risk_lstm.pt already exists
python run.py --skip-train
```

Full new-PC walkthrough: **[SETUP.md](SETUP.md)**

### 4. Access the Dashboard

Once started, open your browser to:

- **🌐 Next.js Dashboard**: http://localhost:3000
- **📊 Backend API**: http://localhost:8000
- **📖 API Documentation**: http://localhost:8000/docs

The browser opens automatically. Use `Ctrl+C` to stop everything.

## 📊 System Components

### Backend (FastAPI + SQLite)
- REST API for data collection and serving
- MQTT integration for IoT communication
- LSTM risk scoring engine
- SQLite database for sensor readings, detections, and alerts

### Vision System (YOLOv8)
- Real-time PPE detection via DroidCam
- Helmet / vest / mask / fall classes
- Automatic violation reporting to backend (with snapshots)

### ESP32 Hardware
- MQ-2 gas + DHT11 temp/humidity
- HTTP POST to `/sensors` every 3 seconds
- Firmware: `hardware/esp32_firmware/esp32_firmware.ino`

### Next.js Dashboard
- Real-time sensor data visualization with Recharts
- Live risk assessment gauge
- Alert and detection history
- System status monitoring

## 🔧 Configuration

### Vision Settings

Configure the vision system in `vision/vision_service.py`:

```python
# Detection confidence threshold
CONF_THRESHOLD = 0.5

# Detection interval (seconds)
DETECTION_INTERVAL = 2.0

# Frame processing rate
FRAME_SKIP = 30  # Process every 30th frame
```

### Risk Prediction

Adjust risk thresholds in `backend/backend_main.py`:

```python
# Risk score that triggers alerts
RISK_SCORE_ALERT_THRESHOLD = 0.7

# How often to recalculate risk
RISK_POLL_SECONDS = 15
```

## 🧠 AI Models

### YOLO Vision Model
- **Purpose**: Detects PPE violations and safety hazards
- **Classes**: Helmet, Safety Vest, Fall Detection, Person, Machinery
- **Location**: `vision/yolo26n.pt` or `vision/yolov8s.pt`

### LSTM Risk Model
- **Purpose**: Predicts safety risk from sensor + detection history
- **Features**: Gas level, temperature, humidity, violation counts
- **Location**: `vision/risk_lstm.pt`
- **Training**: Automatically trained on synthetic data during setup

## 📈 Data Flow

```
ESP32 Sensors → MQTT → Backend DB → LSTM → Risk Score → Alert → ESP32 Buzzer/LED
                  ↓
Webcam → YOLOv8 → Detections → Backend API → LSTM (contributes to risk)
                                    ↓
Dashboard ← Backend API (sensors, detections, alerts, risk)
```

## 🐛 Troubleshooting

### Common Issues

**Backend won't start:**
```bash
# Check if port is in use
netstat -an | findstr :8000

# Try different port
python -m uvicorn backend_main:app --port 8001
```

**No camera detected:**
- Open DroidCam Client and confirm the phone picture is visible
- The app uses the **DroidCam Video** virtual webcam (not a laptop camera)

**MQTT connection fails:**
- System automatically falls back to HTTP-only mode
- Install Mosquitto broker or use Docker: `docker run -p 1883:1883 eclipse-mosquitto`

**AI models missing:**
```bash
cd vision
python train_risk_lstm.py  # Regenerate LSTM model
```

### Debug Mode

Enable debug logging:
```bash
# Backend with debug output
cd backend
python -m uvicorn backend_main:app --reload --log-level debug
```

## 🔧 Development

### Project Structure
```
smart_industry_iot/
├── backend/              # FastAPI backend
├── vision/               # YOLO + LSTM
├── hardware/             # ESP32 firmware
├── frontend/             # Next.js dashboard
├── docs/                 # Documentation
├── SETUP.md              # New-PC setup guide
├── run.py                # Single-command launcher
└── requirements.txt      # Python dependencies
```

### Adding New Features

1. **New sensor field**: Update ESP32 firmware + backend `/sensors` + dashboard KPI
2. **New detection class**: Update YOLO model and retrain
3. **Custom risk logic**: Edit LSTM model in `vision/train_risk_lstm.py`

### Testing

```bash
# Test individual components
python -m pytest tests/

# Test API endpoints
curl http://localhost:8000/sensors/latest

# Test risk calculation
cd vision && python live_risk_score.py
```

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📞 Support

For issues and questions:
- Check the troubleshooting section above
- Review system logs in the console output
- Open an issue on the project repository

---

**🏭 Built for industrial safety, powered by AI** 🤖