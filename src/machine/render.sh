#!/bin/bash
# PY=python with bpy, OUT=frame folder. Four workers; reruns skip finished frames.
cd "$(dirname "$0")"; PY=${PY:-python}; OUT=${OUT:?}
$PY dream.py && $PY sim.py || exit 1
one(){ $PY render.py "$@" 2>&1 | grep -E "FR|Error|line " >> "$OUT/log"; }
mkdir -p "$OUT"
stills(){ for x in "hero 0" "hero 90" "reroute 0" "reroute 50" "restock 0" "breach 0" "gan 0" "footer 0" "footer 124"; do set -- $x; STILL=1 one $1 1200 48 "$OUT" $2 $(($2+1)) 1 4; done; }
[ "$1" = motion ] || stills
for k in 0 1 2 3; do (for id in hero reroute restock breach gan footer; do one $id 640 10 "$OUT" $k 150 4 1; done) & done; wait
