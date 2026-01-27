import cv2
import numpy as np
import time
import json
import os
import threading
from collections import deque
from ultralytics import YOLO

# === Konfigurasi ===
MODEL_PATH = "runs/train/apd_detection_improved/weights/best.pt"
# Threshold akan diambil dari settings.json

def load_settings():
    """Load settings dari file"""
    try:
        with open('settings.json', 'r') as f:
            return json.load(f)
    except:
        return {}

class ThreadedVideoCapture:
    """Threaded video capture untuk performa RTSP yang lebih baik"""
    def __init__(self, source, settings):
        self.source = source
        self.settings = settings
        self.cap = None
        self.frame = None
        self.ret = False
        self.lock = threading.Lock()
        self.running = False
        self.thread = None
        self.frame_count = 0
        self.last_frame_time = 0
        self.fps_counter = 0
        self.fps_time = time.time()
        self.consecutive_failures = 0
        self.max_failures = 10
        
    def _setup_rtsp(self):
        """Setup RTSP dengan optimasi FFMPEG yang lebih agresif"""
        if isinstance(self.source, str) and self.source.startswith('rtsp://'):
            # Set FFMPEG options untuk RTSP dengan optimasi maksimal
            timeout_ms = self.settings.get("rtsp_timeout", 5000) * 1000
            os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = (
                'rtsp_transport;tcp|'  # Gunakan TCP untuk stabilitas
                f'stimeout;{timeout_ms}|'  # Socket timeout
                'buffer_size;32768|'  # Buffer lebih kecil untuk mengurangi delay
                'analyzeduration;0|'  # Tidak analyze duration (lebih cepat)
                'probesize;32|'  # Probe size minimal
                'max_delay;0|'  # Tidak ada max delay
                'fflags;nobuffer|'  # No buffering
                'flags;low_delay'  # Low delay mode
            )
            # Gunakan CAP_FFMPEG untuk RTSP
            self.cap = cv2.VideoCapture(self.source, cv2.CAP_FFMPEG)
        else:
            self.cap = cv2.VideoCapture(self.source)
        
        if self.cap.isOpened():
            # Set buffer size minimal untuk mengurangi delay (WAJIB untuk RTSP)
            buffer_size = self.settings.get('rtsp_buffer_size', 1)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, buffer_size)
            
            # Optimasi lainnya untuk mengurangi delay
            if self.settings.get('rtsp_optimization', True):
                # Set FPS target
                fps = self.settings.get('fps', 20.0)
                self.cap.set(cv2.CAP_PROP_FPS, fps)
                
                # Disable auto exposure dan auto focus untuk mengurangi delay
                try:
                    self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)  # Manual exposure
                except:
                    pass
                
            return True
        return False
    
    def start(self):
        """Start threaded capture"""
        if not self._setup_rtsp():
            return False
        
        self.running = True
        self.thread = threading.Thread(target=self._update, daemon=True)
        self.thread.start()
        return True
    
    def _update(self):
        """Update frame di background thread dengan optimasi untuk mengurangi delay"""
        buffer_skip_count = 0
        while self.running:
            if self.cap and self.cap.isOpened():
                # Skip frame lama di buffer untuk mengurangi delay (hanya jika buffer > 1)
                buffer_size = self.settings.get('rtsp_buffer_size', 1)
                if buffer_size > 1:
                    # Skip frame lama untuk clear buffer
                    for _ in range(min(buffer_size - 1, 3)):  # Max skip 3 frame
                        ret, _ = self.cap.read()
                        if not ret:
                            break
                        buffer_skip_count += 1
                
                # Ambil frame terbaru
                ret, frame = self.cap.read()
                
                with self.lock:
                    self.ret = ret
                    if ret and frame is not None:
                        # Update frame hanya jika berhasil
                        self.frame = frame.copy()
                        self.frame_count += 1
                        self.last_frame_time = time.time()
                        self.consecutive_failures = 0
                        
                        # Update FPS counter
                        self.fps_counter += 1
                        current_time = time.time()
                        if current_time - self.fps_time >= 1.0:
                            if buffer_skip_count > 0:
                                print(f"📊 RTSP: Skipped {buffer_skip_count} frames in buffer (reducing delay)")
                            buffer_skip_count = 0
                            self.fps_time = current_time
                            self.fps_counter = 0
                    else:
                        # Skip frame yang gagal
                        self.consecutive_failures += 1
                        if self.consecutive_failures >= self.max_failures:
                            print(f"⚠️ RTSP: Too many consecutive failures ({self.consecutive_failures}), reconnecting...")
                            self._reconnect()
                        time.sleep(0.01)
            else:
                time.sleep(0.1)
    
    def _reconnect(self):
        """Reconnect RTSP stream jika terjadi error"""
        try:
            if self.cap:
                self.cap.release()
            time.sleep(1)
            if self._setup_rtsp():
                self.consecutive_failures = 0
                print("✅ RTSP reconnected successfully")
            else:
                print("❌ RTSP reconnection failed")
        except Exception as e:
            print(f"⚠️ RTSP reconnection error: {e}")
    
    def read(self):
        """Read latest frame (non-blocking, selalu ambil frame terbaru)"""
        with self.lock:
            if self.frame is not None:
                return self.ret, self.frame.copy()
            return False, None
    
    def get_fps(self):
        """Get current FPS"""
        return self.fps_counter
    
    def release(self):
        """Release capture"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
        if self.cap:
            self.cap.release()
    
    def isOpened(self):
        """Check if capture is opened"""
        return self.cap is not None and self.cap.isOpened()

def create_demo_frame():
    """Buat frame demo jika tidak ada kamera"""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    
    # Background gradient
    for i in range(480):
        color = int(30 + (i / 480) * 50)
        frame[i, :] = [color, color, color]
    
    # Title
    cv2.putText(frame, "APD MONITORING SYSTEM", (100, 100), 
               cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 2)
    cv2.putText(frame, "DEMO MODE - NO CAMERA", (150, 140), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
    
    # Status
    cv2.putText(frame, "No Camera Connected", (180, 200), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.putText(frame, "Connect camera for live detection", (120, 230), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 2)
    
    return frame

def detect_objects(frame, model, last_detections=None, settings=None, is_rtsp=False):
    """Deteksi objek APD dengan threshold yang dioptimalkan, khusus untuk RTSP"""
    if not model:
        return frame, last_detections if last_detections else []
    
    if settings is None:
        settings = {}
    
    vest_scale = settings.get('vest_scale', 0.85)
    
    # Ambil threshold dari settings (lebih akurat untuk RTSP)
    conf_threshold = settings.get('conf_threshold', 0.15)
    helmet_threshold = settings.get('helmet_conf_threshold', 0.03)
    vest_threshold = settings.get('vest_conf_threshold', 0.15)
    strip_threshold = settings.get('strip_conf_threshold', 0.10)
    
    try:
        h, w = frame.shape[:2]
        detect_frame = frame
        
        # Untuk RTSP: gunakan resolusi lebih tinggi untuk akurasi deteksi helm lebih baik
        # Untuk camera: bisa resize lebih kecil untuk performa
        if is_rtsp:
            # RTSP: Resize hanya jika sangat besar, gunakan resolusi lebih tinggi
            max_detect_size = 1920  # Lebih tinggi untuk RTSP (akurasi > performa)
            if max(w, h) > max_detect_size:
                scale = max_detect_size / max(w, h)
                new_w, new_h = int(w * scale), int(h * scale)
                detect_frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            
            # Sharpening untuk RTSP (kadang frame RTSP lebih blur karena kompresi)
            kernel = np.array([[-1,-1,-1],
                              [-1, 9,-1],
                              [-1,-1,-1]])
            detect_frame = cv2.filter2D(detect_frame, -1, kernel * 0.1)  # Subtle sharpening
        else:
            # Camera lokal: resize lebih kecil untuk performa
            max_detect_size = 1280
            if max(w, h) > max_detect_size:
                scale = max_detect_size / max(w, h)
                new_w, new_h = int(w * scale), int(h * scale)
                detect_frame = cv2.resize(frame, (new_w, new_h))
        
        # Tambahkan padding di tepi agar deteksi di sisi kiri/kanan tidak hilang
        pad_px = int(settings.get('edge_padding_px', 32))
        if pad_px > 0:
            padded = cv2.copyMakeBorder(
                detect_frame, pad_px, pad_px, pad_px, pad_px,
                borderType=cv2.BORDER_REPLICATE
            )
        else:
            padded = detect_frame
        
        # Gunakan threshold dan NMS dari settings
        iou_thr = float(settings.get('nms_iou_threshold', 0.45))
        
        results = model(
            padded,
            stream=False,
            verbose=False,
            conf=conf_threshold,
            iou=iou_thr,
            agnostic_nms=True,
            max_det=300
        )
        detections = []
        
        # Scale factor jika frame di-resize
        scale_x = w / detect_frame.shape[1] if detect_frame.shape[1] != w else 1.0
        scale_y = h / detect_frame.shape[0] if detect_frame.shape[0] != h else 1.0
        
        for r in results:
            boxes = r.boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    
                    # Hilangkan pengaruh padding, clamp ke ukuran detect_frame
                    if pad_px > 0:
                        x1 -= pad_px; x2 -= pad_px
                        y1 -= pad_px; y2 -= pad_px
                    x1 = max(0, min(detect_frame.shape[1]-1, x1))
                    x2 = max(0, min(detect_frame.shape[1]-1, x2))
                    y1 = max(0, min(detect_frame.shape[0]-1, y1))
                    y2 = max(0, min(detect_frame.shape[0]-1, y2))
                    
                    # Scale kembali ke ukuran asli
                    x1, x2 = int(x1 * scale_x), int(x2 * scale_x)
                    y1, y2 = int(y1 * scale_y), int(y2 * scale_y)
                    
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    label = model.names[cls]
                    
                    # Filter dengan threshold yang sesuai dari settings
                    should_show = False
                    if 'helmet' in label.lower():
                        # Untuk RTSP, gunakan threshold lebih rendah untuk deteksi helm
                        threshold = helmet_threshold if is_rtsp else max(helmet_threshold, 0.10)
                        should_show = conf >= threshold
                    elif 'vest' in label.lower():
                        should_show = conf >= vest_threshold
                    else:
                        should_show = conf >= strip_threshold
                    
                    if should_show:
                        # Scale vest bounding box lebih kecil
                        if 'vest' in label.lower():
                            # Kecilkan bounding box vest sesuai setting
                            center_x = (x1 + x2) // 2
                            center_y = (y1 + y2) // 2
                            width = (x2 - x1) * vest_scale
                            height = (y2 - y1) * vest_scale
                            x1 = int(center_x - width / 2)
                            y1 = int(center_y - height / 2)
                            x2 = int(center_x + width / 2)
                            y2 = int(center_y + height / 2)
                        
                        # Tentukan warna - hanya gambar jika ada pelanggaran
                        if any(violation in label.lower() for violation in ['no_helmet', 'no_vest', 'bad', 'loose']):
                            color = (0, 0, 255)  # Merah untuk pelanggaran
                            # Gambar bounding box hanya untuk pelanggaran
                            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                            cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1-10), 
                                      cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                        
                        detections.append({'label': label, 'conf': conf, 'bbox': (x1, y1, x2, y2)})
        
        return frame, detections
        
    except Exception as e:
        print(f"⚠️ Detection error: {e}")
        return frame, last_detections if last_detections else []

def draw_info_overlay(frame, detections, fps, camera_status, settings=None):
    """Gambar overlay informasi"""
    h, w = frame.shape[:2]
    
    if settings is None:
        settings = {}
    
    # Semi-transparent overlay
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (350, 170), (0, 0, 0), -1)
    cv2.rectangle(overlay, (10, 10), (350, 170), (255, 255, 255), 1)
    
    # Info text
    cv2.putText(overlay, "APD MONITORING - PREVIEW", (20, 30), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    cv2.putText(overlay, f"FPS: {fps:.1f}", (20, 55), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
    cv2.putText(overlay, f"Detections: {len(detections)}", (20, 75), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
    
    # Status
    status_color = (0, 255, 0) if camera_status else (255, 255, 0)
    status_text = "LIVE" if camera_status else "DEMO"
    cv2.putText(overlay, f"Status: {status_text}", (20, 95), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 2)
    
    # Threshold info dari settings
    helmet_thr = settings.get('helmet_conf_threshold', 0.05)
    vest_thr = settings.get('vest_conf_threshold', 0.15)
    cv2.putText(overlay, f"Helmet: {helmet_thr}", (20, 115), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    cv2.putText(overlay, f"Vest: {vest_thr}", (20, 130), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    
    # RTSP indicator
    camera_type = settings.get('camera_type', 'webcam')
    if camera_type == 'rtsp':
        cv2.putText(overlay, "RTSP Mode", (20, 150), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
    
    # Blend overlay
    alpha = 0.7
    frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
    
    return frame

# --- helper: iou calc & NMS simple ---
def calculate_iou(box1, box2):
    x1a,y1a,x2a,y2a = box1
    x1b,y1b,x2b,y2b = box2
    xi1 = max(x1a, x1b); yi1 = max(y1a, y1b)
    xi2 = min(x2a, x2b); yi2 = min(y2a, y2b)
    if xi2 <= xi1 or yi2 <= yi1: return 0.0
    inter = (xi2-xi1)*(yi2-yi1)
    area1 = (x2a-x1a)*(y2a-y1a); area2 = (x2b-x1b)*(y2b-y1b)
    union = area1 + area2 - inter
    return inter/union if union>0 else 0.0

def simple_nms(dets, iou_thr=0.45):
    if not dets: return []
    dets = sorted(dets, key=lambda d: d['conf'], reverse=True)
    keep=[]
    while dets:
        cur = dets.pop(0); keep.append(cur)
        filtered=[]
        for d in dets:
            if calculate_iou(cur['bbox'], d['bbox']) < iou_thr:
                filtered.append(d)
        dets = filtered
    return keep

def main():
    """Main application entry point"""
    print("🚀 APD Monitoring System - Preview Mode")
    print("=" * 50)
    
    # Load settings
    settings = load_settings()
    
    # Load model
    try:
        model = YOLO(MODEL_PATH)
        print(f"✅ Model loaded: {MODEL_PATH}")
        print(f"📋 Model classes: {model.names}")
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        model = None
    
    # Start camera
    camera_source = settings.get('camera_source', 0)
    camera_type = settings.get('camera_type', 'webcam')
    
    if camera_type == 'file':
        camera_source = settings.get('video_file_path', 0)
    elif camera_type == 'rtsp':
        camera_source = settings.get('rtsp_url', 0)
    
    print(f"🔄 Connecting to: {camera_source}")
    
    # Gunakan ThreadedVideoCapture untuk RTSP, normal capture untuk lainnya
    use_threaded = camera_type == 'rtsp'
    
    if use_threaded:
        cap = ThreadedVideoCapture(camera_source, settings)
        if not cap.start():
            print("❌ RTSP connection failed, trying fallback...")
            cap = None
        else:
            print("✅ RTSP stream connected (threaded mode)")
            # Tunggu sedikit untuk frame pertama
            time.sleep(0.5)
    else:
        cap = cv2.VideoCapture(camera_source)
        if not cap.isOpened():
            print("❌ Camera failed, trying webcam...")
            for i in range(3):
                cap = cv2.VideoCapture(i)
                if cap.isOpened():
                    break
            
            if not cap.isOpened():
                print("❌ No camera available, using demo mode")
                cap = None
        else:
            print("✅ Camera connected")
    
    # Variables
    fps = 0
    last_frame_time = 0
    detection_count = 0
    violation_count = 0
    frame_skip_counter = 0
    # Untuk RTSP: kurangi frame skipping untuk akurasi deteksi helm lebih baik
    if use_threaded:
        detection_skip = 1  # Deteksi setiap frame untuk RTSP (akurasi > performa)
        print("📡 RTSP Mode: Detection every frame for better accuracy")
    else:
        detection_skip = settings.get('detection_skip_frames', 2)  # Camera lokal bisa skip
    last_detections = []
    
    print("✅ System ready!")
    print("📺 Preview window opened")
    print("🎮 Controls: 'q' = quit, 'r' = reset stats, 'd' = toggle detection")
    print(f"⚙️  Detection skip: every {detection_skip} frames")
    print("=" * 50)
    
    detection_enabled = True
    
    try:
        while True:
            # Get frame
            if cap:
                if use_threaded:
                    ret, frame = cap.read()
                else:
                    ret, frame = cap.read()
                
                if not ret or frame is None:
                    print("⚠️ Camera error, using demo mode")
                    cap = None
                    frame = create_demo_frame()
                    camera_status = False
                    detections = []
                else:
                    camera_status = True
                    
                    # Frame skipping untuk deteksi - hanya deteksi setiap N frame
                    frame_skip_counter += 1
                    should_detect = (frame_skip_counter % detection_skip == 0) and detection_enabled
                    
                    if should_detect and model:
                        # Detect objects (pass is_rtsp flag untuk optimasi khusus)
                        frame, detections = detect_objects(frame, model, last_detections, settings, is_rtsp=use_threaded)
                        last_detections = detections
                        
                        # Update statistics
                        detection_count += len(detections)
                        for det in detections:
                            if any(violation in det['label'].lower() for violation in ['no_helmet', 'no_vest']):
                                violation_count += 1
                    else:
                        # Gunakan deteksi sebelumnya untuk menggambar
                        detections = last_detections if last_detections else []
                        # Draw detections dari frame sebelumnya
                        if detections:
                            for det in detections:
                                try:
                                    x1, y1, x2, y2 = det['bbox']
                                    label = det['label']
                                    conf = det['conf']
                                    
                                    # Scale vest bounding box lebih kecil (konsisten dengan deteksi)
                                    if 'vest' in label.lower():
                                        vest_scale_val = settings.get('vest_scale', 0.85)
                                        center_x = (x1 + x2) // 2
                                        center_y = (y1 + y2) // 2
                                        width = (x2 - x1) * vest_scale_val
                                        height = (y2 - y1) * vest_scale_val
                                        x1 = int(center_x - width / 2)
                                        y1 = int(center_y - height / 2)
                                        x2 = int(center_x + width / 2)
                                        y2 = int(center_y + height / 2)
                                    
                                    # Tentukan warna
                                    if any(violation in label.lower() for violation in ['no_helmet', 'no_vest']):
                                        color = (0, 0, 255)  # Merah
                                    else:
                                        color = (0, 255, 0)  # Hijau
                                    
                                    # Gambar bounding box
                                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                                    cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1-10), 
                                              cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                                except Exception as e:
                                    # Skip jika ada error dalam drawing
                                    continue
            else:
                frame = create_demo_frame()
                camera_status = False
                detections = []
            
            # Calculate FPS
            current_time = time.time()
            if last_frame_time > 0:
                time_diff = current_time - last_frame_time
                if time_diff > 0:
                    fps = 1.0 / time_diff
            last_frame_time = current_time
            
            # Draw info overlay
            display_frame = draw_info_overlay(frame, detections, fps, camera_status, settings)
            
            # Show frame
            cv2.imshow("APD Monitoring - Preview Mode", display_frame)
            
            # Handle keys
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('r'):
                detection_count = 0
                violation_count = 0
                print("🔄 Statistics reset")
            elif key == ord('d'):
                detection_enabled = not detection_enabled
                status = "enabled" if detection_enabled else "disabled"
                print(f"🔍 Detection {status}")
    
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if cap:
            if use_threaded:
                cap.release()
            else:
                cap.release()
        cv2.destroyAllWindows()
        print("📹 Preview stopped")

if __name__ == '__main__':
    main()
