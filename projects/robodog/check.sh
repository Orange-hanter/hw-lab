#!/bin/sh
# All checks of the project side by side: firmware cores, mechanics, foot, harness, walking. Exit 1 if one fails.
#   ./check.sh          checks only
#   ./check.sh shots    also exports the CAD and draws the pictures (needs EGL)
cd "$(dirname "$0")" || exit 1
mkdir -p build
if [ "$1" = shots ]; then cad="" shot="--shot build/trot.png"; export MUJOCO_GL=egl; else cad=--check shot=""; fi
run() { timeout -k 10 600 "$@" > "build/$log.log" 2>&1; echo $? > "build/$log.rc"; }
log=firmware; run make -s -C firmware test &
log=mech; run uv run -q mech/build.py $cad &
log=foot; run python3 mech/foot.py &
log=harness; run uv run -q mech/harness.py &
log=sim; run uv run -q sim/run.py &
wait
[ "$1" = shots ] && { uv run -q mech/render.py && uv run -q sim/run.py $shot || exit 1; }
bad=0
for log in firmware mech foot harness sim; do
    rc=$(cat build/$log.rc)
    echo "== $log: exit $rc"; cat "build/$log.log"
    [ "$rc" = 0 ] || bad=1
done
exit $bad
