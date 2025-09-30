#!/usr/bin/env python3
"""
Base Monitor Class - APD Monitoring System
==========================================

Base class untuk semua monitor dalam sistem APD monitoring.

Author: AI Assistant
Date: 2024
"""

import cv2
import numpy as np
import time
import json
import os
from abc import ABC, abstractmethod
from typing import Dict, List, Tuple, Optional, Any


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
        self.stable_threshold = 3
        
        # Filter objek
        self.filter_other_objects = self.settings.get('filter_other_objects', True)
        self.allowed_classes = ['Helmet', 'No_Helmet', 'Vest', 'No_Vest', 'good', 'bad-loose', 'bad-buckle']
        self.helmet_conf_threshold = self.settings.get('helmet_conf_threshold', 0.15)
        self.vest_conf_threshold = self.settings.get('vest_conf_threshold', 0.15)
    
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
    
    def start_camera(self, camera_index: int = 0) -> bool:
        """Start camera dengan error handling dan fallback"""
        try:
            cv2.setLogLevel(0)  # Suppress OpenCV warnings
            
            # Coba camera index yang diminta
            self.camera = cv2.VideoCapture(camera_index)
            
            if not self.camera.isOpened():
                print(f"❌ Camera {camera_index} tidak dapat dibuka, mencoba camera lain...")
                
                # Coba camera index lain (0-5)
                for i in range(6):
                    if i == camera_index:
                        continue
                    self.camera = cv2.VideoCapture(i)
                    if self.camera.isOpened():
                        print(f"✅ Camera {i} berhasil dibuka sebagai fallback")
                        camera_index = i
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
            
            print(f"✅ Camera {camera_index} berhasil diinisialisasi")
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
    
    def filter_unwanted_objects(self, class_name: str, confidence: float) -> Tuple[bool, float]:
        """Filter objek yang tidak diinginkan"""
        if not self.filter_other_objects:
            return True, confidence
        
        # Hanya izinkan class yang relevan dengan APD
        if class_name not in self.allowed_classes:
            print(f"🚫 FILTERED: {class_name} (not in allowed classes)")
            return False, confidence
        
        # Apply same confidence threshold for helmet and vest
        if 'helmet' in class_name.lower() or 'vest' in class_name.lower():
            if confidence < self.helmet_conf_threshold:
                print(f"🚫 APD FILTERED: {class_name} confidence {confidence:.3f} below threshold {self.helmet_conf_threshold}")
                return False, confidence
        
        return True, confidence
    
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
        
        for person_id, person_data in self.tracked_persons.items():
            tracked_bbox = person_data['bbox']
            iou = self._calculate_iou(bbox, tracked_bbox)
            
            if iou > best_iou and iou > 0.3:  # Minimal IoU 0.3 untuk dianggap sama
                best_iou = iou
                closest_person_id = person_id
        
        return closest_person_id
    
    def create_new_person(self, bbox: Tuple) -> str:
        """Buat person ID baru dengan bounding box"""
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
        
        for person_id, person_data in self.tracked_persons.items():
            if current_time - person_data['last_seen'] > 10:  # 10 detik timeout
                persons_to_remove.append(person_id)
        
        for person_id in persons_to_remove:
            del self.tracked_persons[person_id]
            print(f"🧹 Cleaned up old person: {person_id}")
    
    @abstractmethod
    def process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, List[Dict]]:
        """Process frame untuk deteksi - harus diimplementasikan oleh subclass"""
        pass
    
    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Get status monitor - harus diimplementasikan oleh subclass"""
        pass
