#!/usr/bin/env python3
"""
Network-enabled APD Monitoring Server
=====================================

This server allows multiple devices on the local network to access
the APD monitoring system simultaneously.

Features:
- Multi-device access via local network
- Real-time video streaming
- CORS support for web browsers
- Rate limiting for security
- Network discovery and status

Usage:
    python network_server.py

Access from other devices:
    http://[SERVER_IP]:5000
"""

import os
import sys
import json
import socket
import threading
import time
from datetime import datetime
from flask import Flask, render_template, Response, jsonify, request, send_from_directory
from flask_cors import CORS
import cv2
import numpy as np
from ultralytics import YOLO
import sqlite3
from collections import defaultdict
import pygame
import psutil

# Import the original WebAPDMonitor class
from web_monitor import WebAPDMonitor

class NetworkAPDMonitor(WebAPDMonitor):
    """Extended APD Monitor with network capabilities"""
    
    def __init__(self, model_path="runs/train/chinstrap_v9i/weights/best.pt"):
        # Fix device configuration before calling super()
        self._fix_device_config()
        super().__init__(model_path)
        
        # Network-specific settings
        self.network_config = self.load_network_config()
        self.connected_clients = set()
        self.client_sessions = {}
        self.rate_limits = {}
        self.server_start_time = time.time()
        
        # Network discovery
        self.server_ip = self.get_local_ip()
        self.server_name = self.network_config.get('network_info', {}).get('server_name', 'APD Monitoring Server')
        
        print(f"🌐 Network Server initialized")
        print(f"📡 Server IP: {self.server_ip}")
        print(f"🏷️  Server Name: {self.server_name}")
    
    def _fix_device_config(self):
        """Fix device configuration to use CPU if CUDA is not available"""
        try:
            import torch
            if not torch.cuda.is_available():
                # Update settings to use CPU
                if os.path.exists('settings.json'):
                    with open('settings.json', 'r', encoding='utf-8') as f:
                        settings = json.load(f)
                    settings['device'] = 'cpu'
                    with open('settings.json', 'w', encoding='utf-8') as f:
                        json.dump(settings, f, ensure_ascii=False, indent=2)
                    print("🔧 Device configuration updated to CPU")
        except Exception as e:
            print(f"⚠️ Could not fix device config: {e}")
    
    def load_network_config(self):
        """Load network configuration"""
        try:
            if os.path.exists('network_config.json'):
                with open('network_config.json', 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"⚠️ Failed to load network config: {e}")
        
        # Default network config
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
    
    def get_local_ip(self):
        """Get the local IP address of this machine"""
        try:
            # Connect to a remote server to determine local IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception:
            try:
                # Fallback method
                hostname = socket.gethostname()
                local_ip = socket.gethostbyname(hostname)
                return local_ip
            except Exception:
                return "127.0.0.1"
    
    def get_client_ip(self):
        """Get client IP address"""
        if request.headers.get('X-Forwarded-For'):
            return request.headers.get('X-Forwarded-For').split(',')[0].strip()
        return request.remote_addr
    
    def check_rate_limit(self, client_ip):
        """Check if client is within rate limits"""
        if not self.network_config.get('security', {}).get('rate_limit', {}).get('enabled', True):
            return True
        
        now = time.time()
        requests_per_minute = self.network_config.get('security', {}).get('rate_limit', {}).get('requests_per_minute', 60)
        
        if client_ip not in self.rate_limits:
            self.rate_limits[client_ip] = []
        
        # Clean old requests (older than 1 minute)
        self.rate_limits[client_ip] = [req_time for req_time in self.rate_limits[client_ip] if now - req_time < 60]
        
        # Check if under limit
        if len(self.rate_limits[client_ip]) < requests_per_minute:
            self.rate_limits[client_ip].append(now)
            return True
        
        return False
    
    def get_system_info(self):
        """Get comprehensive system information"""
        try:
            # CPU and Memory usage
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            
            # Network connections
            connections = len(psutil.net_connections())
            
            # Server uptime
            uptime_seconds = time.time() - self.server_start_time
            uptime_str = f"{int(uptime_seconds//3600):02d}:{int((uptime_seconds%3600)//60):02d}:{int(uptime_seconds%60):02d}"
            
            return {
                'server_ip': self.server_ip,
                'server_name': self.server_name,
                'uptime': uptime_str,
                'uptime_seconds': uptime_seconds,
                'connected_clients': len(self.connected_clients),
                'cpu_usage': round(cpu_percent, 1),
                'memory_usage': round(memory.percent, 1),
                'memory_available': round(memory.available / (1024**3), 2),  # GB
                'network_connections': connections,
                'camera_status': 'Active' if self.is_running else 'Inactive',
                'model_loaded': bool(self.model),
                'ensemble_enabled': getattr(self, 'ensemble_enabled', False),
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {
                'error': f"Failed to get system info: {e}",
                'server_ip': self.server_ip,
                'timestamp': datetime.now().isoformat()
            }
    
    def generate_violation_frames(self):
        """Generate frames only when APD violations are detected (people not wearing proper safety equipment)"""
        violation_display_duration = 8.0  # Show violation frame for 8 seconds
        last_violation_time = 0
        violation_frame = None
        no_violation_displayed = False
        error_count = 0
        max_errors = 10
        
        while True:
            try:
                current_time = time.time()
                
                # Check if we have recent violations
                has_recent_violation = False
                if hasattr(self, 'recent_violations'):
                    for key, violation_data in self.recent_violations.items():
                        if current_time - violation_data.get('last_ts', 0) < violation_display_duration:
                            has_recent_violation = True
                            break
                
                # Check if we have current violations (people not wearing APD)
                current_violations = (self.current_no_helmet_count > 0 or 
                                    self.current_no_vest_count > 0 or 
                                    getattr(self, 'current_strap_not_ok_count', 0) > 0)
                
                # Check if people are wearing APD correctly (no violations)
                people_wearing_apd = (self.current_helmet_count > 0 or self.current_vest_count > 0)
                all_compliant = people_wearing_apd and not current_violations
                
                if has_recent_violation or current_violations:
                    # Get current frame and process it when violations detected
                    try:
                        frame = self.get_frame()
                        if frame is not None:
                            violation_frame = frame.copy()
                            last_violation_time = current_time
                            no_violation_displayed = False
                            error_count = 0  # Reset error count on success
                    except Exception as e:
                        print(f"⚠️ Error getting frame: {e}")
                        error_count += 1
                        if error_count >= max_errors:
                            # Show error message after too many errors
                            error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                            cv2.putText(error_frame, "KESALAHAN KAMERA", (150, 200), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                            cv2.putText(error_frame, "Periksa koneksi kamera", (100, 250), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                            ret, buffer = cv2.imencode('.jpg', error_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                            if ret:
                                frame_bytes = buffer.tobytes()
                                yield (b'--frame\r\n'
                                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                            time.sleep(5)  # Wait longer on camera errors
                            continue
                
                # Display violation frame if we have violations
                if (violation_frame is not None and 
                    current_time - last_violation_time < violation_display_duration and
                    (has_recent_violation or current_violations)):
                    
                    # Add violation overlay
                    overlay_frame = violation_frame.copy()
                    
                    # Add violation text overlay
                    cv2.putText(overlay_frame, "PELANGGARAN APD TERDETEKSI", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                    cv2.putText(overlay_frame, f"Waktu: {datetime.now().strftime('%H:%M:%S')}", 
                               (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                    
                    # Add violation details
                    violation_details = []
                    if self.current_no_helmet_count > 0:
                        violation_details.append(f"Tidak Pakai Helm: {self.current_no_helmet_count}")
                    if self.current_no_vest_count > 0:
                        violation_details.append(f"Tidak Pakai Rompi: {self.current_no_vest_count}")
                    if getattr(self, 'current_strap_not_ok_count', 0) > 0:
                        violation_details.append(f"Tali Helm Tidak Terpasang: {getattr(self, 'current_strap_not_ok_count', 0)}")
                    
                    # Display violation details
                    for i, detail in enumerate(violation_details):
                        cv2.putText(overlay_frame, detail, (10, 110 + i*30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    
                    # Encode and yield frame
                    ret, buffer = cv2.imencode('.jpg', overlay_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                elif all_compliant and not no_violation_displayed:
                    # Show compliance message when everyone is wearing APD correctly
                    compliance_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(compliance_frame, "SEMUA ORANG MENGGUNAKAN APD", (50, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
                    cv2.putText(compliance_frame, "DENGAN BENAR", (100, 250), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
                    cv2.putText(compliance_frame, f"Waktu: {datetime.now().strftime('%H:%M:%S')}", 
                               (150, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    cv2.putText(compliance_frame, "Helm: OK, Rompi: OK", (150, 330), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    
                    ret, buffer = cv2.imencode('.jpg', compliance_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                    no_violation_displayed = True
                
                else:
                    # Show monitoring message when no activity
                    if not no_violation_displayed:
                        waiting_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                        cv2.putText(waiting_frame, "MONITORING APD...", (100, 200), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                        cv2.putText(waiting_frame, "Menunggu deteksi pelanggaran", (80, 250), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                        cv2.putText(waiting_frame, f"Waktu: {datetime.now().strftime('%H:%M:%S')}", 
                                   (150, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)
                        
                        ret, buffer = cv2.imencode('.jpg', waiting_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                        if ret:
                            frame_bytes = buffer.tobytes()
                            yield (b'--frame\r\n'
                                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                time.sleep(0.1)  # 10 FPS for violation feed
                
            except Exception as e:
                print(f"⚠️ Error in violation_feed: {e}")
                error_count += 1
                # Show error frame
                error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(error_frame, f"Kesalahan: {str(e)[:50]}", (10, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                try:
                    ret, buffer = cv2.imencode('.jpg', error_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                except:
                    pass
                time.sleep(1)

# Create Flask app with network capabilities
app = Flask(__name__)

# Enable CORS for cross-origin requests
CORS(app, origins="*", methods=["GET", "POST", "PUT", "DELETE"])

# Create network monitor instance
monitor = NetworkAPDMonitor()

# Rate limiting decorator
def rate_limit_check(f):
    def decorated_function(*args, **kwargs):
        client_ip = monitor.get_client_ip()
        if not monitor.check_rate_limit(client_ip):
            return jsonify({'error': 'Rate limit exceeded'}), 429
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@app.route('/')
def index():
    """Main dashboard page"""
    return render_template('index.html')

@app.route('/network')
def network_dashboard():
    """Network-specific dashboard with additional network info"""
    return render_template('network_dashboard.html')

@app.route('/video_feed')
@rate_limit_check
def video_feed():
    """Video streaming endpoint with rate limiting"""
    client_ip = monitor.get_client_ip()
    monitor.connected_clients.add(client_ip)
    
    # Auto-start camera if not running
    if not monitor.is_running:
        monitor.start_camera(monitor.camera_source)
    
    return Response(monitor.generate_frames(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/violation_feed')
@rate_limit_check
def violation_feed():
    """Video feed that only shows frames when violations are detected"""
    client_ip = monitor.get_client_ip()
    monitor.connected_clients.add(client_ip)
    
    # Auto-start camera if not running
    if not monitor.is_running:
        monitor.start_camera(monitor.camera_source)
    
    return Response(monitor.generate_violation_frames(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/network/status')
@rate_limit_check
def api_network_status():
    """Enhanced status with network information"""
    base_status = {
        'is_running': monitor.is_running,
        'ensemble_enabled': getattr(monitor, 'ensemble_enabled', False),
        'active_model_path': getattr(monitor, 'model_path', ''),
        'helmet_count': monitor.current_helmet_count,
        'no_helmet_count': monitor.current_no_helmet_count,
        'vest_count': monitor.current_vest_count,
        'no_vest_count': monitor.current_no_vest_count,
        'total_violations': monitor.total_violations,
        'violations': monitor.violations,
        'fps': round(monitor.fps, 1),
        'inference_ms': round(monitor.inference_ms, 1),
        'alarm_enabled': getattr(monitor, 'alarm_enabled', True),
        'camera_attempts': monitor.last_camera_attempts,
        'camera_error': monitor.last_camera_error,
        'conf_threshold': monitor.conf_threshold,
        'timestamp': datetime.now().isoformat()
    }
    
    # Add network-specific information
    network_info = monitor.get_system_info()
    base_status.update(network_info)
    
    return jsonify(base_status)

@app.route('/api/network/discovery')
@rate_limit_check
def api_network_discovery():
    """Network discovery endpoint for finding this server"""
    return jsonify({
        'server_name': monitor.server_name,
        'server_ip': monitor.server_ip,
        'port': monitor.network_config.get('network_settings', {}).get('port', 5000),
        'version': monitor.network_config.get('network_info', {}).get('version', '1.0.0'),
        'description': monitor.network_config.get('network_info', {}).get('description', ''),
        'features': monitor.network_config.get('network_info', {}).get('features', []),
        'status': 'online',
        'uptime': time.time() - monitor.server_start_time,
        'connected_clients': len(monitor.connected_clients),
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/network/clients')
@rate_limit_check
def api_network_clients():
    """Get information about connected clients"""
    return jsonify({
        'connected_clients': list(monitor.connected_clients),
        'total_clients': len(monitor.connected_clients),
        'max_connections': monitor.network_config.get('network_settings', {}).get('max_connections', 50),
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/network/system')
@rate_limit_check
def api_network_system():
    """Get detailed system information"""
    return jsonify(monitor.get_system_info())

@app.route('/violation_dashboard')
def violation_dashboard():
    """Violation-specific dashboard that shows frames only when violations occur"""
    return render_template('violation_dashboard.html')

@app.route('/api/violation_status')
@rate_limit_check
def api_violation_status():
    """Get current violation status and recent violations"""
    current_time = time.time()
    
    # Check for recent violations
    recent_violations = []
    if hasattr(monitor, 'recent_violations'):
        for key, violation_data in monitor.recent_violations.items():
            if current_time - violation_data.get('last_ts', 0) < 10:  # Last 10 seconds
                recent_violations.append({
                    'person_id': key,
                    'timestamp': violation_data.get('last_ts', 0),
                    'violation_types': list(violation_data.get('classes', set())),
                    'time_ago': current_time - violation_data.get('last_ts', 0)
                })
    
    # Current violation status
    current_violations = {
        'no_helmet': monitor.current_no_helmet_count,
        'no_vest': monitor.current_no_vest_count,
        'strap_not_ok': getattr(monitor, 'current_strap_not_ok_count', 0),
        'total_current': (monitor.current_no_helmet_count + 
                         monitor.current_no_vest_count + 
                         getattr(monitor, 'current_strap_not_ok_count', 0))
    }
    
    return jsonify({
        'has_violations': current_violations['total_current'] > 0,
        'current_violations': current_violations,
        'recent_violations': recent_violations,
        'total_violations': monitor.total_violations,
        'timestamp': datetime.now().isoformat()
    })

# Include all original API routes from web_monitor.py
@app.route('/api/status')
@rate_limit_check
def api_status():
    """Original status endpoint with rate limiting"""
    # Calculate compliance rate
    total_detections = monitor.current_helmet_count + monitor.current_no_helmet_count + monitor.current_vest_count + monitor.current_no_vest_count
    compliant_detections = monitor.current_helmet_count + monitor.current_vest_count
    compliance_rate = (compliant_detections / total_detections * 100) if total_detections > 0 else 100
    
    return jsonify({
        'is_running': monitor.is_running,
        'ensemble_enabled': getattr(monitor, 'ensemble_enabled', False),
        'active_model_path': getattr(monitor, 'model_path', ''),
        'helmet_count': monitor.current_helmet_count,
        'no_helmet_count': monitor.current_no_helmet_count,
        'vest_count': monitor.current_vest_count,
        'no_vest_count': monitor.current_no_vest_count,
        'total_violations': monitor.total_violations,
        'violations': monitor.violations,
        'fps': round(monitor.fps, 1),
        'inference_ms': round(monitor.inference_ms, 1),
        'alarm_enabled': getattr(monitor, 'alarm_enabled', True),
        'camera_attempts': monitor.last_camera_attempts,
        'camera_error': monitor.last_camera_error,
        'conf_threshold': monitor.conf_threshold,
        'compliance_rate': round(compliance_rate, 1),
        'timestamp': datetime.now().isoformat()
    })

# Include other essential routes from the original web_monitor.py
@app.route('/api/start')
@rate_limit_check
def api_start():
    """Start monitoring"""
    if monitor.start_camera(monitor.camera_source):
        return jsonify({'status': 'success', 'message': 'Monitoring dimulai'})
    else:
        return jsonify({'status': 'error', 'message': 'Gagal memulai monitoring', 'attempts': monitor.last_camera_attempts, 'error': monitor.last_camera_error})

@app.route('/api/stop')
@rate_limit_check
def api_stop():
    """Stop monitoring"""
    monitor.stop_camera()
    return jsonify({'status': 'success', 'message': 'Monitoring dihentikan'})

@app.route('/api/set_camera', methods=['POST'])
@rate_limit_check
def api_set_camera():
    """Set camera source"""
    data = request.get_json(silent=True) or {}
    source = data.get('source', 0)
    try:
        if isinstance(source, str) and source.isdigit():
            source = int(source)
    except Exception:
        pass
    ok = monitor.set_camera_source(source)
    if ok:
        return jsonify({'status': 'success', 'message': 'Sumber kamera diset', 'source': source})
    else:
        return jsonify({'status': 'error', 'message': 'Gagal set sumber kamera', 'attempts': monitor.last_camera_attempts, 'error': monitor.last_camera_error})

@app.route('/api/set_conf', methods=['POST'])
@rate_limit_check
def api_set_conf():
    """Set confidence threshold"""
    data = request.get_json(silent=True) or {}
    try:
        conf = float(data.get('conf_threshold', monitor.conf_threshold))
        conf = max(0.0, min(1.0, conf))
        monitor.conf_threshold = conf
        monitor.settings['conf_threshold'] = conf
        monitor.save_settings()
        return jsonify({'status': 'success', 'conf_threshold': conf})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400

@app.route('/api/set_alarm', methods=['POST'])
@rate_limit_check
def api_set_alarm():
    """Set alarm settings"""
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get('enabled', True))
    monitor.alarm_enabled = enabled
    monitor.settings['alarm_enabled'] = enabled
    monitor.save_settings()
    return jsonify({'status': 'success', 'alarm_enabled': enabled})

@app.route('/api/test_camera')
@rate_limit_check
def api_test_camera():
    """Test available cameras"""
    available_cameras = []
    
    for i in range(5):  # Test index 0-4
        try:
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    available_cameras.append({
                        'index': i,
                        'resolution': f"{frame.shape[1]}x{frame.shape[0]}",
                        'status': 'Working'
                    })
                cap.release()
        except Exception as e:
            pass
    
    return jsonify({
        'status': 'success',
        'available_cameras': available_cameras,
        'total_found': len(available_cameras)
    })

@app.route('/api/history')
@rate_limit_check
def api_history():
    """Get violation history"""
    conn = sqlite3.connect(monitor.db_path)
    cursor = conn.cursor()
    cursor.execute('SELECT id, person_id, timestamp, violation_type, confidence, image_path FROM violations ORDER BY timestamp DESC LIMIT 50')
    rows = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'status': 'success',
        'history': [
            {
                'id': row[0],
                'person_id': row[1],
                'timestamp': row[2],
                'violation_type': row[3],
                'confidence': row[4],
                'image_path': row[5]
            } for row in rows
        ]
    })

@app.route('/api/reset')
@rate_limit_check
def api_reset():
    """Reset statistics"""
    monitor.total_violations = 0
    monitor.violations = {}
    monitor.last_alarm_time = {}
    monitor.tracked_persons = {}
    monitor.person_counter = 0
    return jsonify({'status': 'success', 'message': 'Statistik dan tracking data direset'})

@app.route('/static/<path:filename>')
def static_files(filename):
    """Serve static files"""
    return send_from_directory('static', filename)

@app.route('/alarm.wav')
def alarm_sound():
    """Serve alarm sound file"""
    return send_from_directory('.', 'alarm.wav', mimetype='audio/wav')

@app.route('/health')
def health():
    """Health check endpoint"""
    ok = monitor.is_running and monitor.camera is not None
    return jsonify({
        'ok': ok,
        'is_running': monitor.is_running,
        'camera_ok': bool(monitor.camera is not None),
        'fps': round(monitor.fps, 1),
        'inference_ms': round(monitor.inference_ms, 1),
        'server_ip': monitor.server_ip,
        'connected_clients': len(monitor.connected_clients)
    }), (200 if ok else 503)

def print_network_info():
    """Print network access information"""
    print("\n" + "="*60)
    print("🌐 NETWORK SERVER STARTED")
    print("="*60)
    print(f"📡 Server IP: {monitor.server_ip}")
    print(f"🌍 Port: {monitor.network_config.get('network_settings', {}).get('port', 5000)}")
    print(f"🏷️  Server Name: {monitor.server_name}")
    print("\n📱 ACCESS FROM OTHER DEVICES:")
    print(f"   • Main Dashboard: http://{monitor.server_ip}:5000")
    print(f"   • Network Dashboard: http://{monitor.server_ip}:5000/network")
    print(f"   • Violation Monitor: http://{monitor.server_ip}:5000/violation_dashboard")
    print(f"   • API Status: http://{monitor.server_ip}:5000/api/network/status")
    print(f"   • Health Check: http://{monitor.server_ip}:5000/health")
    print("\n🔧 NETWORK FEATURES:")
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

if __name__ == '__main__':
    # Load network configuration
    network_settings = monitor.network_config.get('network_settings', {})
    host = network_settings.get('host', '0.0.0.0')
    port = network_settings.get('port', 5000)
    debug = network_settings.get('debug', False)
    threaded = network_settings.get('threaded', True)
    
    # Print network information
    print_network_info()
    
    # Start the server
    try:
        app.run(
            host=host,
            port=port,
            debug=debug,
            threaded=threaded,
            use_reloader=False  # Disable reloader for network stability
        )
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"\n❌ Server error: {e}")
    finally:
        print("👋 Goodbye!")
