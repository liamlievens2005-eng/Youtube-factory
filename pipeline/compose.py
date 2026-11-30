"""usage: python3 compose.py WORK SHOT [SHOT ...]  -> upscales frames, burns word-by-word captions, writes WORK/seg/SHOT.mp4"""
import subprocess, sys, os, glob
from PIL import Image, ImageDraw, ImageFont
from common import load, frame_range, FPS
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "engine", "fonts", "ArchivoBlack-Regular.ttf")
OW, OH = 1080, 1920
work = sys.argv[1]
story, timing = load(work)
WORDS = timing["words"]
_cap = {}
def cap_img(w):
    if w in _cap: return _cap[w]
    f = ImageFont.truetype(FONT, 118)
    bb = f.getbbox(w, stroke_width=13)
    im = Image.new("RGBA", (bb[2] - bb[0] + 30, bb[3] - bb[1] + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((21 - bb[0], 28 - bb[1]), w, font=f, fill=(0, 0, 0, 160), stroke_width=13, stroke_fill=(0, 0, 0, 160))
    d.text((15 - bb[0], 20 - bb[1]), w, font=f, fill=(255, 229, 59), stroke_width=13, stroke_fill=(20, 18, 30))
    _cap[w] = im; return im
def word_at(t):
    for w in WORDS:
        if w["s"] <= t < w["e"]: return w
os.makedirs(f"{work}/seg", exist_ok=True)
for i in [int(x) for x in sys.argv[2:]]:
    f0, f1 = frame_range(timing, i)
    files = sorted(glob.glob(f"{work}/frames/{i}/*.jpg"))
    out = f"{work}/seg/{i:03d}.mp4"; tmp = out.replace(".mp4", ".tmp.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for k, fn in enumerate(files):
        t = (f0 + k) / FPS
        im = Image.open(fn).convert("RGB").resize((OW, OH), Image.LANCZOS)
        w = word_at(t)
        if w and w["w"]:
            ci = cap_img(w["w"]); s = 1.18 - 0.18 * min(1, (t - w["s"]) / 0.09)
            ci2 = ci.resize((int(ci.width * s), int(ci.height * s)), Image.BILINEAR)
            if ci2.width > OW - 40:
                r = (OW - 40) / ci2.width; ci2 = ci2.resize((int(ci2.width * r), int(ci2.height * r)))
            im.paste(ci2, (OW // 2 - ci2.width // 2, 1240 - ci2.height // 2), ci2)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait() == 0 and len(files) == f1 - f0:
        os.replace(tmp, out); print("SEG_OK", i)
    else:
        print("SEG_FAIL", i, len(files), f1 - f0)
