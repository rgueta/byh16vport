import json
import time
import threading
from datetime import datetime
import RPi.GPIO as GPIO


class NFCManager:
    def __init__(self, tags_file="nfc_tags.json"):
        self.tags_file = tags_file
        self.authorized_tags = {}
        self.access_log = []
        self.load_tags()

    def load_tags(self):
        """Cargar tags autorizados desde archivo"""
        try:
            with open(self.tags_file, "r") as f:
                data = json.load(f)
                self.authorized_tags = data.get("authorized_tags", {})
                self.access_log = data.get("access_log", [])
        except Exception as e:
            print(f"Error cargando tags: {e}")
            self.authorized_tags = {}
            self.access_log = []

    def save_tags(self):
        """Guardar tags en archivo"""
        try:
            data = {
                "authorized_tags": self.authorized_tags,
                "access_log": self.access_log[
                    -1000:
                ],  # Mantener últimos 1000 registros
            }
            with open(self.tags_file, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error guardando tags: {e}")

    def add_tag(self, tag_id, owner_name, permissions="user"):
        """Añadir nuevo tag autorizado"""
        self.authorized_tags[tag_id] = {
            "owner": owner_name,
            "permissions": permissions,
            "created": datetime.now().isoformat(),
            "enabled": True,
        }
        self.save_tags()

    def remove_tag(self, tag_id):
        """Eliminar tag"""
        if tag_id in self.authorized_tags:
            del self.authorized_tags[tag_id]
            self.save_tags()
            return True
        return False

    def validate_tag(self, tag_id):
        """Validar tag NFC"""
        if tag_id in self.authorized_tags and self.authorized_tags[tag_id]["enabled"]:
            # Registrar acceso
            log_entry = {
                "tag_id": tag_id,
                "timestamp": datetime.now().isoformat(),
                "access": "granted",
                "owner": self.authorized_tags[tag_id]["owner"],
            }
            self.access_log.append(log_entry)
            self.save_tags()
            return True

        # Registrar intento fallido
        log_entry = {
            "tag_id": tag_id,
            "timestamp": datetime.now().isoformat(),
            "access": "denied",
        }
        self.access_log.append(log_entry)
        self.save_tags()
        return False

    def get_tags_list(self):
        """Obtener lista de tags"""
        return self.authorized_tags

    def get_access_log(self, limit=50):
        """Obtener historial de acceso"""
        return self.access_log[-limit:]
