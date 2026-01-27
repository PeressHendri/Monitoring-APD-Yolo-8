import cv2
import numpy as np
import time
import json
import os
import threading
import platform
from abc import ABC, abstractmethod
from typing import Dict, List, Tuple, Optional, Any
from ultralytics import YOLO


class BaseMonitor(ABC):
    """Base class untuk semua monitor APD"""
    
    def __init__(self, config_path: str = "settings.json"):
        """Initialize base monitor dengan konfigurasi"""
        self.config_path = config_path
        self.settings = self._load_settings()
        self.is_running = False
        self.camera = None
        self.fps = 0
        self.last_frame_time = 0
        
        # Model dan deteksi
        self.model = None
        self.conf_threshold = self.settings.get('conf_threshold', 0.3)
        self.device = self.settings.get('device', 'cpu')
        
        # RTSP Configuration
        self.rtsp_url = self.settings.get('rtsp_url', 'rtsp://service:cctv@172.19.156.152/live.sdp')
        self.output_file = self.settings.get('output_file', 'output.mp4')
        self.fps = self.settings.get('fps', 20.0)
        self.video_writer = None
        self.frame_width = 0
        self.frame_height = 0
        
        # Statistik deteksi
        self.current_helmet_count = 0
        self.current_no_helmet_count = 0
        self.current_vest_count = 0
        self.current_no_vest_count = 0
        self.current_strap_ok_count = 0
        self.current_strap_not_ok_count = 0
        
        # Tracking
        self.tracked_persons = {}
        self.person_counter = 0
        self.tracking_threshold = 100
        # Stabilitas deteksi agar tidak mudah salah (configurable)
        self.stable_threshold = int(self.settings.get('stable_threshold', 3))
        # Lock untuk state bersama agar thread-safe saat diakses dari beberapa thread (stream/API)
        self._state_lock = threading.Lock()
        
        # Filter objek
        self.filter_other_objects = self.settings.get('filter_other_objects', True)
        # Allowed classes for APD detection (normalized to lowercase) with common variants
        self.allowed_classes = [
            'Helmet', 'helmet',
            'No_Helmet', 'No Helmet', 'no_helmet', 'no helmet', 'no-helmet', 'no_helm',
            'Vest', 'vest',
            'No_Vest', 'No Vest', 'no_vest', 'no vest', 'no-vest',
            'good', 'bad-loose', 'bad_loose', 'bad-buckle', 'bad_buckle'
        ]
        self.allowed_classes_lower = {c.lower() for c in self.allowed_classes}
        # Naikkan ambang default untuk akurasi lebih baik (bisa diturunkan via settings)
        self.helmet_conf_threshold = float(self.settings.get('helmet_conf_threshold', 0.25))
        self.vest_conf_threshold = float(self.settings.get('vest_conf_threshold', 0.20))
        self.strip_conf_threshold = float(self.settings.get('strip_conf_threshold', 0.12))
        
        # Load YOLO model untuk RTSP detection
        self.model_path = self.settings.get('model_path', 'runs/train/apd_detection_combined3/weights/best.pt')
        self._load_yolo_model()
        
        # Alarm/violation state
        self.last_violation_ts = 0.0
        self.last_global_alarm_ts = 0.0
        self.alarm_enabled = bool(self.settings.get('alarm_enabled', True))
        self.alarm_cooldown = float(self.settings.get('alarm_cooldown', 3.0))
        self._alarm_init_done = False
        self._alarm_lock = threading.Lock()
        self._alarm_sound = None
        self._alarm_channel = None

    def _load_yolo_model(self):
        """Load YOLO model untuk deteksi APD"""
        try:
            if os.path.exists(self.model_path):
                self.model = YOLO(self.model_path)
                print(f"✅ YOLO model loaded: {self.model_path}")
            else:
                print(f"⚠️ Model file not found: {self.model_path}")
                self.model = None
        except Exception as e:
            print(f"❌ Error loading YOLO model: {e}")
            self.model = None

    def save_settings(self) -> None:
        """Simpan settings ke file konfigurasi dengan aman."""
        try:
            with open(self.config_path, 'w') as f:
                json.dump(self.settings, f, indent=2)
        except Exception as e:
            print(f"⚠️ Gagal menyimpan settings: {e}")

    def _ensure_alarm_init(self) -> None:
        if self._alarm_init_done:
            return
        try:
            import pygame
            # Inisialisasi mixer yang lebih kompatibel di Windows
            try:
                pygame.mixer.init(frequency=44100, size=-16, channels=2)
            except Exception:
                pygame.mixer.init()
            self._alarm_init_done = True
            # Preload sound agar tidak menggunakan mixer.music (lebih andal di Windows)
            alarm_path = os.path.abspath(os.path.join('static', 'alarm.wav'))
            if os.path.exists(alarm_path):
                try:
                    self._alarm_sound = pygame.mixer.Sound(alarm_path)
                    try:
                        self._alarm_sound.set_volume(1.0)
                    except Exception:
                        pass
                except Exception as e:
                    print(f"⚠️ Gagal memuat alarm.wav ke Sound: {e}")
        except Exception as e:
            print(f"⚠️ Gagal inisialisasi audio (pygame): {e}")

    def play_alarm_3_seconds(self) -> None:
        """Putar alarm.wav selama ~3 detik non-blocking di server side."""
        try:
            self._ensure_alarm_init()
            alarm_path = os.path.abspath(os.path.join('static', 'alarm.wav'))
            if not os.path.exists(alarm_path):
                print(f"⚠️ File alarm tidak ditemukan: {alarm_path}")
                return
            # Coba gunakan pygame.mixer.Sound lebih stabil daripada mixer.music
            played = False
            try:
                import pygame
                if self._alarm_sound is None:
                    self._alarm_sound = pygame.mixer.Sound(alarm_path)
                with self._alarm_lock:
                    # Jangan tumpuk alarm jika masih berbunyi
                    if self._alarm_channel and self._alarm_channel.get_busy():
                        return
                    self._alarm_channel = self._alarm_sound.play()
                played = True
                # Stop otomatis setelah 3 detik
                def _stop():
                    try:
                        with self._alarm_lock:
                            if self._alarm_channel:
                                self._alarm_channel.stop()
                    except Exception:
                        pass
                t = threading.Timer(3.0, _stop)
                t.daemon = True
                t.start()
            except Exception as e:
                print(f"⚠️ pygame Sound play gagal: {e}")

            if not played and os.name == 'nt':
                # Fallback Windows built-in async sound
                try:
                    import winsound
                    # Hentikan yang sebelumnya jika ada
                    try:
                        winsound.PlaySound(None, winsound.SND_PURGE)
                    except Exception:
                        pass
                    winsound.PlaySound(alarm_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    # Stop setelah 3 detik dengan mengirim None
                    def _stop_ws():
                        try:
                            winsound.PlaySound(None, winsound.SND_PURGE)
                        except Exception:
                            pass
                    t = threading.Timer(3.0, _stop_ws)
                    t.daemon = True
                    t.start()
                    played = True
                except Exception as e:
                    print(f"⚠️ winsound fallback gagal: {e}")
        except Exception as e:
            print(f"⚠️ Gagal memutar alarm: {e}")
    
    def _load_settings(self) -> Dict[str, Any]:
        """Load settings dari file konfigurasi"""
        try:
            with open(self.config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"⚠️ Settings file {self.config_path} not found, using defaults")
            return {}
        except json.JSONDecodeError as e:
            print(f"⚠️ Error parsing settings file: {e}")
            return {}
    
    def start_camera(self, camera_source: str = None) -> bool:
        """Start camera dengan error handling dan fallback"""
        try:
            cv2.setLogLevel(0)  # Suppress OpenCV warnings
            
            # Gunakan camera_source dari settings atau parameter
            if camera_source is None:
                camera_type = self.settings.get('camera_type', 'webcam')
                if camera_type == 'rtsp':
                    camera_source = self.settings.get('rtsp_url', 0)
                elif camera_type == 'http':
                    camera_source = self.settings.get('http_url', 0)
                elif camera_type == 'file':
                    camera_source = self.settings.get('video_file_path') or self.settings.get('camera_source', 0)
                else:
                    camera_source = self.settings.get('camera_source', 0)
            
            print(f"🔄 Mencoba koneksi ke: {camera_source}")
            
            # Coba camera source (bisa index, file path, atau RTSP/HTTP URL)
            camera_type_eff = self.settings.get('camera_type', 'webcam')
            if isinstance(camera_source, str) and camera_source.startswith(('rtsp://', 'http://', 'https://')):
                # RTSP/HTTP stream
                self.camera = cv2.VideoCapture(camera_source)
                # Set buffer size untuk RTSP (mengurangi delay)
                self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            elif isinstance(camera_source, str) and (camera_type_eff == 'file' or os.path.splitext(str(camera_source))[-1].lower() in ['.mp4', '.avi', '.mov', '.mkv']):
                # Video file
                self.camera = cv2.VideoCapture(camera_source)
            else:
                # Camera index (webcam)
                self.camera = cv2.VideoCapture(int(camera_source))
            
            if not self.camera.isOpened():
                print(f"❌ Camera source {camera_source} tidak dapat dibuka, mencoba fallback...")
                
                # Jika RTSP gagal, coba webcam fallback
                if isinstance(camera_source, str) and camera_source.startswith(('rtsp://', 'http://', 'https://')):
                    print("🔄 RTSP gagal, mencoba webcam...")
                    for i in range(6):
                        self.camera = cv2.VideoCapture(i)
                        if self.camera.isOpened():
                            print(f"✅ Webcam {i} berhasil dibuka sebagai fallback")
                            break
                
                if not self.camera.isOpened():
                    print("❌ Tidak ada camera yang tersedia, menggunakan video demo...")
                    # Fallback ke video demo atau frame kosong
                    self.camera = None
                    self.is_running = True
                    return True
            
            # Test camera dengan beberapa frame
            if self.camera:
                for _ in range(5):
                    ret, frame = self.camera.read()
                    if ret and frame is not None and frame.size > 0:
                        break
                    time.sleep(0.1)
                else:
                    print("❌ Camera tidak menghasilkan frame yang valid, menggunakan mode demo...")
                    self.camera = None
                    self.is_running = True
                    return True
            
            print(f"✅ Camera source {camera_source} berhasil diinisialisasi")
            self.is_running = True
            return True
            
        except Exception as e:
            print(f"❌ Error starting camera: {e}")
            print("Menggunakan mode demo tanpa camera...")
            self.camera = None
            self.is_running = True
            return True
    
    def stop_camera(self):
        """Stop camera dan cleanup"""
        if self.camera:
            self.camera.release()
            self.camera = None
        self.is_running = False
        print("📹 Kamera dihentikan")
    
    def stop_rtsp_detection(self):
        """Stop RTSP detection dan cleanup"""
        self.is_running = False
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None
        cv2.destroyAllWindows()
        print("📹 RTSP detection dihentikan")
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Get frame dari camera dengan auto-restart dan mode demo"""
        if not self.is_running:
            return None
        
        # Mode demo jika tidak ada camera
        if not self.camera:
            return self._generate_demo_frame()
        
        try:
            ret, frame = self.camera.read()
            if not ret or frame is None or frame.size == 0:
                # Jika sumber adalah file video, coba loop ke awal
                camera_type_eff = self.settings.get('camera_type', 'webcam')
                if camera_type_eff == 'file' and self.camera:
                    try:
                        self.camera.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ret, frame = self.camera.read()
                    except Exception:
                        ret = False
                
                if not ret or frame is None or frame.size == 0:
                    print("⚠️ Camera error, attempting restart...")
                    self.stop_camera()
                    time.sleep(1)
                    if self.start_camera():
                        ret, frame = self.camera.read()
                        if not ret or frame is None or frame.size == 0:
                            return self._generate_demo_frame()
                    else:
                        return self._generate_demo_frame()
            
            return frame
            
        except Exception as e:
            print(f"⚠️ Error getting frame: {e}")
            return self._generate_demo_frame()
    
    def _generate_demo_frame(self) -> np.ndarray:
        """Generate demo frame untuk testing tanpa camera"""
        # Buat frame demo 640x480 dengan teks
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # Background gradient
        for i in range(480):
            color = int(50 + (i / 480) * 100)
            frame[i, :] = [color, color, color]
        
        # Text overlay
        cv2.putText(frame, "APD MONITORING SYSTEM", (50, 100), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 255), 3)
        cv2.putText(frame, "DEMO MODE - NO CAMERA", (100, 150), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.putText(frame, "System Ready for Detection", (120, 200), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # Status box
        cv2.rectangle(frame, (50, 250), (590, 400), (100, 100, 100), 2)
        cv2.putText(frame, "Status: Monitoring Active", (70, 280), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, "Detection: Ready", (70, 310), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, "Camera: Demo Mode", (70, 340), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        cv2.putText(frame, "Connect camera for live detection", (70, 370), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        return frame
    
    def calculate_fps(self):
        """Hitung FPS berdasarkan waktu antar frame"""
        current_time = time.time()
        if self.last_frame_time > 0:
            time_diff = current_time - self.last_frame_time
            if time_diff > 0:
                self.fps = 1.0 / time_diff
        self.last_frame_time = current_time
    
    def filter_unwanted_objects(self, class_name: str, confidence: float, bbox: Optional[Tuple[int, int, int, int]] = None, frame_shape: Optional[Tuple[int, int, int]] = None) -> Tuple[bool, float]:
        """Filter objek yang tidak diinginkan dengan threshold adaptif berbasis jarak/ukuran.

        Jika `bbox` dan `frame_shape` diberikan, ambang minimal akan dinaikkan untuk objek
        yang kecil/jauh agar mengurangi false positive pada jarak jauh.
        """
        if not self.filter_other_objects:
            return True, confidence
        
        # Hanya izinkan class yang relevan dengan APD (case-insensitive, keyword fallback)
        class_name_l = class_name.lower()
        keywords_ok = any(k in class_name_l for k in ['helmet', 'vest', 'good', 'bad', 'buckle', 'loose'])
        if class_name_l not in self.allowed_classes_lower and not keywords_ok:
            print(f"🚫 FILTERED: {class_name} (not in allowed classes)")
            return False, confidence
        
        # Threshold dasar per tipe
        base_apd_thr = float(self.helmet_conf_threshold) if ('helmet' in class_name.lower() or 'vest' in class_name.lower()) else None
        base_strip_thr = float(self.strip_conf_threshold) if ('good' in class_name.lower() or 'bad' in class_name.lower() or 'loose' in class_name.lower() or 'buckle' in class_name.lower()) else None

        # Adaptasi berbasis ukuran objek (proxy jarak)
        adaptive_enabled = bool(self.settings.get('distance_adaptive_enabled', True))
        if adaptive_enabled and bbox is not None and frame_shape is not None and len(frame_shape) >= 2:
            try:
                frame_h = max(1, int(frame_shape[0]))
                y1 = int(bbox[1]); y2 = int(bbox[3])
                obj_h = max(1, y2 - y1)
                obj_scale = float(obj_h) / float(frame_h)  # 0..1 proporsi tinggi bbox
                # Parameter adaptasi
                min_scale = float(self.settings.get('adaptive_min_object_scale', 0.08))  # dianggap jauh bila < nilai ini
                max_scale = float(self.settings.get('adaptive_max_object_scale', 0.30))  # dianggap dekat bila > nilai ini
                far_bonus = float(self.settings.get('adaptive_far_conf_bonus', 0.12))    # tambahkan kebutuhan conf hingga +0.12 saat sangat kecil
                near_relax = float(self.settings.get('adaptive_near_conf_relax', 0.00))  # longgarkan sedikit saat sangat besar

                # Hitung penyesuaian: kecil -> +bonus, besar -> -relax
                if obj_scale <= min_scale:
                    adj = far_bonus
                elif obj_scale >= max_scale:
                    adj = -abs(near_relax)
                else:
                    # Interpolasi linear antara +far_bonus ke -near_relax
                    t = (obj_scale - min_scale) / max(1e-6, (max_scale - min_scale))
                    adj = far_bonus * (1.0 - t) - abs(near_relax) * t
            except Exception:
                adj = 0.0
        else:
            adj = 0.0

        # Terapkan threshold akhir
        if base_apd_thr is not None:
            final_thr = max(0.01, min(1.0, base_apd_thr + adj))
            if confidence < final_thr:
                print(f"🚫 APD FILTERED: {class_name} conf {confidence:.3f} < thr {final_thr:.3f} (base {base_apd_thr:.3f}, adj {adj:+.3f})")
                return False, confidence
        elif base_strip_thr is not None:
            final_thr = max(0.01, min(1.0, base_strip_thr + adj))
            if confidence < final_thr:
                print(f"🚫 STRIP FILTERED: {class_name} conf {confidence:.3f} < thr {final_thr:.3f} (base {base_strip_thr:.3f}, adj {adj:+.3f})")
                return False, confidence
        
        return True, confidence

    def estimate_distance_m(self, bbox: Tuple[int, int, int, int], frame_shape: Tuple[int, int, int], class_name: Optional[str] = None) -> Optional[float]:
        """Estimasi jarak menggunakan model pinhole dengan penyesuaian jenis objek.

        Jika deteksi bukan full-body (contoh: helm, rompi/torso, chinstrap),
        konversi tinggi bounding-box objek ke estimasi tinggi tubuh (H_image)
        menggunakan rasio kalibrasi agar jarak lebih akurat.
        Rumus: Z = (F [px] * H_real [cm]) / H_image [px].
        """
        try:
            if not bool(self.settings.get('distance_enabled', False)):
                return None

            focal_length_px = float(self.settings.get('focal_length_px', 800))
            person_ref_height_cm = float(self.settings.get('person_ref_height_cm', 170))

            # Rasio default jika tidak ada di settings
            torso_ratio = float(self.settings.get('torso_ratio', 0.55))  # tinggi torso thd tinggi orang
            helmet_ratio = float(self.settings.get('helmet_ratio', 0.12)) # tinggi helm/kepala thd tinggi orang
            head_ratio = float(self.settings.get('head_ratio', helmet_ratio))

            x1, y1, x2, y2 = bbox
            h_obj_px = max(1, y2 - y1)

            # Hitung estimasi tinggi orang pada citra berdasarkan kelas terdeteksi
            class_l = (class_name or '').lower()
            if any(k in class_l for k in ['no_vest', 'no vest', 'no-vest', 'vest']):
                h_image_px = h_obj_px / max(0.05, torso_ratio)
            elif any(k in class_l for k in ['helmet', 'no_helmet', 'no helmet', 'no-helmet']):
                # Gunakan torso_ratio seperti vest agar jarak ukur sama
                h_image_px = h_obj_px / max(0.05, torso_ratio)
            elif any(k in class_l for k in ['good', 'bad', 'buckle', 'loose', 'strap']):
                h_image_px = h_obj_px / max(0.02, head_ratio)
            else:
                # Asumsi bounding-box sudah mendekati full body
                h_image_px = h_obj_px

            z_cm = (focal_length_px * person_ref_height_cm) / float(max(1.0, h_image_px))
            return round(z_cm / 100.0, 2)
        except Exception:
            return None
    
    def _calculate_iou(self, box1: Tuple, box2: Tuple) -> float:
        """Hitung Intersection over Union untuk dua bounding box"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        # Hitung intersection
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i <= x1_i or y2_i <= y1_i:
            return 0.0
        
        intersection = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Hitung union
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def find_closest_person(self, bbox: Tuple) -> Optional[str]:
        """Cari orang terdekat berdasarkan bounding box dengan IoU"""
        best_iou = 0
        closest_person_id = None
        
        with self._state_lock:
            for person_id, person_data in self.tracked_persons.items():
                tracked_bbox = person_data['bbox']
                iou = self._calculate_iou(bbox, tracked_bbox)
                
                if iou > best_iou and iou > 0.3:  # Minimal IoU 0.3 untuk dianggap sama
                    best_iou = iou
                    closest_person_id = person_id
        
        return closest_person_id
    
    def create_new_person(self, bbox: Tuple) -> str:
        """Buat person ID baru dengan bounding box"""
        with self._state_lock:
            self.person_counter += 1
            person_id = f"Person_{self.person_counter}"
            self.tracked_persons[person_id] = {
                'bbox': bbox,
                'last_seen': time.time(),
                'violations': set(),
                'stable_count': 1
            }
            return person_id
    
    def cleanup_old_persons(self):
        """Hapus person yang sudah lama tidak terlihat"""
        current_time = time.time()
        persons_to_remove = []
        with self._state_lock:
            for person_id, person_data in list(self.tracked_persons.items()):
                if current_time - person_data['last_seen'] > 10:  # 10 detik timeout
                    persons_to_remove.append(person_id)
            for person_id in persons_to_remove:
                del self.tracked_persons[person_id]
        for person_id in persons_to_remove:
            print(f"🧹 Cleaned up old person: {person_id}")
    
    def start_rtsp_detection(self):
        """Start RTSP stream detection dengan YOLO model"""
        if not self.model:
            print("❌ YOLO model not loaded")
            return False
            
        cap = cv2.VideoCapture(self.rtsp_url)
        if not cap.isOpened():
            print("❌ Tidak bisa membuka RTSP stream")
            return False

        # Ambil ukuran frame pertama
        ret, frame = cap.read()
        if not ret:
            print("❌ Tidak ada frame dari RTSP stream")
            cap.release()
            return False

        h, w = frame.shape[:2]
        self.frame_width = w
        self.frame_height = h
        
        # Setup video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        self.video_writer = cv2.VideoWriter(self.output_file, fourcc, self.fps, (w, h))

        print("✅ RTSP stream berhasil dibuka. Tekan 'q' untuk keluar.")
        self.is_running = True

        try:
            while self.is_running:
                ret, frame = cap.read()
                if not ret:
                    print("⚠️ Gagal ambil frame")
                    break

                # === Jalankan deteksi YOLO pada frame dengan threshold ===
                results = self.model(frame, stream=True, verbose=False, conf=self.conf_threshold)

                for r in results:
                    boxes = r.boxes
                    if boxes is not None:
                        for box in boxes:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])  # bounding box
                            conf = float(box.conf[0])              # confidence
                            cls = int(box.cls[0])                  # class id
                            label = self.model.names[cls]          # class name

                            # Apply class-specific threshold filtering
                            should_show, adjusted_conf = self.filter_unwanted_objects(
                                label, conf, (x1, y1, x2, y2), frame.shape
                            )
                            
                            if should_show:
                                # Tentukan warna berdasarkan kelas
                                color = self._get_detection_color(label)
                                
                                # Gambar kotak + teks
                                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                                cv2.putText(
                                    frame,
                                    f"{label} {adjusted_conf:.2f}",
                                    (x1, y1 - 10),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.7,
                                    color,
                                    2
                                )

                # === Tampilkan frame ===
                cv2.imshow("RTSP APD Detection", frame)

                # Simpan ke file
                if self.video_writer:
                    self.video_writer.write(frame)

                # Tekan q untuk berhenti
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

        except KeyboardInterrupt:
            print("🛑 Detection stopped by user")
        except Exception as e:
            print(f"❌ Error during detection: {e}")
        finally:
            # Cleanup
            cap.release()
            if self.video_writer:
                self.video_writer.release()
            cv2.destroyAllWindows()
            self.is_running = False
            print("📹 RTSP detection stopped")

    def _get_detection_color(self, label: str) -> Tuple[int, int, int]:
        """Tentukan warna bounding box berdasarkan kelas deteksi"""
        label_lower = label.lower()
        
        # Warna untuk pelanggaran (merah)
        if any(k in label_lower for k in ['no_helmet', 'no helmet', 'no-helmet', 'no_vest', 'no vest', 'no-vest', 'bad', 'loose']):
            return (0, 0, 255)  # Merah
        # Warna untuk kepatuhan (hijau)
        elif any(k in label_lower for k in ['helmet', 'vest', 'good']):
            return (0, 255, 0)  # Hijau
        # Warna default (biru)
        else:
            return (255, 0, 0)  # Biru
    
    @abstractmethod
    def process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, List[Dict]]:
        """Process frame untuk deteksi - harus diimplementasikan oleh subclass"""
        pass
    
    def get_rtsp_status(self) -> Dict[str, Any]:
        """Get status RTSP detection"""
        return {
            'is_running': self.is_running,
            'rtsp_url': self.rtsp_url,
            'output_file': self.output_file,
            'fps': self.fps,
            'frame_width': self.frame_width,
            'frame_height': self.frame_height,
            'model_loaded': self.model is not None,
            'model_path': self.model_path,
            'conf_threshold': self.conf_threshold,
            'helmet_conf_threshold': self.helmet_conf_threshold,
            'vest_conf_threshold': self.vest_conf_threshold,
            'strip_conf_threshold': self.strip_conf_threshold
        }
    
    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Get status monitor - harus diimplementasikan oleh subclass"""
        pass
