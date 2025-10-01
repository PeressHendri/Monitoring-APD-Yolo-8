# APD Monitoring System

Sistem pemantauan APD (Alat Pelindung Diri) berbasis YOLOv8 dengan deteksi realtime dan alarm otomatis.

## Fitur
- Deteksi helm, rompi, dan chinstrap secara realtime
- Dashboard web dengan streaming video
- Alarm suara otomatis saat pelanggaran
- Kontrol deteksi dari UI

## Instalasi
```bash
pip install -r requirements.txt
```

## Menjalankan
```bash
python main.py
```
Buka: `http://localhost:5000`

## Konfigurasi
Edit `settings.json` untuk mengatur:
- `helmet_conf_threshold`: 0.25 (threshold deteksi helm)
- `strip_conf_threshold`: 0.10 (threshold deteksi chinstrap)
- `vest_conf_threshold`: 0.15 (threshold deteksi rompi)

## Deteksi
- **Helmet, Vest, good** = APD terpasang dengan benar
- **No_Helmet, No_Vest, bad-loose, bad-buckle** = Pelanggaran

## API (utama)
- `GET /` - Dashboard
- `GET /video_feed` - Video stream
- `GET /violation_feed` - Stream fokus pelanggaran
- `GET /api/status` - Status deteksi + ringkasan hari ini
- `POST /api/set_conf` - Set threshold deteksi `{ conf_threshold }`
- `POST /api/set_camera` - Ganti sumber kamera (webcam/rtsp/http)
- `POST /api/start` - Mulai kamera/deteksi
- `POST /api/stop` - Hentikan kamera/deteksi
- `GET /api/history` - Riwayat pelanggaran (filter tanggal opsional)
- `GET /api/stats` - Statistik pelanggaran (periode hari)
- `GET /api/logs` - Log sistem
- `POST /api/cleanup` - Bersihkan data lama
- `GET /api/database/info` - Info database

## Tips
- Klik tombol apapun untuk unlock audio browser
- Pastikan model YOLO tersedia di `runs/train/`

---

## 📹 Konfigurasi CCTV (Gabungan)

### 1) Mengganti Webcam ke CCTV via Dashboard (paling mudah)
1. Buka `http://localhost:5000`
2. Buka bagian Camera Settings
3. Pilih tipe kamera: `webcam`, `rtsp`, atau `http`
4. Masukkan sumber sesuai tipe
5. Klik Terapkan

### 2) Mengganti via `settings.json`
Contoh pengaturan RTSP:
```json
{
  "camera_type": "rtsp",
  "rtsp_url": "rtsp://username:password@192.168.1.100:554/stream1",
  "camera_source": 0
}
```

### Format URL CCTV
- RTSP (umum):
```
rtsp://username:password@ip_address:port/stream_path
```
  - Contoh:
    - `rtsp://admin:password123@192.168.1.100:554/stream1`
    - `rtsp://user:pass@10.0.0.50:8554/live`
    - `rtsp://admin:admin@192.168.1.200:554/cam/realmonitor?channel=1&subtype=0`

- HTTP stream:
```
http://ip_address:port/video
```
  - Contoh: `http://192.168.1.100:8080/video`, `http://10.0.0.50:8080/stream`

### Contoh Vendor
- Hikvision: `rtsp://admin:password@ip:554/Streaming/Channels/101`
- Dahua: `rtsp://admin:password@ip:554/cam/realmonitor?channel=1&subtype=0`
- Axis: `rtsp://username:password@ip:554/axis-media/media.amp`
- Foscam: `rtsp://admin:password@ip:88/videoMain`
- Generic IP Cam: `rtsp://username:password@ip:port/stream1`

### Optimasi & Perilaku
- Buffer RTSP diperkecil untuk mengurangi delay
- Auto-reconnect saat koneksi putus
- Fallback otomatis ke webcam saat RTSP gagal

### Troubleshooting
1) RTSP gagal koneksi:
- Periksa username/password, IP, port, dan dukungan RTSP
- Coba stream di VLC terlebih dulu

2) Video tidak muncul:
- Cek jaringan dan pastikan kamera tidak dipakai aplikasi lain
- Coba restart CCTV

3) Delay tinggi:
- Gunakan resolusi/bitrate lebih rendah
- Pastikan bandwidth jaringan cukup

### Cara Testing Cepat
- VLC:
```
vlc rtsp://username:password@ip:port/stream
```
- OpenCV (Python):
```python
import cv2
cap = cv2.VideoCapture("rtsp://username:password@ip:port/stream")
ret, frame = cap.read()
print("Koneksi berhasil:", ret)
```
- Dashboard: gunakan tombol "Uji Kamera"

### Akses Mobile
- Buka `http://<server_ip>:5000` di ponsel
- UI responsif untuk tampilan video

### Keamanan yang Disarankan
1. Gunakan password kuat, ganti default
2. Gunakan VPN untuk akses remote
3. Update firmware CCTV berkala
4. Gunakan HTTPS jika memungkinkan