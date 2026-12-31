#!/usr/bin/env bash
# idf.py внутри официального Docker-образа ESP-IDF: idf.sh build | menuconfig | size | fullclean
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
image=espressif/idf:v6.1.1
out=firmware/build/esp32

# На Mac сборка уходит на домашний компьютер, назад возвращаются только файлы для flash.sh.
if [ "$(uname)" = Darwin ] && command -v test-remote >/dev/null; then
  cd "$repo"
  if [ "${1:-}" = build ]; then
    mkdir -p "$out/bootloader" "$out/partition_table"
    from=$(git rev-parse --show-prefix)$out  # test-remote считает пути от корня репозитория
    export TEST_REMOTE_PULL="$from/flash_args $from/roboarm.bin $from/bootloader/bootloader.bin $from/partition_table/partition-table.bin"
  fi
  exec test-remote firmware/idf.sh "$@"
fi

tty=()
if [ -t 0 ] && [ -t 1 ]; then tty=(-it); fi
exec docker run --rm ${tty[@]+"${tty[@]}"} --user "$(id -u):$(id -g)" -e HOME=/tmp -e IDF_GIT_SAFE_DIR='*' \
  -v "$repo:/project" -w /project/firmware "$image" idf.py -B build/esp32 "$@"
