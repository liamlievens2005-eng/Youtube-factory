"""usage: python3 compose.py WORK SHOT [SHOT ...]  -> encodes rendered frames of each shot to WORK/seg/SHOT.mp4 (no captions;
captions are burned in at 1080p60 by finish.py)."""
import subprocess, sys, os, glob
from common import load, frame_range, FPS
work = sys.argv[1]
story, timing = load(work)
os.makedirs(f"{work}/seg", exist_ok=True)
# colour grades (per shot "grade", else story "grade"; "none" = untouched)
GRADES = {
    "cinematic": "eq=contrast=1.06:saturation=1.05,vignette=angle=0.45",
    "cold": "colorbalance=rs=-0.06:gs=-0.01:bs=0.08:rm=-0.04:bm=0.06,eq=contrast=1.05:saturation=0.88,vignette=angle=0.5",
    "warm": "colorbalance=rs=0.07:bs=-0.06:rm=0.05:bm=-0.04,eq=saturation=1.08,vignette=angle=0.45",
    "dark": "eq=brightness=-0.06:contrast=1.12:saturation=0.82,vignette=angle=0.65",
    "night": "colorbalance=rs=-0.08:bs=0.12:rm=-0.05:bm=0.08,eq=brightness=-0.05:contrast=1.1:saturation=0.8,vignette=angle=0.6",
    "horror": "colorbalance=rs=-0.04:gs=0.03:bs=0.05,eq=brightness=-0.08:contrast=1.18:saturation=0.55,vignette=angle=0.75",
    "dream": "gblur=sigma=0.6,eq=brightness=0.04:saturation=1.15,vignette=angle=0.4",
    "none": None,
}
for i in [int(x) for x in sys.argv[2:]]:
    f0, f1 = frame_range(timing, i)
    files = sorted(glob.glob(f"{work}/frames/{i}/*.jpg"))
    out = f"{work}/seg/{i:03d}.mp4"; tmp = out.replace(".mp4", ".tmp.mp4")
    if len(files) != f1 - f0:
        print("SEG_FAIL", i, len(files), f1 - f0); continue
    g = story["shots"][i].get("grade", story.get("grade", "cinematic"))
    vf = GRADES.get(g, g if g and "=" in g else GRADES["cinematic"])
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{work}/frames/{i}/%04d.jpg"] + (["-vf", vf] if vf else []) + [
                        "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp])
    if r.returncode == 0:
        os.replace(tmp, out); print("SEG_OK", i)
    else:
        print("SEG_FAIL", i)
