import cv2
import numpy as np
import time
from typing import Dict, List, Tuple, Optional, Any
from ultralytics import YOLO
from .base_monitor import BaseMonitor
from .database import APDDatabase


class APDDetector(BaseMonitor):
    """Detector untuk APD (Alat Pelindung Diri)"""
    
    def __init__(self, model_path: str = "runs/train/apd_detection_combined3/weights/best.pt", db: Optional[APDDatabase] = None):
        """Initialize APD detector"""
        super().__init__()
        self.model_path = model_path
        self.model = None
        self.models: List[YOLO] = []
        self.inference_ms = 0
        self._load_model()
        # NMS settings
        self.nms_iou_threshold = float(self.settings.get('nms_iou_threshold', 0.45))
        self.nms_class_aware = bool(self.settings.get('nms_class_aware', False))
        self.nms_violation_bonus = float(self.settings.get('nms_violation_bonus', 0.05))
        # Logging & timestamps
        self.debug_logging = bool(self.settings.get('debug_logging', False))
        self.last_update_ts = 0.0
        # Database (dependency injection)
        self.db = db if db is not None else APDDatabase()
        self.current_session_id = None
    
    def _load_model(self):
        """Load YOLO model untuk deteksi APD (mendukung ensemble)."""
        try:
            active_paths = []
            if isinstance(self.settings.get('active_model_path'), list):
                active_paths = self.settings.get('active_model_path')
            elif isinstance(self.settings.get('active_model_path'), str):
                active_paths = [self.settings.get('active_model_path')]
            else:
                active_paths = [self.model_path]

            use_ensemble = bool(self.settings.get('ensemble_enabled')) and len(active_paths) > 1

            if use_ensemble:
                print(f"🔄 Loading ensemble models: {len(active_paths)}")
                self.models = []
                for p in active_paths:
                    try:
                        print(f"  • loading {p}")
                        m = YOLO(p)
                        # Warmup
                        dummy = np.zeros((640, 640, 3), dtype=np.uint8)
                        _ = m(dummy, conf=0.1, verbose=False, device=self.device)
                        self.models.append(m)
                    except Exception as e:
                        print(f"⚠️ Failed to load model {p}: {e}")
                self.model = self.models[0] if self.models else None
                print(f"✅ Ensemble loaded: {len(self.models)} model(s)")
            else:
                print(f"🔄 Loading APD model: {self.model_path}")
                self.model = YOLO(active_paths[0])
                dummy_frame = np.zeros((640, 640, 3), dtype=np.uint8)
                _ = self.model(dummy_frame, conf=0.1, verbose=False, device=self.device)
                self.models = [self.model]
                print("✅ APD model loaded and warmed up")
        except Exception as e:
            print(f"❌ Error loading model(s): {e}")
            self.model = None
            self.models = []
    
    def _infer_results(self, frame: np.ndarray, conf_threshold: Optional[float] = None) -> List:
        """Jalankan inferensi YOLO"""
        if conf_threshold is None:
            conf_threshold = self.conf_threshold
        
        if not self.models:
            return []
        
        try:
            # Jalankan di semua model dan gabungkan
            all_results = []
            for m in self.models:
                try:
                    res = m(frame, conf=conf_threshold, verbose=False, device=self.device)
                    all_results.extend(res)
                except Exception as e:
                    print(f"⚠️ Inference error on a model: {e}")
            return all_results
        except Exception as e:
            print(f"⚠️ Inference error: {e}")
            return []

    @staticmethod
    def _iou(boxA: Tuple[int,int,int,int], boxB: Tuple[int,int,int,int]) -> float:
        xA = max(boxA[0], boxB[0])
        yA = max(boxA[1], boxB[1])
        xB = min(boxA[2], boxB[2])
        yB = min(boxA[3], boxB[3])
        interW = max(0, xB - xA)
        interH = max(0, yB - yA)
        interArea = interW * interH
        if interArea <= 0:
            return 0.0
        areaA = max(0, (boxA[2] - boxA[0])) * max(0, (boxA[3] - boxA[1]))
        areaB = max(0, (boxB[2] - boxB[0])) * max(0, (boxB[3] - boxB[1]))
        union = areaA + areaB - interArea
        return (interArea / union) if union > 0 else 0.0

    def _violation_priority_bonus(self, class_name_lower: str) -> float:
        # Beri bonus kecil untuk kelas pelanggaran supaya tidak kalah oleh kelas patuh saat skor mirip
        if any(k in class_name_lower for k in ['no_helmet', 'no-helmet', 'no helm', 'no_vest', 'no-vest', 'bad-loose', 'bad-buckle']):
            return self.nms_violation_bonus
        return 0.0

    def _nms_global(self, dets: List[Dict]) -> List[Dict]:
        if not dets:
            return dets
        # Sort by (conf + violation_bonus) desc
        scored = []
        for d in dets:
            bonus = self._violation_priority_bonus(d['class_name'].lower())
            scored.append((d['confidence'] + bonus, d))
        scored.sort(key=lambda x: x[0], reverse=True)

        picked: List[Dict] = []
        while scored:
            _, best = scored.pop(0)
            picked.append(best)
            remaining = []
            for s, d in scored:
                same_class = (d['class_name'] == best['class_name'])
                if self.nms_class_aware and not same_class:
                    remaining.append((s, d))
                    continue
                iou = self._iou(best['bbox'], d['bbox'])
                if iou <= self.nms_iou_threshold:
                    remaining.append((s, d))
            scored = remaining
        return picked
    
    def process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, List[Dict]]:
        """Process frame untuk deteksi APD"""
        if not self.is_running or frame is None:
            return frame, []
        
        # Hitung FPS
        self.calculate_fps()
        
        # Cleanup old persons
        self.cleanup_old_persons()
        
        # Reset counters
        helmet_count = 0
        no_helmet_count = 0
        vest_count = 0
        no_vest_count = 0
        strap_ok_count = 0
        strap_not_ok_count = 0
        
        # Jalankan inferensi YOLO (semua model)
        t0 = time.time()
        # Gunakan threshold sesuai konfigurasi untuk meningkatkan akurasi
        detection_conf_threshold = max(0.01, min(1.0, float(self.conf_threshold)))
        results = self._infer_results(frame, conf_threshold=detection_conf_threshold) or []
        t1 = time.time()
        self.inference_ms = (t1 - t0) * 1000.0
        
        # Kumpulkan deteksi mentah dari semua model
        raw_dets: List[Dict] = []
        for r in results:
            try:
                names_map = getattr(r, 'names', None)
                if names_map is None:
                    # fallback ke model pertama jika ada
                    names_map = self.models[0].names if (hasattr(self, 'models') and self.models) else getattr(self.model, 'names', {})
            except Exception:
                names_map = getattr(self.model, 'names', {})
            # Pastikan ada boxes
            if not hasattr(r, 'boxes') or r.boxes is None or r.boxes.data is None:
                continue
            for *xyxy, conf, cls in r.boxes.data.tolist():
                x1, y1, x2, y2 = map(int, xyxy)
                try:
                    class_name = names_map.get(int(cls), str(int(cls)))
                except Exception:
                    class_name = str(int(cls))
                class_name_lower = class_name.lower()
                
                # Filter objek yang tidak diinginkan (berbasis jarak/ukuran jika memungkinkan)
                frame_shape = getattr(frame, 'shape', None)
                is_allowed, filtered_conf = self.filter_unwanted_objects(
                    class_name,
                    conf,
                    bbox=(x1, y1, x2, y2),
                    frame_shape=frame_shape
                )
                if not is_allowed:
                    continue
                
                improved_conf = filtered_conf
                raw_dets.append({
                    'bbox': (x1, y1, x2, y2),
                    'confidence': improved_conf,
                    'class_id': int(cls),
                    'class_name': class_name
                })

        # Terapkan NMS global untuk mengurangi duplikasi lintas-model
        filtered = self._nms_global(raw_dets)
        
        detections = []
        for det in filtered:
            x1, y1, x2, y2 = det['bbox']
            class_name = det['class_name']
            class_name_lower = class_name.lower()
            improved_conf = det['confidence']
            detection_center = ((x1 + x2) // 2, (y1 + y2) // 2)
                
            # Debug: Tampilkan semua deteksi sesudah NMS (opsional)
            if self.debug_logging:
                print(f"🔍 DET: '{class_name}' conf {improved_conf:.2f} at {detection_center}")
            
            # Hitung deteksi untuk statistik (normalize checks)
            is_helmet = 'helmet' in class_name_lower and 'no' not in class_name_lower
            is_no_helmet = class_name_lower in ['no_helmet', 'no helm', 'no-helmet', 'no helmets', 'no_helm', 'no helmets'] or 'no_helmet' in class_name_lower or 'no helm' in class_name_lower
            is_vest = 'vest' in class_name_lower and 'no' not in class_name_lower
            is_no_vest = class_name_lower in ['no_vest', 'no vest', 'no-vest'] or 'no_vest' in class_name_lower or 'no vest' in class_name_lower
            is_strap_ok = class_name_lower in ['good']
            # Support common variants for chinstrap not OK
            is_strap_not_ok = (
                class_name_lower in ['bad-loose', 'bad_buckle', 'bad-buckle', 'bad loose', 'strap_not_ok', 'strap-not-ok']
                or 'bad' in class_name_lower and ('loose' in class_name_lower or 'buckle' in class_name_lower)
            )
            
            # Count all detections
            if is_helmet:
                helmet_count += 1
                if self.debug_logging:
                    print(f"🔍 DEBUG: Helmet detected with confidence {improved_conf:.2f}")
            if is_no_helmet:
                no_helmet_count += 1
                if self.debug_logging:
                    print(f"🔍 DEBUG: Tidak Pakai Helm detected with confidence {improved_conf:.2f}")
            if is_vest:
                vest_count += 1
                if self.debug_logging:
                    print(f"🔍 DEBUG: Vest detected with confidence {improved_conf:.2f}")
            if is_no_vest:
                no_vest_count += 1
                if self.debug_logging:
                    print(f"🔍 DEBUG: Tidak Pakai Rompi detected with confidence {improved_conf:.2f}")
            if is_strap_ok:
                strap_ok_count += 1
                if self.debug_logging:
                    print(f"🔍 DEBUG: Chinstrap FASTENED detected with confidence {improved_conf:.2f}")
            if is_strap_not_ok:
                strap_not_ok_count += 1
                if self.debug_logging:
                    print(f"🔍 DEBUG: Chinstrap UNFASTENED detected with confidence {improved_conf:.2f}")
            
            # Tracking pelanggaran per person
            is_violation = is_no_helmet or is_no_vest or is_strap_not_ok
            
            if is_violation:
                bbox = (x1, y1, x2, y2)
                person_id = self.find_closest_person(bbox)
                
                if person_id is None:
                    person_id = self.create_new_person(bbox)
                
                # Update person data (thread-safe)
                with self._state_lock:
                    person_data = self.tracked_persons.get(person_id)
                    if person_data is None:
                        # Person might have been cleaned up concurrently
                        person_data = {
                            'bbox': bbox,
                            'last_seen': time.time(),
                            'violations': set(),
                            'stable_count': 1
                        }
                        self.tracked_persons[person_id] = person_data
                    else:
                        person_data['bbox'] = bbox
                        person_data['last_seen'] = time.time()
                        person_data['stable_count'] += 1
                
                # Only log violations for stable detections
                if person_data['stable_count'] >= self.stable_threshold:
                    violation_types = []
                    if is_no_helmet:
                        violation_types.append("Tidak Pakai Helm")
                    if is_no_vest:
                        violation_types.append("Tidak Pakai Rompi")
                    if is_strap_not_ok:
                        violation_types.append("Tali Helm Tidak Terpasang")
                    
                    if violation_types:
                        with self._state_lock:
                            self.tracked_persons.get(person_id, {}).setdefault('violations', set()).update(violation_types)
                        if self.debug_logging:
                            print(f"🚨 VIOLATION: {person_id} - {', '.join(violation_types)} (confidence: {improved_conf:.2f})")
                        
                        # Log to database
                        for violation_type in violation_types:
                            self._log_violation_to_db(person_id, violation_type, improved_conf, bbox)
            
            # Store detection info
            detections.append({
                'class': class_name,
                'confidence': improved_conf,
                'bbox': (x1, y1, x2, y2),
                'center': detection_center
            })
        
        # Update counters
        self.current_helmet_count = no_helmet_count
        self.current_no_helmet_count = helmet_count
        self.current_vest_count = no_vest_count
        self.current_no_vest_count = vest_count
        self.current_strap_ok_count = strap_ok_count
        self.current_strap_not_ok_count = strap_not_ok_count
        # Mark violation timestamp if any violation present
        try:
            if (no_helmet_count > 0) or (no_vest_count > 0) or (strap_not_ok_count > 0):
                from time import time as _now
                self.last_violation_ts = _now()
                # Server-side alarm trigger (cooldown guarded)
                # Bangkitkan alarm sekali saat ada pelanggaran baru, maksimum 1x per alarm_cooldown detik
                new_violation_events = {
                    'frame': set()
                }
                if no_helmet_count > 0:
                    new_violation_events['frame'].add('No_Helmet')
                if no_vest_count > 0:
                    new_violation_events['frame'].add('No_Vest')
                if strap_not_ok_count > 0:
                    new_violation_events['frame'].add('Chinstrap_Not_OK')
                if new_violation_events['frame']:
                    combined_text = ", ".join(sorted(new_violation_events['frame']))
                    print(f"🚨 ALARM TRIGGERED: {combined_text}")
                    try:
                        now_ts = _now()
                        # Non-overlapping & cooldown guard
                        if getattr(self, 'alarm_enabled', True) and (now_ts - getattr(self, 'last_global_alarm_ts', 0.0) >= max(1.0, float(getattr(self, 'alarm_cooldown', 3.0)))):
                            self.play_alarm_3_seconds()
                            self.last_global_alarm_ts = now_ts
                    except Exception as _e:
                        print(f"⚠️ Alarm playback fallback error: {_e}")
        except Exception:
            pass
        
        # Update last update timestamp
        try:
            import time as _t
            self.last_update_ts = _t.time()
        except Exception:
            pass

        # Start session if not already started
        if self.is_running and not self.current_session_id:
            self._start_session()

        # Draw detections on frame
        processed_frame = self._draw_detections(frame, detections)
        
        return processed_frame, detections
    
    def _draw_detections(self, frame: np.ndarray, detections: List[Dict]) -> np.ndarray:
        """Draw detections pada frame"""
        processed_frame = frame.copy()
        
        for detection in detections:
            class_name = detection['class']
            confidence = detection['confidence']
            x1, y1, x2, y2 = detection['bbox']
            
            # Terjemahkan nama class untuk ditampilkan
            class_name_lower = class_name.lower()
            if 'no_helmet' in class_name_lower or class_name_lower in ['no helmet', 'no-helmet', 'no_helm']:
                display_name = 'Tidak Pakai Helm'
            elif 'no_vest' in class_name_lower or class_name_lower in ['no vest', 'no-vest']:
                display_name = 'Tidak Pakai Rompi'
            elif class_name_lower == 'helmet':
                display_name = 'Helm'
            elif class_name_lower == 'vest':
                display_name = 'Rompi'
            elif class_name_lower == 'good':
                display_name = 'Tali Helm Terpasang'
            elif class_name_lower in ['bad-loose', 'bad_buckle', 'bad-buckle']:
                display_name = 'Tali Helm Tidak Terpasang'
            else:
                # Default: kapitalisasi awal kata untuk nama lain
                display_name = class_name

            # Determine color based on class
            if 'helmet' in class_name.lower() and 'no' not in class_name.lower():
                color = (0, 255, 0)  # Green for helmet
            elif 'vest' in class_name.lower() and 'no' not in class_name.lower():
                color = (0, 255, 255)  # Yellow for vest
            elif 'good' in class_name.lower():
                color = (0, 255, 0)  # Green for good chinstrap
            else:
                color = (0, 0, 255)  # Red for violations
            
            # Draw bounding box
            cv2.rectangle(processed_frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw label dengan estimasi jarak jika diaktifkan (class-aware)
            distance_m = None
            try:
                distance_m = self.estimate_distance_m((x1, y1, x2, y2), processed_frame.shape, class_name)
            except Exception:
                distance_m = None
            if distance_m is not None:
                label = f"{display_name}: {confidence:.2f} | {distance_m} m"
            else:
                label = f"{display_name}: {confidence:.2f}"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            cv2.rectangle(processed_frame, (x1, y1 - label_size[1] - 10), 
                         (x1 + label_size[0], y1), color, -1)
            cv2.putText(processed_frame, label, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        return processed_frame
    
    def get_status(self) -> Dict[str, Any]:
        """Get status detector"""
        return {
            'is_running': self.is_running,
            'fps': self.fps,
            'inference_ms': self.inference_ms,
            'helmet_count': self.current_no_helmet_count,
            'no_helmet_count': self.current_helmet_count,
            'vest_count': self.current_no_vest_count,
            'no_vest_count': self.current_vest_count,
            'strap_ok_count': self.current_strap_ok_count,
            'strap_not_ok_count': self.current_strap_not_ok_count,
            'tracked_persons': len(self.tracked_persons),
            'model_loaded': self.model is not None,
            'session_id': self.current_session_id
        }
    
    def _start_session(self):
        """Start database session"""
        if not self.current_session_id:
            import uuid
            self.current_session_id = f"APD_{uuid.uuid4().hex[:8].upper()}"
            self.db.create_session(self.current_session_id)
            self.db.log_system_event("INFO", f"Session started: {self.current_session_id}", "APDDetector")
    
    def _end_session(self):
        """End database session"""
        if self.current_session_id:
            self.db.end_session(self.current_session_id)
            self.db.log_system_event("INFO", f"Session ended: {self.current_session_id}", "APDDetector")
            self.current_session_id = None
    
    def _log_violation_to_db(self, person_id: str, violation_type: str, confidence: float, bbox: Tuple[int, int, int, int]):
        """Log violation to database"""
        try:
            self.db.log_violation(person_id, violation_type, confidence, bbox)
            self.db.log_system_event("WARNING", f"Violation logged: {person_id} - {violation_type}", "APDDetector")
        except Exception as e:
            print(f"⚠️ Error logging violation to database: {e}")
    
    def stop_camera(self):
        """Stop camera dan cleanup"""
        super().stop_camera()
        self._end_session()
