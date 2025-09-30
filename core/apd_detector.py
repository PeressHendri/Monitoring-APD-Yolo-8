#!/usr/bin/env python3
"""
APD Detector Class - APD Monitoring System
==========================================

Class untuk deteksi APD (Alat Pelindung Diri) menggunakan YOLO.

Author: AI Assistant
Date: 2024
"""

import cv2
import numpy as np
import time
from typing import Dict, List, Tuple, Optional, Any
from ultralytics import YOLO
from .base_monitor import BaseMonitor


class APDDetector(BaseMonitor):
    """Detector untuk APD (Alat Pelindung Diri)"""
    
    def __init__(self, model_path: str = "runs/train/apd_detection_combined3/weights/best.pt"):
        """Initialize APD detector"""
        super().__init__()
        self.model_path = model_path
        self.model = None
        self.models: List[YOLO] = []
        self.inference_ms = 0
        self._load_model()
    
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
        
        # Jalankan inferensi YOLO
        t0 = time.time()
        detection_conf_threshold = max(0.01, self.conf_threshold - 0.05)
        results = self._infer_results(frame, conf_threshold=detection_conf_threshold)
        t1 = time.time()
        self.inference_ms = (t1 - t0) * 1000.0
        
        detections = []
        
        for r in results:
            for *xyxy, conf, cls in r.boxes.data.tolist():
                x1, y1, x2, y2 = map(int, xyxy)
                
                # Get class name
                class_name = self.model.names[int(cls)]
                class_name_lower = class_name.lower()
                
                # Filter objek yang tidak diinginkan
                is_allowed, filtered_conf = self.filter_unwanted_objects(class_name, conf)
                if not is_allowed:
                    continue
                
                # Gunakan confidence yang sama untuk helm dan vest
                improved_conf = filtered_conf
                
                # Debug: Tampilkan semua deteksi
                detection_center = ((x1 + x2) // 2, (y1 + y2) // 2)
                print(f"🔍 DEBUG: Detected '{class_name}' (normalized: '{class_name_lower}') with confidence {improved_conf:.2f} at position {detection_center}")
                
                # Hitung deteksi untuk statistik (normalize checks)
                is_helmet = 'helmet' in class_name_lower and 'no' not in class_name_lower
                is_no_helmet = class_name_lower in ['no_helmet', 'no helm', 'no-helmet', 'no helmets', 'no_helm', 'no helmets'] or 'no_helmet' in class_name_lower or 'no helm' in class_name_lower
                is_vest = 'vest' in class_name_lower and 'no' not in class_name_lower
                is_no_vest = class_name_lower in ['no_vest', 'no vest', 'no-vest'] or 'no_vest' in class_name_lower or 'no vest' in class_name_lower
                is_strap_ok = class_name_lower in ['good']
                is_strap_not_ok = class_name_lower in ['bad-loose', 'bad-buckle']
                
                # Count all detections
                if is_helmet:
                    helmet_count += 1
                    print(f"🔍 DEBUG: Helmet detected with confidence {improved_conf:.2f}")
                if is_no_helmet:
                    no_helmet_count += 1
                    print(f"🔍 DEBUG: Tidak Pakai Helm detected with confidence {improved_conf:.2f}")
                if is_vest:
                    vest_count += 1
                    print(f"🔍 DEBUG: Vest detected with confidence {improved_conf:.2f}")
                if is_no_vest:
                    no_vest_count += 1
                    print(f"🔍 DEBUG: Tidak Pakai Rompi detected with confidence {improved_conf:.2f}")
                if is_strap_ok:
                    strap_ok_count += 1
                    print(f"🔍 DEBUG: Chinstrap FASTENED detected with confidence {improved_conf:.2f}")
                if is_strap_not_ok:
                    strap_not_ok_count += 1
                    print(f"🔍 DEBUG: Chinstrap UNFASTENED detected with confidence {improved_conf:.2f}")
                
                # Tracking pelanggaran per person
                is_violation = is_no_helmet or is_no_vest or is_strap_not_ok
                
                if is_violation:
                    bbox = (x1, y1, x2, y2)
                    person_id = self.find_closest_person(bbox)
                    
                    if person_id is None:
                        person_id = self.create_new_person(bbox)
                    
                    # Update person data
                    person_data = self.tracked_persons[person_id]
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
                            person_data['violations'].update(violation_types)
                            print(f"🚨 VIOLATION: {person_id} - {', '.join(violation_types)} (confidence: {improved_conf:.2f})")
                
                # Store detection info
                detections.append({
                    'class': class_name,
                    'confidence': improved_conf,
                    'bbox': (x1, y1, x2, y2),
                    'center': detection_center
                })
        
        # Update counters
        self.current_helmet_count = helmet_count
        self.current_no_helmet_count = no_helmet_count
        self.current_vest_count = vest_count
        self.current_no_vest_count = no_vest_count
        self.current_strap_ok_count = strap_ok_count
        self.current_strap_not_ok_count = strap_not_ok_count
        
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
            
            # Draw label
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
            'helmet_count': self.current_helmet_count,
            'no_helmet_count': self.current_no_helmet_count,
            'vest_count': self.current_vest_count,
            'no_vest_count': self.current_no_vest_count,
            'strap_ok_count': self.current_strap_ok_count,
            'strap_not_ok_count': self.current_strap_not_ok_count,
            'tracked_persons': len(self.tracked_persons),
            'model_loaded': self.model is not None
        }
