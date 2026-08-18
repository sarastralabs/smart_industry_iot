#!/usr/bin/env python3
"""
Smart Industry IoT System Setup
Automated installation and configuration script for plug-and-play deployment
"""

import subprocess
import sys
import os
import platform
from pathlib import Path

def run_command(cmd, check=True, shell=True):
    """Run a command and return the result"""
    print(f"Running: {cmd}")
    try:
        result = subprocess.run(cmd, shell=shell, check=check, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return result
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {e}")
        if e.stderr:
            print(f"Error output: {e.stderr}")
        return None

def install_dependencies():
    """Install Python dependencies"""
    print("\n=== Installing Python Dependencies ===")
    
    # Upgrade pip first
    run_command(f"{sys.executable} -m pip install --upgrade pip")
    
    # Install requirements
    requirements_file = Path(__file__).parent / "requirements.txt"
    if requirements_file.exists():
        run_command(f"{sys.executable} -m pip install -r {requirements_file}")
    else:
        print("requirements.txt not found, installing minimal dependencies...")
        packages = [
            "fastapi", "uvicorn[standard]", "pydantic", "requests",
            "fastapi-mqtt", "paho-mqtt", "torch", "torchvision", 
            "ultralytics", "numpy", "scikit-learn", "opencv-python"
        ]
        for package in packages:
            run_command(f"{sys.executable} -m pip install {package}")

def setup_mqtt_broker():
    """Setup MQTT broker (Mosquitto)"""
    print("\n=== Setting up MQTT Broker ===")
    
    system = platform.system().lower()
    
    if system == "windows":
        print("For Windows, please install Mosquitto manually:")
        print("1. Download from: https://mosquitto.org/download/")
        print("2. Or use Docker: docker run -it -p 1883:1883 eclipse-mosquitto")
        print("3. Or we'll use embedded broker in the backend")
        
    elif system == "linux":
        # Try to install mosquitto
        distro_commands = [
            "sudo apt-get update && sudo apt-get install -y mosquitto mosquitto-clients",
            "sudo yum install -y mosquitto",
            "sudo pacman -S mosquitto"
        ]
        
        for cmd in distro_commands:
            if run_command(cmd, check=False):
                break
                
    elif system == "darwin":  # macOS
        run_command("brew install mosquitto", check=False)
    
    print("MQTT broker setup complete (or using embedded broker)")

def initialize_ai_models():
    """Initialize AI models and datasets"""
    print("\n=== Initializing AI Models ===")
    
    vision_dir = Path(__file__).parent / "vision"
    os.chdir(vision_dir)
    
    # Train LSTM risk model if not exists
    lstm_model = vision_dir / "risk_lstm.pt"
    if not lstm_model.exists():
        print("Training LSTM risk prediction model...")
        run_command(f"{sys.executable} train_risk_lstm.py")
    else:
        print("LSTM model already exists")
    
    # Check for YOLO model
    yolo_model = vision_dir / "yolo26n.pt"
    if not yolo_model.exists():
        print("YOLO model not found - will download on first use")
    else:
        print("YOLO model ready")

def create_startup_scripts():
    """Create convenient startup scripts"""
    print("\n=== Creating Startup Scripts ===")
    
    project_root = Path(__file__).parent
    
    # Windows batch file
    batch_content = f'''@echo off
echo Starting Smart Industry IoT System...

:: Start MQTT broker (if installed)
start /B mosquitto -v 2>nul

:: Wait a moment for MQTT broker to start
timeout /t 2 /nobreak >nul

:: Start backend
echo Starting backend server...
cd /d "{project_root}\\backend"
start "Backend" cmd /c "python -m uvicorn backend_main:app --reload --host 0.0.0.0 --port 8000"

:: Wait for backend to start
timeout /t 5 /nobreak >nul

:: Start sensor simulation
echo Starting sensor simulation...
cd /d "{project_root}\\iot"
start "Sensors" cmd /c "python simulate_sensors.py --http --scenario normal"

:: Start vision inference
echo Starting vision system...
cd /d "{project_root}\\vision"
start "Vision" cmd /c "python vision_service.py"

:: Start dashboard
echo Starting dashboard...
cd /d "{project_root}\\dashboard"
start "Dashboard" cmd /c "python -m http.server 8080"

echo System started! Check the opened windows.
echo Backend: http://localhost:8000
echo Dashboard: http://localhost:8080
pause
'''
    
    with open(project_root / "start_system.bat", "w") as f:
        f.write(batch_content)
    
    # Linux/Mac shell script
    shell_content = f'''#!/bin/bash
echo "Starting Smart Industry IoT System..."

# Start MQTT broker
mosquitto -v &
MQTT_PID=$!

# Wait for MQTT broker
sleep 2

# Start backend
echo "Starting backend server..."
cd "{project_root}/backend"
python -m uvicorn backend_main:app --reload --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Wait for backend
sleep 5

# Start sensor simulation
echo "Starting sensor simulation..."
cd "{project_root}/iot"
python simulate_sensors.py --http --scenario normal &
SENSOR_PID=$!

# Start vision inference
echo "Starting vision system..."
cd "{project_root}/vision"
python vision_service.py &
VISION_PID=$!

# Start dashboard
echo "Starting dashboard..."
cd "{project_root}/dashboard"
python -m http.server 8080 &
DASHBOARD_PID=$!

echo "System started!"
echo "Backend: http://localhost:8000"
echo "Dashboard: http://localhost:8080"
echo "Press Ctrl+C to stop all services"

# Cleanup function
cleanup() {{
    echo "Stopping services..."
    kill $MQTT_PID $BACKEND_PID $SENSOR_PID $VISION_PID $DASHBOARD_PID 2>/dev/null
    exit 0
}}

trap cleanup INT
wait
'''
    
    startup_script = project_root / "start_system.sh"
    with open(startup_script, "w") as f:
        f.write(shell_content)
    
    # Make executable on Unix systems
    if platform.system() != "Windows":
        os.chmod(startup_script, 0o755)

def main():
    """Main setup function"""
    print("Smart Industry IoT System Setup")
    print("=" * 50)
    
    project_root = Path(__file__).parent
    print(f"Project directory: {project_root}")
    
    # Install dependencies
    install_dependencies()
    
    # Setup MQTT broker
    setup_mqtt_broker()
    
    # Initialize AI models
    initialize_ai_models()
    
    # Create startup scripts
    create_startup_scripts()
    
    print("\n" + "=" * 50)
    print("Setup Complete!")
    print("\nTo start the system:")
    if platform.system() == "Windows":
        print("  Double-click start_system.bat")
        print("  Or run: start_system.bat")
    else:
        print("  Run: ./start_system.sh")
        print("  Or: bash start_system.sh")
    
    print("\nSystem URLs:")
    print("  Backend API: http://localhost:8000")
    print("  Dashboard: http://localhost:8080")
    print("  API Docs: http://localhost:8000/docs")
    
    print("\nManual startup (if scripts don't work):")
    print("1. Backend: cd backend && python -m uvicorn backend_main:app --reload --host 0.0.0.0 --port 8000")
    print("2. Sensors: cd iot && python simulate_sensors.py --http")
    print("3. Vision: cd vision && python vision_service.py")
    print("4. Dashboard: cd dashboard && python -m http.server 8080")

if __name__ == "__main__":
    main()