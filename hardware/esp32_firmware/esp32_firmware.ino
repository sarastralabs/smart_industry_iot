/*
  ============================================================
  Smart Industry IoT — ESP32 Safety Node Firmware
  ============================================================

  Hardware:
    - ESP32-WROOM-32 (38-pin NodeMCU style)
    - MQ-2 Gas Sensor       → GPIO36 (VP, analog)
    - DHT11 Temp/Humidity   → GPIO4  (digital)
    - Active Buzzer         → GPIO5
    - Red LED + 220Ω        → GPIO2
    - Green LED + 220Ω      → GPIO15

  What it does:
    - Every 3s: reads MQ-2 + DHT11, POSTs to backend /sensors
    - Red LED + buzzer ON while gas spikes OR backend risk is high
    - Green LED ON when there is no hazard (Wi-Fi connected, safe)
  ============================================================
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// ── WiFi credentials ─────────────────────────────────────────
#define WIFI_SSID     "vivo#V29e#29"       // ← change this
#define WIFI_PASSWORD "87975545"   // ← change this

// ── Backend URL (your PC's IP) ───────────────────────────────
#define BACKEND_IP   "172.20.16.1"
#define BACKEND_PORT 8000
#define SENSOR_URL   "http://" BACKEND_IP ":" STR(BACKEND_PORT) "/sensors"
#define STR(x)       XSTR(x)
#define XSTR(x)      #x

// ── Pin definitions ──────────────────────────────────────────
#define MQ2_PIN         36   // GPIO36 = VP (ADC1_CH0) — analog
#define DHT_PIN          4   // GPIO4 — digital
#define DHT_TYPE      DHT11  // change to DHT22 if you have that
#define BUZZER_PIN       5
#define LED_RED_PIN      2
#define LED_GREEN_PIN   15

// ── Timing ───────────────────────────────────────────────────
#define SENSOR_INTERVAL_MS   3000   // send sensor data every 3s
#define WIFI_RETRY_DELAY_MS  500
#define WIFI_TIMEOUT_MS     15000

// ── MQ-2 calibration ─────────────────────────────────────────
// ADC on ESP32 is 12-bit (0–4095), 3.3V reference
// We map raw ADC to approximate ppm (simple linear — good enough for demo)
// Calibrate ro_clean_air by running in clean air and noting stable ADC value
#define MQ2_RL_VALUE     5.0   // kΩ load resistor on your MQ-2 module
#define MQ2_CLEAN_ADC  1500    // typical ADC reading in clean air — adjust after testing
#define GAS_ALERT_PPM   580    // red + buzzer when gas_raw reaches this

// ─────────────────────────────────────────────────────────────

DHT dht(DHT_PIN, DHT_TYPE);

unsigned long lastSendTime    = 0;
bool          alertActive     = false;

// ══════════════════════════════════════════════════════════════
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== ESP32 Safety Node Starting ===");

  // Pin modes
  pinMode(LED_RED_PIN,   OUTPUT);
  pinMode(LED_GREEN_PIN, OUTPUT);
  pinMode(BUZZER_PIN,    OUTPUT);
  digitalWrite(LED_RED_PIN,   LOW);
  digitalWrite(LED_GREEN_PIN, LOW);
  digitalWrite(BUZZER_PIN,    LOW);

  // DHT init
  dht.begin();
  delay(2000);   // DHT11 needs 2s after power-on before first read

  // Self-test: flash both LEDs + short beep
  selfTest();

  // Connect to WiFi
  connectWiFi();

  Serial.println("=== Setup complete — entering loop ===\n");
}

// ══════════════════════════════════════════════════════════════
void loop() {
  // Keep WiFi alive
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WiFi] Disconnected — reconnecting...");
    digitalWrite(LED_GREEN_PIN, LOW);
    connectWiFi();
  }

  // Send sensor data every SENSOR_INTERVAL_MS
  unsigned long now = millis();
  if (now - lastSendTime >= SENSOR_INTERVAL_MS) {
    lastSendTime = now;
    sendSensorData();
  }

  delay(50);
}

// ══════════════════════════════════════════════════════════════
// WiFi
// ══════════════════════════════════════════════════════════════
void connectWiFi() {
  Serial.printf("[WiFi] Connecting to %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - start > WIFI_TIMEOUT_MS) {
      Serial.println("\n[WiFi] Timeout! Check SSID/password.");
      // Blink red to show WiFi failure
      for (int i = 0; i < 6; i++) {
        digitalWrite(LED_RED_PIN, HIGH); delay(200);
        digitalWrite(LED_RED_PIN, LOW);  delay(200);
      }
      return;
    }
    Serial.print(".");
    delay(WIFI_RETRY_DELAY_MS);
  }

  Serial.println(" connected!");
  Serial.printf("[WiFi] IP: %s\n", WiFi.localIP().toString().c_str());
  Serial.printf("[WiFi] Signal: %d dBm\n", WiFi.RSSI());
  if (!alertActive) {
    digitalWrite(LED_GREEN_PIN, HIGH);   // Green = connected and safe
  }
}

// ══════════════════════════════════════════════════════════════
// Sensors
// ══════════════════════════════════════════════════════════════
int readMQ2() {
  // Average 10 samples to reduce noise
  long sum = 0;
  for (int i = 0; i < 10; i++) {
    sum += analogRead(MQ2_PIN);
    delay(5);
  }
  int avg = sum / 10;

  // Convert ADC to approximate ppm
  // Simple mapping: ADC 0–4095 → 200–1000 ppm range
  // Replace with proper Rs/Ro calculation if you need accuracy
  int ppm = map(avg, 0, 4095, 200, 1000);
  ppm = constrain(ppm, 200, 1000);

  Serial.printf("[MQ2] ADC=%d  ppm=%d\n", avg, ppm);
  return ppm;
}

float readTemperature() {
  float t = dht.readTemperature();
  if (isnan(t)) {
    Serial.println("[DHT] Temperature read failed — using 25.0");
    return 25.0;
  }
  return t;
}

float readHumidity() {
  float h = dht.readHumidity();
  if (isnan(h)) {
    Serial.println("[DHT] Humidity read failed — using 50.0");
    return 50.0;
  }
  return h;
}

// ══════════════════════════════════════════════════════════════
// HTTP POST to backend
// ══════════════════════════════════════════════════════════════
void sendSensorData() {
  int   gasRaw  = readMQ2();
  float temp    = readTemperature();
  float humid   = readHumidity();

  bool gasDanger     = gasRaw >= GAS_ALERT_PPM;
  bool backendAlert  = false;
  bool gotBackend    = false;

  // Alarm immediately on a local gas spike — do not wait for HTTP
  if (gasDanger) {
    setHazard(true);
  }

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[HTTP] No WiFi — local gas check only");
    setHazard(gasDanger);
    Serial.printf("[Sensor] gas=%d ppm | temp=%.1f C | humidity=%.1f%% | hazard=%s\n\n",
                  gasRaw, temp, humid, gasDanger ? "YES" : "no");
    return;
  }

  // Build JSON payload
  // Must match SensorIn model in backend_main.py:
  //   { node_id, gas_raw, temperature_c, humidity_pct }
  StaticJsonDocument<200> doc;
  doc["node_id"]       = "ESP32_001";
  doc["gas_raw"]       = gasRaw;
  doc["temperature_c"] = temp;
  doc["humidity_pct"]  = humid;
  doc["timestamp_ms"]  = millis();

  String payload;
  serializeJson(doc, payload);

  Serial.printf("[HTTP] POST %s\n", SENSOR_URL);
  Serial.printf("       Body: %s\n", payload.c_str());

  HTTPClient http;
  http.begin(SENSOR_URL);
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(5000);

  int code = http.POST(payload);

  if (code == 200) {
    Serial.printf("[HTTP] 200 OK\n");
    String response = http.getString();
    Serial.printf("[HTTP] Response: %s\n", response.c_str());

    StaticJsonDocument<256> resp;
    DeserializationError err = deserializeJson(resp, response);
    if (!err) {
      backendAlert = resp["alert"] | false;
      gotBackend   = true;
    }
  } else {
    Serial.printf("[HTTP] Error: %d\n", code);
    blinkLED(LED_RED_PIN, 2, 150);   // 2 quick blinks = send error
  }

  http.end();

  // Red + buzzer while gas is high OR backend risk is high.
  // Green only when the latest reading is safe.
  bool danger = gasDanger || (gotBackend && backendAlert);
  setHazard(danger);

  Serial.printf("[Sensor] gas=%d ppm | temp=%.1f C | humidity=%.1f%% | hazard=%s\n\n",
                gasRaw, temp, humid, danger ? "YES" : "no");
}

// ══════════════════════════════════════════════════════════════
// Hazard outputs: red + buzzer vs green
// ══════════════════════════════════════════════════════════════
void setHazard(bool danger) {
  if (danger) {
    if (!alertActive) {
      Serial.println("[ALERT] Gas spike or high risk — red + buzzer ON");
    }
    alertActive = true;
    digitalWrite(LED_GREEN_PIN, LOW);
    digitalWrite(LED_RED_PIN,   HIGH);
    digitalWrite(BUZZER_PIN,    HIGH);
  } else {
    if (alertActive) {
      Serial.println("[ALERT] Cleared — green ON");
    }
    alertActive = false;
    digitalWrite(LED_RED_PIN,   LOW);
    digitalWrite(LED_GREEN_PIN, HIGH);
    digitalWrite(BUZZER_PIN,    LOW);
  }
}

// ══════════════════════════════════════════════════════════════
// Utilities
// ══════════════════════════════════════════════════════════════
void selfTest() {
  Serial.println("[Test] Self-test: LEDs + buzzer");
  digitalWrite(LED_GREEN_PIN, HIGH); delay(400);
  digitalWrite(LED_RED_PIN,   HIGH); delay(400);
  digitalWrite(LED_RED_PIN,   LOW);
  digitalWrite(LED_GREEN_PIN, LOW);
  digitalWrite(BUZZER_PIN,    HIGH); delay(150);
  digitalWrite(BUZZER_PIN,    LOW);
  Serial.println("[Test] Done");
}

void blinkLED(int pin, int times, int ms) {
  for (int i = 0; i < times; i++) {
    digitalWrite(pin, HIGH); delay(ms);
    digitalWrite(pin, LOW);  delay(ms);
  }
}
