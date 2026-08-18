#!/usr/bin/env python3
"""
Smart Industry IoT System Controller
Orchestrates all system components for plug-and-play operation
"""

import os
import sys
import time
import signal
import subprocess
import threading
import webbrowser
from pathlib import Path
from datetime import datetime
import argparse

class SystemController:
    def __init__(self, project_root=None):
        self.project_root = Path(project_root or Path(__file__).parent).resolve()
        self.processes = {}
        self.running = False
        self.start_time = None
        
        # Component configurations
        self.components = {
            "backend": {
                "name": "Backend API Server",
                "cmd": [sys.executable, "-m", "uvicorn", "backend_main:app", 
                       "--reload", "--host", "0.0.0.0", "--port", "8000"],
                "cwd": self.project_root / "backend",
                "url": "http://localhost:8000",
                "health_endpoint": "http://localhost:8000/"
            },
            "sensors": {
                "name": "Sensor Simulator",
                "cmd": [sys.executable, "hardware_simulator.py", "--scenario", "normal", "--http-only"],
                "cwd": self.project_root / "iot",
                "url": None,
                "health_endpoint": None
            },
            "vision": {
                "name": "Vision Service",
                "cmd": [sys.executable, "vision_service.py"],
                "cwd": self.project_root / "vision",
                "url": None,
                "health_endpoint": None
            },
            "dashboard": {
                "name": "Web Dashboard",
                "cmd": [sys.executable, "-m", "http.server", "8080"],
                "cwd": self.project_root / "dashboard",
                "url": "http://localhost:8080",
                "health_endpoint": None
            }
        }
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle system signals for graceful shutdown"""
        print(f"\nReceived signal {signum}, shutting down...")
        self.stop_all_components()
        sys.exit(0)
    
    def check_prerequisites(self):
        """Check if all required files and dependencies exist"""
        print("🔍 Checking system prerequisites...")
        
        issues = []
        
        # Check Python version
        if sys.version_info < (3, 8):
            issues.append(f"Python 3.8+ required, found {sys.version}")
        
        # Check required directories
        required_dirs = ["backend", "iot", "vision", "dashboard"]
        for dir_name in required_dirs:
            dir_path = self.project_root / dir_name
            if not dir_path.exists():
                issues.append(f"Missing directory: {dir_path}")
        
        # Check critical files
        critical_files = [
            "backend/backend_main.py",
            "iot/hardware_simulator.py",
            "vision/vision_service.py",
            "dashboard/index.html"
        ]
        
        for file_path in critical_files:
            full_path = self.project_root / file_path
            if not full_path.exists():
                issues.append(f"Missing file: {full_path}")
        
        # Check if AI models exist, create if needed
        models_to_check = [
            "vision/risk_lstm.pt"
        ]
        
        for model_path in models_to_check:
            full_path = self.project_root / model_path
            if not full_path.exists():
                print(f"⚠️  AI model missing: {model_path}")
                print("   Will be created on first run")
        
        if issues:
            print("\n❌ System prerequisites not met:")
            for issue in issues:
                print(f"   • {issue}")
            return False
        
        print("✅ All prerequisites met")
        return True
    
    def start_component(self, component_name, delay=0):
        """Start a specific system component"""
        if component_name not in self.components:
            print(f"Unknown component: {component_name}")
            return False
        
        if delay > 0:
            time.sleep(delay)
        
        component = self.components[component_name]
        print(f"🚀 Starting {component['name']}...")
        
        try:
            # Create startup environment
            env = os.environ.copy()
            env['PYTHONPATH'] = str(self.project_root)
            
            # Start the process
            process = subprocess.Popen(
                component['cmd'],
                cwd=component['cwd'],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1
            )
            
            self.processes[component_name] = {
                'process': process,
                'config': component,
                'start_time': datetime.now()
            }
            
            # Start output monitoring thread
            threading.Thread(
                target=self._monitor_component_output,
                args=(component_name,),
                daemon=True
            ).start()
            
            print(f"✅ {component['name']} started (PID: {process.pid})")
            
            if component['url']:
                print(f"   🌐 URL: {component['url']}")
            
            return True
            
        except Exception as e:
            print(f"❌ Failed to start {component['name']}: {e}")
            return False
    
    def _monitor_component_output(self, component_name):
        """Monitor and log component output"""
        process_info = self.processes.get(component_name)
        if not process_info:
            return
        
        process = process_info['process']
        component_config = process_info['config']
        
        try:
            for line in iter(process.stdout.readline, ''):
                if not line:
                    break
                
                # Log output with component prefix
                timestamp = datetime.now().strftime("%H:%M:%S")
                print(f"[{timestamp}] [{component_name}] {line.rstrip()}")
                
        except Exception as e:
            print(f"Error monitoring {component_name}: {e}")
    
    def stop_component(self, component_name):
        """Stop a specific system component"""
        if component_name not in self.processes:
            print(f"Component {component_name} is not running")
            return
        
        process_info = self.processes[component_name]
        process = process_info['process']
        config = process_info['config']
        
        print(f"🛑 Stopping {config['name']}...")
        
        try:
            # Graceful shutdown
            process.terminate()
            
            # Wait for graceful shutdown
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                # Force kill if graceful shutdown fails
                print(f"   Force killing {config['name']}...")
                process.kill()
                process.wait()
            
            print(f"✅ {config['name']} stopped")
            del self.processes[component_name]
            
        except Exception as e:
            print(f"❌ Error stopping {config['name']}: {e}")
    
    def start_all_components(self, open_browser=True):
        """Start all system components in the correct order"""
        print("\n🏭 Starting Smart Industry IoT System")
        print("=" * 50)
        
        self.running = True
        self.start_time = datetime.now()
        
        # Start components in dependency order with delays
        startup_sequence = [
            ("backend", 0),      # Start backend first
            ("sensors", 3),      # Wait for backend to be ready
            ("vision", 1),       # Start vision service
            ("dashboard", 2)     # Start dashboard last
        ]
        
        for component_name, delay in startup_sequence:
            if not self.running:  # Check if shutdown was requested
                break
                
            success = self.start_component(component_name, delay)
            if not success:
                print(f"Failed to start {component_name}, continuing anyway...")
        
        if self.running:
            print("\n" + "=" * 50)
            print("🎉 System startup complete!")
            self.print_system_status()
            
            # Open browser to dashboard
            if open_browser:
                dashboard_url = "http://localhost:8080"
                print(f"\n🌐 Opening dashboard: {dashboard_url}")
                try:
                    webbrowser.open(dashboard_url)
                except:
                    print("   Could not auto-open browser")
            
            print("\nPress Ctrl+C to stop the system")
    
    def stop_all_components(self):
        """Stop all running components"""
        print("\n🛑 Stopping all components...")
        self.running = False
        
        # Stop components in reverse order
        component_names = list(self.processes.keys())
        component_names.reverse()
        
        for component_name in component_names:
            self.stop_component(component_name)
        
        print("✅ All components stopped")
    
    def print_system_status(self):
        """Print current system status"""
        print("\n📊 System Status:")
        print("-" * 30)
        
        for name, config in self.components.items():
            if name in self.processes:
                process_info = self.processes[name]
                uptime = datetime.now() - process_info['start_time']
                status = f"✅ Running (uptime: {uptime})"
                if config['url']:
                    status += f"\n      URL: {config['url']}"
            else:
                status = "❌ Stopped"
            
            print(f"{config['name']:20} {status}")
        
        if self.start_time:
            total_uptime = datetime.now() - self.start_time
            print(f"\nTotal system uptime: {total_uptime}")
    
    def restart_component(self, component_name):
        """Restart a specific component"""
        print(f"🔄 Restarting {component_name}...")
        
        if component_name in self.processes:
            self.stop_component(component_name)
            time.sleep(2)
        
        self.start_component(component_name)
    
    def change_sensor_scenario(self, scenario):
        """Change the sensor simulation scenario"""
        valid_scenarios = ["normal", "risky", "gas_leak", "high_temp", "gradual_danger", "emergency"]
        
        if scenario not in valid_scenarios:
            print(f"Invalid scenario. Valid options: {valid_scenarios}")
            return False
        
        print(f"🔄 Changing sensor scenario to: {scenario}")
        
        # Stop current sensor simulator
        if "sensors" in self.processes:
            self.stop_component("sensors")
            time.sleep(1)
        
        # Update sensor command with new scenario
        self.components["sensors"]["cmd"] = [
            sys.executable, "hardware_simulator.py", 
            "--scenario", scenario, "--http-only"
        ]
        
        # Restart sensor simulator
        return self.start_component("sensors")
    
    def interactive_mode(self):
        """Run in interactive mode with command prompt"""
        print("\n🎮 Interactive Mode")
        print("Available commands:")
        print("  status          - Show system status")
        print("  restart <comp>  - Restart component (backend|sensors|vision|dashboard)")
        print("  scenario <name> - Change sensor scenario")
        print("  stop            - Stop all components")
        print("  quit/exit       - Exit interactive mode")
        print()
        
        while self.running:
            try:
                cmd = input("system> ").strip().lower()
                
                if cmd in ['quit', 'exit', 'q']:
                    break
                elif cmd == 'status':
                    self.print_system_status()
                elif cmd == 'stop':
                    self.stop_all_components()
                    break
                elif cmd.startswith('restart '):
                    component = cmd.split(' ', 1)[1]
                    self.restart_component(component)
                elif cmd.startswith('scenario '):
                    scenario = cmd.split(' ', 1)[1]
                    self.change_sensor_scenario(scenario)
                elif cmd == 'help':
                    print("Available commands: status, restart <comp>, scenario <name>, stop, quit")
                elif cmd:
                    print(f"Unknown command: {cmd}. Type 'help' for available commands.")
                    
            except KeyboardInterrupt:
                break
            except EOFError:
                break
        
        print("Exiting interactive mode...")


def main():
    parser = argparse.ArgumentParser(description="Smart Industry IoT System Controller")
    parser.add_argument("--no-browser", action="store_true", 
                       help="Don't auto-open browser")
    parser.add_argument("--interactive", "-i", action="store_true",
                       help="Run in interactive mode")
    parser.add_argument("--scenario", choices=[
        "normal", "risky", "gas_leak", "high_temp", "gradual_danger", "emergency"
    ], default="normal", help="Initial sensor scenario")
    parser.add_argument("--check-only", action="store_true",
                       help="Only check prerequisites, don't start system")
    
    args = parser.parse_args()
    
    # Create controller
    controller = SystemController()
    
    # Check prerequisites
    if not controller.check_prerequisites():
        print("\nPlease fix the issues above and try again.")
        sys.exit(1)
    
    if args.check_only:
        print("✅ System is ready to run")
        sys.exit(0)
    
    # Set initial sensor scenario
    if args.scenario != "normal":
        controller.change_sensor_scenario(args.scenario)
    
    try:
        # Start all components
        controller.start_all_components(open_browser=not args.no_browser)
        
        if args.interactive:
            # Run interactive mode
            controller.interactive_mode()
        else:
            # Just wait for shutdown signal
            while controller.running:
                time.sleep(1)
                
    except KeyboardInterrupt:
        print("\nShutdown requested by user")
    finally:
        controller.stop_all_components()


if __name__ == "__main__":
    main()