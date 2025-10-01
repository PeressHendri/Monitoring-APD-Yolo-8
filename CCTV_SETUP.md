# 📹 Konfigurasi CCTV untuk APD Monitoring System

## 🔧 **Cara Mengganti Webcam ke CCTV**

### **1. Melalui Dashboard (Cara Mudah)**
1. Buka dashboard di `http://localhost:5000`
2. Scroll ke bagian "Camera Settings"
3. Pilih tipe kamera:
   - **Webcam**: Index webcam (0, 1, 2...)
   - **RTSP**: Stream CCTV RTSP
   - **HTTP**: Stream HTTP
4. Masukkan sumber kamera
5. Klik "Terapkan"

### **2. Melalui Settings File**
Edit `settings.json`:
```json
{
  "camera_type": "rtsp",
  "rtsp_url": "rtsp://username:password@192.168.1.100:554/stream1",
  "camera_source": 0
}
```

## 🌐 **Format URL CCTV**

### **RTSP (Paling Umum)**
```
rtsp://username:password@ip_address:port/stream_path
```

**Contoh:**
- `rtsp://admin:password123@192.168.1.100:554/stream1`
- `rtsp://user:pass@10.0.0.50:8554/live`
- `rtsp://admin:admin@192.168.1.200:554/cam/realmonitor?channel=1&subtype=0`

### **HTTP Stream**
```
http://ip_address:port/video
```

**Contoh:**
- `http://192.168.1.100:8080/video`
- `http://10.0.0.50:8080/stream`
- `http://192.168.1.200:8080/cgi-bin/mjpg/video.cgi`

## 📋 **Daftar CCTV yang Didukung**

### **Hikvision**
```
rtsp://admin:password@ip:554/Streaming/Channels/101
```

### **Dahua**
```
rtsp://admin:password@ip:554/cam/realmonitor?channel=1&subtype=0
```

### **Axis**
```
rtsp://username:password@ip:554/axis-media/media.amp
```

### **Foscam**
```
rtsp://admin:password@ip:88/videoMain
```

### **Generic IP Camera**
```
rtsp://username:password@ip:port/stream1
```

## ⚙️ **Konfigurasi Lanjutan**

### **Optimasi untuk RTSP**
Sistem sudah dioptimasi untuk RTSP dengan:
- Buffer size minimal (mengurangi delay)
- Auto-reconnect jika koneksi terputus
- Fallback ke webcam jika RTSP gagal

### **Troubleshooting**

**1. RTSP tidak bisa koneksi:**
- Pastikan username/password benar
- Cek IP address dan port
- Pastikan CCTV mendukung RTSP
- Coba dengan VLC player dulu

**2. Video tidak muncul:**
- Cek koneksi network
- Pastikan CCTV tidak dipakai aplikasi lain
- Coba restart CCTV

**3. Delay tinggi:**
- Gunakan stream dengan resolusi lebih rendah
- Pastikan network bandwidth cukup
- Cek buffer size di settings

## 🔄 **Cara Testing**

1. **Test dengan VLC:**
   ```
   vlc rtsp://username:password@ip:port/stream
   ```

2. **Test dengan OpenCV:**
   ```python
   import cv2
   cap = cv2.VideoCapture("rtsp://username:password@ip:port/stream")
   ret, frame = cap.read()
   print("Koneksi berhasil:", ret)
   ```

3. **Test di Dashboard:**
   - Klik "Uji Kamera"
   - Lihat di bagian video feed

## 📱 **Mobile Access**

CCTV stream juga bisa diakses dari mobile:
- Buka `http://server_ip:5000` di browser mobile
- Video akan otomatis responsive
- Touch controls untuk zoom/pan (jika didukung CCTV)

## 🛡️ **Security Tips**

1. **Gunakan password kuat**
2. **Ganti default username/password**
3. **Gunakan VPN untuk akses remote**
4. **Update firmware CCTV secara berkala**
5. **Gunakan HTTPS jika memungkinkan**

## 📞 **Support**

Jika mengalami masalah:
1. Cek log sistem di dashboard
2. Test koneksi dengan VLC
3. Pastikan CCTV mendukung RTSP/HTTP
4. Cek network connectivity
