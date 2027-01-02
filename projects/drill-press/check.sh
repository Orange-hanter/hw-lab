#!/bin/sh
# Checks of the project side by side: calculations, firmware, and the board where KiCad is installed. Exit 1 if one fails.
cd "$(dirname "$0")" || exit 1
mkdir -p build
run() { timeout -k 10 300 "$@" > "build/$log.log" 2>&1; echo $? > "build/$log.rc"; }
all="calc firmware"
log=calc; run python3 check.py &
log=firmware; run make -s -C firmware test &
if command -v kicad-cli > /dev/null || [ -d /Applications/KiCad ]; then
    all="$all board netlist"
    log=board; run ../../hw check drill-press-ctl &
    log=netlist; run python3 ../drill-press-ctl/check_netlist.py &
fi
wait
bad=0
for log in $all; do
    rc=$(cat "build/$log.rc")
    [ "$rc" = 0 ] || { bad=1; echo "== $log: exit $rc"; cat "build/$log.log"; }
done
exit $bad
