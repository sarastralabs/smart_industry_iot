/*
  ESP32 Industrial Safety Monitoring System
  
  Hardware:
  - ESP32 DevKit V1
  - MQ-2 Gas sensor (Analog pin A0)
  - DHT22 Temperature/Humidity sensor (Digital pin 4)
  - Buzzer (Digital pin 5)
  - Red LED (Digital pin 2)
  - Green LED (Digital pin 15)
  
  Features:
  - WiFi connection to backend
  - MQTT communication
  - HTTP fallback
  - Real sensor readings
  - Alert handling with buzzer/LEDs
*/

#include <WiFi.h>
#include <PubSubClient.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// ── Hardware Pin Definitions ──────────────────────────────────────
#define DHT_PIN         4    // DHT22 data pin
#define DHT_TYPE        DHT22
#define GAS_SENSOR_PIN  A0   // MQ-2 analog pin
#define BUZZER_PIN      5    // Buzzer control pin
#define LED_RED_PIN     2    // Danger LED (red)
#define LED_GREEN_PIN   15   // Safe LED (green)

// ── Network Configuration ─────────────────────────────────────────
const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* MQTT_BROKER = "192.168.1.100";  // Your backend IP
const int   MQTT_PORT = 1883;
const char* BACKEND_URL = "http://192.168.1.100:8000";

// ── MQTT Topics ───────────────────────────────────────────────────
const char* TOPIC_SENSOR_DATA = "factory/sensors/node1";
const char* TOPIC_ALERTS = "factory/alerts/node1";

// ── System Configuration ──────────────────────────────────────────
const char* NODE_ID = "ESP32_001";
const unsigned long SENSOR_INTERVAL = 3000;  // 3 seconds
const unsigned long WIFI_TIMEOUT = 10000;    // 10 seconds
const unsigned long MQTT_TIMEOUT = 5000;     // 5 seconds

// ── Global Objects ────────────────────────────────────────────────
DHT dht(DHT_PIN, DHT_TYPE);
WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);
HTTPClient httpClient;

// ── System State ──────────────────────────────────────────────────
unsigned long lastSensorReading = 0;
unsigned long lastWiFiCheck = 0;
unsigned long alertStartTime = 0;
bool alertActive = false;
bool mqttConnected = false;
bool wifiConnected = false;

// ── Sensor Calibration ────────────────────────────────────────────
const float GAS_SENSOR_VCC = 3.3;
const float GAS_SENSOR_RL = 10.0;  // kΩ load resistance
const int   GAS_SAMPLES = 10;      // Number of samples to average

struct SensorData {
  float gasRaw;
  float temperatureC;
  float humidityPct;
  unsigned long timestamp;
};

// ══════════════════════════════════════════════════════════════════
// Setup Functions
// ══════════════════════════════════════════════════════════════════

void setup() {
  Serial.begin(115200);
  Serial.println("\n🏭 ESP32 Industrial Safety Monitor Starting...");
  
  // Initialize hardware
  initializePins();
  initializeSensors();
  
  // Connect to network
  connectToWiFi();
  setupMQTT();
  
  Serial.println("✅ System Ready - Starting monitoring loop");
  Serial.println("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
  
  // Initial system test
  systemSelfTest();
}

void initializePins() {
  pinMode(LED_RED_PIN, OUTPUT);
  pinMode(LED_GREEN_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  
  // Set initial states
  digitalWrite(LED_RED_PIN, LOW);
  digitalWrite(LED_GREEN_PIN, HIGH);  // Green = system OK
  digitalWrite(BUZZER_PIN, LOW);
  
  Serial.println("📌 GPIO pins initialized");
}

void initializeSensors() {
  dht.begin();
  delay(2000);  // DHT22 needs time to stabilize
  
  // Test sensor readings
  float temp = dht.readTemperature();
  float humidity = dht.readHumidity();
  
  if (isnan(temp) || isnan(humidity)) {
    Serial.println("⚠️  DHT22 sensor not responding - check connections");
  } else {
    Serial.printf("🌡️  DHT22 OK: %.1f°C, %.1f%%\n", temp, humidity);
  }
  
  // Test gas sensor
  int gasRaw = analogRead(GAS_SENSOR_PIN);
  Serial.printf("💨 MQ-2 Gas Sensor: %d (raw ADC)\n", gasRaw);
}

void connectToWiFi() {
  Serial.printf("📶 Connecting to WiFi: %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  
  unsigned long startTime = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - startTime) < WIFI_TIMEOUT) {
    delay(500);
    Serial.print(".");
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    wifiConnected = true;
    Serial.println(" ✅");
    Serial.printf("🔗 IP Address: %s\n", WiFi.localIP().toString().c_str());
    Serial.printf("📡 Signal Strength: %d dBm\n", WiFi.RSSI());
  } else {
    wifiConnected = false;
    Serial.println(" ❌ Failed");
    Serial.println("⚠️  Running in offline mode");
  }
}

void setupMQTT() {
  if (!wifiConnected) return;
  
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(onMqttMessage);
  
  connectToMQTT();
}

void connectToMQTT() {
  if (!wifiConnected) return;
  
  Serial.print("🔌 Connecting to MQTT broker...");
  
  if (mqttClient.connect(NODE_ID)) {
    mqttConnected = true;
    Serial.println(" ✅");
    
    // Subscribe to alert topic
    if (mqttClient.subscribe(TOPIC_ALERTS)) {
      Serial.printf("👂 Subscribed to: %s\n", TOPIC_ALERTS);
    }
  } else {
    mqttConnected = false;
    Serial.println(" ❌ Failed");
    Serial.printf("💥 MQTT Error: %d\n", mqttClient.state());
  }
}

void systemSelfTest() {
  Serial.println("🧪 Running system self-test...");
  
  // LED test
  digitalWrite(LED_RED_PIN, HIGH);
  delay(500);
  digitalWrite(LED_RED_PIN, LOW);
  digitalWrite(LED_GREEN_PIN, HIGH);
  
  // Buzzer test (short beep)
  tone(BUZZER_PIN, 1000, 200);
  delay(300);
  
  Serial.println("✅ Self-test complete");
}

// ══════════════════════════════════════════════════════════════════
// Main Loop
// ══════════════════════════════════════════════════════════════════

void loop() {
  unsigned long currentTime = millis();
  
  // Handle WiFi/MQTT connectivity
  handleConnectivity();
  
  // Read and send sensor data
  if (currentTime - lastSensorReading >= SENSOR_INTERVAL) {
    SensorData data = readSensors();
    sendSensorData(data);
    lastSensorReading = currentTime;
  }
  
  // Handle active alerts
  handleAlerts();
  
  // Process MQTT messages
  if (mqttConnected) {
    mqttClient.loop();
  }
  
  delay(100);  // Small delay to prevent watchdog issues
}

void handleConnectivity() {
  // Check WiFi connection every 30 seconds
  if (millis() - lastWiFiCheck > 30000) {
    lastWiFiCheck = millis();
    
    if (WiFi.status() != WL_CONNECTED && wifiConnected) {
      Serial.println("📶 WiFi disconnected - attempting reconnect...");
      wifiConnected = false;
      mqttConnected = false;
    }
    
    if (!wifiConnected && WiFi.status() != WL_CONNECTED) {
      connectToWiFi();
    }
    
    if (wifiConnected && !mqttConnected) {
      connectToMQTT();
    }
  }
}

// ══════════════════════════════════════════════════════════════════
// Sensor Reading Functions
// ══════════════════════════════════════════════════════════════════

SensorData readSensors() {
  SensorData data;
  data.timestamp = millis();
  
  // Read DHT22 (temperature & humidity)
  data.temperatureC = dht.readTemperature();
  data.humidityPct = dht.readHumidity();
  
  // Handle DHT22 read errors
  if (isnan(data.temperatureC)) {
    data.temperatureC = 25.0;  // Default fallback
    Serial.println("⚠️  DHT22 temperature read error");
  }
  
  if (isnan(data.humidityPct)) {
    data.humidityPct = 50.0;   // Default fallback
    Serial.println("⚠️  DHT22 humidity read error");
  }
  
  // Read MQ-2 Gas Sensor (with averaging)
  data.gasRaw = readGasSensorPPM();
  
  // Print readings to serial monitor
  Serial.printf("[%lu] 💨 Gas: %.0f ppm | 🌡️  %.1f°C | 💧 %.1f%%\n", 
                data.timestamp, data.gasRaw, data.temperatureC, data.humidityPct);
  
  return data;
}

float readGasSensorPPM() {
  // Take multiple samples and average them
  long sum = 0;
  for (int i = 0; i < GAS_SAMPLES; i++) {
    sum += analogRead(GAS_SENSOR_PIN);
    delay(10);
  }
  
  float average = sum / (float)GAS_SAMPLES;
  
  // Convert ADC value to voltage
  float voltage = (average / 4095.0) * GAS_SENSOR_VCC;
  
  // Convert voltage to resistance (simplified MQ-2 model)
  float resistance = ((GAS_SENSOR_VCC - voltage) / voltage) * GAS_SENSOR_RL;
  
  // Convert resistance to approximate PPM (very simplified model)
  // Real MQ-2 needs proper calibration curve
  float ppm = 300.0 + (resistance * 15.0);
  
  // Clamp to reasonable range
  return constrain(ppm, 200, 1000);
}

// ══════════════════════════════════════════════════════════════════
// Data Transmission Functions
// ══════════════════════════════════════════════════════════════════

void sendSensorData(SensorData data) {
  // Try MQTT first, fallback to HTTP
  if (mqttConnected && sendViaMQTT(data)) {
    return;  // Success via MQTT
  }
  
  if (wifiConnected && sendViaHTTP(data)) {
    return;  // Success via HTTP
  }
  
  // Both failed - store locally or indicate error
  Serial.println("❌ Failed to send sensor data - no connectivity");
  blinkLED(LED_RED_PIN, 2, 100);  // Quick red blinks = comm error
}

bool sendViaMQTT(SensorData data) {
  if (!mqttConnected) return false;
  
  // Create JSON payload
  StaticJsonDocument<200> doc;
  doc["node_id"] = NODE_ID;
  doc["gas_raw"] = (int)data.gasRaw;
  doc["temperature_c"] = data.temperatureC;
  doc["humidity_pct"] = data.humidityPct;
  doc["timestamp_ms"] = data.timestamp;
  
  char jsonBuffer[200];
  serializeJson(doc, jsonBuffer);
  
  if (mqttClient.publish(TOPIC_SENSOR_DATA, jsonBuffer)) {
    Serial.println("📤 MQTT: Data sent");
    return true;
  } else {
    Serial.println("❌ MQTT: Publish failed");
    return false;
  }
}

bool sendViaHTTP(SensorData data) {
  if (!wifiConnected) return false;
  
  httpClient.begin(String(BACKEND_URL) + "/sensors");
  httpClient.addHeader("Content-Type", "application/json");
  
  // Create JSON payload
  StaticJsonDocument<200> doc;
  doc["node_id"] = NODE_ID;
  doc["gas_raw"] = (int)data.gasRaw;
  doc["temperature_c"] = data.temperatureC;
  doc["humidity_pct"] = data.humidityPct;
  doc["timestamp_ms"] = data.timestamp;
  
  String jsonString;
  serializeJson(doc, jsonString);
  
  int httpResponseCode = httpClient.POST(jsonString);
  httpClient.end();
  
  if (httpResponseCode == 200) {
    Serial.println("📤 HTTP: Data sent");
    return true;
  } else {
    Serial.printf("❌ HTTP: Error %d\n", httpResponseCode);
    return false;
  }
}

// ══════════════════════════════════════════════════════════════════
// Alert Handling Functions
// ══════════════════════════════════════════════════════════════════

void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  // Convert payload to string
  String message;
  for (int i = 0; i < length; i++) {
    message += (char)payload[i];
  }
  
  Serial.printf("📨 MQTT: %s -> %s\n", topic, message.c_str());
  
  // Handle alert messages
  if (String(topic) == TOPIC_ALERTS) {
    if (message == "ALERT") {
      triggerAlert();
    }
  }
}

void triggerAlert() {
  Serial.println("🚨 ALERT TRIGGERED!");
  
  alertActive = true;
  alertStartTime = millis();
  
  // Visual: Red LED on, Green LED off
  digitalWrite(LED_RED_PIN, HIGH);
  digitalWrite(LED_GREEN_PIN, LOW);
  
  // Audio: Alarm pattern
  startAlarmPattern();
}

void startAlarmPattern() {
  // Non-blocking alarm tone sequence
  // This is a simplified version - real implementation would use timer interrupts
  for (int i = 0; i < 5; i++) {
    tone(BUZZER_PIN, 1000, 200);  // High tone
    delay(250);
    tone(BUZZER_PIN, 500, 200);   // Low tone
    delay(250);
  }
}

void handleAlerts() {
  if (alertActive) {
    // Auto-stop alert after 10 seconds
    if (millis() - alertStartTime > 10000) {
      stopAlert();
    }
  }
}

void stopAlert() {
  Serial.println("🔇 Alert stopped");
  
  alertActive = false;
  
  // Return to normal state
  digitalWrite(LED_RED_PIN, LOW);
  digitalWrite(LED_GREEN_PIN, HIGH);
  noTone(BUZZER_PIN);
}

// ══════════════════════════════════════════════════════════════════
// Utility Functions
// ══════════════════════════════════════════════════════════════════

void blinkLED(int pin, int times, int delayMs) {
  for (int i = 0; i < times; i++) {
    digitalWrite(pin, HIGH);
    delay(delayMs);
    digitalWrite(pin, LOW);
    delay(delayMs);
  }
}

// ══════════════════════════════════════════════════════════════════
// Debug & Monitoring Functions
// ══════════════════════════════════════════════════════════════════

void printSystemStatus() {
  Serial.println("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
  Serial.println("📊 SYSTEM STATUS");
  Serial.println("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
  Serial.printf("🆔 Node ID: %s\n", NODE_ID);
  Serial.printf("📶 WiFi: %s (%s)\n", 
                wifiConnected ? "✅ Connected" : "❌ Disconnected",
                wifiConnected ? WiFi.localIP().toString().c_str() : "No IP");
  Serial.printf("🔌 MQTT: %s\n", mqttConnected ? "✅ Connected" : "❌ Disconnected");
  Serial.printf("⏱️  Uptime: %lu seconds\n", millis() / 1000);
  Serial.printf("🔄 Free Heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("🚨 Alert Status: %s\n", alertActive ? "🔴 ACTIVE" : "🟢 Normal");
  Serial.println("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━");
}