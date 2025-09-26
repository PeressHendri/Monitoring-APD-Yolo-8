# 🌐 Network APD Monitoring System

## Overview
This is a network-enabled version of the APD (Alat Pelindung Diri) monitoring system that allows multiple devices on a local network to access and monitor safety equipment violations in real-time using YOLO object detection.

## 🚀 Quick Start

### Windows Users
1. Double-click `start_network_server.bat`
2. Wait for dependencies to install
3. Access the dashboard from any device on your network

### Linux/macOS Users
```bash
# Install dependencies
pip install -r requirements_network.txt

# Start the server
python start_network_server.py
```

## 📱 Access Methods

### From the Server Computer
- **Main Dashboard**: http://localhost:5000
- **Network Dashboard**: http://localhost:5000/network

### From Other Devices on the Network
- **Main Dashboard**: http://[SERVER_IP]:5000
- **Network Dashboard**: http://[SERVER_IP]:5000/network
- **Violation Monitor**: http://[SERVER_IP]:5000/violation_dashboard
- **API Status**: http://[SERVER_IP]:5000/api/network/status

## 🔧 Features

### Network Features
- ✅ **Multi-device Access**: Multiple devices can connect simultaneously
- ✅ **Real-time Streaming**: Live video feed with detection overlays
- ✅ **CORS Support**: Works with web browsers from any device
- ✅ **Rate Limiting**: Protection against abuse and overload
- ✅ **Network Discovery**: Easy server detection and connection
- ✅ **Client Management**: Monitor connected devices
- ✅ **System Monitoring**: CPU, memory, and network usage tracking

### Detection Features
- ✅ **Helmet Detection**: Detects safety helmets and violations
- ✅ **Safety Vest Detection**: Identifies safety vest usage
- ✅ **Chinstrap Detection**: Monitors helmet strap compliance
- ✅ **Real-time Alerts**: Audio and visual violation notifications
- ✅ **Statistics Tracking**: Comprehensive compliance metrics
- ✅ **Violation Logging**: Database storage with timestamps
- ✅ **Smart Frame Display**: Shows frames only when APD violations are detected
- ✅ **Compliance Confirmation**: Shows confirmation when everyone uses APD correctly
- ✅ **Violation Dashboard**: Dedicated interface for monitoring violations

## 📋 System Requirements

### Server Requirements
- **OS**: Windows 10/11, macOS, or Linux
- **Python**: 3.8 or higher
- **RAM**: 4GB minimum (8GB recommended)
- **Storage**: 2GB free space
- **Camera**: USB webcam or IP camera
- **Network**: Local network connection

### Client Requirements
- **Browser**: Modern web browser (Chrome, Firefox, Safari, Edge)
- **Device**: Smartphone, tablet, or computer
- **Network**: Connected to the same local network as server

## 🛠️ Installation

### Method 1: Automated Setup (Recommended)
```bash
# Windows
start_network_server.bat

# Linux/macOS
python start_network_server.py
```

### Method 2: Manual Setup
```bash
# 1. Install dependencies
pip install -r requirements_network.txt

# 2. Configure network settings (optional)
# Edit network_config.json

# 3. Start the server
python network_server.py
```

## ⚙️ Configuration

### Network Configuration (`network_config.json`)
```json
{
  "network_settings": {
    "host": "0.0.0.0",
    "port": 5000,
    "debug": false,
    "threaded": true,
    "allow_remote_access": true,
    "cors_enabled": true,
    "max_connections": 50
  },
  "security": {
    "enable_auth": false,
    "allowed_ips": [],
    "blocked_ips": [],
    "rate_limit": {
      "enabled": true,
      "requests_per_minute": 60
    }
  }
}
```

### Camera Configuration
- **Auto-detection**: Automatically finds available cameras
- **Manual selection**: Use web interface to select specific camera
- **IP cameras**: Support for RTSP/HTTP streams
- **Resolution**: Auto-detection with 640x480 fallback

## 📊 API Endpoints

### Network Endpoints
- `GET /api/network/status` - Enhanced status with network info
- `GET /api/network/system` - Detailed system metrics
- `GET /api/network/clients` - Connected client information
- `GET /api/network/discovery` - Server discovery information

### Detection Endpoints
- `GET /api/status` - Detection status and statistics
- `GET /api/start` - Start detection
- `GET /api/stop` - Stop detection
- `POST /api/set_camera` - Set camera source
- `POST /api/set_conf` - Set confidence threshold
- `GET /api/test_camera` - Test available cameras

### Utility Endpoints
- `GET /health` - Health check
- `GET /video_feed` - Video stream
- `GET /api/history` - Violation history

## 🔒 Security Features

### Network Security
- **Rate Limiting**: Configurable requests per minute per client
- **IP Filtering**: Whitelist/blacklist specific IP addresses
- **Connection Limits**: Maximum concurrent connections
- **CORS Protection**: Controlled cross-origin requests

### Data Security
- **Local Storage**: All data stays on your network
- **No External Dependencies**: Works offline
- **Encrypted Communication**: Consider HTTPS for production

## 🚨 Troubleshooting

### Common Issues

#### Cannot Access from Other Devices
**Problem**: Other devices cannot connect to the server
**Solutions**:
- Ensure all devices are on the same network
- Check firewall settings (port 5000)
- Verify server IP address
- Try accessing from the server computer first

#### Camera Not Working
**Problem**: Camera not detected or not working
**Solutions**:
- Check camera connection and permissions
- Try different camera index (0, 1, 2, etc.)
- Use the "Test Camera" feature in the web interface
- Ensure camera is not used by other applications

#### Slow Performance
**Problem**: System running slowly with multiple clients
**Solutions**:
- Reduce video quality in settings
- Limit number of concurrent connections
- Use more powerful hardware
- Check network bandwidth

#### Connection Drops
**Problem**: Clients losing connection
**Solutions**:
- Check network stability
- Increase rate limits if too restrictive
- Monitor server resources (CPU, memory)
- Verify network configuration

### Debug Mode
Enable debug mode for detailed logging:
```json
{
  "network_settings": {
    "debug": true
  }
}
```

## 📈 Performance Optimization

### Server Optimization
1. **Hardware**: Use powerful CPU and sufficient RAM
2. **Network**: Ensure stable, high-speed network connection
3. **Camera**: Use high-quality camera with good lighting
4. **Settings**: Optimize confidence thresholds and detection parameters

### Client Optimization
1. **Browser**: Use modern, updated browsers
2. **Device**: Ensure sufficient processing power
3. **Network**: Stable WiFi or Ethernet connection
4. **Display**: Optimize screen resolution and zoom

## 🔄 Maintenance

### Regular Tasks
- **Monitor Logs**: Check server console for errors
- **Resource Usage**: Monitor CPU and memory usage
- **Network Health**: Verify network connectivity
- **Database Cleanup**: Remove old violation records

### Updates
- **Dependencies**: Keep Python packages updated
- **Models**: Update YOLO models for better accuracy
- **Configuration**: Adjust settings based on usage patterns

## 📞 Support

### Getting Help
1. **Check Logs**: Review server console output
2. **Health Check**: Use `/health` endpoint
3. **Network Info**: Use `/api/network/system`
4. **Documentation**: Refer to setup guides

### Reporting Issues
Include the following information:
- Server logs and error messages
- Network configuration
- Client device information
- Steps to reproduce the problem

## 🎯 Best Practices

### Deployment
1. **Testing**: Test with multiple devices before production
2. **Backup**: Regular backup of configuration and data
3. **Monitoring**: Set up monitoring for server health
4. **Security**: Implement appropriate security measures

### Usage
1. **Training**: Train users on the system interface
2. **Documentation**: Maintain documentation for your setup
3. **Maintenance**: Regular system maintenance and updates
4. **Feedback**: Collect user feedback for improvements

## 📁 File Structure

```
Monitoring-APD-Yolo-8/
├── network_server.py              # Main network server
├── start_network_server.py        # Startup script
├── start_network_server.bat       # Windows batch file
├── network_config.json            # Network configuration
├── requirements_network.txt       # Network dependencies
├── NETWORK_SETUP.md              # Detailed setup guide
├── README_NETWORK.md             # This file
├── templates/
│   ├── index.html                # Main dashboard
│   └── network_dashboard.html    # Network dashboard
├── static/                       # Static files
├── web_monitor.py                # Original server
└── ... (other original files)
```

## 🚀 Quick Commands

```bash
# Start network server
python start_network_server.py

# Check server status
curl http://localhost:5000/health

# Get network information
curl http://localhost:5000/api/network/discovery

# Test camera
curl http://localhost:5000/api/test_camera
```

---

## 🎉 Success!

Your network-enabled APD monitoring system is now ready! Multiple devices can connect and monitor safety equipment violations in real-time.

**Happy Monitoring! 🛡️**
