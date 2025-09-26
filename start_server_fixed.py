#!/usr/bin/env python3
"""
Fixed Network APD Monitoring Server Startup
==========================================

This script starts the network server with proper error handling
and warning suppression.
"""

import os
import sys
import warnings
import logging

def suppress_warnings():
    """Suppress common warnings that don't affect functionality"""
    # Suppress pygame warnings
    warnings.filterwarnings("ignore", category=UserWarning, module="pygame")
    
    # Suppress OpenCV warnings
    warnings.filterwarnings("ignore", category=UserWarning, module="cv2")
    
    # Suppress setuptools warnings
    warnings.filterwarnings("ignore", category=UserWarning, module="pkg_resources")
    
    # Suppress ultralytics warnings
    warnings.filterwarnings("ignore", category=UserWarning, module="ultralytics")

def setup_logging():
    """Setup logging to reduce noise"""
    # Reduce OpenCV logging
    os.environ['OPENCV_LOG_LEVEL'] = 'ERROR'
    
    # Reduce ultralytics logging
    logging.getLogger('ultralytics').setLevel(logging.ERROR)
    
    # Reduce pygame logging
    logging.getLogger('pygame').setLevel(logging.ERROR)

def check_dependencies():
    """Check if all required dependencies are available"""
    required_modules = [
        'cv2', 'numpy', 'ultralytics', 'flask', 'flask_cors', 
        'pygame', 'psutil', 'torch'
    ]
    
    missing = []
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    
    if missing:
        print(f"❌ Missing required modules: {', '.join(missing)}")
        print("Please install missing dependencies:")
        print(f"pip install {' '.join(missing)}")
        return False
    
    return True

def fix_device_config():
    """Fix device configuration to use CPU if CUDA is not available"""
    try:
        import torch
        if not torch.cuda.is_available():
            # Update settings.json to use CPU
            if os.path.exists('settings.json'):
                import json
                with open('settings.json', 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                settings['device'] = 'cpu'
                with open('settings.json', 'w', encoding='utf-8') as f:
                    json.dump(settings, f, ensure_ascii=False, indent=2)
                print("🔧 Device configuration updated to CPU")
    except Exception as e:
        print(f"⚠️ Could not fix device config: {e}")

def main():
    """Main startup function"""
    print("🚀 Starting Network APD Monitoring Server (Fixed Version)")
    print("=" * 60)
    
    # Suppress warnings
    suppress_warnings()
    setup_logging()
    
    # Check dependencies
    print("🔍 Checking dependencies...")
    if not check_dependencies():
        print("❌ Please install missing dependencies and try again.")
        sys.exit(1)
    print("✅ All dependencies available")
    
    # Fix device configuration
    print("🔧 Configuring device...")
    fix_device_config()
    
    # Start the server
    print("🌐 Starting network server...")
    try:
        import network_server
        print("✅ Server started successfully!")
        print("\n📱 Access the server at:")
        print(f"   • Main Dashboard: http://localhost:5000")
        print(f"   • Network Dashboard: http://localhost:5000/network")
        print(f"   • Violation Monitor: http://localhost:5000/violation_dashboard")
        print("\n🛑 Press Ctrl+C to stop the server")
        
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"\n❌ Server error: {e}")
        print("Please check the error message and try again")
        sys.exit(1)
    finally:
        print("👋 Goodbye!")

if __name__ == '__main__':
    main()
