#!/usr/bin/env bash
# Прошивает плату собранными файлами: flash.sh /dev/cu.usbserial-XXXX
# Калибровка лежит в отдельном разделе NVS и при этом сохраняется.
# Плата перезагрузится: если серво держат руку, она останется в FAULT до RESUME.
set -euo pipefail
port=${1:?укажите порт: flash.sh /dev/cu.usbserial-XXXX (список: ls /dev/cu.*)}
cd "$(dirname "$0")/build/esp32"
exec uvx esptool --chip esp32 --port "$port" --baud "${BAUD:-230400}" write-flash @flash_args
