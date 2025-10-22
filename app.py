from flask import Flask, render_template, Response, jsonify, request
from picamera2 import Picamera2
import RPi.GPIO as GPIO
import threading
import time
import json
import io
from datetime import datetime
from nfc_manager import NFCManager
import config

app = Flask(__name__)
app.secret_key = config.CONFIG["app"]["secret_key"]

# Inicializar componentes
nfc_manager = NFCManager()
picam2 = None
camera_lock = threading.Lock()

# Variables de estado
system_status = {
    "door_locked": True,
    "night_mode": False,
    "motion_detected": False,
    "last_access": None,
    "failed_attempts": 0,
    "locked_until": None,
}

# Configurar GPIO
GPIO.setmode(GPIO.BCM)
GPIO.setup(config.CONFIG["gpio"]["lock_relay"], GPIO.OUT)
GPIO.setup(config.CONFIG["gpio"]["button_input"], GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(config.CONFIG["gpio"]["led_status"], GPIO.OUT)
GPIO.setup(config.CONFIG["gpio"]["buzzer"], GPIO.OUT)

# Inicializar salidas
GPIO.output(config.CONFIG["gpio"]["lock_relay"], GPIO.HIGH)  # Cerradura cerrada
GPIO.output(config.CONFIG["gpio"]["led_status"], GPIO.LOW)
GPIO.output(config.CONFIG["gpio"]["buzzer"], GPIO.LOW)


def setup_camera():
    """Configurar cámara con modo día/noche automático"""
    global picam2
    try:
        picam2 = Picamera2()

        # Configuración inicial (modo día)
        video_config = picam2.create_video_configuration(
            main={"size": config.CONFIG["camera"]["resolution"]},
            controls={
                "AnalogueGain": config.CONFIG["camera"]["day_gain"],
                "ExposureTime": config.CONFIG["camera"]["day_exposure"],
                "AwbEnable": 1,
                "AeEnable": 1,
                "Brightness": 0.0,
                "Contrast": 1.0,
            },
        )

        picam2.configure(video_config)
        picam2.start()
        time.sleep(2)
        print("✅ Cámara inicializada")
        return True
    except Exception as e:
        print(f"❌ Error cámara: {e}")
        return False


def check_night_mode():
    """Verificar si debe activarse modo noche basado en la hora"""
    hour = datetime.now().hour
    return hour < 7 or hour >= 19  # Noche de 7PM a 7AM


def update_camera_settings():
    """Actualizar configuración de cámara según modo día/noche"""
    global system_status
    with camera_lock:
        if picam2:
            night_mode = check_night_mode()
            system_status["night_mode"] = night_mode

            if night_mode:
                # Modo día

                picam2.set_controls(
                    {
                        "AnalogueGain": config.CONFIG["camera"]["night_gain"],
                        "ExposureTime": config.CONFIG["camera"]["night_exposure"],
                        "AwbEnable": 0,
                        "AeEnable": 0,
                    }
                )
                print("☀️ Modo día activado")
            else:
                # Modo noche - alta ganancia para IR
                picam2.set_controls(
                    {
                        "AnalogueGain": config.CONFIG["camera"]["day_gain"],
                        "ExposureTime": config.CONFIG["camera"]["day_exposure"],
                        "AwbEnable": 1,
                        "AeEnable": 1,
                    }
                )

                print("🌙 Modo noche activado - IR habilitado")


def unlock_door(duration=config.CONFIG["security"]["max_unlock_time"]):
    """Abrir cerradura por tiempo determinado"""
    if system_status["locked_until"] and time.time() < system_status["locked_until"]:
        beep(3)  # Beep de error
        return False

    GPIO.output(config.CONFIG["gpio"]["lock_relay"], GPIO.LOW)  # Activar relay
    GPIO.output(config.CONFIG["gpio"]["led_status"], GPIO.HIGH)  # LED encendido
    system_status["door_locked"] = False
    system_status["last_access"] = datetime.now().isoformat()
    system_status["failed_attempts"] = 0  # Resetear intentos fallidos

    beep(1)  # Beep de confirmación

    # Programar cierre automático
    def auto_lock():
        time.sleep(duration)
        GPIO.output(config.CONFIG["gpio"]["lock_relay"], GPIO.HIGH)
        GPIO.output(config.CONFIG["gpio"]["led_status"], GPIO.LOW)
        system_status["door_locked"] = True
        beep(2)  # Beep de cierre

    threading.Thread(target=auto_lock, daemon=True).start()
    return True


def beep(times=1):
    """Generar beep audibles"""
    for _ in range(times):
        GPIO.output(config.CONFIG["gpio"]["buzzer"], GPIO.HIGH)
        time.sleep(0.1)
        GPIO.output(config.CONFIG["gpio"]["buzzer"], GPIO.LOW)
        time.sleep(0.1)


def monitor_button():
    """Monitorear botón exterior"""
    last_state = GPIO.input(config.CONFIG["gpio"]["button_input"])

    while True:
        current_state = GPIO.input(config.CONFIG["gpio"]["button_input"])

        if current_state != last_state and current_state == GPIO.LOW:
            # Botón presionado
            print("🔘 Botón presionado")
            if unlock_door():
                print("🚪 Puerta abierta por botón")
            else:
                print("❌ No se pudo abrir la puerta")

        last_state = current_state
        time.sleep(0.1)


def camera_monitor():
    """Monitorear y ajustar cámara automáticamente"""
    while True:
        update_camera_settings()
        time.sleep(60)  # Verificar cada minuto


def generate_frames():
    """Generar stream de video"""
    while True:
        with camera_lock:
            if picam2:
                try:
                    # Capturar frame como JPEG
                    stream = io.BytesIO()
                    picam2.capture_file(stream, format="jpeg")
                    frame = stream.getvalue()

                    yield (
                        b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                    )
                except Exception as e:
                    print(f"Error capturando frame: {e}")
                    time.sleep(0.1)
            else:
                time.sleep(0.1)


# Rutas Flask
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    return Response(
        generate_frames(), mimetype="multipart/x-mixed-replace; boundary=frame"
    )


@app.route("/api/unlock", methods=["POST"])
def api_unlock():
    """API para abrir puerta remotamente"""
    if system_status["locked_until"] and time.time() < system_status["locked_until"]:
        return jsonify({"success": False, "message": "Sistema bloqueado temporalmente"})

    if unlock_door():
        return jsonify({"success": True, "message": "Puerta abierta"})
    else:
        return jsonify({"success": False, "message": "Error al abrir puerta"})


@app.route("/api/status")
def api_status():
    """API para obtener estado del sistema"""
    return jsonify(
        {
            "door_locked": system_status["door_locked"],
            "night_mode": system_status["night_mode"],
            "last_access": system_status["last_access"],
            "failed_attempts": system_status["failed_attempts"],
        }
    )


@app.route("/api/nfc/tags", methods=["GET", "POST", "DELETE"])
def manage_nfc_tags():
    """API para gestionar tags NFC"""
    if request.method == "GET":
        return jsonify(nfc_manager.get_tags_list())

    elif request.method == "POST":
        data = request.json
        tag_id = data.get("tag_id")
        owner_name = data.get("owner_name")
        permissions = data.get("permissions", "user")

        if tag_id and owner_name:
            nfc_manager.add_tag(tag_id, owner_name, permissions)
            return jsonify({"success": True, "message": "Tag añadido"})
        else:
            return jsonify({"success": False, "message": "Datos incompletos"})

    elif request.method == "DELETE":
        tag_id = request.args.get("tag_id")
        if tag_id and nfc_manager.remove_tag(tag_id):
            return jsonify({"success": True, "message": "Tag eliminado"})
        else:
            return jsonify({"success": False, "message": "Tag no encontrado"})


@app.route("/api/nfc/validate", methods=["POST"])
def validate_nfc():
    """API para validar tag NFC (simulado)"""
    data = request.json
    tag_id = data.get("tag_id")

    if tag_id and nfc_manager.validate_tag(tag_id):
        if unlock_door():
            return jsonify({"success": True, "message": "Acceso concedido"})
        else:
            return jsonify({"success": False, "message": "Error al abrir puerta"})
    else:
        system_status["failed_attempts"] += 1

        # Bloquear después de intentos fallidos
        if (
            system_status["failed_attempts"]
            >= config.CONFIG["security"]["failed_attempts_limit"]
        ):
            lockout_time = time.time() + config.CONFIG["security"]["lockout_time"]
            system_status["locked_until"] = lockout_time
            return jsonify(
                {
                    "success": False,
                    "message": "Demasiados intentos fallidos. Sistema bloqueado.",
                    "locked_until": lockout_time,
                }
            )

        return jsonify({"success": False, "message": "Acceso denegado"})


@app.route("/api/nfc/log")
def get_access_log():
    """API para obtener historial de acceso"""
    limit = request.args.get("limit", 50, type=int)
    return jsonify(nfc_manager.get_access_log(limit))


if __name__ == "__main__":
    # Inicializar sistema
    print("🚀 Iniciando Video Portero Inteligente...")

    if setup_camera():
        # Iniciar monitores en segundo plano
        threading.Thread(target=monitor_button, daemon=True).start()
        threading.Thread(target=camera_monitor, daemon=True).start()

        print("✅ Sistema inicializado correctamente")
        print(
            f"🌐 Servidor web: http://{config.CONFIG['app']['host']}:{config.CONFIG['app']['port']}"
        )
        print("🔒 Cerradura: BLOQUEADA")
        print("📹 Cámara: ACTIVA")

        # Iniciar servidor Flask
        app.run(
            host=config.CONFIG["app"]["host"],
            port=config.CONFIG["app"]["port"],
            debug=config.CONFIG["app"]["debug"],
            threaded=True,
        )
    else:
        print("❌ Error al inicializar la cámara")

    # Limpiar GPIO al salir
    GPIO.cleanup()
