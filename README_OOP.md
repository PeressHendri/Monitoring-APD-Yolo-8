# APD Monitoring System - OOP Architecture

## 🏗️ Hirarki OOP yang Bersih

Sistem APD Monitoring telah direstrukturisasi menggunakan Object-Oriented Programming (OOP) yang bersih dan modular.

## 📁 Struktur Direktori

```
Monitoring-APD-Yolo-8/
├── core/                          # Core package dengan OOP
│   ├── __init__.py               # Package initialization
│   ├── base_monitor.py           # Base class untuk semua monitor
│   ├── apd_detector.py           # APD detector class
│   └── web_server.py             # Web server class
├── templates/                     # HTML templates
│   ├── index.html
│   ├── network_dashboard.html
│   └── violation_dashboard.html
├── static/                        # Static files
│   ├── css/
│   └── js/
├── main.py                        # Main application (local)
├── network_main.py                # Network application
├── settings.json                  # Configuration
├── network_config.json            # Network configuration
└── requirements.txt               # Dependencies
```

## 🎯 Class Hierarchy

### 1. BaseMonitor (Abstract Base Class)
```python
class BaseMonitor(ABC):
    """Base class untuk semua monitor APD"""
    
    # Common functionality:
    - Camera management
    - Settings loading
    - FPS calculation
    - Object filtering
    - Person tracking
    - IoU calculation
```

### 2. APDDetector (Concrete Implementation)
```python
class APDDetector(BaseMonitor):
    """Detector untuk APD (Alat Pelindung Diri)"""
    
    # Specific functionality:
    - YOLO model loading
    - APD detection logic
    - Violation tracking
    - Frame processing
    - Detection drawing
```

### 3. WebServer (Composition)
```python
class WebServer:
    """Web server untuk APD monitoring system"""
    
    # Web functionality:
    - Flask routes
    - Video streaming
    - API endpoints
    - Template rendering
```

### 4. NetworkAPDMonitor (Extended)
```python
class NetworkAPDMonitor(APDDetector):
    """Network-enabled APD monitor"""
    
    # Network functionality:
    - Client management
    - Rate limiting
    - Network configuration
    - Connection tracking
```

### 5. NetworkWebServer (Extended)
```python
class NetworkWebServer(WebServer):
    """Network-enabled web server"""
    
    # Network functionality:
    - CORS support
    - Network API endpoints
    - Client management
    - System information
```

## 🚀 Cara Penggunaan

### Local Mode
```bash
python main.py
```

### Network Mode
```bash
python network_main.py
```

## 🔧 Konfigurasi

### Settings (settings.json)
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

### Network Settings (network_config.json)
```json
{
  "network_settings": {
    "host": "0.0.0.0",
    "port": 5000,
    "max_connections": 50
  },
  "security": {
    "rate_limit": {
      "enabled": true,
      "requests_per_minute": 60
    }
  }
}
```

## 🎨 Keunggulan OOP

### 1. **Separation of Concerns**
- Setiap class memiliki tanggung jawab yang jelas
- Base class menyediakan common functionality
- Derived classes menambahkan specific functionality

### 2. **Code Reusability**
- BaseMonitor dapat digunakan untuk berbagai jenis monitor
- WebServer dapat digunakan dengan berbagai detector
- Network functionality dapat ditambahkan tanpa mengubah core logic

### 3. **Maintainability**
- Kode lebih mudah dipahami dan di-maintain
- Perubahan pada satu class tidak mempengaruhi class lain
- Testing lebih mudah dilakukan per class

### 4. **Extensibility**
- Mudah menambahkan fitur baru dengan inheritance
- Network functionality ditambahkan tanpa mengubah core
- Dapat menambahkan detector jenis lain dengan mudah

### 5. **Clean Architecture**
- Dependencies yang jelas antar class
- Interface yang konsisten
- Error handling yang terpusat

## 🔄 Data Flow

```
main.py/network_main.py
    ↓
APDDetector/NetworkAPDMonitor
    ↓
BaseMonitor (common functionality)
    ↓
WebServer/NetworkWebServer
    ↓
Flask Routes & Templates
```

## 🧪 Testing

Setiap class dapat ditest secara independen:

```python
# Test APDDetector
detector = APDDetector()
assert detector.start_camera() == True

# Test WebServer
server = WebServer(detector)
assert server.app is not None
```

## 📈 Performance

- **Memory**: Lebih efisien dengan proper object lifecycle
- **CPU**: Optimized dengan proper inheritance
- **Network**: Rate limiting dan connection management
- **Maintenance**: Lebih mudah dengan clear separation

## 🔮 Future Enhancements

Dengan OOP architecture, mudah untuk menambahkan:

1. **New Detector Types**: SafetyShoeDetector, GloveDetector
2. **New Server Types**: MobileServer, APIServer
3. **New Monitor Types**: RealTimeMonitor, BatchMonitor
4. **New Features**: Machine Learning, Analytics, Reporting

## 📝 Notes

- Semua file lama yang tidak diperlukan telah dihapus
- Kode lebih bersih dan maintainable
- Dokumentasi yang lengkap untuk setiap class
- Error handling yang robust
- Type hints untuk better IDE support
