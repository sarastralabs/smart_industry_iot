/*
  Smart Industrial Worker Safety Hazard Detection System
  ESP32 sensor node firmware

  Reads:
    - MQ-2 gas sensor (analog)
    - DHT11 temperature/humidity sensor

  Publishes readings over MQTT every READ_INTERVAL_MS.
  Subscribes to an alert topic — when the backend detects high risk,
  it publishes "ALERT" to this topic, which fires the buzzer + LED.

  Libraries required (install via Arduino Library Manager):
    - PubSubClient (by Nick O'Leary)
    - DHT sensor library (by Adafruit)
    - Adafruit Unified Sensor (dependency of the DHT library)

  Wiring:
    - MQ-2 AOUT  -> GPIO 34 (analog input, input-only pin on ESP32)
    - DHT11 DATA -> GPIO 4
    - Buzzer +   -> GPIO 25
    - LED +      -> GPIO 26 (through a ~220ohm resistor)
    - All GND    -> ESP32 GND
    - All VCC    -> ESP32 5V (or 3.3V if the sensor module specifies it)
*/

#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>

// ---------- CONFIG: fill these in before flashing ----------
const char* WIFI_SSID     = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// IP address of the machine running the MQTT broker (your laptop, on the same WiFi)
const char* MQTT_BROKER   = "192.168.1.100";
const int   MQTT_PORT     = 1883;
const char* MQTT_CLIENT_ID = "esp32-safety-node-1";

// Topics
const char* TOPIC_SENSOR_DATA = "factory/sensors/node1";
const char* TOPIC_ALERT       = "factory/alerts/node1";

// Pins
#define MQ2_PIN     34
#define DHT_PIN     4
#define BUZZER_PIN  25
#define LED_PIN     26
#define DHT_TYPE    DHT11

const unsigned long READ_INTERVAL_MS = 5000;  // publish every 5 seconds
// -------------------------------------------------------------

WiFiClient espClient;
PubSubClient mqttClient(espClient);
DHT dht(DHT_PIN, DHT_TYPE);

unsigned long lastReadTime = 0;

void connectWiFi() {
  Serial.print("Connecting to WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected. IP: " + WiFi.localIP().toString());
}

// Called whenever a message arrives on a subscribed topic
void mqttCallback(char* topic, byte* payload, unsigned int length) {
  String message;
  for (unsigned int i = 0; i < length; i++) {
    message += (char)payload[i];
  }
  Serial.println("Message on [" + String(topic) + "]: " + message);

  if (String(topic) == TOPIC_ALERT && message == "ALERT") {
    triggerAlert();
  }
}

void triggerAlert() {
  // Simple pattern: buzzer + LED on for 2 seconds.
  // Replace with a more elaborate pattern (blinking, tone changes) later if wanted.
  digitalWrite(BUZZER_PIN, HIGH);
  digitalWrite(LED_PIN, HIGH);
  delay(2000);
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LED_PIN, LOW);
}

void connectMQTT() {
  while (!mqttClient.connected()) {
    Serial.print("Connecting to MQTT broker...");
    if (mqttClient.connect(MQTT_CLIENT_ID)) {
      Serial.println("connected");
      mqttClient.subscribe(TOPIC_ALERT);
    } else {
      Serial.print("failed, rc=");
      Serial.print(mqttClient.state());
      Serial.println(" retrying in 2s");
      delay(2000);
    }
  }
}

void setup() {
  Serial.begin(115200);

  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LED_PIN, LOW);

  dht.begin();

  connectWiFi();
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(mqttCallback);
}

void loop() {
  if (!mqttClient.connected()) {
    connectMQTT();
  }
  mqttClient.loop();

  unsigned long now = millis();
  if (now - lastReadTime >= READ_INTERVAL_MS) {
    lastReadTime = now;

    int gasRaw = analogRead(MQ2_PIN);          // 0-4095 on ESP32's 12-bit ADC
    float temperature = dht.readTemperature();  // Celsius
    float humidity = dht.readHumidity();

    if (isnan(temperature) || isnan(humidity)) {
      Serial.println("Failed to read from DHT11 sensor");
      return;
    }

    // Build a simple JSON payload
    String payload = "{";
    payload += "\"node_id\":\"node1\",";
    payload += "\"gas_raw\":" + String(gasRaw) + ",";
    payload += "\"temperature_c\":" + String(temperature, 1) + ",";
    payload += "\"humidity_pct\":" + String(humidity, 1) + ",";
    payload += "\"timestamp_ms\":" + String(now);
    payload += "}";

    Serial.println("Publishing: " + payload);
    mqttClient.publish(TOPIC_SENSOR_DATA, payload.c_str());
  }
}
