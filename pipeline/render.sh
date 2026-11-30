#!/bin/bash
# usage: render.sh WORK SHOT [SHOT ...]   renders 3D frames for the given shots into WORK/frames/SHOT/
HERE="$(cd "$(dirname "$0")" && pwd)"; WORK="$(cd "$1" && pwd)"; shift
for i in "$@"; do
  nf=$(cd "$HERE" && python3 -c "from common import *; s,t=load('$WORK'); a,b=frame_range(t,$i); print(b-a)")
  rm -rf "$WORK/frames/$i"; mkdir -p "$WORK/frames/$i" "$WORK/logs"
  xvfb-run -a -s "-screen 0 1280x1024x24" blender -b --python "$HERE/../engine/shot.py" -- "$WORK/story.json" $i $nf "$WORK/frames/$i" > "$WORK/logs/shot_$i.log" 2>&1
  got=$(ls "$WORK/frames/$i" | wc -l)
  if [ "$got" -eq "$nf" ]; then echo "SHOT_OK $i $got/$nf $(date +%T)"; else echo "SHOT_FAIL $i $got/$nf"; grep -E "Error|Traceback" -A5 "$WORK/logs/shot_$i.log" | head -15; fi
done
