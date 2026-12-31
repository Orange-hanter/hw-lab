#!/usr/bin/env bash
# Собирает и запускает проверки логики руки на этом компьютере. Нужны cmake, C++20, python3, node.
set -euo pipefail
cd "$(dirname "$0")"
build=${HOST_BUILD:-../build/host}      # check.sh гоняет скрипт дважды сразу: сам и из проверок курса
python3 ../gen_params.py --check
cmake -S . -B "$build" >/dev/null
cmake --build "$build" -j 4 >/dev/null
"$build/driver_test"
node reference.mjs > "$build/reference.txt"
"$build/course_test" "$build/reference.txt"
"$build/arm_test"
