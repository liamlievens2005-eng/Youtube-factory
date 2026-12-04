"""Clean Roblox-style face decals (reference: Roblox story shorts): solid black oval eyes with a glint, thick short brows,
simple black mouths, blush. Girls get lashes + permanent soft blush ("f_" prefix).
Each expression -> [f_]NAME{,_blink,_talk,_talk2,_lookl,_lookr}.png (512 px RGBA).  Usage: python3 make_faces3.py OUTDIR"""
import os, sys, math
from PIL import Image, ImageDraw

S, SS = 512, 3
K = (18, 14, 14, 255)
WH = (255, 255, 255, 255)
MOUTH_IN = (70, 18, 24, 255)
TONGUE = (226, 104, 116, 255)
TEETH = (252, 252, 250, 255)
TEAR = (110, 190, 255, 235)
BLUSH = (255, 140, 140, 110)
EX, EY, MY = 70, 236, 318        # eye x offset, eye centre y, mouth y (pre-zoom)


def P(x, y): return (x * SS, y * SS)


def bez(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in [i / n for i in range(n + 1)]]


def stroke(d, pts, w0, w1=None, col=K):
    w1 = w0 if w1 is None else w1
    for i in range(len(pts) - 1):
        w = w0 + (w1 - w0) * i / max(len(pts) - 2, 1)
        d.line([P(*pts[i]), P(*pts[i + 1])], fill=col, width=max(1, int(w * SS)))
        r = w * SS / 2; x, y = P(*pts[i + 1])
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def eye(d, cx, cy, side, e, look=(0, 0), blink=False, female=False):
    w, h = 15 * e.get("w", 1.0), 21 * e.get("h", 1.0)
    if blink or e.get("closed"):
        up = e.get("happy_closed")
        pts = bez((cx - 16, cy + (4 if up else -2)), (cx, cy + (-12 if up else 8)), (cx + 16, cy + (4 if up else -2)))
        stroke(d, pts, 6.5, 6.5)
        if female:
            stroke(d, [(cx + side * 15, cy), (cx + side * 23, cy - 7)], 4, 2)
        return
    if e.get("half"):            # sleepy/annoyed: flat top lid
        d.chord([P(cx - w, cy - h * 0.2), P(cx + w, cy + h)], 0, 180, fill=K)
        stroke(d, [(cx - w - 3, cy - h * 0.2 + 2), (cx + w + 3, cy - h * 0.2 + 2)], 5, 5)
    elif e.get("angry_lid"):     # angled lid cut (inner corner lower)
        d.ellipse([P(cx - w, cy - h), P(cx + w, cy + h)], fill=K)
        d.polygon([P(cx - side * (w + 6), cy - h * 0.15), P(cx + side * (w + 6), cy - h * 0.75),
                   P(cx + side * (w + 6), cy - h - 10), P(cx - side * (w + 6), cy - h - 10)], fill=(0, 0, 0, 0))
    elif e.get("dot"):           # tiny shocked pupils
        d.ellipse([P(cx - w, cy - h), P(cx + w, cy + h)], fill=WH, outline=K, width=int(4.5 * SS))
        d.ellipse([P(cx - 5, cy - 5), P(cx + 5, cy + 5)], fill=K)
        return
    elif e.get("sparkle"):       # star eyes
        pts = []
        for k in range(10):
            r = h * (1.0 if k % 2 == 0 else 0.45); a = -math.pi / 2 + k * math.pi / 5
            pts.append(P(cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=K)
        return
    else:
        d.ellipse([P(cx - w, cy - h), P(cx + w, cy + h)], fill=K)
    gx, gy = cx - w * 0.3 + look[0] * w * 0.5, cy - h * 0.38
    if not e.get("dead"):
        d.ellipse([P(gx - 4.5, gy - 5.5), P(gx + 4.5, gy + 5.5)], fill=WH)
        d.ellipse([P(gx + w * 0.55 - 2, gy + h * 0.75 - 2), P(gx + w * 0.55 + 2.5, gy + h * 0.75 + 2.5)], fill=WH)
    if female:   # lashes on the outer top
        for k, (dx, dy) in enumerate(((0.55, -0.95), (0.85, -0.7), (1.05, -0.4))):
            x0, y0 = cx + side * w * dx, cy + h * dy
            stroke(d, [(x0, y0), (x0 + side * 9, y0 - 7 + k * 2)], 3.6, 2)
    if e.get("wet"):
        d.chord([P(cx - w + 1, cy), P(cx + w - 1, cy + h)], 0, 180, fill=(120, 195, 255, 230))


def brow(d, cx, cy, side, b, female):
    if b is None:
        return
    y = cy - 36 - b.get("y", 0); ang = b.get("ang", 0)   # ang>0 inner end down (angry), <0 inner up (sad)
    L = 26 if female else 30; th = 6.5 if female else 9.5
    inner = (cx - side * L / 2, y + ang * 0.5); outer = (cx + side * L / 2, y - ang * 0.4)
    mid = ((inner[0] + outer[0]) / 2, (inner[1] + outer[1]) / 2 - b.get("arch", 3))
    stroke(d, bez(inner, mid, outer), th, th * 0.7)


def mouth(d, kind, c=S / 2, y=MY):
    if kind == "smile":
        stroke(d, bez((c - 26, y - 4), (c, y + 16), (c + 26, y - 4)), 6, 6)
    elif kind == "small_smile":
        stroke(d, bez((c - 14, y), (c, y + 8), (c + 14, y)), 5.5, 5.5)
    elif kind == "flat":
        stroke(d, [(c - 15, y + 4), (c + 15, y + 4)], 5.5, 5.5)
    elif kind == "frown":
        stroke(d, bez((c - 20, y + 10), (c, y - 4), (c + 20, y + 10)), 6, 6)
    elif kind == "pout":   # the little "^" mouth from the reference
        stroke(d, [(c - 11, y + 8), (c, y - 2), (c + 11, y + 8)], 5.5, 5.5)
    elif kind == "smirk":
        stroke(d, bez((c - 18, y + 4), (c + 6, y + 8), (c + 22, y - 6)), 5.5, 5.5)
    elif kind == "wavy":
        stroke(d, [(c - 22 + i * 3, y + 5 + 4 * math.sin(i * 1.2)) for i in range(15)], 4.5, 4.5)
    elif kind in ("open_smile", "laugh", "grin"):
        h = {"open_smile": 20, "laugh": 30, "grin": 14}[kind]
        top = bez((c - 28, y - 6), (c, y - 2), (c + 28, y - 6))
        bot = bez((c + 28, y - 6), (c, y + h * 1.7), (c - 28, y - 6))
        d.polygon([P(*p) for p in top + bot], fill=K if kind != "grin" else TEETH)
        if kind != "grin":
            d.chord([P(c - 14, y + h * 0.45), P(c + 14, y + h * 1.15)], 180, 360, fill=TONGUE)
        else:
            stroke(d, top + bot + [top[0]], 5, 5)
            stroke(d, [(c - 22, y + 3), (c + 22, y + 3)], 2.5, 2.5)
    elif kind in ("o", "big_o", "small_o"):
        r = {"o": 10, "big_o": 17, "small_o": 6}[kind]
        d.ellipse([P(c - r * 0.85, y - r * 0.4), P(c + r * 0.85, y + r * 1.6)], fill=K)
    elif kind in ("shout", "scream", "sad_open"):
        hh = {"shout": 22, "scream": 32, "sad_open": 16}[kind]
        top = bez((c - 24, y + 6), (c, y - 8), (c + 24, y + 6))
        bot = bez((c + 24, y + 6), (c, y + 6 + hh), (c - 24, y + 6))
        d.polygon([P(*p) for p in top + bot], fill=K)
        if kind == "shout":
            d.polygon([P(*p) for p in bez((c - 18, y + 2), (c, y - 5), (c + 18, y + 2)) + [(c + 15, y + 6), (c - 15, y + 6)]], fill=TEETH)
    elif kind == "clench":
        d.rounded_rectangle([P(c - 24, y - 3), P(c + 24, y + 13)], int(5 * SS), fill=TEETH, outline=K, width=int(4.5 * SS))
        stroke(d, [(c - 22, y + 5), (c + 22, y + 5)], 2.5, 2.5)
    elif kind == "nervous":
        d.rounded_rectangle([P(c - 24, y), P(c + 24, y + 12)], int(5 * SS), fill=TEETH, outline=K, width=int(4 * SS))
        for xx in (-12, 0, 12):
            stroke(d, [(c + xx, y + 1), (c + xx, y + 11)], 2, 2)
    elif kind == "cat":    # :3
        stroke(d, bez((c - 16, y), (c - 8, y + 10), (c, y)), 5, 5); stroke(d, bez((c, y), (c + 8, y + 10), (c + 16, y)), 5, 5)
    elif kind == "tongue":
        stroke(d, bez((c - 22, y), (c, y + 12), (c + 22, y)), 5.5, 5.5)
        d.chord([P(c - 2, y + 2), P(c + 16, y + 22)], 0, 180, fill=TONGUE)
    elif kind == "creepy":
        poly = bez((c - 60, y - 22), (c, y + 50), (c + 60, y - 22))
        d.polygon([P(*p) for p in poly], fill=K)
        d.polygon([P(*p) for p in bez((c - 52, y - 16), (c, y + 10), (c + 52, y - 16))], fill=TEETH)


def blush(d, strong=False):
    for sd in (-1, 1):
        x = S / 2 + sd * (EX + 6)
        d.ellipse([P(x - 16, EY + 26), P(x + 16, EY + 38)], fill=BLUSH if not strong else (255, 110, 110, 160))


def tears(d, stream=False):
    for sd in (-1, 1):
        x = S / 2 + sd * EX
        if stream:
            d.polygon([P(x - 5, EY + 18), P(x + 5, EY + 18), P(x + 7, EY + 90), P(x - 7, EY + 90)], fill=TEAR)
        else:
            d.ellipse([P(x + sd * 8 - 5, EY + 24), P(x + sd * 8 + 5, EY + 40)], fill=TEAR)


def sweat(d):
    x, y = S / 2 + EX + 40, EY - 52
    d.polygon([P(x, y), P(x - 8, y + 16), P(x + 8, y + 16)], fill=TEAR); d.ellipse([P(x - 8, y + 9), P(x + 8, y + 25)], fill=TEAR)


def anger_mark(d):
    x, y = S / 2 + EX + 34, EY - 58
    for a in range(4):
        ang = a * math.pi / 2 + math.pi / 4
        stroke(d, bez((x + 6 * math.cos(ang), y + 6 * math.sin(ang)), (x + 10 * math.cos(ang + 0.6), y + 10 * math.sin(ang + 0.6)),
                      (x + 14 * math.cos(ang), y + 14 * math.sin(ang))), 4, 4, (220, 40, 40, 255))


# name -> (eyes, brows (None = no brows), mouth, talk mouth, extras)
EXPR = {
    "neutral":       ({}, {}, "small_smile", "o", []),
    "smile":         ({}, {"arch": 4}, "smile", "open_smile", []),
    "happy":         ({"closed": True, "happy_closed": True}, {"y": 4, "arch": 5}, "open_smile", "laugh", ["blush"]),
    "grin":          ({}, {"y": 3}, "grin", "laugh", []),
    "laughing":      ({"closed": True, "happy_closed": True}, {"y": 6, "arch": 6}, "laugh", "laugh", ["blush", "tears"]),
    "smirk":         ({"half": True}, {"ang": -3}, "smirk", "smirk", []),
    "annoyed":       ({"half": True}, {"ang": 8}, "flat", "sad_open", []),
    "angry":         ({"angry_lid": True}, {"ang": 14}, "pout", "shout", ["anger"]),
    "furious":       ({"angry_lid": True}, {"ang": 18}, "shout", "shout", ["anger"]),
    "pout":          ({"angry_lid": True}, {"ang": 12}, "pout", "pout", ["blush"]),
    "scared":        ({"dot": True}, {"ang": -12, "y": 6}, "wavy", "sad_open", ["sweat"]),
    "terrified":     ({"dot": True, "h": 1.15}, {"ang": -14, "y": 10}, "scream", "scream", ["sweat"]),
    "surprised":     ({"h": 1.15}, {"y": 10, "arch": 6}, "o", "big_o", []),
    "shocked":       ({"dot": True, "h": 1.2}, {"y": 12, "arch": 7}, "big_o", "big_o", []),
    "happy_surprised": ({"h": 1.15}, {"y": 10, "arch": 6}, "open_smile", "laugh", ["blush"]),
    "starstruck":    ({"sparkle": True}, {"y": 8}, "open_smile", "laugh", ["blush"]),
    "sad":           ({}, {"ang": -12}, "frown", "sad_open", []),
    "crying":        ({"wet": True}, {"ang": -14}, "sad_open", "sad_open", ["tears"]),
    "sobbing":       ({"closed": True}, {"ang": -16}, "scream", "sad_open", ["stream"]),
    "teary_smile":   ({"wet": True}, {"ang": -8}, "smile", "open_smile", ["tears"]),
    "worried":       ({}, {"ang": -12, "y": 4}, "wavy", "sad_open", []),
    "nervous_smile": ({}, {"ang": -10, "y": 4}, "nervous", "nervous", ["sweat"]),
    "embarrassed":   ({"half": True}, {"ang": -8}, "wavy", "small_o", ["blush_strong"]),
    "guilty":        ({"half": True}, {"ang": -10}, "frown", "sad_open", []),
    "hopeful":       ({"h": 1.1}, {"ang": -8, "y": 6}, "small_smile", "o", []),
    "proud":         ({"closed": True, "happy_closed": True}, {"y": 2}, "smirk", "open_smile", []),
    "disgusted":     ({"half": True}, {"ang": 10}, "wavy", "clench", []),
    "confused":      ({}, {"y": 2}, "wavy", "small_o", ["one_brow"]),
    "suspicious":    ({"half": True}, {"ang": 8}, "flat", "sad_open", ["one_brow"]),
    "determined":    ({"angry_lid": True}, {"ang": 10}, "flat", "shout", []),
    "relieved":      ({"closed": True, "happy_closed": True}, {"ang": -6}, "smile", "open_smile", []),
    "tired":         ({"half": True}, {"ang": -3}, "flat", "o", []),
    "sleepy":        ({"closed": True}, {}, "small_o", "small_o", []),
    "closed":        ({"closed": True}, {}, "small_smile", "o", []),
    "wink":          ({}, {"y": 3}, "grin", "laugh", ["wink"]),
    "cool":          ({"half": True}, {"y": -2}, "smirk", "smirk", []),
    "silly":         ({"closed": True, "happy_closed": True}, {"y": 4}, "tongue", "laugh", []),
    "cute":          ({"closed": True, "happy_closed": True}, {"y": 3}, "cat", "laugh", ["blush"]),
    "evil":          ({"angry_lid": True}, {"ang": 16}, "grin", "laugh", []),
    "creepy":        ({"dot": True}, {}, "creepy", "creepy", []),
    "blank":         ({"dead": True}, None, "flat", "o", []),
    "creepy_blank":  ({"dead": True}, None, "creepy", "creepy", []),
    "angry_glow":    ({"dead": True, "angry_lid": True}, {"ang": 16}, "clench", "shout", []),
}
TALK2 = {"open_smile": "o", "laugh": "open_smile", "shout": "sad_open", "sad_open": "small_o", "big_o": "o", "nervous": "clench",
         "pout": "small_o", "smirk": "small_smile", "o": "small_o", "clench": "o", "scream": "big_o", "small_o": "o"}
VARIANTS = ("", "blink", "talk", "talk2", "lookl", "lookr")


def draw(name, variant="", female=False):
    e, b, m, tm, extras = EXPR[name]
    im = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    look = {"lookl": (-1, 0), "lookr": (1, 0)}.get(variant, (0, 0))
    lx = look[0] * 6
    for side in (-1, 1):
        cx = S / 2 + side * EX
        if "wink" in extras and side > 0 and variant != "blink":
            eye(d, cx + lx, EY, side, dict(e, closed=True, happy_closed=True), female=female)
        else:
            eye(d, cx + lx, EY, side, e, look, variant == "blink", female)
        bb = None if b is None else dict(b)
        if bb is not None and "one_brow" in extras and side > 0:
            bb["y"] = bb.get("y", 0) + 10; bb["ang"] = -6
        brow(d, cx, EY, side, bb, female)
    mk = m
    if variant == "talk": mk = tm
    if variant == "talk2": mk = TALK2.get(tm, "small_o")
    mouth(d, mk)
    if "blush" in extras or (female and "blush_strong" not in extras and name not in ("blank", "creepy_blank", "angry_glow", "creepy")):
        blush(d)
    if "blush_strong" in extras: blush(d, True)
    if "tears" in extras: tears(d)
    if "stream" in extras: tears(d, True)
    if "sweat" in extras: sweat(d)
    if "anger" in extras: anger_mark(d)
    Z = 1.75
    big = im.resize((int(S * SS * Z), int(S * SS * Z)), Image.LANCZOS)
    o = (big.size[0] - S * SS) // 2
    return big.crop((o, o, o + S * SS, o + S * SS)).resize((S, S), Image.LANCZOS)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "faces3"
    os.makedirs(out, exist_ok=True)
    n = 0
    for name in EXPR:
        for female in (False, True):
            for v in VARIANTS:
                im = draw(name, v, female)
                assert im.getbbox(), (name, v)
                im.save(os.path.join(out, ("f_" if female else "") + name + ("_" + v if v else "") + ".png")); n += 1
    print("FACES3_OK", len(EXPR), "expressions", n, "images")
