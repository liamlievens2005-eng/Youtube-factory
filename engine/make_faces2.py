"""Hand-drawn style face decals (reference: detailed Roblox story faces): almond eyes with heavy upper lash line,
lids that close for tired/angry looks, lower lash line, eye bags, nose line, tapered brows, mouths with teeth/tongue.
Each expression -> NAME.png, NAME_blink.png, NAME_talk.png, NAME_talk2.png, NAME_lookl.png, NAME_lookr.png (512 px RGBA).
Usage: python3 make_faces2.py OUTDIR"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFilter

S, SS = 512, 3
K = (28, 20, 20, 255)          # line colour (very dark brown)
BR = (52, 33, 24, 255)         # brows
W = (252, 250, 247, 255)       # sclera
IRIS = (58, 38, 30, 255)
TEETH = (250, 248, 240, 255)
MOUTH = (92, 24, 32, 255)
TONGUE = (222, 98, 110, 255)
TEAR = (120, 195, 255, 235)
BLUSH = (240, 110, 110, 70)
SHADE = (90, 50, 40, 60)       # eye bags / creases
EX, EY, MY = 98, 238, 370      # eye x offset, eye centre y, mouth y


def P(x, y): return (x * SS, y * SS)


def bez(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in [i / n for i in range(n + 1)]]


def stroke(d, pts, w0, w1=None, col=K):
    """tapered polyline (w0 -> w1)"""
    w1 = w0 if w1 is None else w1
    n = len(pts)
    for i in range(n - 1):
        w = w0 + (w1 - w0) * i / max(n - 2, 1)
        d.line([P(*pts[i]), P(*pts[i + 1])], fill=col, width=max(1, int(w * SS)))
        r = w * SS / 2
        x, y = P(*pts[i + 1])
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def eye(d, im, cx, cy, side, e, look=(0, 0), blink=False):
    """side: -1 = left of image, +1 = right. e: dict of eye params"""
    w = e.get("w", 52); h = e.get("h", 34) * e.get("open", 1.0)
    tilt = e.get("tilt", 0) * side          # >0: outer corner up (happy squint), inner-down handled by lid
    lid = e.get("lid", 0.0)                 # 0 open .. 1 closed (upper lid drop)
    lidang = e.get("lidang", 0.0)           # angry: inner corner of lid lower (+) / sad: inner higher (-)
    lower = e.get("lower", 0.0)             # lower lid raise (smile squint)
    if blink or e.get("closed"):
        curve = -12 if e.get("happy_closed") else 6
        pts = bez((cx - w, cy + 2 - tilt), (cx, cy + curve + 6), (cx + w, cy + 2 + tilt))
        stroke(d, pts, 7, 5)
        stroke(d, [(cx + side * w * 0.95, cy + 2 + tilt), (cx + side * (w + 10), cy - 4 + tilt)], 5, 2)
        return
    # almond outline points
    top = bez((cx - w, cy + tilt * -1), (cx, cy - h * 1.35), (cx + w, cy + tilt))
    bot = bez((cx + w, cy + tilt), (cx, cy + h * 1.15 - lower * h * 1.2), (cx - w, cy - tilt))
    m = Image.new("L", im.size, 0); md = ImageDraw.Draw(m)
    md.polygon([P(*p) for p in top + bot], fill=255)
    # upper lid mask (lid drop + angle)
    if lid > 0 or lidang:
        inner = cx - side * w; outer = cx + side * w
        ly_in = cy - h * (1.0 - lid * 2.0) + lidang * h * 0.9
        ly_out = cy - h * (1.0 - lid * 2.0) - lidang * h * 0.3
        md.polygon([P(inner - side * 5, cy - h * 3), P(outer + side * 5, cy - h * 3), P(outer + side * 5, ly_out), P(inner - side * 5, ly_in)], fill=0)
    eye_l = Image.new("RGBA", im.size, (0, 0, 0, 0)); ed = ImageDraw.Draw(eye_l)
    ed.rectangle([0, 0, im.size[0], im.size[1]], fill=W)
    # iris + pupil + glints
    ir = e.get("iris", 24) * (0.75 if e.get("small_pupil") else 1.0)
    ix, iy = cx + look[0] * w * 0.42, cy + look[1] * h * 0.5 + 2
    ed.ellipse([P(ix - ir, iy - ir * 1.08), P(ix + ir, iy + ir * 1.08)], fill=IRIS)
    pr = ir * 0.55
    ed.ellipse([P(ix - pr, iy - pr), P(ix + pr, iy + pr)], fill=(14, 10, 10, 255))
    if not e.get("dead"):
        ed.ellipse([P(ix - ir * 0.55, iy - ir * 0.75), P(ix - ir * 0.05, iy - ir * 0.25)], fill=(255, 255, 255, 255))
        ed.ellipse([P(ix + ir * 0.25, iy + ir * 0.3), P(ix + ir * 0.5, iy + ir * 0.55)], fill=(255, 255, 255, 230))
    if e.get("wet"):
        ed.chord([P(cx - w, cy - 2), P(cx + w, cy + h * 1.3)], 0, 180, fill=(140, 205, 255, 150))
    im.paste(eye_l, (0, 0), m)
    # upper lash line follows the (possibly dropped) lid
    if lid > 0 or lidang:
        inner = cx - side * w; outer = cx + side * w
        ly_in = max(cy - h * (1.0 - lid * 2.0) + lidang * h * 0.9, cy - h * 1.2)
        ly_out = max(cy - h * (1.0 - lid * 2.0) - lidang * h * 0.3, cy - h * 1.2)
        lash = bez((inner, ly_in + 4), ((inner + outer) / 2, (ly_in + ly_out) / 2 - 3), (outer, ly_out))
    else:
        lash = top if side > 0 else top[::-1]
        lash = [(x, y) for x, y in (top if side > 0 else top[::-1])]
    lash = sorted(lash, key=lambda p: p[0] * side)
    stroke(d, lash, 5, 9)
    ox, oy = lash[-1]
    stroke(d, [(ox, oy), (ox + side * 9, oy - 6)], 6, 2)                   # outer flick
    lowpts = [p for p in bot]
    stroke(d, lowpts[len(lowpts) // 6: -len(lowpts) // 3] if side > 0 else lowpts[len(lowpts) // 3: -len(lowpts) // 6], 2.5, 2.5)
    if e.get("crease"):
        stroke(d, bez((cx - w * 0.7, cy - h * 1.25 - 6), (cx, cy - h * 1.65 - 8), (cx + w * 0.7, cy - h * 1.25 - 6)), 2.5, 2.5, SHADE)
    if e.get("bags"):
        stroke(d, bez((cx - w * 0.6, cy + h * 1.2 + 6), (cx, cy + h * 1.55 + 8), (cx + w * 0.6, cy + h * 1.2 + 6)), 3, 3, SHADE)


def brow(d, cx, cy, side, b):
    y = cy - b.get("y", 62) * 1.1; ang = b.get("ang", 0)   # ang>0: inner end down (angry), <0: inner up (sad)
    arch = b.get("arch", 8); L = b.get("len", 62); th = b.get("th", 12)
    inner = (cx - side * L * 0.55, y + ang * 0.6)
    outer = (cx + side * L * 0.55, y - ang * 0.25 + b.get("outer", 0))
    mid = ((inner[0] + outer[0]) / 2, (inner[1] + outer[1]) / 2 - arch)
    stroke(d, bez(inner, mid, outer), th, th * 0.35, BR)


def nose(d):
    c = S / 2
    stroke(d, bez((c + 6, 300), (c + 14, 318), (c + 2, 326)), 3.5, 2.5, (120, 70, 55, 200))


def mouth(d, kind, c=S / 2, y=MY, w=1.0):
    if kind == "smile":
        stroke(d, bez((c - 40 * w, y - 6), (c, y + 22), (c + 40 * w, y - 6)), 5, 5)
    elif kind == "soft":
        stroke(d, bez((c - 26 * w, y), (c, y + 10), (c + 26 * w, y)), 4.5, 4.5)
    elif kind == "flat":
        stroke(d, [(c - 24 * w, y + 4), (c + 24 * w, y + 4)], 4.5, 4.5)
    elif kind == "frown":
        stroke(d, bez((c - 30 * w, y + 12), (c, y - 6), (c + 30 * w, y + 12)), 5, 5)
    elif kind == "small_frown":
        stroke(d, bez((c - 18, y + 8), (c, y), (c + 18, y + 8)), 4, 4)
    elif kind == "smirk":
        stroke(d, bez((c - 26, y + 6), (c + 10, y + 10), (c + 36, y - 8)), 4.5, 4.5)
    elif kind == "wavy":
        stroke(d, [(c - 32 + i * 4, y + 6 + 5 * math.sin(i * 1.1)) for i in range(17)], 4, 4)
    elif kind in ("grin", "laugh", "open_smile", "teeth_smile"):
        h = {"grin": 26, "laugh": 44, "open_smile": 32, "teeth_smile": 22}[kind]
        poly = bez((c - 46 * w, y - 8), (c, y + h * 1.6), (c + 46 * w, y - 8))
        d.polygon([P(*p) for p in poly], fill=MOUTH)
        d.polygon([P(*p) for p in bez((c - 40 * w, y - 6), (c, y + 2), (c + 40 * w, y - 6)) + [(c + 36 * w, y + 2), (c - 36 * w, y + 2)]], fill=TEETH)
        if kind in ("laugh", "open_smile"):
            d.chord([P(c - 24, y + h * 0.45), P(c + 24, y + h * 1.05)], 180, 360, fill=TONGUE)
        stroke(d, poly, 4.5, 4.5)
        stroke(d, bez((c - 46 * w, y - 8), (c, y - 2), (c + 46 * w, y - 8)), 4, 4)
    elif kind in ("o", "big_o", "small_o"):
        r = {"o": 16, "big_o": 26, "small_o": 9}[kind]
        d.ellipse([P(c - r * 0.85, y - r * 0.6), P(c + r * 0.85, y + r * 1.5)], fill=MOUTH, outline=K, width=int(4 * SS))
        if kind == "big_o":
            d.chord([P(c - r * 0.55, y + r * 0.5), P(c + r * 0.55, y + r * 1.3)], 180, 360, fill=TONGUE)
    elif kind in ("shout", "scream", "sad_open", "talk_sad"):
        hh = {"shout": 36, "scream": 52, "sad_open": 28, "talk_sad": 20}[kind]
        top = bez((c - 38, y + 8), (c, y - 10), (c + 38, y + 8))
        bot = bez((c + 34, y + 10), (c, y + 10 + hh), (c - 34, y + 10))
        d.polygon([P(*p) for p in top + bot], fill=MOUTH)
        if kind in ("shout", "scream"):
            d.polygon([P(*p) for p in bez((c - 30, y + 4), (c, y - 6), (c + 30, y + 4)) + [(c + 26, y + 12), (c - 26, y + 12)]], fill=TEETH)
        d.chord([P(c - 20, y + hh * 0.55), P(c + 20, y + 8 + hh)], 180, 360, fill=TONGUE)
        stroke(d, top + bot + [top[0]], 4.5, 4.5)
    elif kind == "clench":
        d.rounded_rectangle([P(c - 40, y - 4), P(c + 40, y + 20)], int(8 * SS), fill=TEETH, outline=K, width=int(4.5 * SS))
        stroke(d, [(c - 38, y + 8), (c + 38, y + 8)], 2.5, 2.5)
        for xx in (-20, 0, 20):
            stroke(d, [(c + xx, y - 2), (c + xx, y + 18)], 2, 2)
    elif kind == "pout":
        stroke(d, bez((c - 20, y + 10), (c, y - 4), (c + 20, y + 10)), 5, 5)
        stroke(d, bez((c - 10, y + 16), (c, y + 20), (c + 10, y + 16)), 3, 3, (150, 70, 70, 200))
    elif kind == "nervous":
        poly = bez((c - 40, y), (c, y + 18), (c + 40, y))
        d.polygon([P(*p) for p in poly], fill=TEETH)
        stroke(d, poly + [poly[0]], 4, 4)
        for xx in (-22, -8, 6, 20):
            stroke(d, [(c + xx, y + 1), (c + xx, y + 12)], 1.8, 1.8)
    elif kind == "disgust":
        stroke(d, [(c - 30, y + 10), (c - 14, y + 2), (c, y + 8), (c + 14, y + 0), (c + 30, y + 6)], 4.5, 4.5)
    elif kind == "creepy":
        poly = bez((c - 90, y - 30), (c, y + 70), (c + 90, y - 30))
        d.polygon([P(*p) for p in poly], fill=MOUTH)
        d.polygon([P(*p) for p in bez((c - 84, y - 26), (c, y + 14), (c + 84, y - 26))], fill=TEETH)
        stroke(d, poly + [poly[0]], 5, 5)


def tears(d, side_list=(-1, 1), stream=False):
    for sd in side_list:
        x = S / 2 + sd * (EX + 10)
        if stream:
            d.polygon([P(x - 6, EY + 26), P(x + 6, EY + 26), P(x + 9, EY + 120), P(x - 9, EY + 120)], fill=TEAR)
        d.ellipse([P(x - 7, EY + 40), P(x + 7, EY + 62)], fill=TEAR)


def blush(d, a=70):
    for sd in (-1, 1):
        x = S / 2 + sd * (EX + 22)
        for k in range(4):
            stroke(d, [(x - 16 + k * 9, EY + 52), (x - 22 + k * 9, EY + 64)], 3, 3, (220, 90, 90, 150))


def sweat(d):
    x, y = S / 2 + EX + 70, EY - 70
    d.polygon([P(x, y), P(x - 10, y + 22), P(x + 10, y + 22)], fill=TEAR)
    d.ellipse([P(x - 10, y + 12), P(x + 10, y + 32)], fill=TEAR)


# name -> (eye params, brow params, mouth, talk mouth, extras)
E0 = {}
EXPR = {
    "neutral":     ({}, {}, "soft", "sad_open", []),
    "smile":       ({"lower": 0.25, "tilt": 2}, {"arch": 10}, "smile", "open_smile", []),
    "happy":       ({"lower": 0.45, "tilt": 3}, {"y": 68, "arch": 12}, "open_smile", "laugh", ["blush"]),
    "grin":        ({"lower": 0.35}, {"y": 66, "arch": 10}, "grin", "laugh", []),
    "laughing":    ({"closed": True, "happy_closed": True, "tilt": 4}, {"y": 70, "arch": 14}, "laugh", "laugh", ["blush"]),
    "smirk":       ({"lid": 0.25, "lower": 0.15}, {"ang": -2, "outer": -10}, "smirk", "smirk", []),
    "annoyed":     ({"lid": 0.42, "crease": True}, {"ang": 10, "y": 54}, "flat", "talk_sad", []),
    "angry":       ({"lid": 0.25, "lidang": 0.55, "small_pupil": True}, {"ang": 20, "y": 50, "th": 13}, "clench", "shout", []),
    "furious":     ({"lid": 0.2, "lidang": 0.7, "small_pupil": True}, {"ang": 26, "y": 46, "th": 14}, "shout", "scream", []),
    "scared":      ({"open": 1.2, "small_pupil": True}, {"ang": -14, "y": 72}, "wavy", "sad_open", ["sweat"]),
    "terrified":   ({"open": 1.35, "small_pupil": True}, {"ang": -18, "y": 80}, "scream", "scream", ["sweat"]),
    "surprised":   ({"open": 1.25}, {"y": 80, "arch": 14}, "o", "big_o", []),
    "shocked":     ({"open": 1.35, "small_pupil": True}, {"y": 84, "arch": 16}, "big_o", "big_o", []),
    "happy_surprised": ({"open": 1.2, "lower": 0.2}, {"y": 80, "arch": 14}, "open_smile", "laugh", ["blush"]),
    "sad":         ({"lid": 0.15, "lidang": -0.45}, {"ang": -14, "y": 64}, "frown", "talk_sad", []),
    "crying":      ({"lid": 0.1, "lidang": -0.5, "wet": True}, {"ang": -18, "y": 66}, "sad_open", "sad_open", ["tears"]),
    "sobbing":     ({"closed": True, "tilt": -2}, {"ang": -20, "y": 66}, "scream", "sad_open", ["tears_stream"]),
    "teary_smile": ({"lower": 0.3, "wet": True}, {"ang": -10, "y": 66}, "smile", "open_smile", ["tears"]),
    "worried":     ({"lidang": -0.35}, {"ang": -14, "y": 68}, "wavy", "talk_sad", []),
    "nervous_smile": ({"lidang": -0.3}, {"ang": -12, "y": 68}, "nervous", "nervous", ["sweat"]),
    "embarrassed": ({"lid": 0.2, "lidang": -0.3}, {"ang": -10, "y": 64}, "wavy", "small_o", ["blush"]),
    "guilty":      ({"lid": 0.3, "lidang": -0.4}, {"ang": -12, "y": 60}, "small_frown", "talk_sad", []),
    "hopeful":     ({"open": 1.1, "lower": 0.1}, {"ang": -10, "y": 72, "arch": 12}, "soft", "o", []),
    "proud":       ({"lid": 0.3, "lower": 0.3}, {"y": 68, "arch": 12}, "smile", "open_smile", []),
    "pout":        ({"lid": 0.15}, {"ang": 8, "y": 60}, "pout", "pout", []),
    "disgusted":   ({"lid": 0.35, "lower": 0.25}, {"ang": 14, "y": 56}, "disgust", "clench", []),
    "confused":    ({"open": 1.1}, {"y": 66, "ang": 0}, "wavy", "small_o", ["one_brow"]),
    "suspicious":  ({"lid": 0.48, "look": (0.6, 0)}, {"ang": 10, "y": 56}, "flat", "talk_sad", ["one_brow"]),
    "determined":  ({"lid": 0.2, "lidang": 0.35}, {"ang": 14, "y": 54, "th": 13}, "flat", "shout", []),
    "relieved":    ({"closed": True, "happy_closed": True}, {"ang": -6, "y": 68}, "smile", "open_smile", []),
    "tired":       ({"lid": 0.55, "bags": True, "crease": True}, {"y": 58, "ang": -4}, "flat", "talk_sad", []),
    "sleepy":      ({"lid": 0.7, "bags": True}, {"y": 60}, "small_o", "small_o", []),
    "closed":      ({"closed": True}, {"y": 62}, "soft", "sad_open", []),
    "wink":        ({"lower": 0.3}, {"y": 68, "arch": 12}, "grin", "laugh", ["wink"]),
    "cool":        ({"lid": 0.4}, {"y": 58, "ang": 4}, "smirk", "smirk", []),
    "evil":        ({"lid": 0.35, "lidang": 0.5, "lower": 0.25}, {"ang": 22, "y": 50}, "grin", "laugh", []),
    "creepy":      ({"open": 1.3, "small_pupil": True}, {"ang": 6, "y": 70}, "creepy", "creepy", []),
    "blank":       ({"dead": True, "iris": 0}, {"y": 62}, "flat", "o", []),
    "creepy_blank": ({"dead": True, "iris": 0}, {"y": 62}, "creepy", "creepy", []),
    "angry_glow":  ({"dead": True, "iris": 0, "lidang": 0.5, "lid": 0.2}, {"ang": 22, "y": 50}, "clench", "shout", []),
}


def draw(name, variant=""):
    e, b, m, tm, extras = EXPR[name]
    im = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    look = e.get("look", (0, 0))
    if variant == "lookl": look = (-0.75, 0)
    if variant == "lookr": look = (0.75, 0)
    blink = variant == "blink"
    for side in (-1, 1):
        cx = S / 2 + side * EX
        if "wink" in extras and side > 0 and not blink:
            eye(d, im, cx, EY, side, dict(e, closed=True, happy_closed=True))
        else:
            eye(d, im, cx, EY, side, e, look, blink)
        bb = dict(b)
        if "one_brow" in extras and side > 0:
            bb["y"] = b.get("y", 62) + 14; bb["ang"] = -8
        brow(d, cx, EY, side, bb)
    nose(d)
    mk = m
    if variant == "talk": mk = tm
    if variant == "talk2": mk = {"smile": "o", "open_smile": "o", "laugh": "open_smile", "grin": "o"}.get(tm, "small_o" if tm not in ("scream", "creepy") else tm)
    mouth(d, mk)
    if "blush" in extras: blush(d)
    if "tears" in extras: tears(d)
    if "tears_stream" in extras: tears(d, stream=True)
    if "sweat" in extras: sweat(d)
    Z = 1.32   # zoom about the face centre: bigger, bolder features (reference proportions)
    big = im.resize((int(S * SS * Z), int(S * SS * Z)), Image.LANCZOS)
    o = (big.size[0] - S * SS) // 2
    return big.crop((o, o + int(22 * SS), o + S * SS, o + S * SS + int(22 * SS))).resize((S, S), Image.LANCZOS)


VARIANTS = ("", "blink", "talk", "talk2", "lookl", "lookr")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "faces2"
    os.makedirs(out, exist_ok=True)
    for n in EXPR:
        for v in VARIANTS:
            im = draw(n, v)
            assert im.getbbox(), (n, v)
            im.save(os.path.join(out, n + ("_" + v if v else "") + ".png"))
    print("FACES2_OK", len(EXPR), "expressions", len(EXPR) * len(VARIANTS), "images")
