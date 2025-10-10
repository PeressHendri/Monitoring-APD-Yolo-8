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
from flask import Flask, render_template, Response, jsonify, request, send_file
from typing import Dict, Any, Generator, List
from .apd_detector import APDDetector
from .export_manager import ExportManager
import io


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
        # Simple client tracking
        self._clients = set()
        self._server_start_time = time.time()
        # Export manager
        self.export_manager = ExportManager(detector.db)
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
            # Track client IP for connections list
            try:
                ip = request.remote_addr
                if ip:
                    self._clients.add(ip)
            except Exception:
                pass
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
            # Run a processing tick so counts stay fresh
            try:
                # Hanya proses jika belum ada update dalam 0.9s untuk menghindari double-load saat stream aktif
                frame = None
                import time as _t
                if (_t.time() - getattr(self.detector, 'last_update_ts', 0.0)) > 0.9:
                    frame = self.detector.get_frame()
                    if frame is not None:
                        _ , _ = self.detector.process_frame(frame)
            except Exception:
                pass
            status = self.detector.get_status()
            # Also include aggregated current violations for clients that only read /api/status
            status['total_violations_current'] = (
                status.get('no_helmet_count', 0) + status.get('no_vest_count', 0) + status.get('strap_not_ok_count', 0)
            )
            status['last_violation_ts'] = getattr(self.detector, 'last_violation_ts', 0)
            
            # Add database statistics
            try:
                db_stats = self.detector.db.get_violation_stats(days=1)
                status['total_violations'] = db_stats['total_violations']
                status['today_violations'] = db_stats['total_violations']
                status['helmet_violations'] = db_stats['helmet_violations']
                status['vest_violations'] = db_stats['vest_violations']
                status['strap_violations'] = db_stats['strap_violations']
            except Exception:
                status['total_violations'] = 0
                status['today_violations'] = 0
                status['helmet_violations'] = 0
                status['vest_violations'] = 0
                status['strap_violations'] = 0
            
            return jsonify(status)
        
        @self.app.route('/api/violation_status')
        def api_violation_status():
            """API violation status endpoint"""
            return jsonify(self._get_violation_status())

        @self.app.route('/api/start')
        def api_start():
            """Mulai deteksi - start camera dan set is_running"""
            try:
                # Jika kamera sudah jalan, tidak perlu restart
                if not self.detector.is_running:
                    started = self.detector.start_camera()
                    if not started:
                        return jsonify({'status': 'error', 'message': 'Gagal memulai kamera'}), 500
                return jsonify({'status': 'success'})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500

        @self.app.route('/api/stop')
        def api_stop():
            """Hentikan deteksi - stop camera dan set is_running False"""
            try:
                self.detector.stop_camera()
                return jsonify({'status': 'success'})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500

        @self.app.route('/api/set_conf', methods=['POST'])
        def api_set_conf():
            """Setel ambang kepercayaan deteksi"""
            try:
                data = request.get_json(silent=True) or {}
                value = float(data.get('conf_threshold', 0.3))
                value = max(0.01, min(1.0, value))
                self.detector.conf_threshold = value
                return jsonify({'status': 'success', 'conf_threshold': value})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 400

        @self.app.route('/api/set_camera', methods=['POST'])
        def api_set_camera():
            """Setel camera source (webcam/RTSP/HTTP/File video)"""
            try:
                data = request.get_json(silent=True) or {}
                camera_type = data.get('camera_type', 'webcam')
                camera_source = data.get('camera_source', 0)
                
                # Update settings
                self.detector.settings['camera_type'] = camera_type
                if camera_type == 'rtsp':
                    self.detector.settings['rtsp_url'] = camera_source
                elif camera_type == 'http':
                    self.detector.settings['http_url'] = camera_source
                elif camera_type == 'file':
                    # Terima path file video lokal
                    self.detector.settings['video_file_path'] = str(camera_source)
                else:
                    self.detector.settings['camera_source'] = int(camera_source)
                
                # Save settings
                self.detector.save_settings()
                
                # Restart camera jika sedang berjalan
                if self.detector.is_running:
                    self.detector.stop_camera()
                    time.sleep(1)
                    success = self.detector.start_camera()
                    if not success:
                        return jsonify({'status': 'error', 'message': 'Gagal memulai camera baru'}), 500
                
                return jsonify({
                    'status': 'success', 
                    'camera_type': camera_type,
                    'camera_source': camera_source
                })
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 400

        @self.app.route('/api/set_alarm', methods=['POST'])
        def api_set_alarm():
            """Nyalakan/matikan alarm server-side (pygame) dari UI"""
            try:
                data = request.get_json(silent=True) or {}
                enabled = bool(data.get('enabled', True))
                self.detector.alarm_enabled = enabled
                # Persist to settings
                try:
                    self.detector.settings['alarm_enabled'] = enabled
                    self.detector.save_settings()
                except Exception:
                    pass
                return jsonify({'status': 'success', 'alarm_enabled': enabled})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 400

        @self.app.route('/api/test_camera')
        def api_test_camera():
            """Uji ketersediaan kamera sederhana"""
            try:
                available = []
                for i in range(6):
                    cap = None
                    try:
                        cap = cv2.VideoCapture(i)
                        if cap and cap.isOpened():
                            # Ambil satu frame untuk memastikan
                            ret, frame = cap.read()
                            if ret and frame is not None and frame.size > 0:
                                h, w = frame.shape[:2]
                                available.append({'index': i, 'resolution': f"{w}x{h}"})
                    except Exception:
                        pass
                    finally:
                        if cap:
                            cap.release()
                return jsonify({'status': 'success', 'total_found': len(available), 'available_cameras': available})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500

        @self.app.route('/api/history')
        def api_history():
            """Kembalikan riwayat pelanggaran dari database"""
            try:
                limit = request.args.get('limit', 100, type=int)
                offset = request.args.get('offset', 0, type=int)
                start_date = request.args.get('start_date')
                end_date = request.args.get('end_date')
                
                history = self.detector.db.get_violations(
                    limit=limit, 
                    offset=offset, 
                    start_date=start_date, 
                    end_date=end_date
                )
                
                return jsonify({'status': 'success', 'history': history})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500

        @self.app.route('/api/network/status')
        def api_network_status():
            """API network/server status for merged dashboard"""
            try:
                import socket, psutil
                server_ip = socket.gethostbyname(socket.gethostname())
                cpu = psutil.cpu_percent(interval=None)
                mem = psutil.virtual_memory()._asdict()
            except Exception:
                server_ip = '127.0.0.1'
                cpu = None
                mem = None
            return jsonify({
                'server_ip': server_ip,
                'server_name': 'APD Server',
                'uptime': self._format_uptime(),
                'version': '1.0.0',
                'is_running': True,
                'cpu_percent': cpu,
                'memory': mem,
                'connected_clients': sorted(list(self._clients))
            })

        @self.app.route('/api/network/clients')
        def api_network_clients():
            """API connected clients list (real)"""
            try:
                return jsonify({
                    'connected_clients': sorted(list(self._clients))
                })
            except Exception:
                return jsonify({'connected_clients': []})
        
        @self.app.route('/api/stats')
        def api_stats():
            """API violation statistics"""
            try:
                days = request.args.get('days', 30, type=int)
                stats = self.detector.db.get_violation_stats(days=days)
                return jsonify({'status': 'success', 'stats': stats})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/logs')
        def api_logs():
            """API system logs"""
            try:
                level = request.args.get('level')
                limit = request.args.get('limit', 100, type=int)
                logs = self.detector.db.get_system_logs(level=level, limit=limit)
                return jsonify({'status': 'success', 'logs': logs})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/cleanup', methods=['POST'])
        def api_cleanup():
            """API cleanup old data"""
            try:
                data = request.get_json(silent=True) or {}
                days_to_keep = data.get('days_to_keep', 30)
                result = self.detector.db.cleanup_old_data(days_to_keep)
                return jsonify({'status': 'success', 'result': result})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/database/info')
        def api_database_info():
            """API database information"""
            try:
                info = self.detector.db.get_database_info()
                return jsonify({'status': 'success', 'info': info})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/export/csv')
        def api_export_csv():
            """API export violations to CSV"""
            try:
                limit = request.args.get('limit', 1000, type=int)
                start_date = request.args.get('start_date')
                end_date = request.args.get('end_date')
                
                violations = self.detector.db.get_violations(
                    limit=limit,
                    start_date=start_date,
                    end_date=end_date
                )
                
                csv_content = self.export_manager.export_violations_csv(violations)
                
                # Create response
                output = io.BytesIO()
                output.write(csv_content.encode('utf-8'))
                output.seek(0)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"apd_violations_{timestamp}.csv"
                
                return send_file(
                    output,
                    mimetype='text/csv',
                    as_attachment=True,
                    download_name=filename
                )
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/export/excel')
        def api_export_excel():
            """API export violations to Excel"""
            try:
                limit = request.args.get('limit', 1000, type=int)
                start_date = request.args.get('start_date')
                end_date = request.args.get('end_date')
                
                violations = self.detector.db.get_violations(
                    limit=limit,
                    start_date=start_date,
                    end_date=end_date
                )
                
                excel_content = self.export_manager.export_violations_excel(violations)
                
                # Create response
                output = io.BytesIO(excel_content)
                output.seek(0)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"apd_violations_{timestamp}.xlsx"
                
                return send_file(
                    output,
                    mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    as_attachment=True,
                    download_name=filename
                )
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/export/pdf')
        def api_export_pdf():
            """API export violations to PDF"""
            try:
                limit = request.args.get('limit', 1000, type=int)
                start_date = request.args.get('start_date')
                end_date = request.args.get('end_date')
                
                violations = self.detector.db.get_violations(
                    limit=limit,
                    start_date=start_date,
                    end_date=end_date
                )
                
                pdf_content = self.export_manager.export_violations_pdf(violations)
                
                # Create response
                output = io.BytesIO(pdf_content)
                output.seek(0)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"apd_violations_{timestamp}.pdf"
                
                return send_file(
                    output,
                    mimetype='application/pdf',
                    as_attachment=True,
                    download_name=filename
                )
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/export/statistics')
        def api_export_statistics():
            """API export comprehensive statistics report"""
            try:
                days = request.args.get('days', 30, type=int)
                report = self.export_manager.export_statistics_report(days=days)
                return jsonify({'status': 'success', 'report': report})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
        
        @self.app.route('/api/export/daily_summary')
        def api_export_daily_summary():
            """API export daily summary"""
            try:
                date = request.args.get('date')
                summary = self.export_manager.export_daily_summary(date=date)
                return jsonify({'status': 'success', 'summary': summary})
            except Exception as e:
                return jsonify({'status': 'error', 'message': str(e)}), 500
    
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
                
                # Encode frame (lebih ringan)
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ret:
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                time.sleep(0.125)  # ~8 FPS
                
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
                
                # Always encode and yield frame (lebih ringan)
                ret, buffer = cv2.imencode('.jpg', display_frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ret:
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                time.sleep(0.125)  # ~8 FPS for violation feed
                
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
        # Akses state bersama dengan lock untuk menghindari race condition
        try:
            with getattr(self.detector, '_state_lock'):
                total_tracked = len(self.detector.tracked_persons)
        except Exception:
            total_tracked = len(self.detector.tracked_persons)
        
        return {
            'total_violations': total_tracked,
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
        try:
            with getattr(self.detector, '_state_lock'):
                items = list(self.detector.tracked_persons.items())
        except Exception:
            items = list(self.detector.tracked_persons.items())
        
        for person_id, person_data in items:
            if person_data.get('violations') and current_time - person_data.get('last_seen', 0) < 60:  # Last minute
                recent_violations.append({
                    'person_id': person_id,
                    'violation_types': list(person_data.get('violations', [])),
                    'timestamp': person_data.get('last_seen', current_time),
                    'time_ago': current_time - person_data.get('last_seen', current_time)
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
