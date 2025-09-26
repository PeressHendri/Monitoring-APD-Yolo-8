#!/usr/bin/env python3
"""
Test script for Network APD Monitoring Server
============================================

This script tests the network server for common errors and issues.
"""

import os
import sys
import json
import time
import traceback

def test_imports():
    """Test if all required modules can be imported"""
    print("🔍 Testing imports...")
    
    try:
        import cv2
        print("✅ OpenCV imported successfully")
    except ImportError as e:
        print(f"❌ OpenCV import failed: {e}")
        return False
    
    try:
        import numpy as np
        print("✅ NumPy imported successfully")
    except ImportError as e:
        print(f"❌ NumPy import failed: {e}")
        return False
    
    try:
        from ultralytics import YOLO
        print("✅ Ultralytics imported successfully")
    except ImportError as e:
        print(f"❌ Ultralytics import failed: {e}")
        return False
    
    try:
        import flask
        print("✅ Flask imported successfully")
    except ImportError as e:
        print(f"❌ Flask import failed: {e}")
        return False
    
    try:
        from flask_cors import CORS
        print("✅ Flask-CORS imported successfully")
    except ImportError as e:
        print(f"❌ Flask-CORS import failed: {e}")
        return False
    
    try:
        import pygame
        print("✅ Pygame imported successfully")
    except ImportError as e:
        print(f"❌ Pygame import failed: {e}")
        return False
    
    try:
        import psutil
        print("✅ Psutil imported successfully")
    except ImportError as e:
        print(f"❌ Psutil import failed: {e}")
        return False
    
    return True

def test_device_config():
    """Test device configuration"""
    print("\n🔍 Testing device configuration...")
    
    try:
        import torch
        cuda_available = torch.cuda.is_available()
        print(f"CUDA available: {cuda_available}")
        
        if not cuda_available:
            print("⚠️ CUDA not available, will use CPU")
            # Update settings.json to use CPU
            if os.path.exists('settings.json'):
                with open('settings.json', 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                settings['device'] = 'cpu'
                with open('settings.json', 'w', encoding='utf-8') as f:
                    json.dump(settings, f, ensure_ascii=False, indent=2)
                print("✅ Settings updated to use CPU")
        else:
            print("✅ CUDA available, can use GPU")
        
        return True
    except Exception as e:
        print(f"❌ Device config test failed: {e}")
        return False

def test_camera():
    """Test camera functionality"""
    print("\n🔍 Testing camera...")
    
    try:
        import cv2
        
        # Test camera index 0
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret and frame is not None:
                print(f"✅ Camera 0 working - Resolution: {frame.shape[1]}x{frame.shape[0]}")
                cap.release()
                return True
            else:
                print("❌ Camera 0 opened but cannot read frame")
                cap.release()
                return False
        else:
            print("❌ Camera 0 cannot be opened")
            return False
    except Exception as e:
        print(f"❌ Camera test failed: {e}")
        return False

def test_network_server():
    """Test network server import and basic functionality"""
    print("\n🔍 Testing network server...")
    
    try:
        # Test import
        import network_server
        print("✅ Network server imported successfully")
        
        # Test monitor creation
        monitor = network_server.NetworkAPDMonitor()
        print("✅ NetworkAPDMonitor created successfully")
        
        # Test basic methods
        ip = monitor.get_local_ip()
        print(f"✅ Local IP detected: {ip}")
        
        return True
    except Exception as e:
        print(f"❌ Network server test failed: {e}")
        print(f"Traceback: {traceback.format_exc()}")
        return False

def test_flask_app():
    """Test Flask app creation"""
    print("\n🔍 Testing Flask app...")
    
    try:
        from flask import Flask
        from flask_cors import CORS
        
        app = Flask(__name__)
        CORS(app)
        print("✅ Flask app created successfully")
        
        return True
    except Exception as e:
        print(f"❌ Flask app test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Starting Network APD Monitoring Server Tests")
    print("=" * 60)
    
    tests = [
        ("Import Tests", test_imports),
        ("Device Configuration", test_device_config),
        ("Camera Test", test_camera),
        ("Network Server", test_network_server),
        ("Flask App", test_flask_app)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n📈 Summary: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Server should work correctly.")
        return True
    else:
        print("⚠️ Some tests failed. Please check the errors above.")
        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
