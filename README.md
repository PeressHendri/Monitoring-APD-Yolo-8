# APD Monitoring System

Sistem pemantauan APD (Alat Pelindung Diri) berbasis YOLOv8 dengan arsitektur OOP, antarmuka web realtime, dan alarm suara otomatis saat pelanggaran terdeteksi.

## Fitur Utama
- Deteksi helm, rompi, dan chinstrap (terpasang/tidak) secara realtime
- Streaming video MJPEG ke dashboard web
- Alarm suara otomatis saat pelanggaran: No_Helmet, No_Vest, bad-loose, bad-buckle
- Kontrol start/stop deteksi dari UI, slider ambang kepercayaan
- Statistik live (FPS, hitungan deteksi, uptime) dan riwayat pelanggaran sederhana

## Struktur Proyek
```
Monitoring-APD-Yolo-8/
├── core/
│   ├── __init__.py
│   ├── base_monitor.py      # Base class: kamera, FPS, filter objek, tracking
│   ├── apd_detector.py      # YOLOv8, logika deteksi & pelanggaran
│   └── web_server.py        # Flask, routes, API, video stream
├── templates/
│   └── index.html           # Dashboard utama
├── static/
│   ├── css/ppe_style.css
│   ├── js/ppe_dashboard.js  # Logika UI & alarm audio
│   └── alarm.wav            # Suara alarm
├── runs/train/...           # Artefak training YOLO
├── settings.json            # Konfigurasi runtime
├── main.py                  # Entry point lokal
└── requirements.txt
```

## Instalasi
1) Python 3.9+ disarankan
2) Buat virtualenv lalu instal dependensi:
```bash
pip install -r requirements.txt
```
3) Pastikan model YOLO tersedia (default: `runs/train/apd_detection_combined3/weights/best.pt`).

## Menjalankan Aplikasi
```bash
python main.py
```
Dashboard: `http://localhost:5000`

Langkah awal:
- Klik sekali tombol apa pun (mis. Mulai Deteksi) untuk unlock audio (kebijakan browser)
- Pastikan video tampil; munculkan pelanggaran agar alarm berbunyi

## API Utama (Ringkas)
- `GET /` — Dashboard
- `GET /video_feed` — Stream MJPEG
- `GET /api/status` — Status deteksi (FPS, hitungan, dll.)
- `GET /api/violation_status` — Ringkasan pelanggaran terbaru
- `GET /api/start` — Mulai deteksi (start kamera)
- `GET /api/stop` — Hentikan deteksi
- `POST /api/set_conf` — Setel ambang kepercayaan `{ conf_threshold: float }`
- `GET /api/test_camera` — Uji ketersediaan kamera
- `GET /api/history` — Riwayat pelanggaran sederhana

## Kelas Deteksi (Label Model)
- Helmet, Vest, good (chinstrap terpasang)
- No_Helmet, No_Vest, bad-loose, bad-buckle (pelanggaran)

Backend toleran huruf besar/kecil dan beberapa varian nama umum (mis. `no-helmet`, `no vest`).

## Konfigurasi (settings.json)
```json
{
  "camera_source": 0,
  "conf_threshold": 0.3,
  "helmet_conf_threshold": 0.15,
  "vest_conf_threshold": 0.15,
  "filter_other_objects": true,
  "device": "cpu"
}
```

## Cara Kerja Alarm
1) Frontend memanggil `GET /api/status` tiap 1 detik
2) Jika `no_helmet_count` > 0 atau `no_vest_count` > 0 atau `strap_not_ok_count` > 0, alarm dipicu
3) Audio diputar maksimal setiap ~3 detik (throttle) selama pelanggaran masih ada
4) Saat normal, audio dihentikan dan di-reset

Tip: Di banyak browser, audio baru bisa diputar setelah ada interaksi pengguna (klik/tap). Gunakan tombol “Tes Alarm” atau “Mulai Deteksi” sekali untuk unlock audio.

## Troubleshooting
- Alarm tidak bunyi: pastikan pernah klik tombol di dashboard (unlock audio) dan file `/static/alarm.wav` dapat diakses langsung.
- Hitungan pelanggaran tetap 0: cek log terminal (baris `🔍 DET:`) untuk melihat nama kelas. Bila label berbeda, sesuaikan mapping/penyaringan.
- Kamera tidak tampil: gunakan `/api/test_camera` dari tombol UI untuk melihat ketersediaan dan resolusi.

## Lisensi
Proyek ini untuk keperluan internal/demonstrasi. Sesuaikan lisensi sesuai kebutuhan organisasi Anda.
