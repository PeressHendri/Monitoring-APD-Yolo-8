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
        this.initializeChart();
        this.autoStartVideo();
    }

    generateSessionId() {
        return 'PPE_' + Date.now().toString(36).toUpperCase();
    }

    initializeElements() {
        this.elements = {
            startBtn: document.getElementById('start-detection'),
            stopBtn: document.getElementById('stop-detection'),
            captureBtn: document.getElementById('capture-image'),
            refreshBtn: document.getElementById('refresh-stats'),
            videoFeed: document.getElementById('video-feed'),
            noVideo: document.getElementById('no-video'),
            videoLoading: document.getElementById('video-loading'),
            sessionId: document.getElementById('session-id'),
            frameCount: document.getElementById('frame-count'),
            violationsDetected: document.getElementById('violations-detected'),
            fps: document.getElementById('fps'),
            detectionStatus: document.getElementById('detection-status'),
            totalViolations: document.getElementById('total-violations'),
            todayViolations: document.getElementById('today-violations'),
            activeSessions: document.getElementById('active-sessions'),
            systemUptime: document.getElementById('system-uptime'),
            violationsList: document.getElementById('violations-list'),
            refreshViolations: document.getElementById('refresh-violations'),
            violationChart: document.getElementById('violation-chart'),
            systemStatus: document.getElementById('system-status'),
            // Network merged elements
            serverIp: document.getElementById('server-ip'),
            serverName: document.getElementById('server-name'),
            serverPort: document.getElementById('server-port'),
            serverUptime: document.getElementById('server-uptime'),
            serverVersion: document.getElementById('server-version'),
            serverStatusBadge: document.getElementById('server-status'),
            clientsList: document.getElementById('clients-list'),
            refreshClientsBtn: document.getElementById('refresh-clients')
        };
    }

    bindEvents() {
        this.elements.startBtn.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.startDetection(); });
        this.elements.stopBtn.addEventListener('click', () => this.stopDetection());
        this.elements.captureBtn.addEventListener('click', () => this.captureImage());
        this.elements.refreshBtn.addEventListener('click', () => this.refreshStats());
        if (this.elements.refreshViolations) {
            this.elements.refreshViolations.addEventListener('click', () => this.loadViolations());
        }
        
        // Test camera button
        const testCameraBtn = document.getElementById('test-camera');
        if (testCameraBtn) {
            testCameraBtn.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.testCamera(); });
        }
        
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
        
        // Export buttons
        const btnExportCsv = document.getElementById('export-csv');
        if (btnExportCsv) btnExportCsv.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.exportToCSV(); });
        const btnExportExcel = document.getElementById('export-excel');
        if (btnExportExcel) btnExportExcel.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.exportToExcel(); });
        const btnExportPdf = document.getElementById('export-pdf');
        if (btnExportPdf) btnExportPdf.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.exportToPDF(); });
        const btnReport = document.getElementById('generate-report');
        if (btnReport) btnReport.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.generateStatisticsReport(); });
        const btnCleanup = document.getElementById('cleanup-data');
        if (btnCleanup) btnCleanup.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.cleanupData(); });
        const btnSysInfo = document.getElementById('system-info');
        if (btnSysInfo) btnSysInfo.addEventListener('click', () => { try{this.unlockAudio();}catch(_){} this.showSystemInfo(); });

        // Network merged events
        if (this.elements.refreshClientsBtn) {
            this.elements.refreshClientsBtn.addEventListener('click', () => this.refreshClients());
        }

        // Test alarm button
        try {
            const testAlarmBtn = document.getElementById('test-alarm');
            if (testAlarmBtn) {
                testAlarmBtn.addEventListener('click', () => {
                    try { this.unlockAudio(); } catch (_) {}
                    this.playAlarmSound();
                });
            }
        } catch (_) {}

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

    async startDetection() {
        try {
            this.showLoading(this.elements.startBtn);
            
            const response = await fetch('/api/start');
            const data = await response.json();
            
            if (data.status === 'success') {
                this.isDetecting = true;
                this.updateButtonStates();
                this.showVideoFeed();
                this.startStatusUpdates();
            this.showNotification('Deteksi berhasil dimulai!', 'success');
            this.updateDetectionStatus('Aktif', 'success');
            } else {
                throw new Error(data.message || 'Failed to start detection');
            }
        } catch (error) {
            this.showNotification('Gagal memulai deteksi: ' + error.message, 'danger');
            this.updateDetectionStatus('Kesalahan', 'danger');
        } finally {
            this.hideLoading(this.elements.startBtn);
        }
    }

    async stopDetection() {
        try {
            this.showLoading(this.elements.stopBtn);
            
            const response = await fetch('/api/stop');
            const data = await response.json();
            
            if (data.status === 'success') {
                this.isDetecting = false;
                this.updateButtonStates();
                this.hideVideoFeed();
            this.showNotification('Deteksi berhasil dihentikan!', 'info');
            this.updateDetectionStatus('Nonaktif', 'secondary');
            } else {
                throw new Error(data.message || 'Failed to stop detection');
            }
        } catch (error) {
            this.showNotification('Gagal menghentikan deteksi: ' + error.message, 'danger');
        } finally {
            this.hideLoading(this.elements.stopBtn);
        }
    }

    async captureImage() {
        if (!this.isDetecting) {
            this.showNotification('Silakan mulai deteksi terlebih dahulu!', 'warning');
            return;
        }

        try {
            // Simulate image capture
            const canvas = document.createElement('canvas');
            const ctx = canvas.getContext('2d');
            canvas.width = this.elements.videoFeed.videoWidth || 640;
            canvas.height = this.elements.videoFeed.videoHeight || 480;
            
            ctx.drawImage(this.elements.videoFeed, 0, 0);
            const imageData = canvas.toDataURL('image/jpeg');
            
            // Show captured image in modal
            document.getElementById('captured-image').src = imageData;
            const modal = new bootstrap.Modal(document.getElementById('imageModal'));
            modal.show();
            
            this.showNotification('Gambar berhasil ditangkap!', 'success');
        } catch (error) {
            this.showNotification('Gagal menangkap gambar: ' + error.message, 'danger');
        }
    }

    async refreshStats() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            
            this.updateStats(data);
            this.showNotification('Statistik diperbarui!', 'success');
        } catch (error) {
            this.showNotification('Gagal memperbarui statistik: ' + error.message, 'danger');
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

    async testCamera() {
        try {
            this.showLoading(document.getElementById('test-camera'));
            
            const response = await fetch('/api/test_camera');
            const data = await response.json();
            
            if (data.status === 'success') {
                let message = `Ditemukan ${data.total_found} kamera:\n`;
                data.available_cameras.forEach(cam => {
                    message += `• Kamera ${cam.index}: ${cam.resolution}\n`;
                });
                
                if (data.total_found === 0) {
                    message = 'Tidak ada kamera ditemukan! Mohon periksa:\n• Kamera tersambung\n• Kamera tidak dipakai aplikasi lain\n• Driver kamera terpasang';
                }
                
                this.showNotification(message, data.total_found > 0 ? 'success' : 'warning');
            } else {
                this.showNotification('Gagal menguji kamera', 'danger');
            }
        } catch (error) {
            this.showNotification('Gagal menguji kamera: ' + error.message, 'danger');
        } finally {
            this.hideLoading(document.getElementById('test-camera'));
        }
    }

    async loadViolations() {
        // Skip if container not present on this page
        if (!this.elements.violationsList) return;
        try {
            const response = await fetch('/api/history');
            const data = await response.json();
            
            if (data.status === 'success') {
                this.displayViolations(data.history);
                this.updateViolationChart(data.history);
            }
        } catch (error) {
            console.error('Failed to load violations:', error);
        }
    }

    updateStats(data) {
        this.elements.totalViolations.textContent = data.total_violations || 0;
        this.elements.todayViolations.textContent = this.getTodayViolations(data);
        this.elements.activeSessions.textContent = data.is_running ? '1' : '0';
        if (this.elements.fps) {
            this.elements.fps.textContent = `${data.fps || 0} FPS`;
        }
        if (this.elements.violationsDetected) {
            this.elements.violationsDetected.textContent = data.total_violations || 0;
        }
        
        // Update compliance rate if element exists
        const complianceRateEl = document.getElementById('complianceRate');
        if (complianceRateEl) {
            complianceRateEl.textContent = `${data.compliance_rate || 0}%`;
        }
        
        // Update total workers if element exists
        const totalWorkersEl = document.getElementById('totalWorkers');
        if (totalWorkersEl) {
            totalWorkersEl.textContent = data.total_workers || 0;
        }
        
        // Update webcam status if element exists
        const webcamStatusEl = document.getElementById('webcamStatus');
        if (webcamStatusEl) {
            webcamStatusEl.textContent = data.is_running ? 'Online' : 'Offline';
        }
        
        // Update detection counts
        const helmetCountEl = document.getElementById('helmet-count');
        if (helmetCountEl) {
            helmetCountEl.textContent = data.helmet_count || 0;
        }
        
        const vestCountEl = document.getElementById('vest-count');
        if (vestCountEl) {
            vestCountEl.textContent = data.vest_count || 0;
        }
        
        const noHelmetCountEl = document.getElementById('no-helmet-count');
        if (noHelmetCountEl) {
            noHelmetCountEl.textContent = data.no_helmet_count || 0;
        }
        
        const noVestCountEl = document.getElementById('no-vest-count');
        if (noVestCountEl) {
            noVestCountEl.textContent = data.no_vest_count || 0;
        }
        
        // Update additional stats
        const totalPpeItemsEl = document.getElementById('total-ppe-items');
        if (totalPpeItemsEl) {
            totalPpeItemsEl.textContent = data.total_ppe_items || 0;
        }
        
        const totalViolationsCurrentEl = document.getElementById('total-violations-current');
        if (totalViolationsCurrentEl) {
            totalViolationsCurrentEl.textContent = data.total_violations_current || 0;
        }
        
        const helmetComplianceRateEl = document.getElementById('helmet-compliance-rate');
        if (helmetComplianceRateEl) {
            helmetComplianceRateEl.textContent = `${data.helmet_compliance_rate || 0}%`;
        }
        
        const vestComplianceRateEl = document.getElementById('vest-compliance-rate');
        if (vestComplianceRateEl) {
            vestComplianceRateEl.textContent = `${data.vest_compliance_rate || 0}%`;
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

    getTodayViolations(data) {
        const today = new Date().toISOString().split('T')[0];
        // This would need to be calculated from the actual violation data
            return Math.floor(Math.random() * 10); // Placeholder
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

    displayViolations(violations) {
        const container = this.elements.violationsList;
        if (!container) return;
        
        if (violations.length === 0) {
            container.innerHTML = `
                <div class="text-center text-muted py-4">
                    <i class="fas fa-inbox fa-2x mb-2"></i>
                    <p>No violations detected yet</p>
                </div>
            `;
            return;
        }

        const violationsHtml = violations.slice(0, 10).map(violation => {
            const timeAgo = this.getTimeAgo(violation.timestamp);
            const violationType = this.getViolationType(violation.violation_type);
            const confidence = Math.round(violation.confidence * 100);
            
            return `
                <div class="violation-item">
                    <div class="violation-icon ${violationType.class}">
                        <i class="fas ${violationType.icon}"></i>
                    </div>
                    <div class="violation-details">
                        <h6>${violation.person_id}</h6>
                        <p>${violation.violation_type}</p>
                        <small class="text-muted">Confidence: ${confidence}%</small>
                    </div>
                    <div class="violation-time">
                        <div>${timeAgo}</div>
                        <small class="text-muted">${new Date(violation.timestamp).toLocaleTimeString()}</small>
                    </div>
                </div>
            `;
        }).join('');

        container.innerHTML = violationsHtml;
    }

    getViolationType(type) {
        if (type.includes('Helmet') && type.includes('Vest')) {
            return { class: 'both', icon: 'fa-exclamation-triangle' };
        } else if (type.includes('Helmet')) {
            return { class: 'helmet', icon: 'fa-hard-hat' };
        } else if (type.includes('Vest')) {
            return { class: 'vest', icon: 'fa-vest' };
        }
        return { class: 'helmet', icon: 'fa-exclamation-triangle' };
    }

    getTimeAgo(timestamp) {
        const now = new Date();
        const time = new Date(timestamp);
        const diffMs = now - time;
        const diffMins = Math.floor(diffMs / 60000);
        const diffHours = Math.floor(diffMins / 60);
        const diffDays = Math.floor(diffHours / 24);
        
        if (diffMins < 1) return 'Baru saja';
        if (diffMins < 60) return `${diffMins}m lalu`;
        if (diffHours < 24) return `${diffHours}j lalu`;
        return `${diffDays}h lalu`;
    }

    updateViolationChart(violations) {
        const chartContainer = document.getElementById('violation-chart-container');
        const noDataContainer = document.getElementById('no-violation-data');
        
        if (!violations || violations.length === 0) {
            if (chartContainer) chartContainer.style.display = 'none';
            if (noDataContainer) noDataContainer.style.display = 'block';
            return;
        }

        if (chartContainer) chartContainer.style.display = 'block';
        if (noDataContainer) noDataContainer.style.display = 'none';

        const types = {};
        violations.forEach(v => {
            types[v.violation_type] = (types[v.violation_type] || 0) + 1;
        });

        const ctx = document.getElementById('violation-chart').getContext('2d');
        
        if (window.violationChartInstance) {
            window.violationChartInstance.destroy();
        }

        window.violationChartInstance = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: Object.keys(types),
                datasets: [{
                    data: Object.values(types),
                    backgroundColor: [
                        '#ef4444',
                        '#f59e0b',
                        '#10b981',
                        '#3b82f6',
                        '#8b5cf6'
                    ],
                    borderWidth: 2,
                    borderColor: '#fff'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            padding: 20,
                            usePointStyle: true
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                const label = context.label || '';
                                const value = context.parsed;
                                const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                const percentage = total > 0 ? Math.round((value / total) * 100) : 0;
                                return `${label}: ${value} (${percentage}%)`;
                            }
                        }
                    }
                }
            }
        });
    }

    initializeChart() {
        // Chart will be initialized when violations are loaded
    }

    updateButtonStates() {
        this.elements.startBtn.disabled = this.isDetecting;
        this.elements.stopBtn.disabled = !this.isDetecting;
        this.elements.captureBtn.disabled = !this.isDetecting;
    }

    showVideoFeed() {
        this.elements.videoFeed.style.display = 'block';
        this.elements.noVideo.style.display = 'none';
        this.elements.videoFeed.src = '/video_feed?t=' + Date.now();
    }

    hideVideoFeed() {
        this.elements.videoFeed.style.display = 'none';
        this.elements.noVideo.style.display = 'block';
        this.elements.videoFeed.src = '';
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
        // Network info lebih jarang agar ringan
        if (this._netInterval) clearInterval(this._netInterval);
        this._netInterval = setInterval(() => {
            this.refreshNetworkInfo();
        }, 5000);
    }

    updateUptime() {
        const uptime = Date.now() - this.startTime;
        const hours = Math.floor(uptime / 3600000);
        const minutes = Math.floor((uptime % 3600000) / 60000);
        const seconds = Math.floor((uptime % 60000) / 1000);
        
        this.elements.systemUptime.textContent = 
            `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
    }

    async refreshNetworkInfo() {
        try {
            const statusFetch = this.elements.serverIp ? fetch('/api/network/status') : null;
            const clientsFetch = this.elements.clientsList ? fetch('/api/network/clients') : null;
            const [statusRes, clientsRes] = await Promise.all([
                statusFetch,
                clientsFetch
            ]);

            if (statusRes) {
                const data = await statusRes.json();
                if (this.elements.serverIp) this.elements.serverIp.textContent = data.server_ip || '-';
                if (this.elements.serverName) this.elements.serverName.textContent = data.server_name || 'APD Server';
                if (this.elements.serverPort) this.elements.serverPort.textContent = '5000';
                if (this.elements.serverUptime) this.elements.serverUptime.textContent = data.uptime || '00:00:00';
                if (this.elements.serverVersion) this.elements.serverVersion.textContent = data.version || '-';
                if (this.elements.serverStatusBadge) this.elements.serverStatusBadge.innerHTML = data.is_running ? '<span class="badge bg-success">Online</span>' : '<span class="badge bg-danger">Offline</span>';
                // Optionally show CPU/MEM if you add DOM nodes later
            }

            if (clientsRes) {
                const data = await clientsRes.json();
                if (this.elements.clientsList) {
                    if (data.connected_clients && data.connected_clients.length > 0) {
                        this.elements.clientsList.innerHTML = data.connected_clients.map(c => `
                          <div class="client-card p-2">
                            <div class="d-flex justify-content-between align-items-center">
                              <span><i class=\"fas fa-desktop me-2\"></i>${c}</span>
                              <span class="badge bg-success">Connected</span>
                            </div>
                          </div>
                        `).join('');
                    } else {
                        this.elements.clientsList.innerHTML = `
                          <div class="text-center text-muted py-4">
                            <i class="fas fa-users fa-2x mb-2"></i>
                            <p>Tidak ada klien yang terhubung</p>
                          </div>
                        `;
                    }
                }
            }
        } catch (_) {}
    }

    async refreshClients() {
        await this.refreshNetworkInfo();
        this.showNotification('Daftar klien diperbarui', 'success');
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

    // Export functions
    async exportToCSV() {
        try {
            this.showLoading(document.getElementById('export-csv'));
            window.open('/api/export/csv?limit=1000', '_blank');
            this.showNotification('Export CSV berhasil dimulai!', 'success');
        } catch (error) {
            this.showNotification('Gagal export CSV: ' + error.message, 'danger');
        } finally {
            this.hideLoading(document.getElementById('export-csv'));
        }
    }

    async exportToExcel() {
        try {
            this.showLoading(document.getElementById('export-excel'));
            window.open('/api/export/excel?limit=1000', '_blank');
            this.showNotification('Export Excel berhasil dimulai!', 'success');
        } catch (error) {
            this.showNotification('Gagal export Excel: ' + error.message, 'danger');
        } finally {
            this.hideLoading(document.getElementById('export-excel'));
        }
    }

    async exportToPDF() {
        try {
            this.showLoading(document.getElementById('export-pdf'));
            window.open('/api/export/pdf?limit=1000', '_blank');
            this.showNotification('Export PDF berhasil dimulai!', 'success');
        } catch (error) {
            this.showNotification('Gagal export PDF: ' + error.message, 'danger');
        } finally {
            this.hideLoading(document.getElementById('export-pdf'));
        }
    }

    async generateStatisticsReport() {
        try {
            this.showLoading(document.getElementById('generate-report'));
            
            const response = await fetch('/api/export/statistics?days=30');
            const data = await response.json();
            
            if (data.status === 'success') {
                this.showStatisticsReport(data.report);
                this.showNotification('Laporan statistik berhasil dibuat!', 'success');
            } else {
                throw new Error(data.message || 'Failed to generate statistics report');
            }
        } catch (error) {
            this.showNotification('Gagal membuat laporan statistik: ' + error.message, 'danger');
        } finally {
            this.hideLoading(document.getElementById('generate-report'));
        }
    }

    showStatisticsReport(report) {
        const reportWindow = window.open('', '_blank');
        const reportContent = this.generateStatisticsReportHTML(report);
        
        reportWindow.document.write(reportContent);
        reportWindow.document.close();
        reportWindow.print();
    }

    generateStatisticsReportHTML(report) {
        const generatedAt = new Date(report.generated_at).toLocaleString('id-ID');
        const stats = report.violation_stats;
        const summary = report.summary;
        
        let html = `
            <!DOCTYPE html>
            <html>
            <head>
                <title>Laporan Statistik APD - ${generatedAt}</title>
                <style>
                    body { font-family: Arial, sans-serif; margin: 20px; }
                    .header { text-align: center; margin-bottom: 30px; }
                    .summary { background: #f5f5f5; padding: 15px; margin-bottom: 20px; }
                    .stats-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }
                    .stat-card { background: white; border: 1px solid #ddd; padding: 15px; border-radius: 5px; }
                    .stat-value { font-size: 24px; font-weight: bold; color: #2c3e50; }
                    .stat-label { color: #7f8c8d; margin-bottom: 5px; }
                    table { width: 100%; border-collapse: collapse; margin-top: 20px; }
                    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                    th { background-color: #f2f2f2; }
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Laporan Statistik APD</h1>
                    <p>Dibuat: ${generatedAt}</p>
                    <p>Periode: ${report.period_days} hari terakhir</p>
                </div>
                
                <div class="summary">
                    <h3>Ringkasan Utama</h3>
                    <div class="stats-grid">
                        <div class="stat-card">
                            <div class="stat-label">Total Pelanggaran</div>
                            <div class="stat-value">${stats.total_violations}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Tingkat Kepatuhan</div>
                            <div class="stat-value">${summary.compliance_rate}%</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Pelanggaran Terbanyak</div>
                            <div class="stat-value">${summary.most_common_violation}</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Tren Pelanggaran</div>
                            <div class="stat-value">${summary.violation_trend}</div>
                        </div>
                    </div>
                </div>
                
                <div class="summary">
                    <h3>Detail Pelanggaran</h3>
                    <p>Tidak Pakai Helm: ${stats.helmet_violations}</p>
                    <p>Tidak Pakai Rompi: ${stats.vest_violations}</p>
                    <p>Tali Helm Tidak Terpasang: ${stats.strap_violations}</p>
                </div>
                
                <div class="summary">
                    <h3>Informasi Database</h3>
                    <p>Path: ${report.database_info.database_path}</p>
                    <p>Ukuran: ${report.database_info.database_size_mb} MB</p>
                    <p>Total Tabel: ${report.database_info.total_tables}</p>
                </div>
            </body>
            </html>
        `;
        
        return html;
    }

    downloadCSV(data, filename) {
        const csv = this.convertToCSV(data);
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        window.URL.revokeObjectURL(url);
    }

    convertToCSV(data) {
        const headers = ['Timestamp', 'Person ID', 'Violation Type', 'Confidence'];
        const rows = data.map(v => [
            v.timestamp,
            v.person_id,
            v.violation_type,
            v.confidence
        ]);
        
        return [headers, ...rows].map(row => 
            row.map(field => `"${field}"`).join(',')
        ).join('\n');
    }


    async cleanupData() {
        if (confirm('Anda yakin ingin membersihkan data lama? Tindakan ini tidak dapat dibatalkan.')) {
            try {
                this.showLoading(document.getElementById('cleanup-data'));
                
                const response = await fetch('/api/cleanup', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ days_to_keep: 30 })
                });
                
                const data = await response.json();
                
                if (data.status === 'success') {
                    const result = data.result;
                    this.showNotification(
                        `Data lama berhasil dibersihkan! Violations: ${result.violations_deleted}, Logs: ${result.logs_deleted}, Stats: ${result.stats_deleted}`, 
                        'success'
                    );
                } else {
                    throw new Error(data.message || 'Failed to cleanup data');
                }
            } catch (error) {
                this.showNotification('Gagal membersihkan data: ' + error.message, 'danger');
            } finally {
                this.hideLoading(document.getElementById('cleanup-data'));
            }
        }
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

    async showSystemInfo() {
        try {
            // Get database info
            const dbResponse = await fetch('/api/database/info');
            const dbData = await dbResponse.json();
            
            let dbInfo = '';
            if (dbData.status === 'success') {
                const info = dbData.info;
                dbInfo = `
                    <br><strong>Database Info:</strong><br>
                    Path: ${info.database_path}<br>
                    Size: ${info.database_size_mb} MB<br>
                    Tables: ${info.total_tables}<br>
                    Violations: ${info.table_counts.violations || 0}<br>
                    Logs: ${info.table_counts.system_logs || 0}
                `;
            }
            
            const info = `
                <strong>Informasi Sistem:</strong><br>
                ID Sesi: ${this.sessionId}<br>
                Waktu Menyala: ${this.elements.systemUptime.textContent}<br>
                Frame Diproses: ${this.frameCount}<br>
                Pelanggaran Terdeteksi: ${this.violationCount}<br>
                Status Deteksi: ${this.isDetecting ? 'Aktif' : 'Nonaktif'}${dbInfo}
            `;
            
            this.showNotification(info, 'info');
        } catch (error) {
            // Fallback to basic info
            const info = `
                <strong>Informasi Sistem:</strong><br>
                ID Sesi: ${this.sessionId}<br>
                Waktu Menyala: ${this.elements.systemUptime.textContent}<br>
                Frame Diproses: ${this.frameCount}<br>
                Pelanggaran Terdeteksi: ${this.violationCount}<br>
                Status Deteksi: ${this.isDetecting ? 'Aktif' : 'Nonaktif'}
            `;
            this.showNotification(info, 'info');
        }
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.ppeDashboard = new PPEDashboard();
    
    // Load initial data
    window.ppeDashboard.loadViolations();
    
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
