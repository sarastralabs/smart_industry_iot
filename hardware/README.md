# 🔧 Hardware Simulation Setup

This folder contains real hardware simulation files for the Smart Industry IoT Safety System using **actual microcontroller simulation tools** like Proteus, Wokwi, and PlatformIO.

## 🎯 What's Included

### **Real ESP32 Arduino Code** (`esp32_safety_monitor.ino`)
- Actual C++ code that runs on ESP32 microcontroller
- Real sensor interfaces (MQ-2 gas, DHT22 temp/humidity)
- WiFi + MQTT communication with the backend
- Hardware alert system (LEDs, buzzer)
- Production-ready with error handling and reconnection logic

### **Wokwi Circuit Simulation** (`wokwi/`)
- Online circuit simulator: https://wokwi.com
- Virtual ESP32 with real sensors connected
- Interactive simulation you can run in browser
- No physical hardware needed

### **PlatformIO Project** (`platformio.ini`)
- Professional ESP32 development environment
- Library management and build system
- Hardware debugging capabilities
- VS Code integration

---

## 🚀 Option 1: Wokwi Online Simulation (Easiest)

### 1. Open Wokwi Project
1. Go to https://wokwi.com
2. Click "New Project" → "Arduino ESP32"
3. Replace the default code with `esp32_safety_monitor.ino`
4. Copy `wokwi/diagram.json` to set up the circuit

### 2. Configure WiFi
In the Arduino code, update:
```cpp
const char* WIFI_SSID = "Wokwi-GUEST";     // Use Wokwi's WiFi
const char* WIFI_PASS = "";
const char* BACKEND_URL = "YOUR_BACKEND_IP:8000";
```

### 3. Run Simulation
- Click "Start Simulation" in Wokwi
- Open Serial Monitor to see sensor readings
- Circuit will connect to your backend automatically
- Interact with sensors by clicking on them

### 4. Test Hardware Features
- **Gas Sensor**: Click and drag to change gas levels
- **Temperature**: Click DHT22 to adjust temperature
- **LEDs**: Watch red/green LEDs respond to alerts
- **Buzzer**: Audio alerts when danger detected

---

## 🚀 Option 2: PlatformIO (Advanced)

### 1. Install PlatformIO
```bash
# Install VS Code extension
code --install-extension platformio.platformio-ide

# Or install CLI
pip install platformio
```

### 2. Initialize Project
```bash
cd hardware/
pio project init --board esp32dev
```

### 3. Build & Upload
```bash
# Build firmware
pio run

# Upload to real ESP32 (if connected)
pio run --target upload

# Monitor serial output
pio device monitor
```

---

## 🚀 Option 3: Arduino IDE

### 1. Install Libraries
In Arduino IDE Library Manager, install:
- `PubSubClient` by Nick O'Leary
- `ArduinoJson` by Benoit Blanchon  
- `DHT sensor library` by Adafruit
- `Adafruit Unified Sensor`

### 2. Board Setup
- Board: "ESP32 Dev Module"
- Upload Speed: 921600
- CPU Frequency: 240MHz
- Core Debug Level: Info

### 3. Upload Code
- Connect ESP32 via USB
- Select correct COM port
- Upload `esp32_safety_monitor.ino`

---

## 🔌 Hardware Connections

If using real hardware:

| Component | ESP32 Pin | Notes |
|---|---|---|
| **DHT22 Temp/Humidity** | GPIO 4 | VCC→3.3V, GND→GND |
| **MQ-2 Gas Sensor** | A0 (ADC) | VCC→3.3V, GND→GND |  
| **Red LED** | GPIO 2 | 220Ω resistor to GND |
| **Green LED** | GPIO 15 | 220Ω resistor to GND |
| **Buzzer** | GPIO 5 | Active buzzer, GND→GND |

---

## 📊 Integration with Backend

### Network Configuration
Update these settings in the Arduino code:
```cpp
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";  
const char* MQTT_BROKER = "192.168.1.100";    // Backend IP
const char* BACKEND_URL = "http://192.168.1.100:8000";
```

### Communication Protocols
The ESP32 uses both:
1. **MQTT** (primary): Real-time sensor data publishing
2. **HTTP** (fallback): REST API calls when MQTT fails

### Data Format
Sensor data sent to backend:
```json
{
  "node_id": "ESP32_001",
  "gas_raw": 350,
  "temperature_c": 28.5,
  "humidity_pct": 55.2,
  "timestamp_ms": 1234567890
}
```

---

## 🎮 Simulation Features

### **Realistic Sensor Behavior**
- **MQ-2 Gas**: Responds to "gas leaks" in simulation
- **DHT22**: Temperature/humidity with realistic variations
- **ADC Noise**: Simulated electrical noise on readings

### **Hardware Alerts**  
- **Red LED**: Danger state (risk > 0.7)
- **Green LED**: Normal operation
- **Buzzer**: Alarm pattern on alerts
- **Serial Monitor**: Real-time debugging info

### **Network Resilience**
- **Auto-reconnect**: WiFi and MQTT reconnection
- **Fallback modes**: HTTP when MQTT fails
- **Offline operation**: Continue monitoring without network

---

## 🔧 Customization

### Change Sensor Intervals
```cpp
const unsigned long SENSOR_INTERVAL = 3000;  // 3 seconds
```

### Adjust Gas Sensor Calibration
```cpp
float ppm = 300.0 + (resistance * 15.0);  // Modify conversion formula
```

### Add More Sensors
```cpp
// Example: Add vibration sensor
#define VIBRATION_PIN 12
int vibration = digitalRead(VIBRATION_PIN);
```

---

## 🐛 Troubleshooting

### **"WiFi won't connect"**
- Check SSID/password in code
- Ensure ESP32 is in range
- Try different WiFi network

### **"Sensor readings are NaN"**  
- Check DHT22 connections
- Add delay after dht.begin()
- Verify 3.3V power supply

### **"MQTT connection fails"**
- Verify broker IP address
- Check network firewall settings
- Try HTTP mode as fallback

### **"No serial output"**
- Select correct COM port
- Set baud rate to 115200
- Check USB cable connection

---

This gives you **real hardware simulation** instead of just a Python data generator! 🎯