#!/usr/bin/env python3
"""
Hardware Simulation Setup for Smart Industry IoT Safety System

This script helps set up real hardware simulation using:
- Wokwi (online ESP32 simulator)
- Proteus (professional circuit simulator)  
- PlatformIO (embedded development platform)
- Arduino IDE (simple ESP32 programming)
"""

import os
import sys
import webbrowser
from pathlib import Path

def main():
    print("🔧 Smart Industry IoT - Hardware Simulation Setup")
    print("=" * 60)
    
    hardware_dir = Path(__file__).parent / "hardware"
    
    print("\nChoose your hardware simulation platform:\n")
    print("1. 🌐 Wokwi (Online Simulator) - Easiest, runs in browser")
    print("2. 🔧 Proteus (Professional) - Most accurate, requires license") 
    print("3. ⚡ PlatformIO (Advanced) - Full development environment")
    print("4. 📱 Arduino IDE (Simple) - Basic ESP32 programming")
    print("5. 📖 View Documentation Only")
    print("0. Exit")
    
    choice = input("\nEnter your choice (0-5): ").strip()
    
    if choice == "1":
        setup_wokwi(hardware_dir)
    elif choice == "2":
        setup_proteus(hardware_dir)
    elif choice == "3":
        setup_platformio(hardware_dir)
    elif choice == "4":
        setup_arduino_ide(hardware_dir)
    elif choice == "5":
        view_documentation(hardware_dir)
    elif choice == "0":
        print("👋 Goodbye!")
        sys.exit(0)
    else:
        print("❌ Invalid choice. Please try again.")
        main()

def setup_wokwi(hardware_dir):
    print("\n🌐 Setting up Wokwi Online Simulation...")
    print("=" * 50)
    
    print("✅ Wokwi is ready to use! Follow these steps:")
    print(f"1. Open: https://wokwi.com")
    print(f"2. Create New Project → Arduino ESP32")
    print(f"3. Copy code from: {hardware_dir / 'esp32_safety_monitor.ino'}")
    print(f"4. Import circuit: {hardware_dir / 'wokwi' / 'diagram.json'}")
    print(f"5. Update WiFi settings in code:")
    print(f"   - WIFI_SSID = 'Wokwi-GUEST'")  
    print(f"   - BACKEND_URL = 'YOUR_BACKEND_IP:8000'")
    print(f"6. Click 'Start Simulation'")
    
    if input("\n🌐 Open Wokwi in browser? (y/n): ").lower() == 'y':
        webbrowser.open("https://wokwi.com")
    
    print(f"\n📖 Full instructions: {hardware_dir / 'README.md'}")

def setup_proteus(hardware_dir):
    print("\n🔧 Setting up Proteus Simulation...")
    print("=" * 50)
    
    proteus_file = hardware_dir / "proteus" / "esp32_safety_circuit.md"
    
    print("📋 Proteus Requirements:")
    print("- Proteus 8.9+ with ESP32 library")
    print("- Advanced simulation license")
    print("- ESP32 simulation models")
    
    print(f"\n📐 Circuit Design Instructions:")
    print(f"1. Open Proteus ISIS")
    print(f"2. Follow schematic in: {proteus_file}")
    print(f"3. Load firmware: {hardware_dir / 'esp32_safety_monitor.ino'}")
    print(f"4. Configure simulation parameters")
    print(f"5. Run full system simulation")
    
    print("\n🎮 Interactive Features:")
    print("- Gas level slider (0-1000 ppm)")
    print("- Temperature control (-40 to +80°C)")
    print("- WiFi/MQTT network simulation")
    print("- Real-time oscilloscope monitoring")

def setup_platformio(hardware_dir):
    print("\n⚡ Setting up PlatformIO...")
    print("=" * 50)
    
    print("📦 Installation Steps:")
    print("1. Install VS Code: https://code.visualstudio.com")
    print("2. Install PlatformIO extension in VS Code")
    print("3. Or install CLI: pip install platformio")
    
    print(f"\n🚀 Project Setup:")
    print(f"cd {hardware_dir}")
    print("pio project init --board esp32dev")
    print("pio lib install 'knolleary/PubSubClient'")
    print("pio lib install 'bblanchon/ArduinoJson'") 
    print("pio lib install 'adafruit/DHT sensor library'")
    
    print("\n⚙️ Build & Upload:")
    print("pio run                    # Build firmware")
    print("pio run --target upload    # Upload to ESP32")
    print("pio device monitor         # Serial monitor")
    
    if os.path.exists(hardware_dir / "platformio.ini"):
        print(f"✅ PlatformIO config found: {hardware_dir / 'platformio.ini'}")
    else:
        print("❌ PlatformIO config missing - see README for setup")

def setup_arduino_ide(hardware_dir):
    print("\n📱 Setting up Arduino IDE...")
    print("=" * 50)
    
    print("📦 Installation Steps:")
    print("1. Download Arduino IDE: https://arduino.cc/downloads")
    print("2. Install ESP32 board support:")
    print("   - File → Preferences → Additional Board Manager URLs")
    print("   - Add: https://espressif.github.io/arduino-esp32/package_esp32_index.json")
    print("3. Tools → Board → Boards Manager → Search 'ESP32' → Install")
    
    print("\n📚 Required Libraries (Tools → Manage Libraries):")
    print("- PubSubClient by Nick O'Leary")
    print("- ArduinoJson by Benoit Blanchon")
    print("- DHT sensor library by Adafruit") 
    print("- Adafruit Unified Sensor")
    
    print(f"\n📂 Open Project:")
    print(f"File → Open → {hardware_dir / 'esp32_safety_monitor.ino'}")
    
    print("\n⚙️ Board Configuration:")
    print("- Board: ESP32 Dev Module")
    print("- Upload Speed: 921600")
    print("- CPU Frequency: 240MHz")
    print("- Flash Size: 4MB")

def view_documentation(hardware_dir):
    print("\n📖 Documentation Overview...")
    print("=" * 50)
    
    readme = hardware_dir / "README.md"
    if readme.exists():
        print(f"📋 Main Guide: {readme}")
        if input("📖 Open README.md? (y/n): ").lower() == 'y':
            os.system(f'start "" "{readme}"')  # Windows
    
    print(f"\n📁 Available Files:")
    for file in hardware_dir.rglob("*"):
        if file.is_file():
            print(f"  📄 {file.relative_to(hardware_dir)}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Setup cancelled by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)