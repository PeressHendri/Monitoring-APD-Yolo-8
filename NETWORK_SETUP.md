# 🌐 Network Setup Guide - APD Monitoring System

## Overview
This guide will help you set up the APD (Alat Pelindung Diri) monitoring system for local network access, allowing multiple devices to connect and monitor safety equipment violations in real-time.

## 📋 Prerequisites

### System Requirements
- **Operating System**: Windows 10/11, macOS, or Linux
- **Python**: 3.8 or higher
- **RAM**: Minimum 4GB (8GB recommended)
- **Storage**: 2GB free space
- **Network**: Local network connection (WiFi or Ethernet)

### Hardware Requirements
- **Camera**: USB webcam or IP camera
- **Computer**: For running the server
- **Client Devices**: Smartphones, tablets, or other computers for monitoring

## 🚀 Quick Start

### Step 1: Install Dependencies
```bash
# Install network-specific requirements
pip install -r requirements_network.txt

# Or install individual packages
pip install flask-cors psutil
```

### Step 2: Configure Network Settings
The system uses `network_config.json` for configuration. Default settings:
- **Host**: 0.0.0.0 (allows connections from any IP)
- **Port**: 5000
- **CORS**: Enabled for cross-origin requests
- **Rate Limiting**: 60 requests per minute per client

### Step 3: Start the Network Server
```bash
# Start the network-enabled server
python network_server.py
```

### Step 4: Access from Other Devices
Once the server is running, you can access it from any device on the same network:

**Main Dashboard**: `http://[SERVER_IP]:5000`
**Network Dashboard**: `http://[SERVER_IP]:5000/network`
**API Status**: `http://[SERVER_IP]:5000/api/network/status`

## 🔧 Configuration Options

### Network Configuration (`network_config.json`)
```json
{
  "network_settings": {
    "host": "0.0.0.0",           // Server binding address
    "port": 5000,                // Server port
    "debug": false,              // Debug mode
    "threaded": true,            // Enable threading
    "allow_remote_access": true, // Allow remote connections
    "cors_enabled": true,        // Enable CORS
    "max_connections": 50        // Maximum concurrent connections
  },
  "security": {
    "enable_auth": false,        // Enable authentication
    "allowed_ips": [],           // Whitelist specific IPs
    "blocked_ips": [],          // Blacklist specific IPs
    "rate_limit": {
      "enabled": true,           // Enable rate limiting
      "requests_per_minute": 60  // Rate limit per client
    }
  }
}
```

### Camera Configuration
- **Auto-detect**: The system automatically detects available cameras
- **Manual selection**: Use the web interface to select specific camera
- **IP Cameras**: Support for RTSP/HTTP camera streams
- **Resolution**: Automatic detection with fallback to 640x480

## 📱 Client Access Methods

### 1. Web Browser Access
- **Desktop**: Chrome, Firefox, Safari, Edge
- **Mobile**: Mobile browsers (iOS Safari, Chrome Mobile)
- **Tablet**: iPad, Android tablets

### 2. API Access
The system provides RESTful APIs for integration:
- **Status**: `GET /api/network/status`
- **System Info**: `GET /api/network/system`
- **Client List**: `GET /api/network/clients`
- **Discovery**: `GET /api/network/discovery`

### 3. Mobile App Integration
Use the API endpoints to create custom mobile applications.

## 🔒 Security Considerations

### Network Security
1. **Firewall**: Ensure port 5000 is open on your local network
2. **Access Control**: Consider using IP whitelisting for restricted access
3. **Rate Limiting**: Built-in protection against abuse
4. **HTTPS**: For production use, consider SSL/TLS encryption

### Security Features
- **Rate Limiting**: Prevents abuse with configurable limits
- **IP Filtering**: Whitelist/blacklist specific IP addresses
- **Connection Limits**: Maximum concurrent connections
- **CORS Protection**: Controlled cross-origin requests

## 🌍 Network Discovery

### Finding the Server IP
The server automatically detects and displays its IP address. You can also find it manually:

**Windows:**
```cmd
ipconfig
```

**macOS/Linux:**
```bash
ifconfig
# or
ip addr show
```

### Network Requirements
- **Same Subnet**: All devices must be on the same local network
- **Port Access**: Port 5000 must be accessible
- **Firewall**: Ensure firewall allows connections on port 5000

## 📊 Monitoring Features

### Real-time Monitoring
- **Live Video Stream**: Real-time camera feed
- **Violation Detection**: Automatic APD violation detection
- **Multi-device Access**: Multiple clients can monitor simultaneously
- **Statistics**: Real-time statistics and compliance rates

### Dashboard Features
- **Network Status**: Server and client information
- **System Resources**: CPU, memory, and network usage
- **Connection Management**: Active client monitoring
- **Performance Metrics**: FPS, inference time, and system health

## 🛠️ Troubleshooting

### Common Issues

#### 1. Cannot Access from Other Devices
**Problem**: Other devices cannot connect to the server
**Solutions**:
- Check if devices are on the same network
- Verify firewall settings
- Ensure port 5000 is not blocked
- Check server IP address

#### 2. Camera Not Working
**Problem**: Camera not detected or not working
**Solutions**:
- Check camera connection
- Try different camera index (0, 1, 2, etc.)
- Use the "Test Camera" feature in the web interface
- Check camera permissions

#### 3. Slow Performance
**Problem**: System running slowly with multiple clients
**Solutions**:
- Reduce video quality in settings
- Limit number of concurrent connections
- Use more powerful hardware
- Check network bandwidth

#### 4. Connection Drops
**Problem**: Clients losing connection
**Solutions**:
- Check network stability
- Increase rate limits if too restrictive
- Check server resources (CPU, memory)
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

## 🔄 Updates and Maintenance

### Regular Maintenance
- **Logs**: Monitor server logs for errors
- **Resources**: Check CPU and memory usage
- **Network**: Verify network connectivity
- **Database**: Clean up old violation records

### Updates
- **Dependencies**: Keep Python packages updated
- **Models**: Update YOLO models for better accuracy
- **Configuration**: Adjust settings based on usage patterns

## 📞 Support

### Getting Help
1. **Logs**: Check server console output for errors
2. **Health Check**: Use `/health` endpoint to verify system status
3. **Network Info**: Use `/api/network/system` for detailed system information
4. **Documentation**: Refer to this guide and API documentation

### Reporting Issues
When reporting issues, include:
- Server logs and error messages
- Network configuration
- Client device information
- Steps to reproduce the problem

## 🎯 Best Practices

### Deployment
1. **Testing**: Test with multiple devices before production use
2. **Backup**: Regular backup of configuration and data
3. **Monitoring**: Set up monitoring for server health
4. **Security**: Implement appropriate security measures

### Usage
1. **Training**: Train users on the system interface
2. **Documentation**: Maintain documentation for your specific setup
3. **Maintenance**: Regular system maintenance and updates
4. **Feedback**: Collect user feedback for improvements

---

## 🚀 Quick Commands

```bash
# Start the network server
python network_server.py

# Check server status
curl http://localhost:5000/health

# Get network information
curl http://localhost:5000/api/network/discovery

# Test camera
curl http://localhost:5000/api/test_camera
```

**Happy Monitoring! 🎉**
