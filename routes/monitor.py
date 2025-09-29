from flask import Blueprint, current_app, render_template, Response, jsonify, request, send_from_directory
from datetime import datetime
import os

monitor_bp = Blueprint('monitor', __name__)


def _get_monitor():
	monitor = current_app.config.get('monitor')
	if monitor is None:
		raise RuntimeError('Monitor instance not configured')
	return monitor


@monitor_bp.route('/')
def index():
	return render_template('index.html')


@monitor_bp.route('/video_feed')
def video_feed():
	monitor = _get_monitor()
	if not monitor.is_running:
		monitor.start_camera(0)
	return Response(monitor.generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


@monitor_bp.route('/api/video_feed')
def api_video_feed():
	return video_feed()


@monitor_bp.route('/api/status')
def api_status():
	monitor = _get_monitor()
	total_detections = monitor.current_helmet_count + monitor.current_no_helmet_count + monitor.current_vest_count + monitor.current_no_vest_count
	compliant_detections = monitor.current_helmet_count + monitor.current_vest_count
	compliance_rate = (compliant_detections / total_detections * 100) if total_detections > 0 else 100
	# tambahan
	total_ppe_items = monitor.current_helmet_count + monitor.current_vest_count
	total_violations = monitor.current_no_helmet_count + monitor.current_no_vest_count
	total_detections = total_ppe_items + total_violations
	return jsonify({
		'is_running': monitor.is_running,
		'camera_ok': bool(monitor.camera is not None),
		'ensemble_enabled': getattr(monitor, 'ensemble_enabled', False),
		'active_model_path': getattr(monitor, 'model_path', ''),
		'helmet_count': monitor.current_helmet_count,
		'no_helmet_count': monitor.current_no_helmet_count,
		'vest_count': monitor.current_vest_count,
		'no_vest_count': monitor.current_no_vest_count,
		'total_violations': monitor.total_violations,
		'violations': monitor.violations,
		'fps': round(monitor.fps, 1),
		'inference_ms': round(monitor.inference_ms, 1),
		'alarm_enabled': getattr(monitor, 'alarm_enabled', True),
		'camera_attempts': monitor.last_camera_attempts,
		'camera_error': monitor.last_camera_error,
		'conf_threshold': monitor.conf_threshold,
		'compliance_rate': round(compliance_rate, 1),
		'total_workers': total_detections,
		'total_ppe_items': total_ppe_items,
		'total_violations_current': total_violations,
		'helmet_compliance_rate': round((monitor.current_helmet_count / (monitor.current_helmet_count + monitor.current_no_helmet_count) * 100) if (monitor.current_helmet_count + monitor.current_no_helmet_count) > 0 else 100, 1),
		'vest_compliance_rate': round((monitor.current_vest_count / (monitor.current_vest_count + monitor.current_no_vest_count) * 100) if (monitor.current_vest_count + monitor.current_no_vest_count) > 0 else 100, 1),
		'timestamp': datetime.now().isoformat()
	})


@monitor_bp.route('/api/list_models')
def api_list_models():
	monitor = _get_monitor()
	return jsonify({
		'status': 'success',
		'models': getattr(monitor, 'available_models', []),
		'active_model_path': getattr(monitor, 'model_path', ''),
		'ensemble_enabled': getattr(monitor, 'ensemble_enabled', False)
	})


@monitor_bp.route('/api/set_model', methods=['POST'])
def api_set_model():
	monitor = _get_monitor()
	data = request.get_json(silent=True) or {}
	path = str(data.get('model_path', '')).strip()
	if not path:
		return jsonify({'status': 'error', 'message': 'model_path kosong'}), 400
	try:
		new_model = monitor._infer_results.__self__.__class__.__bases__[0]  # no-op, keep lint calm
		from ultralytics import YOLO
		new_model = YOLO(path)
		monitor.model = new_model
		monitor.model_path = path
		monitor.settings['active_model_path'] = path
		monitor.save_settings()
		return jsonify({'status': 'success', 'active_model_path': path})
	except Exception as e:
		return jsonify({'status': 'error', 'message': str(e)}), 400


@monitor_bp.route('/api/toggle_ensemble', methods=['POST'])
def api_toggle_ensemble():
	monitor = _get_monitor()
	data = request.get_json(silent=True) or {}
	enabled = bool(data.get('enabled', False))
	monitor.ensemble_enabled = enabled
	monitor.settings['ensemble_enabled'] = enabled
	if enabled and getattr(monitor, 'available_models', []):
		try:
			from ultralytics import YOLO
			monitor.ensemble_models = [YOLO(p) for p in monitor.available_models]
		except Exception as e:
			return jsonify({'status': 'error', 'message': f'Gagal memuat ensemble: {e}'}), 400
	else:
		monitor.ensemble_models = []
	monitor.save_settings()
	return jsonify({'status': 'success', 'ensemble_enabled': enabled})


@monitor_bp.route('/api/start')
def api_start():
	monitor = _get_monitor()
	if monitor.start_camera(monitor.camera_source):
		monitor.is_running = True
		return jsonify({'status': 'success', 'message': 'Monitoring dimulai'})
	else:
		return jsonify({'status': 'error', 'message': 'Gagal memulai monitoring', 'attempts': monitor.last_camera_attempts, 'error': monitor.last_camera_error})


@monitor_bp.route('/api/stop')
def api_stop():
	monitor = _get_monitor()
	monitor.stop_camera()
	return jsonify({'status': 'success', 'message': 'Monitoring dihentikan'})


@monitor_bp.route('/api/reset')
def api_reset():
	monitor = _get_monitor()
	monitor.total_violations = 0
	monitor.violations = {}
	monitor.last_alarm_time = {}
	monitor.tracked_persons = {}
	monitor.person_counter = 0
	return jsonify({'status': 'success', 'message': 'Statistik dan tracking data direset'})


@monitor_bp.route('/api/set_camera', methods=['POST'])
def api_set_camera():
	monitor = _get_monitor()
	data = request.get_json(silent=True) or {}
	source = data.get('source', 0)
	try:
		if isinstance(source, str) and source.isdigit():
			source = int(source)
	except Exception:
		pass
	ok = monitor.set_camera_source(source)
	if ok:
		return jsonify({'status': 'success', 'message': 'Sumber kamera diset', 'source': source})
	else:
		return jsonify({'status': 'error', 'message': 'Gagal set sumber kamera', 'attempts': monitor.last_camera_attempts, 'error': monitor.last_camera_error})


@monitor_bp.route('/api/set_conf', methods=['POST'])
def api_set_conf():
	monitor = _get_monitor()
	data = request.get_json(silent=True) or {}
	try:
		conf = float(data.get('conf_threshold', monitor.conf_threshold))
		conf = max(0.0, min(1.0, conf))
		monitor.conf_threshold = conf
		monitor.settings['conf_threshold'] = conf
		monitor.save_settings()
		return jsonify({'status': 'success', 'conf_threshold': conf})
	except Exception as e:
		return jsonify({'status': 'error', 'message': str(e)}), 400


@monitor_bp.route('/api/set_alarm', methods=['POST'])
def api_set_alarm():
	monitor = _get_monitor()
	data = request.get_json(silent=True) or {}
	enabled = bool(data.get('enabled', True))
	monitor.alarm_enabled = enabled
	monitor.settings['alarm_enabled'] = enabled
	monitor.save_settings()
	return jsonify({'status': 'success', 'alarm_enabled': enabled})


@monitor_bp.route('/health')
def health():
	monitor = _get_monitor()
	ok = monitor.is_running and monitor.camera is not None
	return jsonify({
		'ok': ok,
		'is_running': monitor.is_running,
		'camera_ok': bool(monitor.camera is not None),
		'fps': round(monitor.fps, 1),
		'inference_ms': round(monitor.inference_ms, 1)
	}), (200 if ok else 503)


@monitor_bp.route('/api/history')
def api_history():
	monitor = _get_monitor()
	import sqlite3
	conn = sqlite3.connect(monitor.db_path)
	cursor = conn.cursor()
	cursor.execute('SELECT id, person_id, timestamp, violation_type, confidence, image_path FROM violations ORDER BY timestamp DESC LIMIT 50')
	rows = cursor.fetchall()
	conn.close()
	return jsonify({
		'status': 'success',
		'history': [
			{
				'id': row[0],
				'person_id': row[1],
				'timestamp': row[2],
				'violation_type': row[3],
				'confidence': row[4],
				'image_path': row[5]
			} for row in rows
		]
	})


@monitor_bp.route('/history')
def history_page():
	return render_template('history.html')


@monitor_bp.route('/violation_image/<path:filename>')
def violation_image(filename):
	monitor = _get_monitor()
	try:
		image_path = os.path.join(monitor.violation_images_dir, filename)
		if os.path.exists(image_path):
			from flask import send_file
			return send_file(image_path, mimetype='image/jpeg')
		else:
			return "Gambar tidak ditemukan", 404
	except Exception as e:
		return f"Error serving image: {e}", 500


@monitor_bp.route('/static/<path:filename>')
def static_files(filename):
	return send_from_directory('static', filename)


@monitor_bp.route('/alarm.wav')
def alarm_sound():
	return send_from_directory('.', 'alarm.wav', mimetype='audio/wav')


@monitor_bp.route('/api/test_camera')
def api_test_camera():
	available_cameras = []
	import cv2
	for i in range(5):
		try:
			cap = cv2.VideoCapture(i)
			if cap.isOpened():
				ret, frame = cap.read()
				if ret and frame is not None:
					available_cameras.append({
						'index': i,
						'resolution': f"{frame.shape[1]}x{frame.shape[0]}",
						'status': 'Working'
					})
				cap.release()
		except Exception:
			pass
	return jsonify({
		'status': 'success',
		'available_cameras': available_cameras,
		'total_found': len(available_cameras)
	})
