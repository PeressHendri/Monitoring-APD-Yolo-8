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

class WebAPDMonitor:
    def __init__(self, model_path="runs/train/chinstrap_v9i/weights/best.pt"):
        self.settings_path = "settings.json"
        self.settings = {
            'camera_source': 0,
            'conf_threshold': 0.2,
            'alarm_enabled': True,
            'host': '0.0.0.0',
            'port': 5000,
            'model_path': model_path,
            'device': 'cpu'
        }
        self.load_settings()
        # Multi-model settings
        self.available_models = []
        try:
            if isinstance(self.settings.get('models'), list):
                self.available_models = [str(p) for p in self.settings.get('models') if isinstance(p, str) and p]
        except Exception:
            self.available_models = []
        # Resolusi path model: dukung apd_model_path, strap_model_path, model_path
        resolved_model = None
        if isinstance(self.settings.get('apd_model_path'), str) and self.settings.get('apd_model_path'):
            resolved_model = self.settings.get('apd_model_path')
        elif isinstance(self.settings.get('model_path'), str) and self.settings.get('model_path'):
            resolved_model = self.settings.get('model_path')
        elif isinstance(self.settings.get('strap_model_path'), str) and self.settings.get('strap_model_path'):
            resolved_model = self.settings.get('strap_model_path')
        else:
            resolved_model = model_path
        # Gunakan active_model_path jika tersedia
        active_model_path = str(self.settings.get('active_model_path') or resolved_model)
        self.model_path = active_model_path
        self.device = str(self.settings.get('device', 'cpu'))  # default ke CPU di lingkungan ini
        self.ensemble_enabled = bool(self.settings.get('ensemble_enabled', False))
        # Muat model aktif
        self.model = YOLO(self.model_path)
        print(f"✅ Model aktif dimuat: {self.model_path}")
        print(f"🔍 Class names model aktif: {self.model.names}")
        
        # Muat semua model jika ensemble diaktifkan
        self.ensemble_models = []
        if self.ensemble_enabled and self.available_models:
            try:
                self.ensemble_models = [YOLO(p) for p in self.available_models]
                print(f"✅ Ensemble models dimuat: {len(self.ensemble_models)} model")
                for i, model in enumerate(self.ensemble_models):
                    print(f"🔍 Model {i+1} classes: {model.names}")
            except Exception as e:
                print(f"⚠️ Gagal memuat ensemble models: {e}")
        self.conf_threshold = float(self.settings.get('conf_threshold', 0.01))  # Turunkan ke 0.01 untuk test
        self.alarm_enabled = bool(self.settings.get('alarm_enabled', True))
        self.camera_source = self.settings.get('camera_source', 0)
        self.camera = None
        self.is_running = False
        self.auto_start = True  # Otomatis mulai monitoring
        self.last_camera_attempts = ""
        self.last_camera_error = ""
        self.debug = True  # Aktifkan debug mode
        self.last_frame_time = time.time()
        self.fps = 0.0
        self.inference_ms = 0.0
        self.last_global_alarm_ts = 0.0  # Batasi alarm global agar tidak terus berbunyi
        
        # Statistik
        self.total_violations = 0
        self.current_helmet_count = 0
        self.current_no_helmet_count = 0
        self.current_vest_count = 0
        self.current_no_vest_count = 0
        self.violations = {}
        self.last_alarm_time = {}
        self.alarm_cooldown = 3
        # Cache pelanggaran terbaru berbasis lokasi untuk mencegah alarm berulang
        # Bentuk: { key: { 'last_ts': float, 'classes': set([...]) } }
        self.recent_violations = {}
        
        # Sistem tracking wajah
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        self.tracked_persons = {}  # {person_id: {'face_center': (x,y), 'last_seen': time, 'violations': set}}
        self.person_counter = 0
        self.tracking_threshold = 50  # Jarak maksimal untuk dianggap orang yang sama
        
        # Sistem suara
        try:
            pygame.mixer.init()
        except Exception as e:
            print(f"⚠️ Gagal init mixer: {e}")
        self.alarm_sound = "alarm.wav"
        self.setup_alarm()
        
        # Database untuk riwayat
        self.init_database()

        # Warm-up model untuk stabilitas awal
        try:
            dummy = np.zeros((480, 640, 3), dtype=np.uint8)
            results = self.model(dummy, conf=self.conf_threshold, verbose=False, device=self.device)
            print(f"✅ Model warm-up selesai - got {len(results)} results")
            
            # Test deteksi dengan confidence sangat rendah
            test_results = self.model(dummy, conf=0.001, verbose=False, device=self.device)
            print(f"🔍 Test deteksi dengan conf=0.001: {len(test_results)} results")
            for r in test_results:
                if r.boxes is not None:
                    for box in r.boxes:
                        cls = int(box.cls[0])
                        conf = float(box.conf[0])
                        class_name = self.model.names[cls]
                        print(f"🔍 Test detected: {class_name} (conf: {conf:.3f})")
            
            # Warm-up ensemble models jika aktif
            for i, m in enumerate(self.ensemble_models):
                results = m(dummy, conf=self.conf_threshold, verbose=False, device=self.device)
                print(f"✅ Ensemble model {i+1} warm-up selesai - got {len(results)} results")
        except Exception as e:
            print(f"⚠️ Warm-up gagal: {e}")
        
        # Mulai kamera otomatis sesuai settings
        if self.auto_start:
            self.start_camera(self.camera_source)
        
        print("🌐 Sistem Monitoring APD Siap!")
    
    def setup_alarm(self):
        """Setup suara alarm"""
        if os.path.exists(self.alarm_sound):
            pygame.mixer.music.load(self.alarm_sound)
            print("🔊 Suara alarm siap!")
        else:
            self.create_alarm_sound()

    def load_settings(self):
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.settings.update(data)
        except Exception as e:
            print(f"⚠️ Gagal memuat settings: {e}")

    def save_settings(self):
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
            
            # Buat suara beep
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
        """Inisialisasi database SQLite untuk riwayat pelanggaran"""
        self.db_path = "apd_violations.db"
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Buat tabel pelanggaran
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
        
        # Buat direktori untuk gambar pelanggaran
        self.violation_images_dir = "violation_images"
        os.makedirs(self.violation_images_dir, exist_ok=True)
        
        print("📊 Database diinisialisasi")
    
    def start_camera(self, camera_index=0):
        """Mulai kamera. Dukungan index/RTSP/HTTP dan coba beberapa opsi di Windows."""
        try:
            self.last_camera_attempts = ""
            self.last_camera_error = ""
            print(f"🔍 Mencoba memulai kamera dengan index: {camera_index}")
            
            # Jika source adalah URL
            if isinstance(camera_index, str):
                print(f"🔍 Mencoba URL kamera: {camera_index}")
                cap = cv2.VideoCapture(camera_index)
                self.last_camera_attempts = camera_index
                if cap.isOpened():
                    self.camera = cap
                    self.is_running = True
                    print(f"✅ Kamera dimulai pada URL: {camera_index}")
                    return True
                else:
                    cap.release()
                    self.last_camera_error = "Gagal membuka URL kamera"
                    print(f"❌ Gagal membuka kamera URL: {camera_index}")
                    return False

            tried = []
            indices_to_try = [int(camera_index), 0, 1, 2, 3]
            backends = [None]
            
            # Tambahkan lebih banyak backend untuk Windows
            if hasattr(cv2, 'CAP_DSHOW'):
                backends.append(cv2.CAP_DSHOW)
            if hasattr(cv2, 'CAP_MSMF'):
                backends.append(cv2.CAP_MSMF)
            if hasattr(cv2, 'CAP_V4L2'):
                backends.append(cv2.CAP_V4L2)
                
            print(f"🔍 Mencoba {len(indices_to_try)} index kamera dengan {len(backends)} backend")
            
            for idx in indices_to_try:
                for backend in backends:
                    try:
                        if backend is None:
                            cap = cv2.VideoCapture(idx)
                            tried.append(f"({idx})")
                        else:
                            cap = cv2.VideoCapture(idx, backend)
                            tried.append(f"({idx}, backend={backend})")
                        
                        if cap.isOpened():
                            # Test apakah kamera benar-benar bisa membaca frame
                            ret, frame = cap.read()
                            if ret and frame is not None:
                                self.camera = cap
                                self.is_running = True
                                self.camera_source = idx
                                self.settings['camera_source'] = idx
                                self.save_settings()
                                print(f"✅ Kamera dimulai pada {tried[-1]} - Frame size: {frame.shape}")
                                self.last_camera_attempts = ' '.join(tried)
                                return True
                            else:
                                print(f"⚠️ Kamera {tried[-1]} terbuka tapi tidak bisa membaca frame")
                                cap.release()
                        else:
                            cap.release()
                    except Exception as e:
                        print(f"⚠️ Error mencoba {tried[-1]}: {e}")
                        if 'cap' in locals():
                            cap.release()
                            
            self.last_camera_attempts = ' '.join(tried)
            self.last_camera_error = "Semua index kamera gagal"
            print(f"❌ Gagal membuka kamera. Dicoba: {self.last_camera_attempts}")
            print(f"💡 Tips: Pastikan kamera tidak digunakan aplikasi lain")
            return False
        except Exception as e:
            print(f"❌ Error kamera: {e}")
            self.last_camera_error = str(e)
            return False

    def set_camera_source(self, source):
        """Set sumber kamera dan restart jika perlu."""
        self.stop_camera()
        self.camera_source = source
        self.settings['camera_source'] = source
        self.save_settings()
        return self.start_camera(source)
    
    def stop_camera(self):
        """Hentikan kamera"""
        if self.camera is not None:
            self.camera.release()
            self.camera = None
            self.is_running = False
            print("📹 Kamera dihentikan")
    
    def detect_faces(self, frame):
        """Deteksi wajah dalam frame"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.1, 4)
        return faces
    
    def find_closest_person(self, detection_center):
        """Cari orang terdekat berdasarkan center deteksi"""
        min_distance = float('inf')
        closest_person_id = None
        
        for person_id, person_data in self.tracked_persons.items():
            face_center = person_data['face_center']
            distance = np.sqrt((detection_center[0] - face_center[0])**2 + 
                             (detection_center[1] - face_center[1])**2)
            
            if distance < min_distance and distance < self.tracking_threshold:
                min_distance = distance
                closest_person_id = person_id
        
        return closest_person_id
    
    def create_new_person(self, face_center):
        """Buat person ID baru"""
        self.person_counter += 1
        person_id = f"Person_{self.person_counter}"
        self.tracked_persons[person_id] = {
            'face_center': face_center,
            'last_seen': time.time(),
            'violations': set()  # Set untuk menyimpan jenis pelanggaran
        }
        return person_id
    
    def _nms(self, boxes, scores, iou_threshold=0.5):
        """Non-maximum suppression sederhana untuk bbox format [x1,y1,x2,y2]."""
        if len(boxes) == 0:
            return []
        boxes_np = np.array(boxes, dtype=np.float32)
        scores_np = np.array(scores, dtype=np.float32)
        indices = scores_np.argsort()[::-1]
        selected = []
        while indices.size > 0:
            current = indices[0]
            selected.append(current)
            if indices.size == 1:
                break
            rest = indices[1:]
            x1 = np.maximum(boxes_np[current, 0], boxes_np[rest, 0])
            y1 = np.maximum(boxes_np[current, 1], boxes_np[rest, 1])
            x2 = np.minimum(boxes_np[current, 2], boxes_np[rest, 2])
            y2 = np.minimum(boxes_np[current, 3], boxes_np[rest, 3])
            w = np.maximum(0, x2 - x1)
            h = np.maximum(0, y2 - y1)
            inter = w * h
            area_current = (boxes_np[current, 2] - boxes_np[current, 0]) * (boxes_np[current, 3] - boxes_np[current, 1])
            area_rest = (boxes_np[rest, 2] - boxes_np[rest, 0]) * (boxes_np[rest, 3] - boxes_np[rest, 1])
            iou = inter / (area_current + area_rest - inter + 1e-6)
            indices = rest[iou <= iou_threshold]
        return selected

    def _infer_results(self, frame):
        """Jalankan inferensi single-model atau ensemble dan gabungkan hasilnya."""
        if self.ensemble_enabled and self.ensemble_models:
            combined = []
            for m in self.ensemble_models:
                try:
                    res = m(frame, conf=self.conf_threshold, verbose=False, device=self.device)
                    combined.extend(res)
                except Exception as e:
                    print(f"⚠️ Ensemble model error: {e}")
            return combined
        else:
            return self.model(frame, conf=self.conf_threshold, verbose=False, device=self.device)

    def process_frame(self, frame):
        """Proses frame untuk deteksi dengan tracking wajah"""
        if not self.is_running:
            print("⚠️ DEBUG: process_frame skipped - is_running = False")
            return frame, []
        
        print(f"🔍 DEBUG: process_frame running - is_running = {self.is_running}")
        
        # Nonaktifkan deteksi wajah agar tidak bergantung pada wajah
        faces = []

        # Jalankan inferensi YOLO (single atau ensemble)
        t0 = time.time()
        results = self._infer_results(frame)
        t1 = time.time()
        self.inference_ms = (t1 - t0) * 1000.0
        
        print(f"🔍 DEBUG: Inference completed in {self.inference_ms:.1f}ms, got {len(results)} results")
        # Hitung FPS dari waktu antar frame
        dt = t1 - self.last_frame_time
        if dt > 0:
            self.fps = 1.0 / dt
        self.last_frame_time = t1
        
        # Debug: Print class names yang tersedia
        if self.debug and hasattr(self.model, 'names'):
            print(f"🔍 Available classes: {self.model.names}")
            print(f"🔍 Current confidence threshold: {self.conf_threshold}")
            print(f"🔍 Model class mapping: {dict(self.model.names)}")
            print(f"🔍 Ensemble enabled: {self.ensemble_enabled}")
            print(f"🔍 Number of ensemble models: {len(self.ensemble_models)}")
            
            # Print class names dari semua ensemble models
            if self.ensemble_enabled and self.ensemble_models:
                for i, model in enumerate(self.ensemble_models):
                    if hasattr(model, 'names'):
                        print(f"🔍 Ensemble model {i+1} classes: {dict(model.names)}")
        
        detections = []
        helmet_count = 0
        no_helmet_count = 0
        vest_count = 0
        no_vest_count = 0
        strap_ok_count = 0
        strap_not_ok_count = 0
        
        # Proses deteksi APD dengan tracking per person
        new_violation_events = {}  # key -> set(types) baru pada frame ini
        person_violations = {}  # Track violations per person
        
        for r in results:
            if r.boxes is not None:
                for box in r.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    class_name = self.model.names[cls]
                    
                    # Debug: Print deteksi
                    if self.debug:
                        print(f"Detected: {class_name} conf {conf:.2f}")
                    
                    detection_center = ((x1 + x2) // 2, (y1 + y2) // 2)
                    
                    detections.append({
                        'bbox': [x1, y1, x2, y2],
                        'confidence': conf,
                        'class': class_name,
                        'center': detection_center
                    })
                    
                    # Normalize class name untuk case-insensitive matching
                    class_name_lower = class_name.lower()
                    
                    # Debug: Tampilkan semua deteksi
                    print(f"🔍 DEBUG: Detected '{class_name}' (normalized: '{class_name_lower}') with confidence {conf:.2f} at position {detection_center}")
                    
                    # Hitung deteksi untuk statistik (helmet/vest/chinstrap)
                    # Cek dengan class names yang sebenarnya dari kedua model
                    
                    # APD Detection (dari apd_detection_combined3)
                    is_helmet = class_name_lower in ['helmet']
                    is_no_helmet = class_name_lower in ['no_helmet']
                    is_vest = class_name_lower in ['vest']
                    is_no_vest = class_name_lower in ['no_vest']
                    
                    # Chinstrap Detection (dari chinstrap_combined)
                    # AMAN: tali terpasang dengan benar
                    is_strap_ok = class_name_lower in ['good']
                    
                    # PELANGGARAN: tali tidak terpasang dengan benar
                    is_strap_not_ok = class_name_lower in ['bad-loose', 'bad-buckle']
                    
                    if is_helmet:
                        helmet_count += 1
                        print(f"🔍 DEBUG: Helmet detected with confidence {conf:.2f}")
                    elif is_no_helmet:
                        no_helmet_count += 1
                        print(f"🔍 DEBUG: No_Helmet detected with confidence {conf:.2f}")
                    elif is_vest:
                        vest_count += 1
                        print(f"🔍 DEBUG: Vest detected with confidence {conf:.2f}")
                    elif is_no_vest:
                        no_vest_count += 1
                        print(f"🔍 DEBUG: No_Vest detected with confidence {conf:.2f}")
                    elif is_strap_ok:
                        strap_ok_count += 1
                        print(f"🔍 DEBUG: Chinstrap FASTENED detected with confidence {conf:.2f}")
                    elif is_strap_not_ok:
                        strap_not_ok_count += 1
                        print(f"🔍 DEBUG: Chinstrap UNFASTENED detected with confidence {conf:.2f}")
                    
                    # Tracking pelanggaran per person (maksimal 3: No Helmet, No Vest, No Chinstrap)
                    is_violation = is_no_helmet or is_no_vest or is_strap_not_ok
                    
                    if is_violation:
                        # Gunakan kunci berbasis lokasi untuk tracking person
                        cell_x, cell_y = detection_center[0]//30, detection_center[1]//30
                        person_key = f"PERSON:{cell_x}:{cell_y}"
                        now_ts = time.time()
                        
                        # Inisialisasi person jika belum ada
                        if person_key not in person_violations:
                            person_violations[person_key] = {
                                'last_ts': now_ts,
                                'violations': set(),
                                'center': detection_center
                            }
                        
                        # Update person data
                        person_data = person_violations[person_key]
                        person_data['last_ts'] = now_ts
                        person_data['center'] = detection_center
                        
                        # Tambahkan pelanggaran jika belum ada (maksimal 3 jenis)
                        if is_no_helmet and 'No_Helmet' not in person_data['violations']:
                            if len(person_data['violations']) < 3:  # Maksimal 3 pelanggaran per person
                                person_data['violations'].add('No_Helmet')
                                new_violation_events.setdefault(person_key, set()).add('Tidak Pakai Helm')
                                print(f"🚨 VIOLATION: {person_key} - Tidak Pakai Helm (confidence: {conf:.2f})")
                        elif is_no_vest and 'No_Vest' not in person_data['violations']:
                            if len(person_data['violations']) < 3:  # Maksimal 3 pelanggaran per person
                                person_data['violations'].add('No_Vest')
                                new_violation_events.setdefault(person_key, set()).add('Tidak Pakai Rompi')
                                print(f"🚨 VIOLATION: {person_key} - Tidak Pakai Rompi (confidence: {conf:.2f})")
                        elif is_strap_not_ok and 'No_Chinstrap' not in person_data['violations']:
                            if len(person_data['violations']) < 3:  # Maksimal 3 pelanggaran per person
                                person_data['violations'].add('No_Chinstrap')
                                violation_type = 'Tali Helm Longgar' if class_name_lower == 'bad-loose' else 'Buckle Helm Tidak Terpasang'
                                new_violation_events.setdefault(person_key, set()).add(violation_type)
                                print(f"🚨 VIOLATION: {person_key} - {violation_type} (confidence: {conf:.2f})")
        
        # Terapkan NMS sederhana jika menggunakan ensemble untuk mengurangi duplikasi
        if self.ensemble_enabled and len(detections) > 1:
            boxes = [d['bbox'] for d in detections]
            scores = [d['confidence'] for d in detections]
            keep_idx = self._nms(boxes, scores, iou_threshold=0.5)
            detections = [detections[i] for i in keep_idx]

		# Update statistik
        self.current_helmet_count = helmet_count
        self.current_no_helmet_count = no_helmet_count
        self.current_vest_count = vest_count
        self.current_no_vest_count = no_vest_count
        self.current_strap_ok_count = strap_ok_count
        self.current_strap_not_ok_count = strap_not_ok_count
        
        # Debug: Print total detections
        print(f"🔍 Total detections in frame: {len(detections)}")
        print(f"🔍 APD - Helmet: {helmet_count}, No Helmet: {no_helmet_count}, Vest: {vest_count}, No Vest: {no_vest_count}")
        print(f"🔍 CHINSTRAP - OK: {strap_ok_count}, NOT OK: {strap_not_ok_count}")
        print(f"🔍 Total violations detected: {len(new_violation_events)}")
        if new_violation_events:
            print(f"🚨 NEW VIOLATIONS: {new_violation_events}")
        else:
            print("✅ No new violations detected")
        
        # Jika ada pelanggaran baru pada frame ini, bunyikan alarm sekali saja
        if new_violation_events:
            # Gabungkan deskripsi untuk logging
            combined_descs = []
            for key, types in new_violation_events.items():
                combined_descs.append(" + ".join(sorted(types)))
            combined_text = ", ".join(combined_descs)
            
            print(f"🚨 ALARM TRIGGERED: {combined_text}")
            
            # Putar alarm.wav maksimal 1x per 3 detik (hindari overlap dan bunyi terus)
            if getattr(self, 'alarm_enabled', True):
                now_ts = time.time()
                if now_ts - self.last_global_alarm_ts >= max(1.0, float(self.alarm_cooldown)):
                    try:
                        if not pygame.mixer.music.get_busy():
                            self.play_alarm_3_seconds()
                        else:
                            # Jika sedang berbunyi, biarkan selesai (maks 3 detik)
                            pass
                    except Exception:
                        self.play_alarm_3_seconds()
                    self.last_global_alarm_ts = now_ts
            
            # Tambah total pelanggaran sebanyak jumlah person yang melanggar (bukan per jenis pelanggaran)
            self.total_violations += len(new_violation_events)
            
            # Log pelanggaran untuk setiap person
            if frame is not None:
                for key, types in new_violation_events.items():
                    # Buat person_id yang lebih readable
                    person_id = f"Person_{key.split(':')[1]}_{key.split(':')[2]}"
                    violation_text = " + ".join(sorted(types))
                    self.log_violation(person_id, violation_text, 1.0, frame)
                    
                    # Update recent_violations untuk cleanup
                    self.recent_violations[key] = {
                        'last_ts': time.time(),
                        'classes': set(types)
                    }

        # Bersihkan cache pelanggaran lama (lebih dari 15 detik)
        cleanup_now = time.time()
        # Struktur entry: { 'last_ts': float, 'classes': set([...]) }
        keys_to_remove = [k for k, v in self.recent_violations.items() if cleanup_now - v.get('last_ts', 0) > 15]
        for k in keys_to_remove:
            del self.recent_violations[k]
        
        # Gambar deteksi APD - HANYA untuk pelanggaran (violations)
        for i, detection in enumerate(detections):
            x1, y1, x2, y2 = detection['bbox']
            conf = detection['confidence']
            class_name = detection['class']
            
            # Normalize class name untuk pengecekan
            class_name_lower = class_name.lower()
            
            # Cek apakah ini pelanggaran dengan class names yang sebenarnya dari kedua model
            
            # APD Violations (dari apd_detection_combined3)
            is_no_helmet = class_name_lower in ['no_helmet']
            is_no_vest = class_name_lower in ['no_vest']
            
            # Chinstrap Violations (dari chinstrap_combined)
            is_strap_not_ok = class_name_lower in ['bad-loose', 'bad-buckle']
            
            is_violation = is_no_helmet or is_no_vest or is_strap_not_ok
            
            if is_violation:
                # Semua pelanggaran gunakan warna MERAH
                color = (0, 0, 255)
                
                # Gambar bounding box untuk pelanggaran
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
                
                # Gambar label dengan background untuk pelanggaran (gunakan label lokal)
                display_name = class_name
                if class_name_lower == 'no_helmet':
                    display_name = 'Tidak Pakai Helm'
                elif class_name_lower == 'no_vest':
                    display_name = 'Tidak Pakai Rompi'
                elif class_name_lower == 'bad-loose':
                    display_name = 'Tali Helm Longgar'
                elif class_name_lower == 'bad-buckle':
                    display_name = 'Buckle Helm Tidak Terpasang'
                label = f"{display_name} {conf:.2f}"
                label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
                cv2.rectangle(frame, (x1, y1-30), (x1 + label_size[0], y1), color, -1)
                cv2.putText(frame, label, (x1, y1-10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            # Deteksi yang compliant (helmet, vest, chinstrap_fastened) TIDAK digambar frame
            # Ini akan membuat deteksi yang aman tidak terlihat frame-nya
        
        return frame, detections
    
    def trigger_alarm(self, person_id, violation_type, confidence, frame=None):
        """Trigger alarm untuk pelanggaran dengan tracking yang lebih baik"""
        current_time = time.time()
        
        # Cek apakah orang ini sudah trigger alarm baru-baru ini (dalam 5 detik)
        if person_id in self.last_alarm_time:
            if current_time - self.last_alarm_time[person_id] < 5:
                return  # Jangan trigger alarm lagi untuk orang yang sama
        
        # Update waktu alarm untuk orang ini
        self.last_alarm_time[person_id] = current_time
        self.violations[person_id] = self.violations.get(person_id, 0) + 1
        self.total_violations += 1
        
        # Putar suara alarm selama 3 detik menggunakan alarm.wav
        self.play_alarm_3_seconds()
        
        # Log pelanggaran ke database dengan gambar
        self.log_violation(person_id, violation_type, confidence, frame)
        
        # Tampilkan informasi tracking
        if person_id in self.tracked_persons:
            violations = self.tracked_persons[person_id]['violations']
            print(f"🚨 ALARM! {person_id} - {violation_type}! (Pelanggaran: {list(violations)})")
        else:
            print(f"🚨 ALARM! {person_id} - {violation_type}! (Pelanggaran #{self.violations[person_id]})")
    
    def play_alarm_3_seconds(self):
        """Putar suara alarm selama 3 detik menggunakan alarm.wav"""
        try:
            # Putar file alarm.wav
            pygame.mixer.music.play()
            
            # Hentikan alarm setelah 3 detik
            def stop_alarm():
                time.sleep(3)
                pygame.mixer.music.stop()
            
            # Jalankan stop alarm di thread terpisah
            alarm_thread = threading.Thread(target=stop_alarm)
            alarm_thread.daemon = True
            alarm_thread.start()
            
        except Exception as e:
            print(f"Error memutar alarm: {e}")
            print("\a")  # System beep sebagai fallback
    
    def get_frame(self):
        """Ambil frame dari kamera"""
        if self.camera is None or not self.is_running:
            # Buat frame hitam jika tidak ada kamera
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            status_text = f"Camera: {self.camera is not None}, Running: {self.is_running}"
            cv2.putText(frame, status_text, (50, 240), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            return frame
        
        try:
            ret, frame = self.camera.read()
            if not ret or frame is None:
                # Buat frame error
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, "Error membaca frame", (50, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                return frame
            
            # Proses frame
            frame, detections = self.process_frame(frame)
            return frame
            
        except Exception as e:
            print(f"⚠️ Error in get_frame: {e}")
            # Buat frame error
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(frame, f"Camera Error: {str(e)[:30]}", (10, 240), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            return frame
    
    def generate_frames(self):
        """Generate frame untuk video stream"""
        while True:
            try:
                frame = self.get_frame()
                
                # Encode frame sebagai JPEG
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if not ret:
                    # Buat frame error jika encode gagal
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
                # Buat frame error
                error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(error_frame, f"Stream Error: {str(e)[:50]}", (10, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                try:
                    ret, buffer = cv2.imencode('.jpg', error_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                except:
                    pass
                time.sleep(1)  # Wait 1 second before retry
    
    def log_violation(self, person_id, violation_type, confidence, frame):
        """Log pelanggaran ke database"""
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Simpan gambar pelanggaran
            image_filename = f"violation_{person_id}_{int(time.time())}.jpg"
            image_path = os.path.join(self.violation_images_dir, image_filename)
            
            if frame is not None:
                cv2.imwrite(image_path, frame)
            
            # Simpan ke database
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO violations (person_id, timestamp, violation_type, confidence, image_path)
                VALUES (?, ?, ?, ?, ?)
            ''', (person_id, timestamp, violation_type, confidence, image_path))
            conn.commit()
            conn.close()
            
        except Exception as e:
            print(f"Error logging violation: {e}")

# Instance monitor global
monitor = WebAPDMonitor()

@app.route('/')
def index():
    """Halaman utama"""
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    """Route streaming video"""
    # Auto-start kamera jika belum berjalan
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
    """API untuk mendapatkan status saat ini"""
    # Hitung compliance rate
    total_detections = monitor.current_helmet_count + monitor.current_no_helmet_count + monitor.current_vest_count + monitor.current_no_vest_count
    compliant_detections = monitor.current_helmet_count + monitor.current_vest_count
    compliance_rate = (compliant_detections / total_detections * 100) if total_detections > 0 else 100
    
    # Hitung statistik tambahan
    total_ppe_items = monitor.current_helmet_count + monitor.current_vest_count
    total_violations = monitor.current_no_helmet_count + monitor.current_no_vest_count
    total_detections = total_ppe_items + total_violations
    
    return jsonify({
        'is_running': monitor.is_running,
        'camera_ok': bool(monitor.camera is not None),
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
        'total_workers': total_detections,
        'total_ppe_items': total_ppe_items,
        'total_violations_current': total_violations,
        'helmet_compliance_rate': round((monitor.current_helmet_count / (monitor.current_helmet_count + monitor.current_no_helmet_count) * 100) if (monitor.current_helmet_count + monitor.current_no_helmet_count) > 0 else 100, 1),
        'vest_compliance_rate': round((monitor.current_vest_count / (monitor.current_vest_count + monitor.current_no_vest_count) * 100) if (monitor.current_vest_count + monitor.current_no_vest_count) > 0 else 100, 1),
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/list_models')
def api_list_models():
    return jsonify({
        'status': 'success',
        'models': getattr(monitor, 'available_models', []),
        'active_model_path': getattr(monitor, 'model_path', ''),
        'ensemble_enabled': getattr(monitor, 'ensemble_enabled', False)
    })

@app.route('/api/set_model', methods=['POST'])
def api_set_model():
    data = request.get_json(silent=True) or {}
    path = str(data.get('model_path', '')).strip()
    if not path:
        return jsonify({'status': 'error', 'message': 'model_path kosong'}), 400
    try:
        # Muat model baru
        new_model = YOLO(path)
        monitor.model = new_model
        monitor.model_path = path
        monitor.settings['active_model_path'] = path
        monitor.save_settings()
        return jsonify({'status': 'success', 'active_model_path': path})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400

@app.route('/api/toggle_ensemble', methods=['POST'])
def api_toggle_ensemble():
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get('enabled', False))
    monitor.ensemble_enabled = enabled
    monitor.settings['ensemble_enabled'] = enabled
    # Muat/bersihkan ensemble models
    if enabled and getattr(monitor, 'available_models', []):
        try:
            monitor.ensemble_models = [YOLO(p) for p in monitor.available_models]
        except Exception as e:
            return jsonify({'status': 'error', 'message': f'Gagal memuat ensemble: {e}'}), 400
    else:
        monitor.ensemble_models = []
    monitor.save_settings()
    return jsonify({'status': 'success', 'ensemble_enabled': enabled})

@app.route('/api/start')
def api_start():
    """Mulai monitoring"""
    if monitor.start_camera(monitor.camera_source):
        monitor.is_running = True  # Pastikan is_running = True
        print("✅ Monitoring dimulai - is_running = True")
        return jsonify({'status': 'success', 'message': 'Monitoring dimulai'})
    else:
        return jsonify({'status': 'error', 'message': 'Gagal memulai monitoring', 'attempts': monitor.last_camera_attempts, 'error': monitor.last_camera_error})

@app.route('/api/stop')
def api_stop():
    """Hentikan monitoring"""
    monitor.stop_camera()
    return jsonify({'status': 'success', 'message': 'Monitoring dihentikan'})

@app.route('/api/reset')
def api_reset():
    """Reset statistik dan tracking data"""
    monitor.total_violations = 0
    monitor.violations = {}
    monitor.last_alarm_time = {}
    monitor.tracked_persons = {}
    monitor.person_counter = 0
    return jsonify({'status': 'success', 'message': 'Statistik dan tracking data direset'})

@app.route('/api/set_camera', methods=['POST'])
def api_set_camera():
    data = request.get_json(silent=True) or {}
    source = data.get('source', 0)
    # Convert numeric strings to int index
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
def api_set_conf():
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
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get('enabled', True))
    monitor.alarm_enabled = enabled
    monitor.settings['alarm_enabled'] = enabled
    monitor.save_settings()
    return jsonify({'status': 'success', 'alarm_enabled': enabled})

@app.route('/health')
def health():
    ok = monitor.is_running and monitor.camera is not None
    return jsonify({
        'ok': ok,
        'is_running': monitor.is_running,
        'camera_ok': bool(monitor.camera is not None),
        'fps': round(monitor.fps, 1),
        'inference_ms': round(monitor.inference_ms, 1)
    }), (200 if ok else 503)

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

@app.route('/history')
def history_page():
    """Halaman riwayat"""
    return render_template('history.html')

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

@app.route('/alarm.wav')
def alarm_sound():
    """Serve alarm sound file"""
    return send_from_directory('.', 'alarm.wav', mimetype='audio/wav')

@app.route('/api/test_camera')
def api_test_camera():
    """Test kamera yang tersedia"""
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

if __name__ == '__main__':
    print("Server dimulai di http://localhost:5000")
    print("Buka browser dan akses http://localhost:5000")
    print("Tekan Ctrl+C untuk menghentikan server")
    
    app.run(host='0.0.0.0', port=5000, debug=False)
