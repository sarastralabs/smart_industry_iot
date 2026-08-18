#!/usr/bin/env python3
"""
Enhanced Hardware Simulator for Smart Industry IoT System
Mimics ESP32 + sensors with realistic behaviors and scenarios
"""

import json
import time
import random
import threading
import argparse
from datetime import datetime, timedelta
from pathlib import Path
import requests
import sys

# Try MQTT import, fallback to HTTP-only mode
try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False
    print("MQTT not available - using HTTP-only mode")

class HardwareSimulator:
    def __init__(self, node_id="node1", backend_url="http://127.0.0.1:8000", use_mqtt=True):
        self.node_id = node_id
        self.backend_url = backend_url
        self.use_mqtt = use_mqtt and MQTT_AVAILABLE
        
        # MQTT Configuration
        self.mqtt_broker = "127.0.0.1"
        self.mqtt_port = 1883
        self.sensor_topic = f"factory/sensors/{node_id}"
        self.alert_topic = f"factory/alerts/{node_id}"
        
        # Simulation state
        self.running = False
        self.scenario = "normal"
        self.simulation_step = 0
        self.alert_active = False
        
        # Sensor baselines
        self.base_gas = 300
        self.base_temp = 28.0
        self.base_humidity = 55.0
        
        # Scenario configurations
        self.scenarios = {
            "normal": self._normal_scenario,
            "risky": self._risky_scenario, 
            "gas_leak": self._gas_leak_scenario,
            "high_temp": self._high_temp_scenario,
            "gradual_danger": self._gradual_danger_scenario,
            "emergency": self._emergency_scenario
        }
        
        # MQTT client setup
        if self.use_mqtt:
            self.mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            self.mqtt_client.on_connect = self._on_mqtt_connect
            self.mqtt_client.on_message = self._on_mqtt_message
        else:
            self.mqtt_client = None
    
    def _on_mqtt_connect(self, client, userdata, flags, rc, properties=None):
        """MQTT connection callback"""
        if rc == 0:
            print(f"Connected to MQTT broker at {self.mqtt_broker}:{self.mqtt_port}")
            client.subscribe(self.alert_topic)
            print(f"Subscribed to alert topic: {self.alert_topic}")
        else:
            print(f"Failed to connect to MQTT broker (rc={rc})")
    
    def _on_mqtt_message(self, client, userdata, msg):
        """Handle incoming MQTT messages (alerts)"""
        try:
            message = msg.payload.decode()
            print(f"\n🚨 ALERT RECEIVED: {message}")
            print(f"Topic: {msg.topic}")
            print(f"Time: {datetime.now().strftime('%H:%M:%S')}")
            
            if message == "ALERT":
                self.alert_active = True
                self._simulate_buzzer_led()
            
        except Exception as e:
            print(f"Error processing MQTT message: {e}")
    
    def _simulate_buzzer_led(self):
        """Simulate buzzer and LED activation"""
        print("🔊 BUZZER: BEEP BEEP BEEP!")
        print("🔴 LED: FLASHING RED!")
        print("⚠️  SAFETY ALERT TRIGGERED!")
        
        # Simulate alert duration
        threading.Timer(3.0, self._stop_alert).start()
    
    def _stop_alert(self):
        """Stop the alert simulation"""
        self.alert_active = False
        print("🔇 Buzzer stopped")
        print("⚫ LED off")
    
    def _normal_scenario(self, step):
        """Normal operating conditions"""
        gas = self.base_gas + random.uniform(-30, 30)
        temp = self.base_temp + random.uniform(-2, 2)
        humidity = self.base_humidity + random.uniform(-5, 5)
        
        return {
            "gas_raw": int(max(200, min(gas, 500))),
            "temperature_c": round(max(15, min(temp, 35)), 1),
            "humidity_pct": round(max(30, min(humidity, 80)), 1)
        }
    
    def _risky_scenario(self, step):
        """Gradually increasing risk"""
        gas_increase = min(step * 20, 400)
        temp_increase = min(step * 0.5, 10)
        
        gas = self.base_gas + gas_increase + random.uniform(-20, 20)
        temp = self.base_temp + temp_increase + random.uniform(-1, 1)
        humidity = self.base_humidity + random.uniform(-5, 5)
        
        return {
            "gas_raw": int(max(200, min(gas, 950))),
            "temperature_c": round(max(15, min(temp, 50)), 1),
            "humidity_pct": round(max(30, min(humidity, 80)), 1)
        }
    
    def _gas_leak_scenario(self, step):
        """Simulated gas leak - rapid gas increase"""
        if step < 5:
            # Normal for first few readings
            gas = self.base_gas + random.uniform(-20, 20)
        else:
            # Sudden gas spike
            gas = 700 + step * 30 + random.uniform(-50, 50)
        
        temp = self.base_temp + random.uniform(-1, 3)
        humidity = self.base_humidity + random.uniform(-3, 3)
        
        return {
            "gas_raw": int(max(200, min(gas, 1000))),
            "temperature_c": round(max(15, min(temp, 40)), 1),
            "humidity_pct": round(max(30, min(humidity, 80)), 1)
        }
    
    def _high_temp_scenario(self, step):
        """High temperature scenario (equipment overheating)"""
        temp_base = 35 + step * 0.8 + random.uniform(-1, 2)
        
        gas = self.base_gas + random.uniform(-20, 40)  # Slight gas increase with heat
        temp = temp_base
        humidity = max(20, self.base_humidity - step * 1.5)  # Humidity drops with heat
        
        return {
            "gas_raw": int(max(200, min(gas, 600))),
            "temperature_c": round(max(15, min(temp, 55)), 1),
            "humidity_pct": round(max(15, min(humidity, 80)), 1)
        }
    
    def _gradual_danger_scenario(self, step):
        """Slowly building dangerous conditions"""
        # All parameters gradually increase
        gas = self.base_gas + step * 15 + random.uniform(-15, 15)
        temp = self.base_temp + step * 0.4 + random.uniform(-1, 1)
        humidity = self.base_humidity + step * 0.8 + random.uniform(-3, 3)
        
        return {
            "gas_raw": int(max(200, min(gas, 900))),
            "temperature_c": round(max(15, min(temp, 48)), 1),
            "humidity_pct": round(max(20, min(humidity, 90)), 1)
        }
    
    def _emergency_scenario(self, step):
        """Emergency conditions - all parameters dangerous"""
        gas = 850 + random.uniform(-100, 100)
        temp = 45 + random.uniform(-3, 5)
        humidity = 25 + random.uniform(-5, 15)
        
        return {
            "gas_raw": int(max(750, min(gas, 1000))),
            "temperature_c": round(max(40, min(temp, 55)), 1),
            "humidity_pct": round(max(15, min(humidity, 40)), 1)
        }
    
    def generate_sensor_reading(self):
        """Generate a sensor reading based on current scenario"""
        scenario_func = self.scenarios.get(self.scenario, self._normal_scenario)
        readings = scenario_func(self.simulation_step)
        
        payload = {
            "node_id": self.node_id,
            "timestamp_ms": int(time.time() * 1000),
            **readings
        }
        
        return payload
    
    def send_via_mqtt(self, payload):
        """Send sensor data via MQTT"""
        try:
            json_payload = json.dumps(payload)
            result = self.mqtt_client.publish(self.sensor_topic, json_payload)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                return True
            else:
                print(f"MQTT publish failed: {result.rc}")
                return False
                
        except Exception as e:
            print(f"MQTT send error: {e}")
            return False
    
    def send_via_http(self, payload):
        """Send sensor data via HTTP"""
        try:
            response = requests.post(
                f"{self.backend_url}/sensors",
                json=payload,
                timeout=3
            )
            
            if response.status_code == 200:
                return True
            else:
                print(f"HTTP send failed: {response.status_code}")
                return False
                
        except requests.RequestException as e:
            print(f"HTTP send error: {e}")
            return False
    
    def send_sensor_data(self, payload):
        """Send sensor data using preferred method"""
        success = False
        
        # Try MQTT first if available
        if self.use_mqtt and self.mqtt_client:
            success = self.send_via_mqtt(payload)
        
        # Fallback to HTTP or use HTTP if MQTT not available
        if not success:
            success = self.send_via_http(payload)
        
        return success
    
    def print_sensor_reading(self, payload):
        """Print sensor reading in a formatted way"""
        timestamp = datetime.fromtimestamp(payload["timestamp_ms"] / 1000).strftime("%H:%M:%S")
        
        gas_color = "OK" if payload["gas_raw"] < 500 else "WARN" if payload["gas_raw"] < 800 else "DANGER"
        temp_color = "OK" if payload["temperature_c"] < 35 else "WARN" if payload["temperature_c"] < 42 else "DANGER"
        
        print(f"[{timestamp}] Gas: {payload['gas_raw']:4d} ppm ({gas_color}) | "
              f"Temp: {payload['temperature_c']:4.1f}C ({temp_color}) | "
              f"Humidity: {payload['humidity_pct']:4.1f}% | "
              f"Scenario: {self.scenario}")
    
    def connect_mqtt(self):
        """Connect to MQTT broker"""
        if not self.use_mqtt:
            return True
            
        try:
            self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, 60)
            self.mqtt_client.loop_start()
            time.sleep(1)  # Give it time to connect
            return True
        except Exception as e:
            print(f"Failed to connect to MQTT broker: {e}")
            print("Falling back to HTTP-only mode")
            self.use_mqtt = False
            return False
    
    def change_scenario(self, new_scenario):
        """Change the simulation scenario"""
        if new_scenario in self.scenarios:
            self.scenario = new_scenario
            self.simulation_step = 0  # Reset step counter
            print(f"\nScenario changed to: {new_scenario}")
        else:
            print(f"Unknown scenario: {new_scenario}")
            print(f"Available scenarios: {list(self.scenarios.keys())}")
    
    def run_simulation(self, duration_seconds=None, interval_seconds=3):
        """Run the hardware simulation"""
        print(f"\nStarting Hardware Simulator")
        print(f"Node ID: {self.node_id}")
        print(f"Backend: {self.backend_url}")
        print(f"Scenario: {self.scenario}")
        print(f"Communication: {'MQTT + HTTP' if self.use_mqtt else 'HTTP only'}")
        print(f"Interval: {interval_seconds} seconds")
        
        if duration_seconds:
            print(f"Duration: {duration_seconds} seconds")
        
        print("\nPress Ctrl+C to stop\n")
        
        # Connect to MQTT if enabled
        if self.use_mqtt:
            self.connect_mqtt()
        
        self.running = True
        start_time = time.time()
        
        try:
            while self.running:
                # Generate and send sensor reading
                payload = self.generate_sensor_reading()
                
                success = self.send_sensor_data(payload)
                self.print_sensor_reading(payload)
                
                if not success:
                    print("  ⚠️  Failed to send data")
                
                # Increment simulation step
                self.simulation_step += 1
                
                # Check if duration limit reached
                if duration_seconds and (time.time() - start_time) >= duration_seconds:
                    print(f"\nSimulation completed ({duration_seconds} seconds)")
                    break
                
                # Wait for next reading
                time.sleep(interval_seconds)
                
        except KeyboardInterrupt:
            print("\n\nSimulation stopped by user")
        finally:
            self.stop_simulation()
    
    def stop_simulation(self):
        """Stop the simulation and cleanup"""
        self.running = False
        
        if self.use_mqtt and self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
        
        print("Hardware simulator stopped")


def main():
    parser = argparse.ArgumentParser(description="Smart Industry IoT Hardware Simulator")
    parser.add_argument("--scenario", choices=[
        "normal", "risky", "gas_leak", "high_temp", "gradual_danger", "emergency"
    ], default="normal", help="Simulation scenario")
    
    parser.add_argument("--node-id", default="node1", help="Node identifier")
    parser.add_argument("--backend", default="http://127.0.0.1:8000", help="Backend URL")
    parser.add_argument("--interval", type=float, default=3.0, help="Reading interval (seconds)")
    parser.add_argument("--duration", type=int, help="Simulation duration (seconds)")
    parser.add_argument("--http-only", action="store_true", help="Use HTTP only (no MQTT)")
    
    args = parser.parse_args()
    
    # Create and run simulator
    simulator = HardwareSimulator(
        node_id=args.node_id,
        backend_url=args.backend,
        use_mqtt=not args.http_only
    )
    
    simulator.change_scenario(args.scenario)
    simulator.run_simulation(
        duration_seconds=args.duration,
        interval_seconds=args.interval
    )


if __name__ == "__main__":
    main()