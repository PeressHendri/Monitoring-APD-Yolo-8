#!/usr/bin/env python3
"""
Main Application - APD Monitoring System
========================================

Main application menggunakan hirarki OOP yang bersih.

Author: AI Assistant
Date: 2024
"""

import sys
import os
import warnings
from core import APDDetector, WebServer

# Suppress warnings
warnings.filterwarnings("ignore", category=UserWarning, module="pygame")
warnings.filterwarnings("ignore", category=FutureWarning)

def main():
    """Main application entry point"""
    print("🚀 APD Monitoring System - Starting...")
    print("=" * 50)
    
    try:
        # Initialize APD detector
        print("🔄 Initializing APD detector...")
        detector = APDDetector()
        
        # Start camera
        print("🔄 Starting camera...")
        if not detector.start_camera():
            print("❌ Failed to start camera. Exiting...")
            return 1
        
        # Initialize web server
        print("🔄 Initializing web server...")
        server = WebServer(detector, host="0.0.0.0", port=5000)
        
        # Run server
        print("✅ System ready!")
        print("🌐 Web interface available at:")
        print("   - Main Dashboard: http://localhost:5000")
        print("   - Network Dashboard: http://localhost:5000/network")
        print("   - Violation Dashboard: http://localhost:5000/violations")
        print("   - Video Feed: http://localhost:5000/video_feed")
        print("   - Violation Feed: http://localhost:5000/violation_feed")
        print("\nPress Ctrl+C to stop...")
        
        server.run(debug=False)
        
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        detector.stop_camera()
        print("✅ Shutdown complete")
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == '__main__':
    sys.exit(main())
