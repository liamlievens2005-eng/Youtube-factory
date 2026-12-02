"""Draws Roblox-style face decals (transparent PNGs) into engine/faces/. Run with system python3 (needs Pillow).
The decal covers the front arc of the head; centre of the image = centre of the face."""
import os, math
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces")
S = 512  # supersampled, saved at 256
K = (25, 22, 24, 255)
W = (255, 255, 255, 255)

SS = 2  # draw at 2x and downsample for smooth edges at the 512 px output


class _D2:
    """ImageDraw proxy: takes coordinates in the 512 px design space, draws on the 2x canvas"""
    def __init__(self, im):
        self.d = ImageDraw.Draw(im)

    def __getattr__(self, n):
        f = getattr(self.d, n)

        def call(xy, *a, **k):
            if isinstance(xy, (list, tuple)) and xy and isinstance(xy[0], (list, tuple)):
                xy = [(x * SS, y * SS) for x, y in xy]
            else:
                xy = [v * SS for v in xy]
            for key in ("width", "radius"):
                if key in k:
                    k[key] = int(k[key] * SS)
            if n == "rounded_rectangle" and a:
                a = (a[0] * SS,) + tuple(a[1:])
            return f(xy, *a, **k)
        return call


def canvas():
    im = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0)); return im, _D2(im)

BLINK = False

def eye(d, cx, cy, w=58, h=66, glint=True, wet=False):
    """big cartoon eye: white sclera with a thick outline, large pupil, glint (reference style)"""
    cy += 14   # keep the bigger eyes clear of the brows
    if BLINK:
        arc(d, [cx - 38, cy - 20, cx + 38, cy + 20], 20, 160, 11); return
    h = max(h * 1.25, 52)
    d.ellipse([cx - w, cy - h, cx + w, cy + h], fill=W, outline=K, width=9)
    if wet:   # watery lower half
        d.chord([cx - w + 7, cy - h * 0.1, cx + w - 7, cy + h - 7], 0, 180, fill=(110, 190, 255, 255))
    pw, ph = w * 0.56, h * 0.6
    d.ellipse([cx - pw, cy - ph + h * 0.12, cx + pw, cy + ph + h * 0.12], fill=K)
    if glint:
        d.ellipse([cx - pw * 0.55, cy - ph * 0.55, cx - pw * 0.05, cy - ph * 0.05], fill=W)
        d.ellipse([cx + pw * 0.2, cy + ph * 0.35, cx + pw * 0.45, cy + ph * 0.6], fill=W)

def brow(d, cx, cy, ang=0, length=70, th=13):
    a = math.radians(ang); dx, dy = math.cos(a) * length / 2, math.sin(a) * length / 2
    d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=K, width=th)
    for p in ((cx - dx, cy - dy), (cx + dx, cy + dy)):
        d.ellipse([p[0] - th / 2, p[1] - th / 2, p[0] + th / 2, p[1] + th / 2], fill=K)

def arc(d, box, a0, a1, th=12):
    d.arc(box, a0, a1, fill=K, width=th)

def cbrow(d, cx, cy, tilt=0, bend=10, length=84, th=17):
    """Curved, tapered eyebrow. tilt>0 raises the outer end (for the RIGHT brow pass -tilt to mirror);
    bend>0 arches upward."""
    pts = []
    for k in range(13):
        u = k / 12 - 0.5
        x = cx + u * length
        y = cy - tilt * u * 1.2 - bend * (1 - 4 * u * u)
        pts.append((x, y))
    for k in range(12):
        w = th * (0.65 + 0.35 * math.sin(math.pi * (k + 0.5) / 12))
        d.line([pts[k], pts[k + 1]], fill=K, width=int(w))
    for p, w in ((pts[0], th * 0.65), (pts[-1], th * 0.65)):
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=K)

def blush(d, c, a=110):
    for x in (c - 165, c + 165):
        d.ellipse([x - 38, EY + 75, x + 38, EY + 105], fill=(255, 110, 130, a))

def sweat(d, x, y):
    d.polygon([(x, y - 34), (x - 17, y + 6), (x + 17, y + 6)], fill=(120, 200, 255, 235))
    d.ellipse([x - 17, y - 10, x + 17, y + 22], fill=(120, 200, 255, 235))
    d.ellipse([x - 7, y - 2, x + 2, y + 8], fill=(235, 250, 255, 255))

def wobbly(d, c, y, amp=7, w=55, th=11):
    pts = [(c - w + k * (2 * w / 16), y + (amp if k % 4 in (1, 2) else -amp) * (1 if k % 2 else 0.4)) for k in range(17)]
    d.line(pts, fill=K, width=th, joint="curve")

def closed_eye(d, cx, cy, up=True):
    arc(d, [cx - 32, cy - 22, cx + 32, cy + 22], 200 if up else 20, 340 if up else 160, 11)

EX, EY, MY = 120, 215, 345   # eye x-offset, eye y, mouth y

def face(name):
    im, d = canvas(); c = S // 2
    L, R = c - EX, c + EX
    if name == "smile":
        eye(d, L, EY); eye(d, R, EY)
        cbrow(d, L, EY - 82, 4, 9); cbrow(d, R, EY - 82, -4, 9)
        arc(d, [c - 70, MY - 70, c + 70, MY + 20], 25, 155)
    elif name == "happy":
        closed_eye(d, L, EY + 10); closed_eye(d, R, EY + 10)
        cbrow(d, L, EY - 62, 4, 10); cbrow(d, R, EY - 62, -4, 10); blush(d, c)
        d.chord([c - 85, MY - 60, c + 85, MY + 70], 0, 180, fill=K)
        d.chord([c - 45, MY + 5, c + 45, MY + 62], 200, 340, fill=(230, 90, 110, 255))
    elif name == "grin":
        eye(d, L, EY); eye(d, R, EY)
        cbrow(d, L, EY - 84, 6, 8); cbrow(d, R, EY - 84, -6, 8)
        d.chord([c - 90, MY - 50, c + 90, MY + 60], 0, 180, fill=K)
        d.rectangle([c - 70, MY + 4, c + 70, MY + 22], fill=W)
    elif name == "smirk":
        eye(d, L, EY); eye(d, R, EY)
        brow(d, R, EY - 85, -8, 60)
        arc(d, [c - 30, MY - 60, c + 110, MY + 10], 30, 120)
    elif name == "neutral":
        eye(d, L, EY); eye(d, R, EY)
        cbrow(d, L, EY - 80, 0, 3); cbrow(d, R, EY - 80, 0, 3)
        d.line([(c - 45, MY), (c + 45, MY)], fill=K, width=12)
    elif name == "annoyed":
        eye(d, L, EY + 8, h=36); eye(d, R, EY + 8, h=36)
        for x in (L, R):
            d.rectangle([x - 34, EY - 40, x + 34, EY - 4], fill=(0, 0, 0, 0))
            d.line([(x - 34, EY - 4), (x + 34, EY - 4)], fill=K, width=10)
        brow(d, L, EY - 60, 12); brow(d, R, EY - 60, -12)
        arc(d, [c - 45, MY - 5, c + 45, MY + 55], 200, 340)
    elif name == "angry":
        eye(d, L, EY + 10, h=40); eye(d, R, EY + 10, h=40)
        brow(d, L, EY - 50, 25, 80, 16); brow(d, R, EY - 50, -25, 80, 16)
        arc(d, [c - 60, MY - 5, c + 60, MY + 70], 200, 340, 14)
    elif name in ("scared", "surprised"):
        for x in (L, R):
            if BLINK:
                arc(d, [x - 30, EY - 18, x + 30, EY + 18], 20, 160, 10); continue
            d.ellipse([x - 40, EY - 55, x + 40, EY + 55], fill=W, outline=K, width=9)
            d.ellipse([x - 16, EY - 18, x + 16, EY + 18], fill=K)
        if name == "scared":
            brow(d, L, EY - 90, -18); brow(d, R, EY - 90, 18)
            d.ellipse([c - 42, MY - 25, c + 42, MY + 75], fill=K)
            d.ellipse([c - 25, MY + 25, c + 25, MY + 70], fill=(230, 90, 110, 255))
        else:
            brow(d, L, EY - 95, 0); brow(d, R, EY - 95, 0)
            d.ellipse([c - 28, MY - 10, c + 28, MY + 55], fill=K)
    elif name == "sad":
        eye(d, L, EY + 5, h=44); eye(d, R, EY + 5, h=44)
        brow(d, L, EY - 70, -20); brow(d, R, EY - 70, 20)
        arc(d, [c - 55, MY + 5, c + 55, MY + 65], 200, 340)
    elif name == "crying":
        eye(d, L, EY, wet=True); eye(d, R, EY, wet=True)
        cbrow(d, L, EY - 78, 26, -4); cbrow(d, R, EY - 78, -26, -4)
        for x in (L, R):
            d.rounded_rectangle([x - 15, EY + 40, x + 15, EY + 175], 15, fill=(90, 175, 255, 240))
            d.ellipse([x - 22, EY + 160, x + 22, EY + 205], fill=(90, 175, 255, 240))
        d.chord([c - 70, MY - 10, c + 70, MY + 80], 180, 360, fill=K)
        d.rectangle([c - 55, MY + 18, c + 55, MY + 32], fill=W)
    elif name == "closed":
        closed_eye(d, L, EY, up=False); closed_eye(d, R, EY, up=False)
        d.line([(c - 35, MY), (c + 35, MY)], fill=K, width=11)
    elif name == "creepy":
        eye(d, L, EY, w=22, h=30, glint=False); eye(d, R, EY, w=22, h=30, glint=False)
        d.chord([c - 140, MY - 70, c + 140, MY + 70], 0, 180, fill=K)
        d.chord([c - 125, MY - 55, c + 125, MY + 52], 0, 180, fill=W)
        for k in range(-5, 6):
            d.line([(c + k * 22, MY), (c + k * 22, MY + 45)], fill=K, width=5)
    elif name == "blank":           # eyes added as glowing geometry
        d.line([(c - 40, MY), (c + 40, MY)], fill=K, width=10)
    elif name == "creepy_blank":
        d.chord([c - 140, MY - 70, c + 140, MY + 70], 0, 180, fill=K)
        d.chord([c - 125, MY - 55, c + 125, MY + 52], 0, 180, fill=W)
        for k in range(-5, 6):
            d.line([(c + k * 22, MY), (c + k * 22, MY + 45)], fill=K, width=5)
    elif name == "angry_glow":
        brow(d, L, EY - 50, 25, 80, 16); brow(d, R, EY - 50, -25, 80, 16)
        arc(d, [c - 60, MY - 5, c + 60, MY + 70], 200, 340, 14)
    elif name == "sleepy":
        closed_eye(d, L, EY, up=False); closed_eye(d, R, EY, up=False)
        d.ellipse([c - 18, MY, c + 18, MY + 36], fill=K)
    elif name == "wink":
        eye(d, L, EY); closed_eye(d, R, EY, up=True)
        cbrow(d, L, EY - 84, 4, 10); cbrow(d, R, EY - 62, -8, 6)
        d.chord([c - 70, MY - 45, c + 70, MY + 45], 0, 180, fill=K)
    elif name == "cool":   # sunglasses
        d.rounded_rectangle([L - 70, EY - 45, L + 60, EY + 35], 25, fill=K)
        d.rounded_rectangle([R - 60, EY - 45, R + 70, EY + 35], 25, fill=K)
        d.rectangle([L + 50, EY - 35, R - 50, EY - 20], fill=K)
        arc(d, [c - 60, MY - 50, c + 60, MY + 20], 25, 155)
    elif name == "worried":
        eye(d, L, EY + 6, h=44); eye(d, R, EY + 6, h=44)
        cbrow(d, L, EY - 72, 26, -4); cbrow(d, R, EY - 72, -26, -4)
        wobbly(d, c, MY + 22, 8, 58, 12)
    elif name == "terrified":
        for x in (L, R):
            if BLINK:
                arc(d, [x - 30, EY - 18, x + 30, EY + 18], 20, 160, 10); continue
            d.ellipse([x - 44, EY - 60, x + 44, EY + 60], fill=W, outline=K, width=9)
            d.ellipse([x - 10, EY - 10, x + 10, EY + 10], fill=K)
        cbrow(d, L, EY - 100, 30, -2); cbrow(d, R, EY - 100, -30, -2)
        d.rounded_rectangle([c - 55, MY - 10, c + 55, MY + 60], 22, fill=K)
        d.rectangle([c - 44, MY - 2, c + 44, MY + 10], fill=W)
        sweat(d, R + 95, EY - 70)
    elif name == "determined":
        eye(d, L, EY + 8, h=40); eye(d, R, EY + 8, h=40)
        cbrow(d, L, EY - 54, -24, 2, 84, 19); cbrow(d, R, EY - 54, 24, 2, 84, 19)
        arc(d, [c - 50, MY - 40, c + 50, MY + 12], 30, 150, 12)
    elif name == "relieved":
        closed_eye(d, L, EY + 6, up=False); closed_eye(d, R, EY + 6, up=False)
        cbrow(d, L, EY - 66, 14, 6); cbrow(d, R, EY - 66, -14, 6)
        arc(d, [c - 60, MY - 55, c + 60, MY + 15], 25, 155); sweat(d, R + 95, EY - 60)
    elif name == "suspicious":
        for x in (L, R):
            if BLINK:
                arc(d, [x - 30, EY - 18, x + 30, EY + 18], 20, 160, 10); continue
            d.ellipse([x - 4, EY - 22, x + 44, EY + 34], fill=K)
            d.rectangle([x - 40, EY - 40, x + 50, EY - 8], fill=(0, 0, 0, 0))
            d.line([(x - 30, EY - 8), (x + 50, EY - 8)], fill=K, width=10)
        cbrow(d, L, EY - 48, -16, 0, 80, 18); cbrow(d, R, EY - 78, -6, 8, 76, 15)
        d.line([(c - 30, MY + 10), (c + 50, MY)], fill=K, width=12)
    elif name == "shocked":
        for x in (L, R):
            if BLINK:
                arc(d, [x - 30, EY - 18, x + 30, EY + 18], 20, 160, 10); continue
            d.ellipse([x - 38, EY - 52, x + 38, EY + 52], fill=W, outline=K, width=9)
            d.ellipse([x - 12, EY - 12, x + 12, EY + 12], fill=K)
        cbrow(d, L, EY - 105, 0, 14); cbrow(d, R, EY - 105, 0, 14)
        d.ellipse([c - 36, MY - 15, c + 36, MY + 85], fill=K)
    elif name == "embarrassed":
        eye(d, L, EY + 4, h=42); eye(d, R, EY + 4, h=42)
        cbrow(d, L, EY - 74, 18, -2); cbrow(d, R, EY - 74, -18, -2)
        blush(d, c, 170); wobbly(d, c, MY + 12, 7, 55, 12); sweat(d, R + 95, EY - 70)
    elif name == "evil":
        eye(d, L, EY + 10, h=34, glint=False); eye(d, R, EY + 10, h=34, glint=False)
        cbrow(d, L, EY - 44, -30, -4, 88, 20); cbrow(d, R, EY - 44, 30, -4, 88, 20)
        d.chord([c - 95, MY - 55, c + 95, MY + 55], 0, 180, fill=K)
        d.chord([c - 80, MY - 45, c + 80, MY + 38], 0, 180, fill=W)
    im = im.resize((S, S), Image.LANCZOS)
    im.save(os.path.join(OUT, f"{name}.png"))

HAPPY = {"smile", "happy", "grin", "wink", "cool", "smirk", "relieved", "evil"}
SAD = {"sad", "crying", "worried", "embarrassed"}
FEAR = {"scared", "surprised", "terrified", "shocked"}
ANGRY = {"angry", "angry_glow", "determined"}
CREEPY = {"creepy", "creepy_blank"}

def talk_mouth(im, name):
    """Replace the mouth with an open, speaking mouth that keeps the emotion."""
    d = ImageDraw.Draw(im); c = S // 2   # works on the 512 px image
    d.rectangle([c - 118, MY - 75, c + 118, MY + 95], fill=(0, 0, 0, 0))
    if name in HAPPY:
        d.chord([c - 70, MY - 40, c + 70, MY + 70], 0, 180, fill=K)
        d.chord([c - 38, MY + 22, c + 38, MY + 66], 200, 340, fill=(230, 90, 110, 255))
    elif name in SAD:
        d.chord([c - 55, MY - 5, c + 55, MY + 75], 180, 360, fill=K)
    elif name in FEAR:
        d.ellipse([c - 50, MY - 35, c + 50, MY + 85], fill=K)
        d.ellipse([c - 28, MY + 30, c + 28, MY + 78], fill=(230, 90, 110, 255))
    elif name in ANGRY:
        d.rounded_rectangle([c - 75, MY - 10, c + 75, MY + 60], 25, fill=K)
        d.rectangle([c - 58, MY - 2, c + 58, MY + 14], fill=W)
    elif name in CREEPY:
        d.chord([c - 140, MY - 70, c + 140, MY + 90], 0, 180, fill=K)
        d.chord([c - 125, MY - 55, c + 125, MY + 72], 0, 180, fill=W)
        d.rectangle([c - 115, MY + 18, c + 115, MY + 30], fill=K)
    else:
        d.ellipse([c - 32, MY - 18, c + 32, MY + 42], fill=K)

NAMES = ["smile", "happy", "grin", "smirk", "neutral", "annoyed", "angry", "scared", "surprised", "sad", "crying",
         "closed", "creepy", "blank", "creepy_blank", "angry_glow", "sleepy", "wink", "cool",
         "worried", "terrified", "determined", "relieved", "suspicious", "shocked", "embarrassed", "evil"]
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n in NAMES:
        face(n)
        globals()["BLINK"] = True; face(n); globals()["BLINK"] = False
        os.replace(os.path.join(OUT, f"{n}.png.tmp") if False else os.path.join(OUT, f"{n}.png"), os.path.join(OUT, f"{n}_blink.png")) if False else None
    # regenerate cleanly: base, blink, talk
    for n in NAMES:
        globals()["BLINK"] = False; face(n)
        base = Image.open(os.path.join(OUT, f"{n}.png")).convert("RGBA")
        globals()["BLINK"] = True; face(n); globals()["BLINK"] = False
        os.replace(os.path.join(OUT, f"{n}.png"), os.path.join(OUT, f"{n}_blink.png"))
        base.save(os.path.join(OUT, f"{n}.png"))
        t = base.copy(); talk_mouth(t, n); t.save(os.path.join(OUT, f"{n}_talk.png"))
    sheet = Image.new("RGBA", (128 * 9, 128 * 10), (242, 196, 154, 255))
    k = 0
    for n in NAMES:
        for v in ("", "_blink", "_talk"):
            f = Image.open(os.path.join(OUT, f"{n}{v}.png")).resize((128, 128)); sheet.alpha_composite(f, ((k % 9) * 128, (k // 9) * 128)); k += 1
    sheet.convert("RGB").save("/tmp/faces_sheet.jpg")
    print("FACES_OK", len(NAMES))
