#!/usr/bin/env python3
"""
Network APD Monitoring Server Startup Script
===========================================

This script provides an easy way to start the network-enabled
APD monitoring server with proper configuration and error handling.

Usage:
    python start_network_server.py

Features:
- Automatic dependency checking
- Network configuration validation
- Error handling and recovery
- System information display
- Easy server management
"""

import os
import sys
import json
import subprocess
import socket
import time
from datetime import datetime

def check_dependencies():
    """Check if required dependencies are installed"""
    required_packages = [
        'flask',
        'flask_cors',
        'opencv-python',
        'ultralytics',
        'numpy',
        'pygame',
        'psutil'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print("❌ Missing required packages:")
        for package in missing_packages:
            print(f"   • {package}")
        print("\n💡 Install missing packages with:")
        print(f"   pip install {' '.join(missing_packages)}")
        return False
    
    return True

def check_network_config():
    """Check and validate network configuration"""
    config_file = 'network_config.json'
    
    if not os.path.exists(config_file):
        print(f"⚠️  Network config file '{config_file}' not found")
        print("   Using default configuration...")
        return True
    
    try:
        with open(config_file, 'r') as f:
            config = json.load(f)
        
        # Validate required settings
        network_settings = config.get('network_settings', {})
        if 'host' not in network_settings:
            print("⚠️  Missing 'host' in network settings")
            return False
        if 'port' not in network_settings:
            print("⚠️  Missing 'port' in network settings")
            return False
        
        print("✅ Network configuration validated")
        return True
        
    except json.JSONDecodeError as e:
        print(f"❌ Invalid JSON in network config: {e}")
        return False
    except Exception as e:
        print(f"❌ Error reading network config: {e}")
        return False

def get_local_ip():
    """Get the local IP address"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception:
        return "127.0.0.1"

def check_port_availability(port):
    """Check if the specified port is available"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(('', port))
        s.close()
        return True
    except OSError:
        return False

def display_startup_info():
    """Display startup information"""
    local_ip = get_local_ip()
    
    print("\n" + "="*60)
    print("🌐 NETWORK APD MONITORING SERVER")
    print("="*60)
    print(f"📅 Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🌍 Server IP: {local_ip}")
    print(f"🔌 Port: 5000")
    print(f"🏷️  Server Name: APD Monitoring Server")
    print("\n📱 ACCESS FROM OTHER DEVICES:")
    print(f"   • Main Dashboard: http://{local_ip}:5000")
    print(f"   • Network Dashboard: http://{local_ip}:5000/network")
    print(f"   • API Status: http://{local_ip}:5000/api/network/status")
    print(f"   • Health Check: http://{local_ip}:5000/health")
    print("\n🔧 FEATURES:")
    print("   • Multi-device access")
    print("   • Real-time video streaming")
    print("   • CORS support for web browsers")
    print("   • Rate limiting for security")
    print("   • Network discovery")
    print("\n⚠️  SECURITY NOTES:")
    print("   • Server is accessible from local network")
    print("   • Rate limiting is enabled")
    print("   • No authentication by default")
    print("   • Consider firewall settings")
    print("\n🛑 To stop server: Press Ctrl+C")
    print("="*60)

def main():
    """Main startup function"""
    print("🚀 Starting Network APD Monitoring Server...")
    
    # Check dependencies
    print("\n📦 Checking dependencies...")
    if not check_dependencies():
        print("\n❌ Please install missing dependencies and try again.")
        sys.exit(1)
    print("✅ All dependencies satisfied")
    
    # Check network configuration
    print("\n⚙️  Validating network configuration...")
    if not check_network_config():
        print("\n❌ Network configuration validation failed.")
        sys.exit(1)
    print("✅ Network configuration valid")
    
    # Check port availability
    print("\n🔌 Checking port availability...")
    if not check_port_availability(5000):
        print("⚠️  Port 5000 is already in use")
        print("   Please stop the existing service or change the port")
        sys.exit(1)
    print("✅ Port 5000 is available")
    
    # Check if network_server.py exists
    if not os.path.exists('network_server.py'):
        print("❌ network_server.py not found")
        print("   Please ensure you're in the correct directory")
        sys.exit(1)
    
    # Display startup information
    display_startup_info()
    
    # Start the server
    print("\n🔄 Starting server...")
    try:
        # Import and run the network server
        import network_server
        print("✅ Server started successfully!")
        
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"\n❌ Server error: {e}")
        print("   Please check the error message and try again")
        sys.exit(1)
    finally:
        print("👋 Goodbye!")

if __name__ == '__main__':
    main()
