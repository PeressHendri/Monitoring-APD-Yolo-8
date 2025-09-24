class PPEDashboard {
    constructor() {
        this.isRunning = false;
        this.statsInterval = null;
        this.elements = {
            videoFeed: document.getElementById('video-feed'),
            videoPlaceholder: document.getElementById('video-placeholder'),
            startBtn: document.getElementById('start-btn'),
            stopBtn: document.getElementById('stop-btn'),
            captureBtn: document.getElementById('capture-btn'),
            testCameraBtn: document.getElementById('test-camera'),
            confidenceSlider: document.getElementById('confidence-slider'),
            confidenceValue: document.getElementById('confidence-value'),
            notifications: document.getElementById('notifications')
        };
        
        this.init();
    }

    init() {
        this.bindEvents();
        this.startStatsUpdate();
        this.showVideoFeed();
    }

    bindEvents() {
        this.elements.startBtn.addEventListener('click', () => this.startDetection());
        this.elements.stopBtn.addEventListener('click', () => this.stopDetection());
        this.elements.captureBtn.addEventListener('click', () => this.captureImage());
        this.elements.testCameraBtn.addEventListener('click', () => this.testCamera());
        this.elements.confidenceSlider.addEventListener('input', (e) => {
            this.elements.confidenceValue.textContent = e.target.value;
            this.setConfidence(e.target.value);
        });
    }

    async startDetection() {
        try {
            this.showLoading(this.elements.startBtn);
            const response = await fetch('/api/start', { method: 'POST' });
            const data = await response.json();
            
            if (data.status === 'success') {
                this.isRunning = true;
                this.updateUI();
                this.showNotification('Detection started!', 'success');
            } else {
                this.showNotification('Failed to start: ' + data.message, 'error');
            }
        } catch (error) {
            this.showNotification('Error: ' + error.message, 'error');
        } finally {
            this.hideLoading(this.elements.startBtn);
        }
    }

    async stopDetection() {
        try {
            this.showLoading(this.elements.stopBtn);
            const response = await fetch('/api/stop', { method: 'POST' });
            const data = await response.json();
            
            if (data.status === 'success') {
                this.isRunning = false;
                this.updateUI();
                this.showNotification('Detection stopped!', 'success');
            } else {
                this.showNotification('Failed to stop: ' + data.message, 'error');
            }
        } catch (error) {
            this.showNotification('Error: ' + error.message, 'error');
        } finally {
            this.hideLoading(this.elements.stopBtn);
        }
    }

    async captureImage() {
        try {
            this.showLoading(this.elements.captureBtn);
            const response = await fetch('/api/capture', { method: 'POST' });
            const data = await response.json();
            
            if (data.status === 'success') {
                this.showNotification('Image captured!', 'success');
            } else {
                this.showNotification('Failed to capture: ' + data.message, 'error');
            }
        } catch (error) {
            this.showNotification('Error: ' + error.message, 'error');
        } finally {
            this.hideLoading(this.elements.captureBtn);
        }
    }

    async testCamera() {
        try {
            this.showLoading(this.elements.testCameraBtn);
            const response = await fetch('/api/test_camera');
            const data = await response.json();
            
            if (data.status === 'success') {
                const message = data.total_found > 0 
                    ? `Found ${data.total_found} camera(s)` 
                    : 'No cameras found!';
                this.showNotification(message, data.total_found > 0 ? 'success' : 'warning');
            } else {
                this.showNotification('Camera test failed', 'error');
            }
        } catch (error) {
            this.showNotification('Error: ' + error.message, 'error');
        } finally {
            this.hideLoading(this.elements.testCameraBtn);
        }
    }

    async setConfidence(value) {
        try {
            await fetch('/api/set_conf', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ confidence: parseFloat(value) })
            });
        } catch (error) {
            console.error('Failed to set confidence:', error);
        }
    }

    async updateStats() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            
            // Update statistics
            document.getElementById('total-violations').textContent = data.total_violations || 0;
            document.getElementById('today-violations').textContent = data.today_violations || 0;
            document.getElementById('fps').textContent = (data.fps || 0).toFixed(1);
            document.getElementById('frames-processed').textContent = data.frames_processed || 0;
            document.getElementById('helmet-count').textContent = data.helmet_count || 0;
            document.getElementById('vest-count').textContent = data.vest_count || 0;
            document.getElementById('no-helmet-count').textContent = data.no_helmet_count || 0;
            document.getElementById('no-vest-count').textContent = data.no_vest_count || 0;
            
            // Update status
            const statusIndicator = document.getElementById('status-indicator');
            const statusText = document.getElementById('status-text');
            
            if (data.is_running) {
                statusIndicator.className = 'status status-online';
                statusText.textContent = 'Active';
            } else {
                statusIndicator.className = 'status status-offline';
                statusText.textContent = 'Inactive';
            }
            
            this.isRunning = data.is_running || false;
            this.updateUI();
            
        } catch (error) {
            console.error('Failed to update stats:', error);
        }
    }

    updateUI() {
        this.elements.startBtn.disabled = this.isRunning;
        this.elements.stopBtn.disabled = !this.isRunning;
    }

    showVideoFeed() {
        const timestamp = new Date().getTime();
        this.elements.videoFeed.src = `/video_feed?t=${timestamp}`;
        
        this.elements.videoFeed.onload = () => {
            this.elements.videoFeed.style.display = 'block';
            this.elements.videoPlaceholder.style.display = 'none';
        };
        
        this.elements.videoFeed.onerror = () => {
            this.elements.videoFeed.style.display = 'none';
            this.elements.videoPlaceholder.style.display = 'block';
        };
    }

    startStatsUpdate() {
        this.statsInterval = setInterval(() => this.updateStats(), 2000);
        this.videoInterval = setInterval(() => this.showVideoFeed(), 5000);
    }

    showLoading(element) {
        if (element) {
            element.disabled = true;
            const originalText = element.innerHTML;
            element.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Loading...';
            element.setAttribute('data-original-text', originalText);
        }
    }

    hideLoading(element) {
        if (element) {
            element.disabled = false;
            const originalText = element.getAttribute('data-original-text');
            if (originalText) {
                element.innerHTML = originalText;
                element.removeAttribute('data-original-text');
            }
        }
    }

    showNotification(message, type = 'success') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        
        this.elements.notifications.appendChild(notification);
        
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 3000);
    }
}

// Initialize dashboard
document.addEventListener('DOMContentLoaded', () => {
    new PPEDashboard();
});