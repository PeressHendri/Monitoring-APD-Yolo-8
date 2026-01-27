# SOFTWARE REQUIREMENTS SPECIFICATION (SRS)
## Sistem Monitoring APD (Alat Pelindung Diri) Berbasis YOLOv8

**Versi Dokumen:** 1.0  
**Tanggal:** 2024  
**Status:** Final  

---

## DAFTAR ISI

1. [Pendahuluan](#1-pendahuluan)
2. [Deskripsi Umum](#2-deskripsi-umum)
3. [Persyaratan Fungsional](#3-persyaratan-fungsional)
4. [Persyaratan Non-Fungsional](#4-persyaratan-non-fungsional)
5. [Arsitektur Sistem](#5-arsitektur-sistem)
6. [Spesifikasi Teknis](#6-spesifikasi-teknis)
7. [Antarmuka Sistem](#7-antarmuka-sistem)
8. [Basis Data](#8-basis-data)
9. [Keamanan](#9-keamanan)
10. [Pengujian](#10-pengujian)

---

## 1. PENDAHULUAN

### 1.1 Tujuan Dokumen
Dokumen ini menjelaskan spesifikasi kebutuhan perangkat lunak untuk Sistem Monitoring APD (Alat Pelindung Diri) berbasis YOLOv8. Dokumen ini ditujukan untuk pengembang, tester, dan stakeholder yang terlibat dalam pengembangan sistem.

### 1.2 Ruang Lingkup
Sistem ini dirancang untuk melakukan monitoring real-time terhadap penggunaan APD di area kerja menggunakan teknologi computer vision dengan model YOLOv8. Sistem dapat mendeteksi:
- Penggunaan helm keselamatan
- Penggunaan rompi keselamatan (safety vest)
- Pemasangan tali helm (chinstrap)

Sistem juga dapat mengidentifikasi pelanggaran dan menghasilkan laporan statistik.

### 1.3 Definisi, Akronim, dan Singkatan
- **APD**: Alat Pelindung Diri
- **YOLOv8**: You Only Look Once version 8, model deep learning untuk object detection
- **RTSP**: Real-Time Streaming Protocol
- **NMS**: Non-Maximum Suppression
- **IoU**: Intersection over Union
- **FPS**: Frames Per Second
- **API**: Application Programming Interface
- **REST**: Representational State Transfer

### 1.4 Referensi
- IEEE Std 830-1998: Recommended Practice for Software Requirements Specifications
- YOLOv8 Documentation: https://docs.ultralytics.com
- OpenCV Documentation: https://docs.opencv.org
- Flask Documentation: https://flask.palletsprojects.com

### 1.5 Overview Dokumen
Dokumen ini terstruktur dalam 10 bagian utama yang mencakup semua aspek spesifikasi sistem, mulai dari persyaratan fungsional hingga pengujian.

---

## 2. DESKRIPSI UMUM

### 2.1 Perspektif Produk
Sistem Monitoring APD adalah aplikasi desktop/web yang berjalan pada server dengan kemampuan:
- Menerima input video dari berbagai sumber (webcam, RTSP, HTTP stream, file video)
- Memproses video secara real-time menggunakan model YOLOv8
- Menampilkan hasil deteksi melalui web dashboard
- Menyimpan data pelanggaran ke database
- Menghasilkan laporan dalam berbagai format

### 2.2 Fungsi Produk
Sistem menyediakan fungsi-fungsi utama berikut:

1. **Deteksi Real-time APD**
   - Deteksi helm keselamatan
   - Deteksi rompi keselamatan
   - Deteksi pemasangan tali helm
   - Identifikasi pelanggaran (tidak pakai helm, tidak pakai rompi, tali helm tidak terpasang)

2. **Monitoring dan Visualisasi**
   - Streaming video real-time dengan overlay deteksi
   - Dashboard statistik pelanggaran
   - Grafik tren pelanggaran
   - Status sistem real-time

3. **Manajemen Data**
   - Penyimpanan data pelanggaran
   - Pencarian dan filter data pelanggaran
   - Ekspor data ke CSV, Excel, PDF
   - Statistik harian/mingguan/bulanan

4. **Sistem Alarm**
   - Alarm audio saat terdeteksi pelanggaran
   - Notifikasi visual di dashboard
   - Logging pelanggaran otomatis

5. **Konfigurasi Sistem**
   - Pengaturan threshold deteksi
   - Konfigurasi sumber kamera
   - Pengaturan parameter model
   - Manajemen pengguna

### 2.3 Karakteristik Pengguna
Sistem ditujukan untuk:
- **Administrator**: Mengelola konfigurasi sistem, melihat laporan, mengakses semua fitur
- **Operator**: Memantau dashboard, melihat statistik, mengekspor data
- **Viewer**: Hanya melihat dashboard dan statistik (read-only)

### 2.4 Batasan
- Sistem memerlukan koneksi kamera yang stabil untuk monitoring real-time
- Performa deteksi bergantung pada spesifikasi hardware (CPU/GPU)
- Model YOLOv8 memerlukan training data yang representatif
- Sistem bekerja optimal dengan resolusi kamera minimal 640x480
- Database SQLite memiliki limitasi untuk penggunaan skala besar

### 2.5 Asumsi dan Ketergantungan
- Sistem operasi: Windows 10/11, Linux, atau macOS
- Python 3.8 atau lebih tinggi terinstall
- Kamera atau sumber video tersedia dan dapat diakses
- Koneksi jaringan stabil (untuk RTSP/HTTP stream)
- Model YOLOv8 sudah ditraining dan tersedia dalam format `.pt`

---

## 3. PERSYARATAN FUNGSIONAL

### 3.1 Deteksi APD

#### FR-001: Deteksi Helm Keselamatan
**Prioritas:** High  
**Deskripsi:** Sistem harus dapat mendeteksi penggunaan helm keselamatan pada person di area monitoring.

**Input:**
- Frame video dari kamera
- Model YOLOv8 yang sudah ditraining

**Proses:**
- Model YOLOv8 memproses setiap frame
- Deteksi bounding box untuk objek "helmet"
- Filter berdasarkan confidence threshold
- Aplikasi NMS untuk menghilangkan duplikasi

**Output:**
- Bounding box dengan label "Helm" (hijau)
- Confidence score
- Koordinat bounding box

**Kondisi:**
- Confidence threshold dapat dikonfigurasi (default: 0.25)
- Deteksi harus stabil (minimal 3 frame berturut-turut)

#### FR-002: Deteksi Rompi Keselamatan
**Prioritas:** High  
**Deskripsi:** Sistem harus dapat mendeteksi penggunaan rompi keselamatan pada person.

**Input:** Frame video dari kamera

**Output:**
- Bounding box dengan label "Rompi" (kuning)
- Confidence score
- Koordinat bounding box

**Kondisi:**
- Confidence threshold dapat dikonfigurasi (default: 0.20)
- Bounding box dapat di-scale untuk akurasi lebih baik

#### FR-003: Deteksi Pemasangan Tali Helm
**Prioritas:** Medium  
**Deskripsi:** Sistem harus dapat mendeteksi apakah tali helm terpasang dengan benar atau tidak.

**Input:** Frame video dari kamera

**Output:**
- Label "Tali Helm Terpasang" (hijau) atau "Tali Helm Tidak Terpasang" (merah)
- Confidence score

**Kondisi:**
- Confidence threshold dapat dikonfigurasi (default: 0.12)

#### FR-004: Deteksi Pelanggaran
**Prioritas:** High  
**Deskripsi:** Sistem harus dapat mengidentifikasi pelanggaran APD.

**Jenis Pelanggaran:**
1. Tidak Pakai Helm (No_Helmet)
2. Tidak Pakai Rompi (No_Vest)
3. Tali Helm Tidak Terpasang (Chinstrap_Not_OK)

**Proses:**
- Deteksi pelanggaran harus stabil (minimal 3 frame berturut-turut)
- Tracking person untuk menghindari duplikasi logging
- Logging otomatis ke database

**Output:**
- Bounding box merah dengan label pelanggaran
- Notifikasi alarm
- Log ke database

### 3.2 Manajemen Video Input

#### FR-005: Dukungan Multiple Camera Source
**Prioritas:** High  
**Deskripsi:** Sistem harus mendukung berbagai sumber input video.

**Sumber yang Didukung:**
1. **Webcam**: Camera index (0, 1, 2, ...)
2. **RTSP Stream**: URL RTSP (rtsp://user:pass@ip:port/stream)
3. **HTTP Stream**: URL HTTP (http://ip:port/video)
4. **Video File**: File video lokal (.mp4, .avi, .mov, .mkv)

**Fitur:**
- Auto-detection webcam yang tersedia
- Reconnection otomatis untuk RTSP
- Buffer management untuk mengurangi delay
- Fallback ke webcam jika RTSP gagal

#### FR-006: Optimasi RTSP Stream
**Prioritas:** Medium  
**Deskripsi:** Sistem harus mengoptimalkan performa untuk RTSP stream.

**Optimasi:**
- Buffer size minimal (default: 1 frame)
- Frame skipping untuk mengurangi delay
- TCP transport untuk stabilitas
- Timeout configuration
- Auto-reconnection dengan retry mechanism

### 3.3 Web Dashboard

#### FR-007: Real-time Video Streaming
**Prioritas:** High  
**Deskripsi:** Sistem harus menyediakan video streaming real-time melalui web dashboard.

**Fitur:**
- MJPEG stream dengan frame rate ~8 FPS
- Overlay informasi deteksi pada video
- Status overlay (FPS, jumlah deteksi, status kamera)
- Responsive design untuk berbagai ukuran layar

#### FR-008: Dashboard Statistik
**Prioritas:** High  
**Deskripsi:** Sistem harus menampilkan statistik real-time di dashboard.

**Informasi yang Ditampilkan:**
- Jumlah helm terdeteksi
- Jumlah rompi terdeteksi
- Jumlah pelanggaran (tidak pakai helm, tidak pakai rompi, tali helm tidak terpasang)
- FPS sistem
- Status deteksi (aktif/nonaktif)
- Total pelanggaran hari ini
- Statistik periode (harian/mingguan/bulanan)

#### FR-009: Kontrol Sistem
**Prioritas:** High  
**Deskripsi:** Sistem harus menyediakan kontrol untuk mengatur sistem melalui dashboard.

**Kontrol yang Tersedia:**
- Start/Stop deteksi
- Pengaturan confidence threshold (slider)
- Pengaturan sumber kamera
- Enable/Disable alarm
- Test camera connection

### 3.4 Manajemen Database

#### FR-010: Penyimpanan Data Pelanggaran
**Prioritas:** High  
**Deskripsi:** Sistem harus menyimpan semua data pelanggaran ke database.

**Data yang Disimpan:**
- Timestamp pelanggaran
- Person ID (tracking ID)
- Jenis pelanggaran
- Confidence score
- Bounding box coordinates (x1, y1, x2, y2)
- Image path (opsional)

**Kondisi:**
- Auto-logging saat pelanggaran terdeteksi
- Thread-safe untuk concurrent access
- Index pada timestamp untuk performa query

#### FR-011: Query dan Filter Data
**Prioritas:** Medium  
**Deskripsi:** Sistem harus menyediakan kemampuan query dan filter data pelanggaran.

**Filter yang Tersedia:**
- Rentang tanggal (start_date, end_date)
- Jenis pelanggaran
- Confidence threshold
- Limit dan offset untuk pagination

#### FR-012: Statistik dan Laporan
**Prioritas:** Medium  
**Deskripsi:** Sistem harus dapat menghasilkan statistik dan laporan.

**Statistik yang Tersedia:**
- Total pelanggaran per periode
- Breakdown per jenis pelanggaran
- Daily/weekly/monthly statistics
- Compliance rate
- Trend analysis
- Top violators

### 3.5 Ekspor Data

#### FR-013: Ekspor ke CSV
**Prioritas:** Medium  
**Deskripsi:** Sistem harus dapat mengekspor data pelanggaran ke format CSV.

**Fitur:**
- Export dengan filter tanggal
- Export dengan limit jumlah data
- Format: Timestamp, Person ID, Violation Type, Confidence, Bbox coordinates

#### FR-014: Ekspor ke Excel
**Prioritas:** Medium  
**Deskripsi:** Sistem harus dapat mengekspor data ke format Excel (.xlsx).

**Fitur:**
- Formatting header dengan warna
- Auto-adjust column width
- Multiple sheets untuk statistik
- Styling untuk readability

#### FR-015: Ekspor ke PDF
**Prioritas:** Low  
**Deskripsi:** Sistem harus dapat mengekspor laporan ke format PDF.

**Fitur:**
- Summary report dengan ringkasan
- Table data pelanggaran
- Grafik statistik (jika tersedia)
- Professional formatting

### 3.6 Sistem Alarm

#### FR-016: Alarm Audio
**Prioritas:** High  
**Deskripsi:** Sistem harus memutar alarm audio saat terdeteksi pelanggaran.

**Fitur:**
- Alarm berbunyi selama 3 detik
- Cooldown period (default: 3 detik) untuk menghindari spam
- Enable/Disable melalui dashboard
- Support multiple audio backend (pygame, winsound)

#### FR-017: Notifikasi Visual
**Prioritas:** Medium  
**Deskripsi:** Sistem harus menampilkan notifikasi visual saat pelanggaran terdeteksi.

**Fitur:**
- Overlay text pada video feed
- Badge/indicator di dashboard
- Color coding (merah untuk pelanggaran)

### 3.7 Konfigurasi Sistem

#### FR-018: Pengaturan Threshold
**Prioritas:** High  
**Deskripsi:** Sistem harus memungkinkan pengaturan threshold deteksi.

**Threshold yang Dapat Dikonfigurasi:**
- General confidence threshold
- Helmet confidence threshold
- Vest confidence threshold
- Strip (chinstrap) confidence threshold

**Metode:**
- Slider di dashboard (real-time update)
- File konfigurasi (settings.json)
- API endpoint

#### FR-019: Konfigurasi Model
**Prioritas:** Medium  
**Deskripsi:** Sistem harus mendukung konfigurasi model deteksi.

**Konfigurasi:**
- Path model file
- Ensemble model (multiple models)
- Device selection (CPU/GPU)
- NMS parameters (IoU threshold, class-aware)

#### FR-020: Pengaturan Kamera
**Prioritas:** High  
**Deskripsi:** Sistem harus memungkinkan konfigurasi sumber kamera.

**Pengaturan:**
- Tipe kamera (webcam/RTSP/HTTP/file)
- Camera source (index/URL/path)
- RTSP timeout
- Buffer size
- FPS target

### 3.8 Tracking dan Person Management

#### FR-021: Person Tracking
**Prioritas:** Medium  
**Deskripsi:** Sistem harus dapat tracking person untuk menghindari duplikasi logging.

**Fitur:**
- IoU-based tracking
- Person ID assignment
- Cleanup person yang sudah tidak terlihat (>10 detik)
- Stable detection threshold (minimal 3 frame)

#### FR-022: Distance Estimation
**Prioritas:** Low  
**Deskripsi:** Sistem harus dapat mengestimasi jarak person dari kamera (opsional).

**Metode:**
- Pinhole camera model
- Object size-based estimation
- Configurable focal length dan reference height

---

## 4. PERSYARATAN NON-FUNGSIONAL

### 4.1 Performa

#### NFR-001: Frame Rate
**Deskripsi:** Sistem harus dapat memproses minimal 15 FPS untuk deteksi real-time.

**Target:**
- Minimum: 10 FPS
- Optimal: 20-30 FPS
- Maximum latency: 200ms per frame

#### NFR-002: Response Time
**Deskripsi:** Response time untuk operasi sistem harus memenuhi standar berikut:

- Video stream: < 200ms delay
- API response: < 100ms
- Dashboard update: < 500ms
- Database query: < 50ms (untuk 1000 records)

#### NFR-003: Throughput
**Deskripsi:** Sistem harus dapat menangani:
- Multiple concurrent web clients (minimal 10)
- Real-time video processing
- Concurrent database operations

### 4.2 Keandalan

#### NFR-004: Uptime
**Deskripsi:** Sistem harus memiliki uptime minimal 95%.

**Fitur:**
- Auto-recovery dari error
- Graceful degradation saat kamera error
- Error logging dan monitoring

#### NFR-005: Error Handling
**Deskripsi:** Sistem harus menangani error dengan baik.

**Error yang Harus Ditangani:**
- Camera connection failure → Fallback ke demo mode
- RTSP stream disconnection → Auto-reconnect
- Model loading failure → Error message yang jelas
- Database error → Retry mechanism

### 4.3 Usabilitas

#### NFR-006: User Interface
**Deskripsi:** Interface harus user-friendly dan intuitif.

**Kriteria:**
- Responsive design (desktop, tablet)
- Clear visual feedback
- Intuitive navigation
- Help text dan tooltips

#### NFR-007: Dokumentasi
**Deskripsi:** Sistem harus dilengkapi dengan dokumentasi yang lengkap.

**Dokumentasi yang Diperlukan:**
- User manual
- Installation guide
- Configuration guide
- API documentation

### 4.4 Portabilitas

#### NFR-008: Platform Support
**Deskripsi:** Sistem harus dapat berjalan pada berbagai platform.

**Platform yang Didukung:**
- Windows 10/11
- Linux (Ubuntu 20.04+, Debian 11+)
- macOS 11+

### 4.5 Maintainability

#### NFR-009: Code Quality
**Deskripsi:** Kode harus maintainable dan well-documented.

**Standar:**
- Modular architecture
- Clear code structure
- Comprehensive comments
- Type hints (Python)

#### NFR-010: Logging
**Deskripsi:** Sistem harus memiliki logging yang comprehensive.

**Log yang Diperlukan:**
- System events
- Errors dan warnings
- Performance metrics
- User actions

### 4.6 Skalabilitas

#### NFR-011: Scalability
**Deskripsi:** Sistem harus dapat di-scale untuk kebutuhan yang lebih besar.

**Aspek:**
- Database dapat di-migrate ke PostgreSQL/MySQL
- Support multiple camera sources
- Load balancing untuk web server

---

## 5. ARSITEKTUR SISTEM

### 5.1 Arsitektur Umum

Sistem menggunakan arsitektur modular dengan komponen utama:

```
┌─────────────────────────────────────────────────┐
│              Web Dashboard (Frontend)            │
│         HTML/CSS/JavaScript (Bootstrap)         │
└──────────────────┬──────────────────────────────┘
                   │ HTTP/REST API
┌──────────────────▼──────────────────────────────┐
│            Flask Web Server                       │
│         - Route handling                         │
│         - API endpoints                          │
│         - Video streaming                        │
└──────────────────┬──────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────┐
│         APD Detector (Core)                      │
│         - YOLOv8 Model                           │
│         - Frame processing                       │
│         - Detection logic                        │
│         - Person tracking                        │
└──────────────────┬──────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────┐
│         Base Monitor                             │
│         - Camera management                      │
│         - Settings management                    │
│         - Alarm system                           │
└──────────────────┬──────────────────────────────┘
                   │
        ┌──────────┴──────────┐
        │                     │
┌───────▼────────┐   ┌────────▼────────┐
│   Database     │   │  Export Manager │
│   (SQLite)     │   │  (CSV/Excel/PDF)│
└────────────────┘   └─────────────────┘
```

### 5.2 Komponen Utama

#### 5.2.1 Web Server (Flask)
- **File:** `core/web_server.py`
- **Fungsi:** 
  - HTTP server untuk web dashboard
  - REST API endpoints
  - Video streaming (MJPEG)
  - Static file serving

#### 5.2.2 APD Detector
- **File:** `core/apd_detector.py`
- **Fungsi:**
  - Load dan inference YOLOv8 model
  - Frame processing dan detection
  - Person tracking
  - Violation logging

#### 5.2.3 Base Monitor
- **File:** `core/base_monitor.py`
- **Fungsi:**
  - Camera management (webcam/RTSP/HTTP/file)
  - Settings management
  - Alarm system
  - Frame acquisition

#### 5.2.4 Database
- **File:** `core/database.py`
- **Fungsi:**
  - SQLite database operations
  - Violation logging
  - Statistics calculation
  - Data query dan filter

#### 5.2.5 Export Manager
- **File:** `core/export_manager.py`
- **Fungsi:**
  - Export ke CSV
  - Export ke Excel
  - Export ke PDF
  - Statistics report generation

### 5.3 Data Flow

```
Camera/Video Source
    │
    ▼
Base Monitor (get_frame)
    │
    ▼
APD Detector (process_frame)
    │
    ├──► YOLOv8 Model (inference)
    │
    ├──► Detection Results
    │
    ├──► Person Tracking
    │
    ├──► Violation Detection
    │       │
    │       ├──► Database (log_violation)
    │       └──► Alarm System (play_alarm)
    │
    └──► Processed Frame
            │
            ▼
    Web Server (video_feed)
            │
            ▼
    Web Dashboard (display)
```

---

## 6. SPESIFIKASI TEKNIS

### 6.1 Teknologi yang Digunakan

#### Backend
- **Python 3.8+**
- **Flask 2.3.0+**: Web framework
- **Ultralytics YOLOv8 8.0.0+**: Object detection model
- **OpenCV 4.8.0+**: Computer vision library
- **NumPy 1.24.0+**: Numerical computing
- **SQLite3**: Database (built-in Python)
- **Pygame 2.5.0+**: Audio playback
- **OpenPyXL 3.1.0+**: Excel export
- **ReportLab 4.0.0+**: PDF export

#### Frontend
- **HTML5/CSS3/JavaScript**
- **Bootstrap 5.1.3**: UI framework
- **Font Awesome 6.0.0**: Icons
- **Chart.js** (opsional): Grafik statistik

### 6.2 Model YOLOv8

#### Spesifikasi Model
- **Format:** PyTorch (.pt)
- **Input Size:** 640x640 (default, dapat diubah)
- **Classes:**
  - Helmet
  - No_Helmet
  - Vest
  - No_Vest
  - Good (chinstrap terpasang)
  - Bad-Loose / Bad-Buckle (chinstrap tidak terpasang)

#### Konfigurasi Inference
- **Confidence Threshold:** Configurable (default: 0.02-0.3)
- **IoU Threshold (NMS):** 0.45 (default)
- **Max Detections:** 300
- **Device:** CPU/GPU (CUDA)

### 6.3 Database Schema

#### Table: violations
```sql
CREATE TABLE violations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    person_id TEXT NOT NULL,
    violation_type TEXT NOT NULL,
    confidence REAL NOT NULL,
    bbox_x1 INTEGER,
    bbox_y1 INTEGER,
    bbox_x2 INTEGER,
    bbox_y2 INTEGER,
    image_path TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### Table: daily_stats
```sql
CREATE TABLE daily_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL UNIQUE,
    total_violations INTEGER DEFAULT 0,
    helmet_violations INTEGER DEFAULT 0,
    vest_violations INTEGER DEFAULT 0,
    strap_violations INTEGER DEFAULT 0,
    total_detections INTEGER DEFAULT 0,
    helmet_detections INTEGER DEFAULT 0,
    vest_detections INTEGER DEFAULT 0,
    compliance_rate REAL DEFAULT 0.0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### Table: system_logs
```sql
CREATE TABLE system_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    module TEXT,
    details TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### Table: sessions
```sql
CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    start_time REAL NOT NULL,
    end_time REAL,
    total_frames INTEGER DEFAULT 0,
    total_violations INTEGER DEFAULT 0,
    avg_fps REAL DEFAULT 0.0,
    status TEXT DEFAULT 'active',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 6.4 API Endpoints

#### Video Streaming
- `GET /video_feed` - MJPEG video stream dengan deteksi overlay
- `GET /violation_feed` - Video stream khusus untuk pelanggaran

#### Status & Control
- `GET /api/status` - Status sistem real-time
- `GET /api/violation_status` - Status pelanggaran
- `POST /api/start` - Mulai deteksi
- `POST /api/stop` - Hentikan deteksi
- `POST /api/set_conf` - Set confidence threshold
- `POST /api/set_camera` - Set camera source
- `POST /api/set_alarm` - Enable/disable alarm
- `GET /api/test_camera` - Test camera connection

#### Data & History
- `GET /api/history` - Riwayat pelanggaran
- `GET /api/stats` - Statistik pelanggaran
- `GET /api/logs` - System logs
- `GET /api/database/info` - Database information

#### Export
- `GET /api/export/csv` - Export ke CSV
- `GET /api/export/excel` - Export ke Excel
- `GET /api/export/pdf` - Export ke PDF
- `GET /api/export/statistics` - Statistics report
- `GET /api/export/daily_summary` - Daily summary

#### Network
- `GET /api/network/status` - Network/server status
- `GET /api/network/clients` - Connected clients

### 6.5 Konfigurasi (settings.json)

```json
{
  "camera_source": 0,
  "camera_type": "webcam",
  "rtsp_url": "rtsp://user:pass@ip:port/stream",
  "conf_threshold": 0.02,
  "helmet_conf_threshold": 0.02,
  "vest_conf_threshold": 0.15,
  "strip_conf_threshold": 0.1,
  "model_path": "runs/train/apd_detection_improved/weights/best.pt",
  "device": "cpu",
  "alarm_enabled": true,
  "alarm_cooldown": 3.0,
  "nms_iou_threshold": 0.45,
  "stable_threshold": 3,
  "fps": 20.0,
  "rtsp_buffer_size": 1,
  "rtsp_timeout": 3000
}
```

---

## 7. ANTARMUKA SISTEM

### 7.1 Antarmuka Pengguna (Web Dashboard)

#### Layout Dashboard
- **Header:** Logo, judul sistem, status sistem
- **Main Area:** Video feed dengan overlay
- **Sidebar/Overlay:** Statistik real-time
- **Controls:** Camera settings, confidence slider, start/stop button
- **Footer:** System information, version

#### Komponen UI
1. **Video Feed Container**
   - Video stream dengan overlay deteksi
   - Status overlay (FPS, detections count)
   - Loading indicator
   - Error message display

2. **Statistics Panel**
   - Helmet count (hijau)
   - Vest count (kuning)
   - No helmet count (merah)
   - No vest count (orange)
   - Total violations today
   - FPS indicator

3. **Control Panel**
   - Camera type selector
   - Camera source input
   - Confidence threshold slider
   - Start/Stop button
   - Alarm toggle

### 7.2 Antarmuka Program (API)

#### Request Format
- **Method:** GET/POST
- **Content-Type:** application/json (untuk POST)
- **Response Format:** JSON

#### Response Format Standar
```json
{
  "status": "success|error",
  "message": "Optional message",
  "data": { ... }
}
```

### 7.3 Antarmuka Hardware

#### Camera Interface
- **Webcam:** DirectShow (Windows), V4L2 (Linux)
- **RTSP:** RTSP protocol via OpenCV
- **HTTP:** HTTP stream via OpenCV
- **File:** Local video file via OpenCV

#### Audio Interface
- **Pygame Mixer:** Cross-platform audio
- **Winsound:** Windows fallback

---

## 8. BASIS DATA

### 8.1 Database Management System
- **DBMS:** SQLite 3
- **File:** `apd_monitoring.db`
- **Location:** Project root directory

### 8.2 Indexes
- `idx_violations_timestamp` - Index pada timestamp untuk query cepat
- `idx_violations_person_id` - Index pada person_id
- `idx_daily_stats_date` - Index pada date
- `idx_system_logs_timestamp` - Index pada timestamp logs
- `idx_sessions_session_id` - Index pada session_id

### 8.3 Data Retention
- Default: 30 hari
- Configurable melalui API cleanup
- Old data dapat dihapus otomatis

### 8.4 Backup & Recovery
- Manual backup: Copy file database
- Auto-backup: Dapat diimplementasikan sebagai fitur tambahan

---

## 9. KEAMANAN

### 9.1 Authentication (Future Enhancement)
- Sistem saat ini belum memiliki authentication
- Rekomendasi: Implementasi basic auth atau JWT untuk production

### 9.2 Data Security
- Database file harus dilindungi dari akses tidak sah
- Logs tidak boleh mengandung informasi sensitif
- RTSP credentials disimpan di settings.json (harus dilindungi)

### 9.3 Network Security
- Web server dapat diakses dari network (0.0.0.0)
- Rekomendasi: Firewall rules untuk production
- HTTPS untuk production (menggunakan reverse proxy)

---

## 10. PENGUJIAN

### 10.1 Unit Testing
- Test untuk setiap komponen utama
- Test database operations
- Test detection logic
- Test export functions

### 10.2 Integration Testing
- Test API endpoints
- Test video streaming
- Test database integration
- Test alarm system

### 10.3 System Testing
- End-to-end testing
- Performance testing
- Stress testing
- Usability testing

### 10.4 Acceptance Testing
- User acceptance testing
- Functional requirement validation
- Non-functional requirement validation

### 10.5 Test Cases (Contoh)

#### TC-001: Deteksi Helm
1. Setup: Camera connected, model loaded
2. Action: Person dengan helm masuk ke frame
3. Expected: Helm terdeteksi dengan bounding box hijau, confidence > threshold

#### TC-002: Deteksi Pelanggaran Tidak Pakai Helm
1. Setup: Camera connected, model loaded
2. Action: Person tanpa helm masuk ke frame
3. Expected: 
   - Pelanggaran terdeteksi dengan bounding box merah
   - Alarm berbunyi
   - Data tersimpan ke database

#### TC-003: RTSP Connection
1. Setup: RTSP URL configured
2. Action: Start detection
3. Expected: RTSP stream connected, video displayed

#### TC-004: Export CSV
1. Setup: Database berisi data pelanggaran
2. Action: Request export CSV via API
3. Expected: File CSV terdownload dengan data yang benar

---

## LAMPIRAN

### A. Glosarium
- **APD**: Alat Pelindung Diri
- **YOLO**: You Only Look Once - algoritma object detection
- **NMS**: Non-Maximum Suppression - teknik untuk menghilangkan duplikasi deteksi
- **IoU**: Intersection over Union - metrik untuk mengukur overlap bounding box
- **RTSP**: Real-Time Streaming Protocol
- **MJPEG**: Motion JPEG - format video streaming

### B. Daftar File Penting
- `main.py` - Entry point aplikasi
- `core/apd_detector.py` - Detector utama
- `core/web_server.py` - Web server
- `core/database.py` - Database manager
- `core/base_monitor.py` - Base monitor class
- `core/export_manager.py` - Export manager
- `templates/index.html` - Dashboard template
- `static/js/ppe_dashboard.js` - Frontend JavaScript
- `settings.json` - Konfigurasi sistem
- `requirements.txt` - Dependencies

### C. Referensi Teknis
- YOLOv8 Documentation: https://docs.ultralytics.com
- OpenCV Documentation: https://docs.opencv.org
- Flask Documentation: https://flask.palletsprojects.com
- SQLite Documentation: https://www.sqlite.org/docs.html

---

**Dokumen ini disusun berdasarkan analisis kode sumber sistem Monitoring APD YOLOv8.**

**Versi:** 1.0  
**Tanggal:** 2024  
**Status:** Final
