"""usage: python3 compose.py WORK SHOT [SHOT ...]  -> encodes rendered frames of each shot to WORK/seg/SHOT.mp4 (no captions;
captions are burned in at 1080p60 by finish.py)."""
import subprocess, sys, os, glob
from common import load, frame_range, FPS
work = sys.argv[1]
story, timing = load(work)
os.makedirs(f"{work}/seg", exist_ok=True)
for i in [int(x) for x in sys.argv[2:]]:
    f0, f1 = frame_range(timing, i)
    files = sorted(glob.glob(f"{work}/frames/{i}/*.jpg"))
    out = f"{work}/seg/{i:03d}.mp4"; tmp = out.replace(".mp4", ".tmp.mp4")
    if len(files) != f1 - f0:
        print("SEG_FAIL", i, len(files), f1 - f0); continue
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{work}/frames/{i}/%04d.jpg",
                        "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp])
    if r.returncode == 0:
        os.replace(tmp, out); print("SEG_OK", i)
    else:
        print("SEG_FAIL", i)
