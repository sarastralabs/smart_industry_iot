# Proteus Circuit Design for ESP32 Safety System

## 🔌 Component List for Proteus

### **Microcontroller**
- **ESP32-WROOM-32** (Main MCU)
  - Part: ESP32-WROOM-32 or ESP32-DevKit-V1
  - Libraries: ESP32 simulation library from Labcenter

### **Sensors**
1. **MQ-2 Gas Sensor**
   - Part: MQ2 (Gas Sensor Library)
   - Connections: VCC→3.3V, GND→GND, A0→GPIO36(A0)
   - Simulation: Variable resistor to simulate gas concentration

2. **DHT22 Temperature/Humidity**  
   - Part: DHT22 or AM2302
   - Connections: VCC→3.3V, GND→GND, Data→GPIO4
   - Simulation: Temperature and humidity sources

### **Indicators**
1. **LED Indicators**
   - Red LED: GPIO2 + 220Ω resistor
   - Green LED: GPIO15 + 220Ω resistor
   - Part: LED-RED, LED-GREEN

2. **Buzzer**
   - Active Buzzer: GPIO5
   - Part: BUZZER or PIEZO
   - Frequency: 1kHz typical

### **Power Supply**
- **3.3V Regulator**: AMS1117-3.3
- **Input**: 5V from USB or external supply
- **Decoupling**: 100nF + 10μF capacitors

### **Communication**
- **WiFi Module**: Built into ESP32
- **UART**: USB-to-Serial converter (CH340G/CP2102)

---

## 📋 Proteus Schematic Instructions

### **1. Place Components**
```
- ESP32-WROOM-32 (IC1)
- MQ-2 Gas Sensor (U2) 
- DHT22 Sensor (U3)
- Red LED (D1) + R1 (220Ω)
- Green LED (D2) + R2 (220Ω)  
- Buzzer (BZ1)
- Power Supply (3.3V regulator)
```

### **2. Wiring Connections**

**Power Rails:**
```
VCC (3.3V) ──┬── ESP32 VDD
             ├── MQ-2 VCC
             ├── DHT22 VCC  
             └── LED Anodes (through resistors)

GND ─────────┬── ESP32 GND
             ├── MQ-2 GND
             ├── DHT22 GND
             ├── LED Cathodes
             └── Buzzer (-)
```

**Signal Connections:**
```
ESP32 GPIO4  ──── DHT22 Data Pin
ESP32 A0     ──── MQ-2 Analog Output
ESP32 GPIO2  ──── Red LED (through 220Ω)
ESP32 GPIO15 ──── Green LED (through 220Ω)
ESP32 GPIO5  ──── Buzzer (+)
```

### **3. Simulation Setup**

**Gas Sensor Simulation:**
- Right-click MQ-2 → Edit Properties
- Set "Gas Concentration" as variable (0-1000 ppm)
- Link to potentiometer for interactive control

**Temperature/Humidity Simulation:**  
- Right-click DHT22 → Edit Properties
- Set Temperature: -40 to +80°C  
- Set Humidity: 0-100% RH
- Enable "Simulate Environmental Conditions"

**WiFi Simulation:**
- Add Virtual Terminal for serial communication
- Use TCP/IP simulation blocks if available
- Or simulate with UART data transmission

---

## 🎮 Interactive Simulation Features

### **Real-time Control**
1. **Gas Level Slider**: 0-1000 ppm gas concentration
2. **Temperature Knob**: 20-50°C ambient temperature  
3. **Humidity Dial**: 30-90% relative humidity
4. **Network Status**: WiFi connection indicator

### **Visual Feedback**
1. **LED Status**:
   - Green: Normal operation (risk < 0.3)
   - Red: Danger detected (risk > 0.7)
   - Blinking: Communication errors

2. **Buzzer Patterns**:
   - Single beep: System startup
   - Rapid beeps: Alert condition
   - Continuous tone: Emergency

### **Data Monitoring**
1. **Serial Terminal**: Real-time sensor readings
2. **Oscilloscope**: Analog sensor waveforms  
3. **Logic Analyzer**: Digital communication signals
4. **Virtual Instruments**: Voltage/current meters

---

## ⚙️ Proteus Project Settings

### **Simulation Parameters**
```ini
# Microcontroller Settings
MCU_FREQ = 240MHz
FLASH_SIZE = 4MB  
RAM_SIZE = 520KB
WIFI_ENABLE = True

# Sensor Settings  
GAS_SENSOR_RANGE = 0-1000ppm
TEMP_RANGE = -40 to +125°C
HUMIDITY_RANGE = 0-100%RH
ADC_RESOLUTION = 12-bit (0-4095)

# Communication
UART_BAUD = 115200
WIFI_STANDARD = 802.11 b/g/n
MQTT_ENABLE = True
```

### **Advanced Features**
1. **Mixed-Mode Simulation**: Analog + Digital
2. **Real-time Analysis**: Live signal probing
3. **Environmental Modeling**: Temperature effects
4. **Network Simulation**: TCP/IP stack modeling

---

## 📊 Proteus vs Other Simulators

| Feature | Proteus | Wokwi | PlatformIO |
|---|---|---|---|
| **Circuit Design** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐ |
| **Code Debugging** | ⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Sensor Accuracy** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐ |
| **Ease of Use** | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Free Access** | ❌ | ✅ | ✅ |
| **Professional** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐ |

---

## 🔄 Integration Workflow

### **1. Design Phase**
- Create schematic in Proteus
- Verify component connections
- Run basic circuit simulation

### **2. Code Development**  
- Write Arduino code in IDE
- Compile and generate HEX file
- Load firmware into Proteus MCU

### **3. Simulation Testing**
- Run full system simulation
- Test all sensor scenarios
- Validate communication protocols

### **4. Hardware Validation**
- Build physical prototype
- Compare simulation vs reality
- Calibrate sensor models

---

**This gives you professional-grade hardware simulation like real engineering teams use!** 🏭⚡