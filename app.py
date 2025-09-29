from flask import Flask
from routes.monitor import monitor_bp
from web_monitor import WebAPDMonitor


def create_app() -> Flask:
	app = Flask(__name__)
	# Instantiate core monitor
	monitor = WebAPDMonitor()
	# Store in app config for blueprint access
	app.config['monitor'] = monitor
	# Register routes
	app.register_blueprint(monitor_bp)
	return app


if __name__ == '__main__':
	app = create_app()
	print("Server dimulai di http://localhost:5000")
	print("Buka browser dan akses http://localhost:5000")
	print("Tekan Ctrl+C untuk menghentikan server")
	app.run(host='0.0.0.0', port=5000, debug=False)
