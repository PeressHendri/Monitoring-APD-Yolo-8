# 🛡️ Panduan Monitoring APD (Alat Pelindung Diri)

## Overview
Sistem monitoring APD yang cerdas yang hanya menampilkan frame video ketika ada pelanggaran APD terdeteksi, dan menampilkan konfirmasi ketika semua orang menggunakan APD dengan benar.

## 🎯 Fitur Utama

### ✅ **Smart Frame Display**
- **Mode Pelanggaran**: Frame video ditampilkan hanya saat ada pelanggaran APD
- **Mode Kepatuhan**: Menampilkan pesan konfirmasi saat semua orang menggunakan APD
- **Mode Monitoring**: Menampilkan pesan "MONITORING APD..." saat tidak ada aktivitas

### ✅ **Deteksi Pelanggaran APD**
- **Tidak Pakai Helm**: Deteksi orang yang tidak menggunakan helm
- **Tidak Pakai Rompi**: Deteksi orang yang tidak menggunakan rompi keselamatan
- **Tali Helm Tidak Terpasang**: Deteksi helm yang tidak dikencangkan dengan benar

### ✅ **Konfirmasi Kepatuhan**
- **Pesan Hijau**: "SEMUA ORANG MENGGUNAKAN APD DENGAN BENAR"
- **Status OK**: "Helm: OK, Rompi: OK"
- **Waktu Konfirmasi**: Timestamp saat konfirmasi

## 🔧 Cara Kerja Sistem

### **1. Mode Pelanggaran (Violation Mode)**
```
Kondisi: Ada orang yang tidak menggunakan APD
Tampilan: Frame video dengan overlay "PELANGGARAN APD DETECTED"
Durasi: 8 detik setelah pelanggaran terdeteksi
```

### **2. Mode Kepatuhan (Compliance Mode)**
```
Kondisi: Semua orang menggunakan APD dengan benar
Tampilan: Pesan konfirmasi hijau "SEMUA ORANG MENGGUNAKAN APD DENGAN BENAR"
Durasi: Sampai ada pelanggaran baru
```

### **3. Mode Monitoring (Monitoring Mode)**
```
Kondisi: Tidak ada aktivitas terdeteksi
Tampilan: Pesan "MONITORING APD..." dengan waktu
Durasi: Sampai ada aktivitas terdeteksi
```

## 📱 Akses Monitoring

### **URL Monitoring**
- **Violation Dashboard**: `http://[SERVER_IP]:5000/violation_dashboard`
- **Violation Feed**: `http://[SERVER_IP]:5000/violation_feed`
- **API Status**: `http://[SERVER_IP]:5000/api/violation_status`

### **Dashboard Features**
- **Real-time Monitoring**: Update setiap 1 detik
- **Visual Alerts**: Banner merah saat pelanggaran terdeteksi
- **Statistics Panel**: Jumlah pelanggaran saat ini dan detail
- **Recent Violations**: Daftar pelanggaran 10 detik terakhir

## 🎨 Interface Monitoring

### **Alert Banner**
- **Pelanggaran**: Banner merah "PELANGGARAN APD DETECTED!"
- **Kepatuhan**: Banner hijau "Semua Orang Menggunakan APD"
- **Status**: Indikator status real-time

### **Video Feed**
- **Pelanggaran**: Frame video dengan overlay detail pelanggaran
- **Kepatuhan**: Pesan konfirmasi dengan timestamp
- **Monitoring**: Pesan "MONITORING APD..." dengan waktu

### **Statistics Panel**
- **Pelanggaran Saat Ini**: Jumlah pelanggaran aktif
- **Tidak Pakai Helm**: Jumlah orang tanpa helm
- **Tidak Pakai Rompi**: Jumlah orang tanpa rompi
- **Tali Helm**: Jumlah helm dengan tali tidak terpasang
- **Total Hari Ini**: Total pelanggaran sepanjang hari

## 🔍 Deteksi Pelanggaran

### **Jenis Pelanggaran**
1. **Tidak Pakai Helm**
   - Deteksi: `no_helmet_count > 0`
   - Overlay: "Tidak Pakai Helm: X"

2. **Tidak Pakai Rompi**
   - Deteksi: `no_vest_count > 0`
   - Overlay: "Tidak Pakai Rompi: X"

3. **Tali Helm Tidak Terpasang**
   - Deteksi: `strap_not_ok_count > 0`
   - Overlay: "Tali Helm Tidak Terpasang: X"

### **Logika Deteksi**
```python
# Pelanggaran terdeteksi jika:
current_violations = (no_helmet_count > 0 or 
                     no_vest_count > 0 or 
                     strap_not_ok_count > 0)

# Kepatuhan terkonfirmasi jika:
all_compliant = (helmet_count > 0 or vest_count > 0) and not current_violations
```

## ⚙️ Konfigurasi

### **Durasi Display**
- **Pelanggaran**: 8 detik setelah deteksi
- **Kepatuhan**: Sampai ada pelanggaran baru
- **Monitoring**: Sampai ada aktivitas terdeteksi

### **Update Rate**
- **Dashboard**: 1 detik
- **Video Feed**: 10 FPS
- **API Status**: Real-time

### **Threshold Detection**
- **Confidence**: Dapat disesuaikan (default: 0.2)
- **Sensitivity**: Dapat diatur melalui slider
- **Model**: YOLO dengan ensemble support

## 🚨 Alert System

### **Visual Alerts**
- **Banner Merah**: Saat pelanggaran terdeteksi
- **Banner Hijau**: Saat semua patuh
- **Status Indicator**: Real-time status

### **Audio Alerts**
- **Alarm Sound**: Bunyi alarm saat pelanggaran
- **Cooldown**: 3 detik antara alarm
- **Volume**: Dapat diatur

### **Notification System**
- **Real-time**: Update setiap detik
- **Persistent**: Tampil sampai kondisi berubah
- **Detailed**: Informasi lengkap pelanggaran

## 📊 Monitoring Dashboard

### **Real-time Statistics**
- **Current Violations**: Jumlah pelanggaran aktif
- **Violation Types**: Detail jenis pelanggaran
- **Compliance Rate**: Persentase kepatuhan
- **Total Today**: Total pelanggaran hari ini

### **Recent Activity**
- **Last 10 Seconds**: Pelanggaran terbaru
- **Person Tracking**: ID orang yang melanggar
- **Violation Types**: Jenis pelanggaran per orang
- **Timestamps**: Waktu pelanggaran

### **System Status**
- **Camera Status**: Status kamera aktif/inaktif
- **Model Status**: Status model AI loaded
- **Network Status**: Status koneksi jaringan
- **Performance**: FPS dan inference time

## 🔧 Troubleshooting

### **Common Issues**

#### **Frame Tidak Ditampilkan**
- **Penyebab**: Tidak ada pelanggaran terdeteksi
- **Solusi**: Cek apakah ada orang di area monitoring
- **Verifikasi**: Pastikan kamera berfungsi dengan baik

#### **Pesan Kepatuhan Tidak Muncul**
- **Penyebab**: Sistem belum mendeteksi orang dengan APD
- **Solusi**: Pastikan ada orang yang terdeteksi menggunakan APD
- **Verifikasi**: Cek deteksi helm dan rompi

#### **Alarm Tidak Berbunyi**
- **Penyebab**: Audio disabled atau file alarm tidak ada
- **Solusi**: Enable alarm di settings
- **Verifikasi**: Cek file alarm.wav

### **Debug Mode**
```python
# Enable debug mode untuk logging detail
debug = True
```

## 📈 Best Practices

### **Monitoring Setup**
1. **Posisi Kamera**: Pastikan area kerja terlihat jelas
2. **Lighting**: Pencahayaan yang cukup untuk deteksi
3. **Angle**: Sudut kamera optimal untuk deteksi APD
4. **Distance**: Jarak yang tepat untuk deteksi akurat

### **Maintenance**
1. **Regular Check**: Cek sistem setiap hari
2. **Model Update**: Update model AI secara berkala
3. **Data Cleanup**: Bersihkan data lama secara berkala
4. **Performance**: Monitor performa sistem

### **Training**
1. **User Training**: Latih operator sistem
2. **Response Protocol**: Protokol respons pelanggaran
3. **Documentation**: Dokumentasi prosedur
4. **Backup**: Backup data dan konfigurasi

## 🎯 Use Cases

### **Construction Site**
- **Monitoring**: Area kerja konstruksi
- **APD Required**: Helm, rompi, sepatu safety
- **Violations**: Tidak pakai helm/rompi
- **Response**: Alert supervisor

### **Manufacturing**
- **Monitoring**: Lantai produksi
- **APD Required**: Helm, rompi, kacamata
- **Violations**: Tidak pakai APD lengkap
- **Response**: Stop production line

### **Warehouse**
- **Monitoring**: Area gudang
- **APD Required**: Helm, rompi
- **Violations**: Tidak pakai helm/rompi
- **Response**: Alert security

## 📞 Support

### **Getting Help**
1. **Logs**: Cek server logs untuk error
2. **Health Check**: Gunakan endpoint `/health`
3. **API Status**: Cek `/api/violation_status`
4. **Documentation**: Refer ke panduan ini

### **Reporting Issues**
Sertakan informasi berikut:
- Server logs dan error messages
- Screenshot dashboard
- Kondisi saat error terjadi
- Langkah reproduksi masalah

---

## 🚀 Quick Start

```bash
# Start monitoring server
python network_server.py

# Access violation dashboard
http://[SERVER_IP]:5000/violation_dashboard

# Check violation status
curl http://[SERVER_IP]:5000/api/violation_status
```

**Happy Monitoring! 🛡️**
