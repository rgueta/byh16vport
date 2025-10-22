import json
import os

# Configuración de la aplicación
CONFIG = {
    "app": {
        "host": "0.0.0.0",
        "port": 8000,
        "debug": False,
        "secret_key": "tu_clave_secreta_aqui_cambiar",
    },
    "camera": {
        "day_gain": 2.0,
        "night_gain": 8.0,
        "day_exposure": 10000,
        "night_exposure": 100000,
        "resolution": (1280, 720),
        "framerate": 15,
    },
    "gpio": {
        "lock_relay": 17,  # GPIO para cerradura magnética
        "button_input": 27,  # GPIO para botón exterior
        "led_status": 22,  # GPIO para LED de estado
        "buzzer": 23,  # GPIO para buzzer
    },
    "nfc": {"tags_file": "nfc_tags.json", "scan_interval": 0.1},
    "security": {
        "max_unlock_time": 10,  # Segundos que permanece abierto
        "failed_attempts_limit": 3,
        "lockout_time": 300,  # Segundos de bloqueo tras intentos fallidos
    },
}

# Crear archivo de tags NFC si no existe
if not os.path.exists("nfc_tags.json"):
    with open("nfc_tags.json", "w") as f:
        json.dump({"authorized_tags": {}, "access_log": []}, f)
