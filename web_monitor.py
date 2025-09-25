#!/usr/bin/env python3
"""
Sistem Monitoring APD dengan Dual Model LENGKAP:
1. Model APD: Deteksi Helmet, No_Helmet, Vest, No_Vest
2. Model Strap: Deteksi Good, Bad-Loose, Bad-Buckle
3. Fitur Lengkap: Video Feed, Kamera Control, Settings, History, dll
"""

from flask import Flask, render_template, Response, jsonify, request, send_from_directory
import cv2
import numpy as np
from ultralytics import YOLO
import threading
import time
import json
from datetime import datetime
import os
import pygame
import sqlite3
from collections import defaultdict

app = Flask(__name__)

class DualModelAPDMonitor:
    def __init__(self):
        # Load settings
        self.settings_path = "settings.json"
        self.settings = self.load_settings()
        
        # Load kedua model dari settings
        self.apd_model_path = self.settings.get('apd_model_path', "runs/train/apd_detection_combined3/weights/best.pt")
        self.strap_model_path = self.settings.get('strap_model_path', "runs/train/apd_strap_finetuned/weights/best.pt")
        
        # Load model APD (sudah ada)
        self.apd_model = YOLO(self.apd_model_path)
        
        # Load model Strap
        if os.path.exists(self.strap_model_path):
            self.strap_model = YOLO(self.strap_model_path)
            self.strap_available = True
        else:
            print(f"⚠️ Model strap tidak ditemukan: {self.strap_model_path}")
            self.strap_model = None
            self.strap_available = False
        
        self.conf_threshold = self.settings.get('conf_threshold', 0.2)
        self.alarm_enabled = self.settings.get('alarm_enabled', True)
        self.show_frames_on_monitor = self.settings.get('show_frames_on_monitor', False)
        self.camera_source = self.settings.get('camera_source', 0)
        self.camera = None
        self.is_running = False
        
        # Statistik
        self.current_helmet_count = 0
        self.current_no_helmet_count = 0
        self.current_vest_count = 0
        self.current_no_vest_count = 0
        self.current_good_strap_count = 0
        self.current_bad_strap_count = 0
        
        # Sistem suara
        try:
            pygame.mixer.init()
            self.alarm_sound = "alarm.wav"
            if os.path.exists(self.alarm_sound):
                pygame.mixer.music.load(self.alarm_sound)
            else:
                self.create_alarm_sound()
        except Exception as e:
            print(f"⚠️ Gagal init mixer: {e}")
        
        # Database
        self.init_database()
        
        # Mulai kamera otomatis
        self.start_camera(self.camera_source)
        
        print("🌐 Dual Model APD Monitor Siap!")
        if self.strap_available:
            print("✅ Model Strap tersedia")
        else:
            print("⚠️ Model Strap tidak tersedia - hanya deteksi APD dasar")
    
    def load_settings(self):
        """Load settings dari file JSON"""
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"⚠️ Gagal memuat settings: {e}")
        return {}
    
    def save_settings(self):
        """Save settings ke file JSON"""
        try:
            with open(self.settings_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"⚠️ Gagal menyimpan settings: {e}")
    
    def create_alarm_sound(self):
        """Buat suara alarm"""
        try:
            import numpy as np
            import wave
            
            sample_rate = 44100
            duration = 1.0
            frequency = 800
            
            t = np.linspace(0, duration, int(sample_rate * duration), False)
            wave_data = np.sin(frequency * 2 * np.pi * t) * 0.4
            wave_data = (wave_data * 32767).astype(np.int16)
            
            with wave.open(self.alarm_sound, 'w') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(sample_rate)
                wav_file.writeframes(wave_data.tobytes())
            
            pygame.mixer.music.load(self.alarm_sound)
            print("🔊 Suara alarm siap!")
        except Exception as e:
            print(f"⚠️ Menggunakan system beep: {e}")
    
    def init_database(self):
        """Inisialisasi database SQLite"""
        self.db_path = "apd_violations.db"
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id TEXT,
                timestamp TEXT,
                violation_type TEXT,
                confidence REAL,
                image_path TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
        
        self.violation_images_dir = "violation_images"
        os.makedirs(self.violation_images_dir, exist_ok=True)
    
    def start_camera(self, camera_index=0):
        """Mulai kamera"""
        try:
            self.stop_camera()  # Stop kamera lama dulu
            self.camera_source = camera_index
            
            if isinstance(camera_index, str):
                self.camera = cv2.VideoCapture(camera_index)
            else:
                self.camera = cv2.VideoCapture(camera_index)
            
            if self.camera.isOpened():
                ret, frame = self.camera.read()
                if ret and frame is not None:
                    self.is_running = True
                    print(f"✅ Kamera dimulai pada: {camera_index}")
                    return True
                else:
                    self.camera.release()
                    self.camera = None
                    print(f"❌ Kamera terbuka tapi tidak bisa membaca frame")
                    return False
            else:
                print(f"❌ Gagal membuka kamera: {camera_index}")
                return False
        except Exception as e:
            print(f"❌ Error kamera: {e}")
            return False
    
    def stop_camera(self):
        """Hentikan kamera"""
        if self.camera is not None:
            self.camera.release()
            self.camera = None
            self.is_running = False
            print("📹 Kamera dihentikan")
    
    def process_frame(self, frame):
        """Proses frame dengan kedua model"""
        if frame is None:
            return frame, []
        
        detections = []
        violations = []
        
        # Reset counters untuk frame ini
        frame_helmet_count = 0
        frame_no_helmet_count = 0
        frame_vest_count = 0
        frame_no_vest_count = 0
        frame_good_strap_count = 0
        frame_bad_strap_count = 0
        
        # Model 1: Deteksi APD (Helmet, No_Helmet, Vest, No_Vest)
        apd_results = self.apd_model(frame, conf=self.conf_threshold, verbose=False)
        
        for r in apd_results:
            if r.boxes is not None:
                for box in r.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    class_name = self.apd_model.names[cls]
                    
                    detections.append({
                        'bbox': [x1, y1, x2, y2],
                        'confidence': conf,
                        'class': class_name,
                        'model': 'APD'
                    })
                    
                    # Update statistik APD
                    if class_name.lower() in ['helmet', 'helm']:
                        frame_helmet_count += 1
                    elif class_name.lower() in ['no_helmet', 'no_helm']:
                        frame_no_helmet_count += 1
                        violations.append(f"Tidak Pakai Helm (conf: {conf:.2f})")
                    elif class_name.lower() in ['vest', 'safety_vest']:
                        frame_vest_count += 1
                    elif class_name.lower() in ['no_vest', 'novest']:
                        frame_no_vest_count += 1
                        violations.append(f"Tidak Pakai Rompi (conf: {conf:.2f})")
        
        # Model 2: Deteksi Strap (jika tersedia)
        if self.strap_available:
            strap_results = self.strap_model(frame, conf=self.conf_threshold, verbose=False)
            
            for r in strap_results:
                if r.boxes is not None:
                    for box in r.boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                        conf = float(box.conf[0])
                        cls = int(box.cls[0])
                        class_name = self.strap_model.names[cls]
                        
                        detections.append({
                            'bbox': [x1, y1, x2, y2],
                            'confidence': conf,
                            'class': class_name,
                            'model': 'STRAP'
                        })
                        
                        # Update statistik Strap
                        if class_name.lower() in ['good']:
                            frame_good_strap_count += 1
                        elif class_name.lower() in ['bad-loose', 'bad-buckle']:
                            frame_bad_strap_count += 1
                            violations.append(f"Strap Helm Tidak Aman - {class_name} (conf: {conf:.2f})")
        
        # Update global counters
        self.current_helmet_count = frame_helmet_count
        self.current_no_helmet_count = frame_no_helmet_count
        self.current_vest_count = frame_vest_count
        self.current_no_vest_count = frame_no_vest_count
        self.current_good_strap_count = frame_good_strap_count
        self.current_bad_strap_count = frame_bad_strap_count
        
        # Trigger alarm jika ada pelanggaran
        if violations and self.alarm_enabled:
            self.trigger_alarm(violations, frame)
        
        # Gambar deteksi (sesuai setting)
        frame = self.draw_detections(frame, detections, show_frames=self.show_frames_on_monitor)
        
        return frame, detections
    
    def draw_detections(self, frame, detections, show_frames=True):
        """Gambar bounding box dan label (opsional untuk layar monitor)"""
        if not show_frames:
            return frame
            
        for detection in detections:
            x1, y1, x2, y2 = detection['bbox']
            conf = detection['confidence']
            class_name = detection['class']
            model = detection['model']
            
            # Warna berdasarkan model dan class
            if model == 'APD':
                if class_name.lower() in ['helmet', 'helm']:
                    color = (0, 255, 0)  # Hijau
                elif class_name.lower() in ['vest', 'safety_vest']:
                    color = (0, 255, 255)  # Kuning
                elif class_name.lower() in ['no_helmet', 'no_helm']:
                    color = (0, 0, 255)  # Merah
                elif class_name.lower() in ['no_vest', 'novest']:
                    color = (255, 0, 255)  # Magenta
                else:
                    color = (128, 128, 128)
            else:  # STRAP model
                if class_name.lower() in ['good']:
                    color = (0, 255, 0)  # Hijau
                elif class_name.lower() in ['bad-loose', 'bad-buckle']:
                    color = (255, 165, 0)  # Orange
                else:
                    color = (128, 128, 128)
            
            # Gambar bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            
            # Gambar label
            label = f"{class_name} {conf:.2f}"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
            cv2.rectangle(frame, (x1, y1-30), (x1 + label_size[0], y1), color, -1)
            cv2.putText(frame, label, (x1, y1-10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return frame
    
    def trigger_alarm(self, violations, frame):
        """Trigger alarm untuk pelanggaran"""
        try:
            pygame.mixer.music.play()
            print(f"🚨 ALARM: {', '.join(violations)}")
            
            # Log ke database
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            violation_text = " | ".join(violations)
            
            # Buat frame dengan deteksi untuk capture pelanggaran
            violation_frame = frame.copy()
            
            # Proses frame lagi untuk mendapatkan deteksi pelanggaran saja
            detections = []
            apd_results = self.apd_model(frame, conf=self.conf_threshold, verbose=False)
            
            for r in apd_results:
                if r.boxes is not None:
                    for box in r.boxes:
                        cls = int(box.cls[0])
                        class_name = self.apd_model.names[cls]
                        
                        # Hanya gambar deteksi pelanggaran
                        if class_name.lower() in ['no_helmet', 'no_helm', 'no_vest', 'novest']:
                            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                            conf = float(box.conf[0])
                            detections.append({
                                'bbox': [x1, y1, x2, y2],
                                'confidence': conf,
                                'class': class_name,
                                'model': 'APD'
                            })
            
            # Deteksi strap pelanggaran
            if self.strap_available:
                strap_results = self.strap_model(frame, conf=self.conf_threshold, verbose=False)
                
                for r in strap_results:
                    if r.boxes is not None:
                        for box in r.boxes:
                            cls = int(box.cls[0])
                            class_name = self.strap_model.names[cls]
                            
                            # Hanya gambar deteksi pelanggaran strap
                            if class_name.lower() in ['bad-loose', 'bad-buckle']:
                                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                                conf = float(box.conf[0])
                                detections.append({
                                    'bbox': [x1, y1, x2, y2],
                                    'confidence': conf,
                                    'class': class_name,
                                    'model': 'STRAP'
                                })
            
            # Gambar frame dengan deteksi pelanggaran untuk capture
            violation_frame = self.draw_detections(violation_frame, detections, show_frames=True)
            
            # Simpan gambar pelanggaran dengan frame
            image_filename = f"violation_{int(time.time())}.jpg"
            image_path = os.path.join(self.violation_images_dir, image_filename)
            cv2.imwrite(image_path, violation_frame)
            
            # Simpan ke database
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO violations (person_id, timestamp, violation_type, confidence, image_path)
                VALUES (?, ?, ?, ?, ?)
            ''', ("DualModel", timestamp, violation_text, 1.0, image_path))
            conn.commit()
            conn.close()
            
        except Exception as e:
            print(f"Error triggering alarm: {e}")
    
    def get_frame(self):
        """Ambil frame dari kamera"""
        if self.camera is None or not self.is_running:
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(frame, "Kamera tidak tersedia", (50, 240), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            return frame
        
        try:
            ret, frame = self.camera.read()
            if not ret or frame is None:
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, "Error membaca frame", (50, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                return frame
            
            frame, detections = self.process_frame(frame)
            return frame
            
        except Exception as e:
            print(f"⚠️ Error in get_frame: {e}")
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(frame, f"Camera Error: {str(e)[:30]}", (10, 240), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            return frame
    
    def generate_frames(self):
        """Generate frame untuk video stream"""
        while True:
            try:
                frame = self.get_frame()
                
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if not ret:
                    error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(error_frame, "Encode Error", (50, 240), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    ret, buffer = cv2.imencode('.jpg', error_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if not ret:
                        continue
                
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
                time.sleep(0.033)  # ~30 FPS
                
            except Exception as e:
                print(f"⚠️ Error in generate_frames: {e}")
                time.sleep(1)
    
    def get_status(self):
        """Dapatkan status sistem"""
        total_detections = (self.current_helmet_count + self.current_no_helmet_count + 
                           self.current_vest_count + self.current_no_vest_count)
        
        if self.strap_available:
            total_detections += (self.current_good_strap_count + self.current_bad_strap_count)
        
        return {
            'is_running': self.is_running,
            'apd_model_loaded': True,
            'strap_model_loaded': self.strap_available,
            'helmet_count': self.current_helmet_count,
            'no_helmet_count': self.current_no_helmet_count,
            'vest_count': self.current_vest_count,
            'no_vest_count': self.current_no_vest_count,
            'good_strap_count': self.current_good_strap_count,
            'bad_strap_count': self.current_bad_strap_count,
            'total_detections': total_detections,
            'conf_threshold': self.conf_threshold,
            'alarm_enabled': self.alarm_enabled,
            'show_frames_on_monitor': self.show_frames_on_monitor,
            'camera_source': self.camera_source,
            'timestamp': datetime.now().isoformat()
        }

# Instance monitor global
monitor = DualModelAPDMonitor()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    """Route streaming video"""
    if not monitor.is_running:
        monitor.start_camera(0)
    return Response(monitor.generate_frames(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/video_feed')
def api_video_feed():
    """API route for video feed (alias)"""
    return video_feed()

@app.route('/api/status')
def api_status():
    return jsonify(monitor.get_status())

@app.route('/api/test_models')
def api_test_models():
    """Test apakah kedua model bisa dimuat"""
    return jsonify({
        'apd_model': os.path.exists(monitor.apd_model_path),
        'strap_model': os.path.exists(monitor.strap_model_path),
        'apd_model_path': monitor.apd_model_path,
        'strap_model_path': monitor.strap_model_path
    })

@app.route('/api/start', methods=['POST'])
def api_start():
    """Start detection"""
    try:
        monitor.is_running = True
        return jsonify({'status': 'success', 'message': 'Detection started'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/stop', methods=['POST'])
def api_stop():
    """Stop detection"""
    try:
        monitor.is_running = False
        return jsonify({'status': 'success', 'message': 'Detection stopped'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/set_camera', methods=['POST'])
def api_set_camera():
    """Set sumber kamera"""
    data = request.get_json(silent=True) or {}
    source = data.get('source', 0)
    try:
        if isinstance(source, str) and source.isdigit():
            source = int(source)
    except Exception:
        pass
    ok = monitor.start_camera(source)
    if ok:
        return jsonify({'status': 'success', 'message': 'Sumber kamera diset', 'source': source})
    else:
        return jsonify({'status': 'error', 'message': 'Gagal set sumber kamera'})

@app.route('/api/set_conf', methods=['POST'])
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
def api_set_alarm():
    """Set alarm enabled/disabled"""
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get('enabled', True))
    monitor.alarm_enabled = enabled
    monitor.settings['alarm_enabled'] = enabled
    monitor.save_settings()
    return jsonify({'status': 'success', 'alarm_enabled': enabled})

@app.route('/api/set_frames', methods=['POST'])
def api_set_frames():
    """Set tampilkan frame di monitor atau tidak"""
    data = request.get_json(silent=True) or {}
    show_frames = bool(data.get('show_frames', False))
    monitor.show_frames_on_monitor = show_frames
    monitor.settings['show_frames_on_monitor'] = show_frames
    monitor.save_settings()
    return jsonify({'status': 'success', 'show_frames_on_monitor': show_frames})

@app.route('/api/reset')
def api_reset():
    """Reset statistik"""
    monitor.current_helmet_count = 0
    monitor.current_no_helmet_count = 0
    monitor.current_vest_count = 0
    monitor.current_no_vest_count = 0
    monitor.current_good_strap_count = 0
    monitor.current_bad_strap_count = 0
    return jsonify({'status': 'success', 'message': 'Statistik direset'})

@app.route('/api/history')
def api_history():
    """Dapatkan riwayat pelanggaran"""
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

@app.route('/violation_image/<path:filename>')
def violation_image(filename):
    """Serve gambar pelanggaran"""
    try:
        image_path = os.path.join(monitor.violation_images_dir, filename)
        if os.path.exists(image_path):
            from flask import send_file
            return send_file(image_path, mimetype='image/jpeg')
        else:
            return "Gambar tidak ditemukan", 404
    except Exception as e:
        return f"Error serving image: {e}", 500

@app.route('/static/<path:filename>')
def static_files(filename):
    """Serve static files"""
    return send_from_directory('static', filename)

@app.route('/health')
def health():
    """Health check"""
    ok = monitor.is_running and monitor.camera is not None
    return jsonify({
        'ok': ok,
        'is_running': monitor.is_running,
        'camera_ok': bool(monitor.camera is not None),
        'apd_model_loaded': True,
        'strap_model_loaded': monitor.strap_available
    }), (200 if ok else 503)

if __name__ == '__main__':
    print("Server dimulai di http://localhost:5000")
    print("Buka browser dan akses http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=False)
