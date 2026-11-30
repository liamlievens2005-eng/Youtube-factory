"""usage: python3 compose.py WORK SHOT [SHOT ...]  -> upscales frames, burns word-by-word captions, writes WORK/seg/SHOT.mp4"""
import subprocess, sys, os, glob
from PIL import Image, ImageDraw, ImageFont
from common import load, frame_range, FPS
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "engine", "fonts", "Montserrat.ttf")
OW, OH = 1080, 1920
work = sys.argv[1]
story, timing = load(work)
WORDS = timing["words"]
_cap = {}
def cap_img(w):
    """Reference style: white Montserrat ExtraBold, thin dark outline, soft drop shadow."""
    if w in _cap: return _cap[w]
    from PIL import ImageFilter
    f = ImageFont.truetype(FONT, 84)
    try: f.set_variation_by_name("ExtraBold")
    except Exception: pass
    bb = f.getbbox(w, stroke_width=3)
    W_, H_ = bb[2] - bb[0] + 60, bb[3] - bb[1] + 60
    sh = Image.new("RGBA", (W_, H_), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    ds.text((30 - bb[0] + 3, 30 - bb[1] + 6), w, font=f, fill=(0, 0, 0, 200), stroke_width=5, stroke_fill=(0, 0, 0, 200))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(sh)
    d.text((30 - bb[0], 30 - bb[1]), w, font=f, fill=(255, 255, 255), stroke_width=3, stroke_fill=(30, 30, 36))
    _cap[w] = sh; return sh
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
            ci = cap_img(w["w"]); s = 1.1 - 0.1 * min(1, (t - w["s"]) / 0.08)
            ci2 = ci.resize((int(ci.width * s), int(ci.height * s)), Image.BILINEAR)
            if ci2.width > OW - 40:
                r = (OW - 40) / ci2.width; ci2 = ci2.resize((int(ci2.width * r), int(ci2.height * r)))
            im.paste(ci2, (OW // 2 - ci2.width // 2, 1300 - ci2.height // 2), ci2)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait() == 0 and len(files) == f1 - f0:
        os.replace(tmp, out); print("SEG_OK", i)
    else:
        print("SEG_FAIL", i, len(files), f1 - f0)
