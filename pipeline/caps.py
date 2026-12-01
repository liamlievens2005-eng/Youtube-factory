"""Word-by-word captions in the reference style (yellow Montserrat ExtraBold, thick dark outline, soft shadow).
Override colour per story with "caption_color": "ffe11a" (hex)."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "engine", "fonts", "Montserrat.ttf")
_cap = {}
CAP_RGB = (255, 225, 26)
def cap_img(w, size=84):
    k = (w, size, CAP_RGB)
    if k in _cap: return _cap[k]
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_name("ExtraBold")
    except Exception: pass
    bb = f.getbbox(w, stroke_width=6)
    W_, H_ = bb[2] - bb[0] + 60, bb[3] - bb[1] + 60
    sh = Image.new("RGBA", (W_, H_), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    ds.text((30 - bb[0] + 3, 30 - bb[1] + 6), w, font=f, fill=(0, 0, 0, 200), stroke_width=8, stroke_fill=(0, 0, 0, 200))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(sh)
    d.text((30 - bb[0], 30 - bb[1]), w, font=f, fill=CAP_RGB, stroke_width=6, stroke_fill=(16, 14, 12))
    _cap[k] = sh; return sh
class Captioner:
    def __init__(self, words, W=1080, H=1920):
        self.words = words; self.W = W; self.H = H; self.i = 0
    def word_at(self, t):
        ws = self.words
        while self.i < len(ws) - 1 and ws[self.i]["e"] <= t: self.i += 1
        while self.i > 0 and ws[self.i]["s"] > t: self.i -= 1
        w = ws[self.i] if ws else None
        return w if w and w["s"] <= t < w["e"] else None
    def apply(self, im, t):
        w = self.word_at(t)
        if not (w and w["w"]): return im
        sc = self.W / 1080
        ci = cap_img(w["w"], int(84 * sc)); s = 1.1 - 0.1 * min(1, (t - w["s"]) / 0.08)
        ci2 = ci.resize((int(ci.width * s), int(ci.height * s)), Image.BILINEAR)
        if ci2.width > self.W - 40:
            r = (self.W - 40) / ci2.width; ci2 = ci2.resize((int(ci2.width * r), int(ci2.height * r)))
        im.paste(ci2, (self.W // 2 - ci2.width // 2, int(1300 * sc) - ci2.height // 2), ci2)
        return im
