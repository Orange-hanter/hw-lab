#!/bin/sh
# All checks of the project side by side: firmware core, mechanics, cables, strength, touch sensors, simulation, course. Exit 1 if one fails.
#   ./check.sh          checks only, about a minute
#   ./check.sh shots    also exports the CAD and draws the pictures (needs EGL)
cd "$(dirname "$0")" || exit 1
mkdir -p build
if [ "$1" = shots ]; then cad=""; export MUJOCO_GL=egl; else cad=--check; fi
run() { timeout -k 10 300 "$@" > "build/$log.log" 2>&1; echo $? > "build/$log.rc"; }
log=firmware; run firmware/test/run.sh &
log=mech; run uv run -q mech/build.py $cad &
log=harness; run uv run -q mech/harness.py &
log=strength; run python3 mech/strength.py &
log=touch; run uv run -q mech/touch.py &
log=sim; run uv run -q sim/run.py &
log=course; run env HOST_BUILD=../build/host-course sh -c 'cd course && node --test --test-reporter=dot tests/*.test.mjs && node scripts/check-docs.mjs && uv run -q --with numpy python scripts/figures/build.py --check' &
wait
[ "$1" = shots ] && { uv run -q mech/render.py && uv run -q sim/run.py --shot build/pick.png || exit 1; }
bad=0
for log in firmware mech harness strength touch sim course; do
    rc=$(cat build/$log.rc)
    echo "== $log: exit $rc"; cat "build/$log.log"
    [ "$rc" = 0 ] || bad=1
done
exit $bad
