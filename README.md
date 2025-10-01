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

## API
- `GET /` - Dashboard
- `GET /video_feed` - Video stream
- `GET /api/status` - Status deteksi
- `POST /api/set_conf` - Set threshold

## Tips
- Klik tombol apapun untuk unlock audio browser
- Pastikan model YOLO tersedia di `runs/train/`