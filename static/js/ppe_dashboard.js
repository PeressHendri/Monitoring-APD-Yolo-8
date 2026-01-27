class PPEDashboard {
    constructor() {
        this.isDetecting = false;
        this.sessionId = this.generateSessionId();
        this.frameCount = 0;
        this.violationCount = 0;
        this.startTime = Date.now();
        this.updateInterval = null;
        this.violationChart = null;
        this.alarmActive = false;
        this.lastViolationTime = null;
        this.alarmLastPlayedTs = 0; 
        this.alarmAudio = new Audio('/static/alarm.wav');
        this.alarmAudio.preload = 'auto';
        this.alarmAudio.volume = 1.0;
        
        this.initializeElements();
        this._notificationLastShownAt = 0;
        this._notificationKeyToLastTs = {};
        this.bindEvents();
        this.startStatusUpdates();
        this.autoStartVideo();
    }

    generateSessionId() {
        return 'PPE_' + Date.now().toString(36).toUpperCase();
    }

    initializeElements() {
        this.elements = {
            videoFeed: document.getElementById('video-feed'),
            noVideo: document.getElementById('no-video'),
            videoLoading: document.getElementById('video-loading'),
            detectionStatus: document.getElementById('detection-status'),
            helmetCount: document.getElementById('helmet-count'),
            vestCount: document.getElementById('vest-count'),
            noHelmetCount: document.getElementById('no-helmet-count'),
            noVestCount: document.getElementById('no-vest-count'),
            systemStatus: document.getElementById('system-status')
        };
    }

    bindEvents() {
        // Confidence slider
        const confidenceSlider = document.getElementById('confidence-slider');
        if (confidenceSlider) {
            confidenceSlider.addEventListener('input', (e) => {
                document.getElementById('confidence-value').textContent = e.target.value;
            });
            
            confidenceSlider.addEventListener('change', (e) => {
                this.setConfidence(e.target.value);
            });
        }

        // Camera settings
        const cameraTypeSelect = document.getElementById('camera-type');
        const cameraSourceInput = document.getElementById('camera-source');
        const applyCameraBtn = document.getElementById('apply-camera');
        
        if (cameraTypeSelect && cameraSourceInput && applyCameraBtn) {
            // Update placeholder based on camera type
            cameraTypeSelect.addEventListener('change', (e) => {
                const type = e.target.value;
                if (type === 'webcam') {
                    cameraSourceInput.placeholder = '0, 1, 2... (index webcam)';
                } else if (type === 'rtsp') {
                    cameraSourceInput.placeholder = 'rtsp://username:password@ip:port/stream';
                } else if (type === 'http') {
                    cameraSourceInput.placeholder = 'http://ip:port/video';
                }
            });
            
            // Apply camera settings
            applyCameraBtn.addEventListener('click', () => {
                this.applyCameraSettings();
            });
        }

        // Global audio unlock on first user gesture
        const unlockOnce = () => { try { this.unlockAudio(); } catch (_) {} document.removeEventListener('click', unlockOnce, true); document.removeEventListener('touchstart', unlockOnce, true); };
        document.addEventListener('click', unlockOnce, true);
        document.addEventListener('touchstart', unlockOnce, true);
    }


    async refreshStats() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            
            this.updateStats(data);
        } catch (error) {
            console.error('Failed to refresh stats:', error);
        }
    }

    async setConfidence(value) {
        try {
            const response = await fetch('/api/set_conf', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ conf_threshold: parseFloat(value) })
            });
            
            const data = await response.json();
            if (data.status === 'success') {
                this.showNotification(`Ambang kepercayaan disetel ke ${value}`, 'success');
            } else {
                this.showNotification('Gagal menyetel ambang kepercayaan', 'danger');
            }
        } catch (error) {
            this.showNotification('Gagal menyetel ambang kepercayaan: ' + error.message, 'danger');
        }
    }



    updateStats(data) {
        // Update detection counts
        if (this.elements.helmetCount) {
            this.elements.helmetCount.textContent = data.helmet_count || 0;
        }
        
        if (this.elements.vestCount) {
            this.elements.vestCount.textContent = data.vest_count || 0;
        }
        
        if (this.elements.noHelmetCount) {
            this.elements.noHelmetCount.textContent = data.no_helmet_count || 0;
        }
        
        if (this.elements.noVestCount) {
            this.elements.noVestCount.textContent = data.no_vest_count || 0;
        }
        
        // Update system status
        if (data.is_running) {
            this.elements.systemStatus.innerHTML = '<i class="fas fa-circle text-success me-1"></i>Sistem Online';
            this.updateDetectionStatus('Aktif', 'success');
        } else {
            this.elements.systemStatus.innerHTML = '<i class="fas fa-circle text-danger me-1"></i>Sistem Offline';
            this.updateDetectionStatus('Nonaktif', 'secondary');
        }
        
        // Check for violations and trigger alarm
        if ((data.no_helmet_count|0) > 0 || (data.no_vest_count|0) > 0 || (data.strap_not_ok_count|0) > 0 || (data.total_violations_current|0) > 0) {
            this.triggerAlarm(data);
        } else {
            this.stopAlarm();
        }
    }


    triggerAlarm(data) {
        if (!this.alarmActive) {
            this.alarmActive = true;
        }
        // While violation persists, attempt to play sound on a throttle
        this.playAlarmSound();
    }

    stopAlarm() {
        if (this.alarmActive) {
            this.alarmActive = false;
            try { this.elements.violationsDetected && this.elements.violationsDetected.classList.remove('alarm-active'); } catch(_) {}
            // Ensure any playing audio is stopped immediately
            try {
                if (this.alarmAudio) {
                    this.alarmAudio.pause();
                    this.alarmAudio.currentTime = 0;
                }
            } catch (_) {}
        }
    }

    unlockAudio() {
        if (this._audioUnlocked || !this.alarmAudio) return;
        try {
            const prevVol = this.alarmAudio.volume || 1.0;
            this.alarmAudio.volume = 0.0;
            const p = this.alarmAudio.play();
            if (p && typeof p.then === 'function') {
                p.then(() => {
                    try { this.alarmAudio.pause(); this.alarmAudio.currentTime = 0; } catch (_) {}
                    this.alarmAudio.volume = prevVol;
                    this._audioUnlocked = true;
                }).catch(() => { this.alarmAudio.volume = prevVol; });
            } else {
                try { this.alarmAudio.pause(); this.alarmAudio.currentTime = 0; } catch (_) {}
                this.alarmAudio.volume = prevVol;
                this._audioUnlocked = true;
            }
        } catch (_) {}
    }

    playAlarmSound() {
        try {
            const now = Date.now();
            // throttle: play at most once every 3000 ms
            if (now - (this.alarmLastPlayedTs || 0) < 3000) return;
            this.alarmLastPlayedTs = now;

            // stop any previous audio
            if (this.alarmAudio && !this.alarmAudio.ended) {
                try { this.alarmAudio.pause(); this.alarmAudio.currentTime = 0; } catch (_) {}
            }

            // create/play
            if (!this.alarmAudio) {
                this.alarmAudio = new Audio('/static/alarm.wav');
                this.alarmAudio.preload = 'auto';
                this.alarmAudio.volume = 1.0;
            }
            try { this.alarmAudio.currentTime = 0; } catch (_) {}
            this.alarmAudio.play().catch(e => console.log('Audio play failed:', e));

            // force stop after 3 seconds
            setTimeout(() => {
                if (this.alarmAudio) {
                    try { this.alarmAudio.pause(); this.alarmAudio.currentTime = 0; } catch (_) {}
                }
            }, 3000);
        } catch (error) {
            console.log('Audio not available:', error);
        }
    }

    showVisualAlarm(violationTypes) {
        // Disabled visual overlay per requirement
        return;
    }

    hideVisualAlarm() {
        const alarmOverlay = document.getElementById('alarm-overlay');
        if (alarmOverlay) {
            alarmOverlay.remove();
        }
    }




    // Auto start video feed when page loads
    autoStartVideo() {
        this.retryDelayMs = 1000; // start 1s
        this.maxRetryDelayMs = 15000; // max 15s
        this.startVideoStream();
    }

    startVideoStream() {
        // Show loading overlay
        if (this.elements.videoLoading) this.elements.videoLoading.style.display = 'flex';
        this.elements.noVideo.style.display = 'none';
        this.elements.videoFeed.style.display = 'block';
        this.elements.videoFeed.src = '/video_feed?t=' + Date.now();
    }

    updateDetectionStatus(status, type) {
        this.elements.detectionStatus.innerHTML = `<span class="badge bg-${type}">${status}</span>`;
    }

    startStatusUpdates() {
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
        }
        
        this.updateInterval = setInterval(() => {
            this.refreshStats();
            this.updateUptime();
        }, 1500);
    }

    updateUptime() {
        const uptime = Date.now() - this.startTime;
        const hours = Math.floor(uptime / 3600000);
        const minutes = Math.floor((uptime % 3600000) / 60000);
        const seconds = Math.floor((uptime % 60000) / 1000);
        
        this.elements.systemUptime.textContent = 
            `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
    }


    showLoading(element) {
        element.disabled = true;
        const originalText = element.innerHTML;
        element.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Loading...';
        element.dataset.originalText = originalText;
    }

    hideLoading(element) {
        element.disabled = false;
        element.innerHTML = element.dataset.originalText || element.innerHTML;
    }

    showNotification(message, type = 'info') {
        // Throttle notifications to avoid spamming the UI
        try {
            const now = Date.now();
            const minIntervalMs = 2500; // global throttle between any notifications
            if (now - (this._notificationLastShownAt || 0) < minIntervalMs) {
                return;
            }

            // Per-message throttle (avoid repeating same text too often)
            const key = `${type}|${typeof message === 'string' ? message : JSON.stringify(message)}`;
            const lastTs = this._notificationKeyToLastTs[key] || 0;
            const perMessageIntervalMs = 8000;
            if (now - lastTs < perMessageIntervalMs) {
                return;
            }
            this._notificationKeyToLastTs[key] = now;
            this._notificationLastShownAt = now;
        } catch (_) {}
        try { console.log(`[${type}]`, message); } catch (_) {}
        try {
            const container = document.getElementById('notifications');
            if (!container) return;

            const alert = document.createElement('div');
            alert.className = `alert alert-${type}`;
            alert.role = 'alert';
            alert.style.margin = '0';
            alert.style.minWidth = '260px';
            alert.innerHTML = typeof message === 'string' ? message : String(message);

            // Keep container tidy: remove older alerts if more than 2
            try {
                const existing = container.querySelectorAll('.alert');
                if (existing.length >= 2) {
                    existing[0].remove();
                }
            } catch (_) {}

            container.appendChild(alert);

            // Auto dismiss after 3 seconds
            setTimeout(() => {
                try { alert.remove(); } catch (_) {}
            }, 3000);
        } catch (_) {}
    }


    async applyCameraSettings() {
        try {
            const cameraType = document.getElementById('camera-type').value;
            const cameraSource = document.getElementById('camera-source').value;
            
            if (!cameraSource.trim()) {
                this.showNotification('Masukkan sumber kamera!', 'warning');
                return;
            }
            
            this.showLoading(document.getElementById('apply-camera'));
            
            const response = await fetch('/api/set_camera', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    camera_type: cameraType,
                    camera_source: cameraSource
                })
            });
            
            const data = await response.json();
            
            if (data.status === 'success') {
                this.showNotification(`Camera berhasil diubah ke ${cameraType}: ${cameraSource}`, 'success');
                // Refresh video feed
                setTimeout(() => {
                    this.elements.videoFeed.src = '/video_feed?t=' + Date.now();
                }, 1000);
            } else {
                throw new Error(data.message || 'Failed to change camera');
            }
        } catch (error) {
            this.showNotification('Gagal mengubah camera: ' + error.message, 'danger');
        } finally {
            this.hideLoading(document.getElementById('apply-camera'));
        }
    }

}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.ppeDashboard = new PPEDashboard();
    
    // Handle video feed errors with exponential backoff
    const video = document.getElementById('video-feed');
    video.addEventListener('error', () => {
        console.log('Video feed error, scheduling retry...');
        try {
            const dash = window.ppeDashboard;
            dash.elements.videoFeed.src = '';
            dash.elements.noVideo.style.display = 'block';
            if (dash.elements.videoLoading) dash.elements.videoLoading.style.display = 'flex';
            // Backoff
            dash.retryDelayMs = Math.min((dash.retryDelayMs || 1000) * 2, dash.maxRetryDelayMs || 15000);
            setTimeout(() => {
                dash.startVideoStream();
            }, dash.retryDelayMs);
        } catch (e) {
            setTimeout(() => {
                video.src = '/video_feed?t=' + Date.now();
            }, 4000);
        }
    });

    // Handle video feed load
    video.addEventListener('load', () => {
        console.log('Video feed loaded successfully');
        const dash = window.ppeDashboard;
        dash.retryDelayMs = 1000; // reset backoff
        video.style.display = 'block';
        document.getElementById('no-video').style.display = 'none';
        const loader = document.getElementById('video-loading');
        if (loader) loader.style.display = 'none';
    });
});

// Handle page visibility changes
document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
        // Page is hidden, reduce update frequency
        if (window.ppeDashboard.updateInterval) {
            clearInterval(window.ppeDashboard.updateInterval);
            window.ppeDashboard.updateInterval = setInterval(() => {
                window.ppeDashboard.refreshStats();
            }, 5000);
        }
    } else {
        // Page is visible, resume normal updates
        window.ppeDashboard.startStatusUpdates();
    }
});





