#!/bin/bash
# diagnose_camera.sh

echo "🔍 Diagnóstico de Cámara OV5647"

echo -e "\n1. Verificando conexión física:"
echo "   - Asegúrate que el cable plano esté bien conectado"
echo "   - Verifica que esté en el puerto CSI (no HDMI)"

echo -e "\n2. Verificando detección de cámara:"
vcgencmd get_camera
ls -la /dev/video*
ls -la /dev/v4l*

echo -e "\n3. Verificando I2C:"
sudo i2cdetect -y 1
sudo i2cdetect -y 0

echo -e "\n4. Verificando overlays:"
grep -i "camera\|dtoverlay\|i2c" /boot/config.txt

echo -e "\n5. Información del sistema:"
cat /proc/device-tree/model
uname -a
