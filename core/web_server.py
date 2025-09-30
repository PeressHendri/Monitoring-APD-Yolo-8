#!/usr/bin/env python3
"""
Web Server Class - APD Monitoring System
========================================

Class untuk web server Flask dengan routing dan API endpoints.

Author: AI Assistant
Date: 2024
"""

import cv2
import numpy as np
import time
from datetime import datetime
from flask import Flask, render_template, Response, jsonify, request
from typing import Dict, Any, Generator, List
from .apd_detector import APDDetector


class WebServer:
    """Web server untuk APD monitoring system"""
    
    def __init__(self, detector: APDDetector, host: str = "0.0.0.0", port: int = 5000):
        """Initialize web server"""
        self.detector = detector
        self.host = host
        self.port = port
        
        # Get absolute path to templates and static folders
        import os
        template_folder = os.path.abspath('templates')
        static_folder = os.path.abspath('static')
        
        self.app = Flask(__name__, template_folder=template_folder, static_folder=static_folder)
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            """Main dashboard"""
            return render_template('index.html')
        
        @self.app.route('/network')
        def network_dashboard():
            """Network dashboard merged to main - redirect to index"""
            from flask import redirect, url_for
            return redirect(url_for('index'))
        
        @self.app.route('/violations')
        def violation_dashboard():
            """Violation dashboard"""
            return render_template('violation_dashboard.html')
        
        @self.app.route('/video_feed')
        def video_feed():
            """Video feed endpoint"""
            return Response(self._generate_frames(), 
                          mimetype='multipart/x-mixed-replace; boundary=frame')
        
        @self.app.route('/violation_feed')
        def violation_feed():
            """Violation feed endpoint"""
            return Response(self._generate_violation_frames(), 
                          mimetype='multipart/x-mixed-replace; boundary=frame')
        
        @self.app.route('/api/status')
        def api_status():
            """API status endpoint"""
            return jsonify(self.detector.get_status())
        
        @self.app.route('/api/violation_status')
        def api_violation_status():
            """API violation status endpoint"""
            return jsonify(self._get_violation_status())

        @self.app.route('/api/network/status')
        def api_network_status():
            """API network/server status for merged dashboard"""
            # Basic synthesized info; replace with real system metrics if available
            try:
                import socket
                server_ip = socket.gethostbyname(socket.gethostname())
            except Exception:
                server_ip = '127.0.0.1'
            return jsonify({
                'server_ip': server_ip,
                'server_name': 'APD Server',
                'uptime': self._format_uptime(),
                'version': '1.0.0',
                'is_running': True
            })

        @self.app.route('/api/network/clients')
        def api_network_clients():
            """API connected clients list (placeholder)"""
            # If you track clients, return real list. For now, return empty list.
            return jsonify({
                'connected_clients': []
            })
    
    def _generate_frames(self) -> Generator[bytes, None, None]:
        """Generate frames untuk video feed"""
        while True:
            try:
                frame = self.detector.get_frame()
                if frame is None:
                    # Create error frame
                    error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(error_frame, "KAMERA TIDAK TERSEDIA", (50, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    cv2.putText(error_frame, "Periksa koneksi kamera", (50, 250), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    frame = error_frame
                else:
                    # Process frame
                    frame, _ = self.detector.process_frame(frame)
                
                # Encode frame
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if ret:
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                time.sleep(0.1)  # 10 FPS
                
            except Exception as e:
                print(f"⚠️ Error in video_feed: {e}")
                time.sleep(1)
    
    def _generate_violation_frames(self) -> Generator[bytes, None, None]:
        """Generate frames untuk violation feed"""
        violation_display_duration = 8.0
        last_violation_time = 0
        violation_frame = None
        error_count = 0
        max_errors = 10
        
        while True:
            try:
                current_time = time.time()
                
                # Always get current frame first
                try:
                    current_frame = self.detector.get_frame()
                    if current_frame is not None:
                        # Process frame to get detections
                        processed_frame, detections = self.detector.process_frame(current_frame)
                    else:
                        # Create error frame if no camera
                        processed_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                        cv2.putText(processed_frame, "KAMERA TIDAK TERSEDIA", (50, 200), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                        cv2.putText(processed_frame, "Periksa koneksi kamera", (50, 250), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                except Exception as e:
                    print(f"⚠️ Error getting frame: {e}")
                    error_count += 1
                    if error_count >= max_errors:
                        # Show error message after too many errors
                        processed_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                        cv2.putText(processed_frame, "KESALAHAN KAMERA", (150, 200), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                        cv2.putText(processed_frame, "Periksa koneksi kamera", (100, 250), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    else:
                        # Show temporary error
                        processed_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                        cv2.putText(processed_frame, f"Error: {str(e)[:30]}", (50, 200), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                
                # Check if we have current violations
                current_violations = (self.detector.current_no_helmet_count > 0 or 
                                    self.detector.current_no_vest_count > 0 or 
                                    self.detector.current_strap_not_ok_count > 0)
                
                # Check if people are wearing APD correctly
                people_wearing_apd = (self.detector.current_helmet_count > 0 or 
                                    self.detector.current_vest_count > 0)
                all_compliant = people_wearing_apd and not current_violations
                
                # Always show a frame - decide what to display
                if current_violations:
                    # Show violation frame with overlay
                    display_frame = processed_frame.copy()
                    
                    # Add violation text overlay
                    cv2.putText(display_frame, "PELANGGARAN APD TERDETEKSI", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                    cv2.putText(display_frame, f"Waktu: {datetime.now().strftime('%H:%M:%S')}", 
                               (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                    
                    # Add violation details
                    violation_details = []
                    if self.detector.current_no_helmet_count > 0:
                        violation_details.append(f"Tidak Pakai Helm: {self.detector.current_no_helmet_count}")
                    if self.detector.current_no_vest_count > 0:
                        violation_details.append(f"Tidak Pakai Rompi: {self.detector.current_no_vest_count}")
                    if self.detector.current_strap_not_ok_count > 0:
                        violation_details.append(f"Tali Helm Tidak Terpasang: {self.detector.current_strap_not_ok_count}")
                    
                    # Display violation details
                    for i, detail in enumerate(violation_details):
                        cv2.putText(display_frame, detail, (10, 110 + i*30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    
                    # Store violation frame for display duration
                    violation_frame = display_frame.copy()
                    last_violation_time = current_time
                    
                elif all_compliant and people_wearing_apd:
                    # Show compliance message when everyone is wearing APD correctly
                    display_frame = processed_frame.copy()
                    cv2.putText(display_frame, "SEMUA ORANG MENGGUNAKAN APD", (50, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
                    cv2.putText(display_frame, "DENGAN BENAR", (100, 250), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
                    cv2.putText(display_frame, f"Waktu: {datetime.now().strftime('%H:%M:%S')}", 
                               (150, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    cv2.putText(display_frame, "Helm: OK, Rompi: OK", (150, 330), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    
                else:
                    # Show monitoring message when no activity
                    display_frame = processed_frame.copy()
                    cv2.putText(display_frame, "MONITORING APD...", (100, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    cv2.putText(display_frame, "Menunggu deteksi pelanggaran", (80, 250), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                    cv2.putText(display_frame, f"Waktu: {datetime.now().strftime('%H:%M:%S')}", 
                               (150, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)
                
                # Always encode and yield frame
                ret, buffer = cv2.imencode('.jpg', display_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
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
    
    def _get_violation_status(self) -> Dict[str, Any]:
        """Get violation status untuk API"""
        status = self.detector.get_status()
        
        return {
            'total_violations': len(self.detector.tracked_persons),
            'current_violations': {
                'total_current': status['no_helmet_count'] + status['no_vest_count'] + status['strap_not_ok_count'],
                'no_helmet': status['no_helmet_count'],
                'no_vest': status['no_vest_count'],
                'strap_not_ok': status['strap_not_ok_count']
            },
            'recent_violations': self._get_recent_violations(),
            'status': status
        }
    
    def _get_recent_violations(self) -> List[Dict[str, Any]]:
        """Get recent violations"""
        recent_violations = []
        current_time = time.time()
        
        for person_id, person_data in self.detector.tracked_persons.items():
            if person_data['violations'] and current_time - person_data['last_seen'] < 60:  # Last minute
                recent_violations.append({
                    'person_id': person_id,
                    'violation_types': list(person_data['violations']),
                    'timestamp': person_data['last_seen'],
                    'time_ago': current_time - person_data['last_seen']
                })
        
        return recent_violations

    def _format_uptime(self) -> str:
        """Format simple uptime based on process start_time."""
        try:
            if not hasattr(self, '_server_start_time'):
                self._server_start_time = time.time()
            elapsed = int(time.time() - self._server_start_time)
            h = elapsed // 3600
            m = (elapsed % 3600) // 60
            s = elapsed % 60
            return f"{h:02d}:{m:02d}:{s:02d}"
        except Exception:
            return "00:00:00"
    
    def run(self, debug: bool = False):
        """Run web server"""
        print(f"🚀 Starting web server on {self.host}:{self.port}")
        self.app.run(host=self.host, port=self.port, debug=debug, threaded=True)
