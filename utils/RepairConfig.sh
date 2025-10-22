#!/bin/bash
# fix_camera_config.sh

echo "🔄 Aplicando reparación de configuración..."

# Backup de config.txt
sudo cp /boot/firmware/config.txt /boot/firmware/config.txt.backup.$(date +%Y%m%d_%H%M%S)

# Crear configuración optimizada para OV5647
sudo tee /boot/firmware/config.txt > /dev/null << EOF
# Camera configuration for OV5647
start_x=1
gpu_mem=128
disable_camera_led=1

# OV5647 specific
dtoverlay=ov5647
camera_auto_detect=0

# I2C configuration
dtparam=i2c_arm=on
dtparam=i2c1=on
dtparam=i2c_arm_baudrate=400000

# Performance
force_turbo=0
initial_turbo=0

# Display
disable_overscan=1
EOF

echo "✅ Configuración aplicada. Reiniciando en 5 segundos..."
sleep 5
sudo reboot
