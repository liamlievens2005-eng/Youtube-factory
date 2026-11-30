"""Draws Roblox-style face decals (transparent PNGs) into engine/faces/. Run with system python3 (needs Pillow).
The decal covers the front arc of the head; centre of the image = centre of the face."""
import os, math
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces")
S = 512  # supersampled, saved at 256
K = (25, 22, 24, 255)
W = (255, 255, 255, 255)

def canvas():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); return im, ImageDraw.Draw(im)

BLINK = False

def eye(d, cx, cy, w=26, h=52, glint=True):
    if BLINK:
        arc(d, [cx - 30, cy - 18, cx + 30, cy + 18], 20, 160, 10); return
    d.ellipse([cx - w, cy - h, cx + w, cy + h], fill=K)
    if glint:
        d.ellipse([cx - w * 0.45, cy - h * 0.7, cx + w * 0.15, cy - h * 0.15], fill=W)

def brow(d, cx, cy, ang=0, length=70, th=13):
    a = math.radians(ang); dx, dy = math.cos(a) * length / 2, math.sin(a) * length / 2
    d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=K, width=th)
    for p in ((cx - dx, cy - dy), (cx + dx, cy + dy)):
        d.ellipse([p[0] - th / 2, p[1] - th / 2, p[0] + th / 2, p[1] + th / 2], fill=K)

def arc(d, box, a0, a1, th=12):
    d.arc(box, a0, a1, fill=K, width=th)

def closed_eye(d, cx, cy, up=True):
    arc(d, [cx - 32, cy - 22, cx + 32, cy + 22], 200 if up else 20, 340 if up else 160, 11)

EX, EY, MY = 95, 215, 330   # eye x-offset, eye y, mouth y

def face(name):
    im, d = canvas(); c = S // 2
    L, R = c - EX, c + EX
    if name == "smile":
        eye(d, L, EY); eye(d, R, EY)
        arc(d, [c - 70, MY - 70, c + 70, MY + 20], 25, 155)
    elif name == "happy":
        closed_eye(d, L, EY + 10); closed_eye(d, R, EY + 10)
        d.chord([c - 85, MY - 60, c + 85, MY + 70], 0, 180, fill=K)
        d.chord([c - 45, MY + 5, c + 45, MY + 62], 200, 340, fill=(230, 90, 110, 255))
    elif name == "grin":
        eye(d, L, EY); eye(d, R, EY)
        d.chord([c - 90, MY - 50, c + 90, MY + 60], 0, 180, fill=K)
        d.rectangle([c - 70, MY + 4, c + 70, MY + 22], fill=W)
    elif name == "smirk":
        eye(d, L, EY); eye(d, R, EY)
        brow(d, R, EY - 85, -8, 60)
        arc(d, [c - 30, MY - 60, c + 110, MY + 10], 30, 120)
    elif name == "neutral":
        eye(d, L, EY); eye(d, R, EY)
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
        closed_eye(d, L, EY, up=False); closed_eye(d, R, EY, up=False)
        brow(d, L, EY - 60, -22); brow(d, R, EY - 60, 22)
        for x in (L, R):
            d.rounded_rectangle([x - 14, EY + 20, x + 14, EY + 150], 14, fill=(110, 190, 255, 230))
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
        d.chord([c - 70, MY - 45, c + 70, MY + 45], 0, 180, fill=K)
    elif name == "cool":   # sunglasses
        d.rounded_rectangle([L - 70, EY - 45, L + 60, EY + 35], 25, fill=K)
        d.rounded_rectangle([R - 60, EY - 45, R + 70, EY + 35], 25, fill=K)
        d.rectangle([L + 50, EY - 35, R - 50, EY - 20], fill=K)
        arc(d, [c - 60, MY - 50, c + 60, MY + 20], 25, 155)
    im = im.resize((256, 256), Image.LANCZOS)
    im.save(os.path.join(OUT, f"{name}.png"))

HAPPY = {"smile", "happy", "grin", "wink", "cool", "smirk"}
SAD = {"sad", "crying"}
FEAR = {"scared", "surprised"}
ANGRY = {"angry", "angry_glow"}
CREEPY = {"creepy", "creepy_blank"}

def talk_mouth(im, name):
    """Replace the mouth with an open, speaking mouth that keeps the emotion."""
    d = ImageDraw.Draw(im); c = S // 2
    d.rectangle([c - 150, MY - 75, c + 150, MY + 95], fill=(0, 0, 0, 0))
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
         "closed", "creepy", "blank", "creepy_blank", "angry_glow", "sleepy", "wink", "cool"]
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n in NAMES:
        face(n)
        globals()["BLINK"] = True; face(n); globals()["BLINK"] = False
        os.replace(os.path.join(OUT, f"{n}.png.tmp") if False else os.path.join(OUT, f"{n}.png"), os.path.join(OUT, f"{n}_blink.png")) if False else None
    # regenerate cleanly: base, blink, talk
    for n in NAMES:
        globals()["BLINK"] = False; face(n)
        base = Image.open(os.path.join(OUT, f"{n}.png")).convert("RGBA").resize((S, S))
        globals()["BLINK"] = True; face(n); globals()["BLINK"] = False
        os.replace(os.path.join(OUT, f"{n}.png"), os.path.join(OUT, f"{n}_blink.png"))
        base.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, f"{n}.png"))
        t = base.copy(); talk_mouth(t, n); t.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, f"{n}_talk.png"))
    sheet = Image.new("RGBA", (128 * 9, 128 * 7), (242, 196, 154, 255))
    k = 0
    for n in NAMES:
        for v in ("", "_blink", "_talk"):
            f = Image.open(os.path.join(OUT, f"{n}{v}.png")).resize((128, 128)); sheet.alpha_composite(f, ((k % 9) * 128, (k // 9) * 128)); k += 1
    sheet.convert("RGB").save("/tmp/faces_sheet.jpg")
    print("FACES_OK", len(NAMES))
