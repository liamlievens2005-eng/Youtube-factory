#!/bin/bash
# usage: preview.sh WORK  -> renders one still per shot (middle frame) and a contact sheet WORK/preview.jpg
HERE="$(cd "$(dirname "$0")" && pwd)"; WORK="$(cd "$1" && pwd)"
n=$(python3 -c "import json;print(len(json.load(open('$WORK/story.json'))['shots']))")
for ((i=0;i<n;i++)); do
  nf=$(cd "$HERE" && python3 -c "from common import *; s,t=load('$WORK'); a,b=frame_range(t,$i); print(b-a)")
  xvfb-run -a -s "-screen 0 1280x1024x24" blender -b --python "$HERE/../engine/shot.py" -- "$WORK/story.json" $i $nf "$WORK/preview/$i" $((nf*6/10)) > /dev/null 2>&1 || echo "PREVIEW_FAIL $i"
done
python3 - "$WORK" <<'PY'
import sys, glob
from PIL import Image
w = sys.argv[1]; fs = []
for d in sorted(glob.glob(f"{w}/preview/*"), key=lambda p: int(p.rsplit("/", 1)[1])):
    g = glob.glob(d + "/*.jpg"); fs.append(g[0] if g else None)
cols = 8; rows = (len(fs) + cols - 1) // cols
s = Image.new("RGB", (cols * 180, rows * 320))
for k, f in enumerate(fs):
    if f: s.paste(Image.open(f).resize((180, 320)), ((k % cols) * 180, (k // cols) * 320))
s.save(f"{w}/preview.jpg", quality=85); print("PREVIEW_OK", len(fs))
PY
