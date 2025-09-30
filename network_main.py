#!/usr/bin/env python3
"""
Network Main Application - APD Monitoring System
================================================

Network application menggunakan hirarki OOP yang bersih.

Author: AI Assistant
Date: 2024
"""

import sys
import os
import warnings
import json
import time
from flask import Flask, request, jsonify
from flask_cors import CORS
from core import APDDetector, WebServer

# Suppress warnings
warnings.filterwarnings("ignore", category=UserWarning, module="pygame")
warnings.filterwarnings("ignore", category=FutureWarning)

class NetworkAPDMonitor(APDDetector):
    """Network-enabled APD monitor dengan client management"""
    
    def __init__(self, model_path: str = "runs/train/apd_detection_combined3/weights/best.pt"):
        super().__init__(model_path)
        self.clients = {}
        self.rate_limits = {}
        self.max_connections = 50
        self.requests_per_minute = 60
        
        # Load network config
        self.network_config = self._load_network_config()
        self._apply_network_settings()
    
    def _load_network_config(self) -> dict:
        """Load network configuration"""
        try:
            with open('network_config.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("⚠️ Network config not found, using defaults")
            return {
                "network_settings": {
                    "host": "0.0.0.0",
                    "port": 5000,
                    "debug": False,
                    "threaded": True,
                    "allow_remote_access": True,
                    "cors_enabled": True,
                    "max_connections": 50
                },
                "security": {
                    "enable_auth": False,
                    "allowed_ips": [],
                    "blocked_ips": [],
                    "rate_limit": {
                        "enabled": True,
                        "requests_per_minute": 60
                    }
                }
            }
    
    def _apply_network_settings(self):
        """Apply network settings"""
        net_settings = self.network_config.get('network_settings', {})
        self.max_connections = net_settings.get('max_connections', 50)
        
        security = self.network_config.get('security', {})
        rate_limit = security.get('rate_limit', {})
        self.requests_per_minute = rate_limit.get('requests_per_minute', 60)
    
    def add_client(self, client_ip: str) -> bool:
        """Add client dengan rate limiting"""
        if len(self.clients) >= self.max_connections:
            print(f"⚠️ Max connections reached, rejecting {client_ip}")
            return False
        
        self.clients[client_ip] = {
            'connected_at': time.time(),
            'last_request': time.time(),
            'request_count': 0
        }
        print(f"✅ Client connected: {client_ip}")
        return True
    
    def check_rate_limit(self, client_ip: str) -> bool:
        """Check rate limit untuk client"""
        if client_ip not in self.clients:
            return True
        
        current_time = time.time()
        client_data = self.clients[client_ip]
        
        # Reset counter setiap menit
        if current_time - client_data['last_request'] > 60:
            client_data['request_count'] = 0
            client_data['last_request'] = current_time
        
        client_data['request_count'] += 1
        
        if client_data['request_count'] > self.requests_per_minute:
            print(f"⚠️ Rate limit exceeded for {client_ip}")
            return False
        
        return True
    
    def remove_client(self, client_ip: str):
        """Remove client"""
        if client_ip in self.clients:
            del self.clients[client_ip]
            print(f"✅ Client disconnected: {client_ip}")

class NetworkWebServer(WebServer):
    """Network-enabled web server"""
    
    def __init__(self, detector: NetworkAPDMonitor, host: str = "0.0.0.0", port: int = 5000):
        super().__init__(detector, host, port)
        self.detector = detector
        self._setup_network_routes()
        self._setup_cors()
    
    def _setup_cors(self):
        """Setup CORS untuk network access"""
        CORS(self.app, origins="*")
    
    def _setup_network_routes(self):
        """Setup network-specific routes"""
        
        @self.app.before_request
        def before_request():
            """Handle client connection dan rate limiting"""
            client_ip = request.remote_addr
            
            # Add client
            if not self.detector.add_client(client_ip):
                return jsonify({'error': 'Max connections reached'}), 503
            
            # Check rate limit
            if not self.detector.check_rate_limit(client_ip):
                return jsonify({'error': 'Rate limit exceeded'}), 429
        
        @self.app.after_request
        def after_request(response):
            """Add CORS headers"""
            response.headers.add('Access-Control-Allow-Origin', '*')
            response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
            response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
            return response
        
        @self.app.route('/api/network_info')
        def api_network_info():
            """API untuk network information"""
            return jsonify({
                'server_name': 'APD Monitoring Server',
                'version': '1.0.0',
                'host': self.host,
                'port': self.port,
                'clients_connected': len(self.detector.clients),
                'max_connections': self.detector.max_connections,
                'uptime': time.time() - getattr(self.detector, 'start_time', time.time()),
                'features': [
                    'Real-time video streaming',
                    'APD violation detection',
                    'Multi-device access',
                    'Local network support'
                ]
            })
        
        @self.app.route('/api/system_info')
        def api_system_info():
            """API untuk system information"""
            status = self.detector.get_status()
            return jsonify({
                'system': {
                    'is_running': status['is_running'],
                    'fps': status['fps'],
                    'inference_ms': status['inference_ms'],
                    'model_loaded': status['model_loaded']
                },
                'detections': {
                    'helmet_count': status['helmet_count'],
                    'no_helmet_count': status['no_helmet_count'],
                    'vest_count': status['vest_count'],
                    'no_vest_count': status['no_vest_count'],
                    'strap_ok_count': status['strap_ok_count'],
                    'strap_not_ok_count': status['strap_not_ok_count']
                },
                'tracking': {
                    'tracked_persons': status['tracked_persons']
                }
            })

def main():
    """Main network application entry point"""
    print("🚀 APD Monitoring System - Network Mode")
    print("=" * 50)
    
    try:
        # Initialize network APD detector
        print("🔄 Initializing network APD detector...")
        detector = NetworkAPDMonitor()
        detector.start_time = time.time()
        
        # Start camera
        print("🔄 Starting camera...")
        if not detector.start_camera():
            print("❌ Failed to start camera. Exiting...")
            return 1
        
        # Initialize network web server
        print("🔄 Initializing network web server...")
        server = NetworkWebServer(detector, host="0.0.0.0", port=5000)
        
        # Run server
        print("✅ Network system ready!")
        print("🌐 Network interface available at:")
        print("   - Main Dashboard: http://0.0.0.0:5000")
        print("   - Dashboard Jaringan: (digabung) http://0.0.0.0:5000")
        print("   - Violation Dashboard: http://0.0.0.0:5000/violations")
        print("   - API Status: http://0.0.0.0:5000/api/status")
        print("   - API Network Info: http://0.0.0.0:5000/api/network_info")
        print("   - API System Info: http://0.0.0.0:5000/api/system_info")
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
    import time
    sys.exit(main())
