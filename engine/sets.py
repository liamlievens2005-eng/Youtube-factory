"""Set builders. Every set keeps an open 'stage' near the origin (x -7..7, y -4..5) where characters stand,
with the camera looking from -Y towards +Y. Backgrounds are built behind (+Y) and to the sides.
Signature: build(time, seed, nf, variant) where time in {day, sunset, night}."""
import math, random
from lib3d import *
from props import *
import textures as T

SET_NAMES = ["snow", "cabin", "town", "beach", "room", "school", "forest", "cave", "lab", "city", "park", "store", "void", "mansion"]

def lighting(time, seed=0, moon=True):
    if time == "day":
        sky_gradient("1565d8", "8ccaff", 1.0)
        sun((0.75, 0.12, 0.65), 3.4, "fff1d8", angle=0.15)
        r = random.Random(seed)
        for i in range(9):
            fluffy_cloud(-110 + i * 27 + r.uniform(-8, 8), r.uniform(110, 150), r.uniform(30, 60), r.uniform(1.6, 2.6), seed + i)
    elif time == "sunset":
        sky_gradient("6b4aa0", "ff9a52", 1.0)
        sun((1.35, 0.05, 0.4), 3.0, "ffb06b")
        for i in range(5):
            cloud(-60 + i * 30, 120, 34 + (i % 2) * 6, 1.4, seed + i, c="ffc49a")
    else:
        sky_gradient("05081f", "1f1a4a", 1.0)
        stars(seed=seed + 1)
        if moon:
            sphere((-40, 110, 48), 6, "f4f1d8", emit=4)
        sun((0.9, 0.2, -0.6), 2.0, "a9bcff")

def ground(c, size=240):
    if c in ("4f8f3a", "5aa83a", "3d7a35"):
        c = T.grass()
    box((0, 40, -0.53), (size, size, 1), c, 0)

def fluffy_cloud(x, y, z, s=2.0, seed=0):
    r = random.Random(seed)
    m = mat("ffffff", rough=1.0, emit=0.35)
    for k in range(7):
        ico((x + r.uniform(-5, 5) * s, y + r.uniform(-1.5, 1.5) * s, z + r.uniform(-0.6, 1.6) * s), r.uniform(2.2, 3.6) * s, m, scale=(1, 0.8, 0.62))

# ---------------- outdoor ----------------
def town(time, seed, nf, variant=None):
    """Suburban street. Stage = sidewalk (y -3..3) in front of a lawn and big two-story houses."""
    r = random.Random(seed); night = time == "night"
    lighting(time, seed)
    box((0, 60, -0.53), (300, 160, 1), T.grass() if not night else "1f3a24", 0)
    box((0, -14, -0.04), (300, 14, 0.12), T.asphalt(), 0)                      # road
    for xx in range(-80, 81, 8):
        box((xx, -14, 0.035), (4, 0.3, 0.02), "f2c230", 0)
    box((0, -6.6, 0.18), (300, 0.8, 0.36), T.concrete("b9b6ae", 1.0), 0.04)   # curb
    box((0, 0, 0.1), (300, 6.2, 0.2), T.concrete(), 0)                          # sidewalk (stage)
    pal = [("6f9cd9", "3b3f52", "2a3f6e"), ("e9e2cf", "5a3a32", "2f5a3a"), ("f2c9c4", "4a4a58", "7a2e3a"),
           ("cfe3c8", "3b3f52", "2f4f6e"), ("f3e2a6", "6b3a2a", "3a5a8a"), ("c8d4e8", "3b3f52", "6e2a2a")]
    for i, x in enumerate((-46, -23, 0, 23, 46)):
        w_, rf, sh = pal[(i + seed) % len(pal)]
        house2(x + r.uniform(-1, 1), 13, w=16, d=12, floors=2, wall=w_, roof=rf, shutter=sh, night=night, seed=seed + i)
        box((x - 2.5, 7.8, 0.12), (2.6, 9.6, 0.25), T.concrete("d6d2c8", 1.3), 0.02)  # front path
        if i % 2 == 0:
            tree(x + 10.5, 9 + r.uniform(-1, 1), 1.25, seed=seed + i, night=night)
        bush(x + 4, 11.6, 1.3, seed=seed + i); bush(x - 7, 11.6, 1.1, flowers=r.choice(["ff5a7a", "ffd23f", "ffffff"]), seed=seed + 7 + i)
        mailbox(x - 5, 3.6)
    for xx in (-35, -12, 12, 35):
        lamppost(xx, -3.6, night)
    car(r.choice([-16, -6, 14]), -11.5, 0, r.choice(["d63a3a", "2f6fd6", "f2c230", "ffffff", "3a3a3a"]), night)
    if r.random() < 0.6: car(r.choice([22, 30, -28]), -16.5, math.pi, r.choice(["2fb36b", "8e44ad", "e67e22"]), night)
    hydrant(7.5, -2.4)
    for i in range(14):   # far houses & trees for depth
        xx = -120 + i * 18
        house2(xx, 70 + (i % 3) * 8, w=14, d=10, floors=2, wall=pal[i % 6][0], roof=pal[i % 6][1], shutter=pal[i % 6][2], night=night, seed=90 + i, detail=False)
        tree(xx + 9, 62, 1.6, seed=200 + i, night=night)

def house2(x, yf, w=16, d=12, floors=2, wall="6f9cd9", roof="3b3f52", shutter="2a3f6e", night=False, seed=0, detail=True):
    """Detailed Roblox-suburb house. (x, yf) = centre of the FRONT wall at ground level; house extends to +y."""
    rnd = random.Random(seed)
    fh = 5.6; H = fh * floors; cy = yf + d / 2
    box((x, cy, H / 2), (w, d, H), T.siding(wall), 0)
    box((x, cy, 0.9), (w + 0.12, d + 0.12, 1.8), T.brickwall("a09584", "d8d2c4"), 0.02)          # stone base
    for sx in (-1, 1):
        box((x + sx * (w / 2 - 0.1), yf - 0.05, H / 2), (0.5, 0.4, H), "f6f4ee", 0.04)          # corner trims
    for f in range(1, floors):
        box((x, yf - 0.05, f * fh), (w + 0.2, 0.35, 0.35), "f6f4ee", 0.03)
    box((x, yf - 0.05, H), (w + 0.4, 0.5, 0.45), "f6f4ee", 0.03)
    prism((x, cy, H + 0.2), w + 1.6, d + 1.6, 5.0, T.shingles(roof))
    box((x + w * 0.3, cy + d * 0.15, H + 4.5), (1.6, 1.6, 4.5), T.brickwall("8c4a3a", "c8b8a8", 1.5, stone=False), 0.05)
    # windows
    for f in range(floors):
        xs = (-w * 0.3, w * 0.3) if f == 0 else (-w * 0.3, 0, w * 0.3)
        for wx in xs:
            if f == 0 and wx < 0 and detail: continue   # door goes there
            zc = f * fh + fh * 0.55
            lit = night and rnd.random() < 0.7
            box((x + wx, yf - 0.12, zc), (2.9, 0.3, 3.4), "f6f4ee", 0.05)
            box((x + wx, yf - 0.2, zc), (2.4, 0.2, 2.9), "ffd36e" if lit else "3a5f8a", 0, emit=2.5 if lit else 0, rough=0.08)
            if detail:
                box((x + wx, yf - 0.32, zc), (0.14, 0.08, 2.9), "f6f4ee", 0); box((x + wx, yf - 0.32, zc), (2.4, 0.08, 0.14), "f6f4ee", 0)
                for sx in (-1, 1):
                    box((x + wx + sx * 1.85, yf - 0.18, zc), (0.8, 0.15, 3.4), shutter, 0.03)
                box((x + wx, yf - 0.4, zc - 1.75), (3.1, 0.6, 0.18), "f6f4ee", 0.03)
    if not detail: return
    # door + porch
    dx = x - w * 0.3
    box((dx, yf - 0.1, 2.9), (2.9, 0.3, 5.2), "f6f4ee", 0.05)
    box((dx, yf - 0.22, 2.75), (2.3, 0.2, 4.7), shutter, 0.04)
    for k in range(2):
        for sx in (-0.5, 0.5):
            box((dx + sx, yf - 0.34, 1.6 + k * 2.0), (0.8, 0.05, 1.5), mul(shutter, 1.15), 0.02)
    sphere((dx + 0.85, yf - 0.4, 2.7), 0.12, "e6b93b", metal=1, rough=0.25)
    box((dx, yf - 2.2, 0.35), (6.5, 4.2, 0.7), T.wood("8a5a32"), 0.04)       # porch floor
    box((dx, yf - 4.5, 0.18), (3.0, 1.0, 0.36), T.concrete("cfcac0"), 0.03)   # step
    for sx in (-1, 1):
        box((dx + sx * 3.0, yf - 4.0, 3.2), (0.45, 0.45, 5.6), "f6f4ee", 0.05)  # columns
    box((dx, yf - 2.2, 6.1), (7.2, 4.8, 0.5), "f6f4ee", 0.05)                 # porch roof
    rail = box((0, 0, -60), (0.12, 0.12, 1.2), "f6f4ee", 0)
    locs = [(dx + sx * 3.0, yf - 4.0 + k * 0.45, 1.3) for sx in (-1, 1) for k in range(1, 8)]
    instances(rail, locs)
    for sx in (-1, 1):
        box((dx + sx * 3.0, yf - 2.2, 1.9), (0.15, 3.8, 0.15), "f6f4ee", 0)
    lamp_ = box((dx + 1.9, yf - 0.3, 4.6), (0.35, 0.3, 0.55), "2b2b2b", 0.04)
    box((dx + 1.9, yf - 0.46, 4.6), (0.22, 0.05, 0.38), "fff1c4", 0, emit=6 if night else 0.5)
    if night: point((dx, yf - 2.5, 5.2), 120, "ffcf86", 1.0, shadow=False)

def tower(x, y, w, d, h, c="7fb3e6", night=False, seed=0):
    rnd = random.Random(seed)
    box((x, y, h / 2), (w, d, h), c, 0.1)
    box((x, y, h + 0.4), (w * 0.6, d * 0.6, 0.8), mul(c, 0.8), 0.05)
    base = box((0, 0, -50), (0.9, 0.12, 1.1), "2c3e66", 0, rough=0.15)
    lit = box((0, 0, -50), (0.9, 0.12, 1.1), "ffd36e", 0, emit=3)
    L1, L2 = [], []
    for z in range(2, int(h) - 1, 2):
        for i in range(int(w // 1.6)):
            p = (x - w / 2 + 0.9 + i * 1.6, y - d / 2 - 0.05, z)
            (L2 if (night and rnd.random() < 0.5) else L1).append(p)
    instances(base, L1); instances(lit, L2)

def beach(time, seed, nf, variant=None):
    r = random.Random(seed); night = time == "night"
    lighting(time, seed)
    box((0, -10, -0.53), (200, 40, 1), "e8d29a" if not night else "8c7a58", 0)    # sand (stage)
    dry = variant == "dry"
    if dry:
        box((0, 60, -2.5), (200, 100, 1), "4a3f3a", 0)
        for i in range(25):
            box((r.uniform(-40, 40), r.uniform(14, 80), -1.95), (r.uniform(2, 6), r.uniform(1, 3), 0.1), "2f4a6b", 0.05, rough=0.1)
    else:
        box((0, 60, -0.35), (300, 100, 0.4), "1f78d1" if not night else "123a6a", 0, rough=0.06)
        for i in range(40):
            box((r.uniform(-60, 60), r.uniform(12, 70), -0.1), (r.uniform(1.5, 3), 0.3, 0.1), "d8f0ff", 0.05)
    box((0, 10.5, -0.4), (200, 2, 0.2), "f6f0dd", 0.05)  # foam line
    for x in (-16, -9, 11, 18):
        tree(x, r.uniform(1, 6), 1.0, kind="palm", seed=x)
    # umbrella + towel + pier
    cyl((-4, 4, 2), 0.1, 4, "eeeeee")
    cone((-4, 4, 4.2), 3, 0.1, 1.0, "e74c3c", verts=12)
    box((-2, 3, 0.03), (2, 3.5, 0.06), "3498db", 0.02)
    for i in range(10):
        box((9, 12 + i * 3, 0.6), (3, 3, 0.3), "8a6a3e", 0.03)
        cyl((10.4, 12 + i * 3, -0.5), 0.15, 3, "6b4423")
    boat_c = r.choice(["c0392b", "f0f0f0", "2e86de"])
    box((-12, 22, -0.1 if not dry else -1.4), (6, 2.4, 1.4), boat_c, 0.25, rot=(0.25 if dry else 0, 0, 0.4))
    for i in range(6):
        rock(r.uniform(-20, 20), r.uniform(-8, 8), 0.7, "8d8478", seed=i)
    for i in range(8):
        box((r.uniform(-14, 14), r.uniform(-8, 8), 0.12), (0.4, 0.4, 0.2), r.choice(["f5c6d2", "fff1c4"]), 0.08)  # shells

def forest(time, seed, nf, variant=None):
    r = random.Random(seed); night = time == "night"
    lighting(time, seed, moon=True)
    ground("3d7a35" if not night else T.grass("16301a", "24502a", False))
    box((0, 20, -0.03), (4, 80, 0.1), "8a6a3e" if not night else "4a3a28", 0)
    k = 0
    for i in range(90):
        x = r.uniform(-45, 45); y = r.uniform(-12, 70)
        if abs(x) < 8 and y < 10: continue
        if abs(x) < 3: continue
        tree(x, y, r.uniform(0.9, 1.5), kind=r.choice(["round", "pine", "pine"]), seed=seed + i, night=night)
    for i in range(18):
        x, y = r.uniform(-14, 14), r.uniform(-6, 12)
        if abs(x) < 2.5: continue
        r.choice([lambda: rock(x, y, 0.8, seed=i), lambda: mushroom(x, y, r.uniform(0.6, 1.2)), lambda: bush(x, y, 0.8, seed=i)])()
    box((6, 6, 0.5), (6, 1.0, 1.0), "6b4423", 0.3, rot=(0, 0, 0.3))  # fallen log
    if night:
        particles(nf, "fireflies", 50, (-14, 14, -6, 20), (0.5, 5), seed)
        point((0, 4, 8), 800, "9fb4ff", 6, shadow=False)

def city(time, seed, nf, variant=None):
    r = random.Random(seed); night = time == "night"
    lighting(time, seed, moon=False)
    ground("3a3a40")
    box((0, 2, -0.02), (200, 9, 0.1), T.asphalt(), 0)
    for x in range(-10, 11, 2):
        box((x * 1.0, -3.2, 0.05), (1.0, 1.6, 0.02), "f2f2f2", 0)       # crosswalk
    for x in range(-60, 61, 6):
        box((x, 2, 0.05), (2.5, 0.25, 0.02), "f2c230", 0)
    box((0, 8, 0.12), (200, 3, 0.25), T.concrete("b0aca4"), 0.02)
    cols = ["7fb3e6", "9aa3b8", "c8c8d0", "6d7f99", "b8a89a", "8fa8c8"]
    for i, x in enumerate(range(-48, 49, 12)):
        h = r.randint(22, 60)
        tower(x, 18 + r.uniform(0, 6), 10, 8, h, r.choice(cols), night, seed=seed + i)
        if r.random() < 0.6:
            c = r.choice(["ff3d7f", "27e0ff", "ffd23f", "7aff5a"])
            box((x, 13.5, r.uniform(8, 14)), (6, 0.3, 3), c, 0.05, emit=5 if night else 1.5)
    for i, x in enumerate(range(-80, 81, 14)):
        tower(x, 55, 12, 10, r.randint(40, 90), r.choice(cols), night, seed=seed + 50 + i)
    for x in (-18, -6, 6, 18):
        lamppost(x, 7.5, night)
    for k in range(3):
        car(r.uniform(-25, 25), r.choice([0.2, 3.8]), r.choice([0, math.pi]), r.choice(["d63a3a", "2f6fd6", "f2c230", "ffffff", "3a3a3a"]), night)
    hydrant(-3, 7.6); bench(10, 8.6)
    # traffic light
    cyl((-8, 7.2, 3), 0.15, 6, "2b2b2b"); box((-8, 7.0, 6.2), (0.8, 0.6, 2.2), "222222", 0.1)
    for k, cc in enumerate(("ff3333", "ffcc33", "33ff66")):
        sphere((-8, 6.65, 6.9 - k * 0.7), 0.22, cc, emit=6 if k == 0 else 0.3)

def park(time, seed, nf, variant=None):
    r = random.Random(seed); night = time == "night"
    lighting(time, seed)
    ground("5aa83a" if not night else T.grass("1c3a1c", "2a5a2a"))
    box((0, 3, -0.02), (60, 3, 0.1), T.concrete("d8c8a8", 1.5), 0)
    box((0, 20, -0.02), (3, 40, 0.1), T.concrete("d8c8a8", 1.5), 0)
    # fountain
    cyl((0, 12, 0.5), 4, 1, "b8b8c0"); cyl((0, 12, 0.85), 3.6, 0.4, "4aa3e8", rough=0.05)
    cyl((0, 12, 2), 0.5, 3, "b8b8c0"); cyl((0, 12, 3.6), 1.6, 0.4, "b8b8c0"); sphere((0, 12, 4.4), 0.6, "8fd0ff", rough=0.05)
    for x in (-10, 10):
        bench(x, 6, math.pi)
    for i in range(14):
        x, y = r.uniform(-40, 40), r.uniform(8, 50)
        if abs(x) < 7 and y < 20: continue
        tree(x, y, r.uniform(1, 1.4), kind=r.choice(["round", "round", "autumn"]), seed=seed + i, night=night)
    flowers(-7, 9, 4, 2, seed); flowers(7, 9, 4, 2, seed + 1)
    # playground
    box((16, 14, 2.5), (3, 3, 0.3), "e74c3c", 0.05)
    for dx in (-1.3, 1.3):
        for dy in (-1.3, 1.3):
            cyl((16 + dx, 14 + dy, 1.3), 0.12, 2.6, "f2c230")
    box((16, 10.5, 1.3), (1.6, 4.5, 0.2), "3498db", 0.05, rot=(0.6, 0, 0))
    for x in (-16, -20):
        lamppost(x, 4.5, night)
    # pond
    cyl((-22, 22, 0.02), 6, 0.1, "2f80c8", rough=0.05, verts=32)

# ---------------- underground / special ----------------
def cave(time, seed, nf, variant=None):
    r = random.Random(seed)
    world("0c0a16", 1)
    ground("3b3446")
    for i in range(140):
        a = r.uniform(0, math.pi * 2)
        x, y = r.uniform(-45, 45), r.uniform(-15, 70)
        if abs(x) < 9 and y < 14:
            z = r.uniform(18, 26)
        else:
            z = r.uniform(0, 26)
        s = r.uniform(4, 10)
        box((x, y, z), (s, s, s * 0.8), mul("3b3150", r.uniform(0.7, 1.2)), 0.6, rot=(r.uniform(-.3, .3), r.uniform(-.3, .3), a))
    for i in range(20):
        cone((r.uniform(-25, 25), r.uniform(0, 40), 17), 0.8, 0, r.uniform(3, 7), "4a3f5c", verts=6)
    glow = "5dffe3" if variant != "red" else "ff4060"
    for i in range(16):
        x, y = r.uniform(-16, 16), r.uniform(-4, 25)
        if abs(x) < 4 and y < 6: continue
        crystal(x, y, 0, r.uniform(0.8, 1.6), glow, seed=i)
    for (x, y) in ((-10, 10), (10, 10), (0, 25), (-18, 2), (18, 2)):
        point((x, y, 6), 2500, glow, 3.0, shadow=False)
    point((0, -6, 10), 600, "a6b6ff", 3)
    cyl((8, 14, 0.03), 4, 0.1, "1b6a8a", rough=0.05, verts=32, emit=0.5)
    particles(nf, "sparkles", 30, (-14, 14, -4, 20), (1, 8), seed)

def lab(time, seed, nf, variant=None):
    r = random.Random(seed)
    world("0c0a18", 1)
    for i in range(-10, 11):
        for j in range(-3, 13):
            c = "2b2840" if (i + j) % 2 else "37344f"
            box((i * 2, j * 2, -0.25), (2, 2, 0.5), c, 0.03, rough=0.25)
    box((0, 25, 10), (44, 1, 20), "1b1830", 0)
    for x in range(-20, 21, 4):
        box((x, 24.3, 10), (0.6, 0.4, 20), "2b2848", 0.05)
    for z in (6, 12):
        cyl((0, 23.8, z), 0.35, 44, "5c5c70", rot=(0, math.pi / 2, 0), metal=0.7, rough=0.3)
    for (x, y) in ((-9, 10), (9, 10), (-14, 16), (14, 16)):
        pod(x, y, r.choice(["8ff3ff", "a6ff8f"]))
    for (x, y, rz) in ((-6, 3, 0.3), (6, 3, -0.3), (0, 18, 0)):
        console(x, y, rz)
    for x in (-18, 18):
        box((x, 20, 0.6), (2, 2, 1.2), "f2c230", 0.05); box((x, 20, 1.3), (2.1, 2.1, 0.15), "111111", 0)
    for x in (-12, 0, 12):
        box((x, 10, 19.5), (6, 1, 0.3), "e8f4ff", 0.02, emit=4)
    point((0, 2, 12), 2500, "ffe2c8", 3)
    point((0, 20, 14), 3000, "ff3355" if variant == "alarm" else "62ffe0", 4, shadow=False)

def void(time, seed, nf, variant=None):
    world("030305", 1)
    cyl((0, 0, -0.05), 6, 0.1, "202028", verts=48)
    spot((0, -2, 14), (0.15, 0, 0), 4000, "ffffff" if variant != "red" else "ff4a4a", 0.7)
    point((0, -9, 6), 700, "c8d4ff" if variant != "red" else "ff8a8a", 3, shadow=False)
    particles(nf, "dust", 60, (-6, 6, -4, 4), (0.5, 10), seed)

# ---------------- interiors ----------------
def _room_shell(wall, floor, w=22, d=16, h=12, window=True, night=False, seed=0):
    cy, L = (d - 24) / 2, d + 20   # room runs from y=-24 (behind camera) to the back wall at y=d-4
    box((0, d - 4, h / 2), (w, 0.5, h), wall, 0)
    box((-w / 2, cy, h / 2), (0.5, L, h), mul(wall, 0.95), 0)
    box((w / 2, cy, h / 2), (0.5, L, h), mul(wall, 0.95), 0)
    box((0, cy, -0.25), (w, L, 0.5), floor if isinstance(floor, bpy.types.Material) else T.wood(floor), 0)
    box((0, cy, h + 0.25), (w, L, 0.5), "f4f1ea", 0)
    box((0, d - 4.3, 0.3), (w, 0.15, 0.6), "ffffff", 0)  # skirting
    if window:
        wx = -5
        box((wx, d - 4.15, 7), (5, 0.3, 4.5), "ffffff", 0.05)
        box((wx, d - 4.3, 7), (4.4, 0.2, 3.9), "1a2550" if night else "bfe8ff", 0, emit=0.6 if night else 2.5)
        box((wx, d - 4.4, 7), (0.2, 0.1, 3.9), "ffffff", 0); box((wx, d - 4.4, 7), (4.4, 0.1, 0.2), "ffffff", 0)
        for sx in (wx - 3, wx + 3):
            box((sx, d - 4.5, 7.2), (1.2, 0.3, 5.5), "b8232f", 0.15)
    box((7, d - 4.2, 3.2), (2.6, 0.2, 6.4), "8a5a2e", 0.05)  # door
    box((7.9, d - 4.35, 3.2), (0.2, 0.1, 0.2), "e6b93b", 0, metal=1)
    cyl((0, 4, h - 0.2), 1.2, 0.3, "fff6e0", emit=4 if night else 1)

def room(time, seed, nf, variant="living"):
    r = random.Random(seed); night = time == "night"
    walls = {"living": "f6e3a8", "bedroom": "c9d8f2", "kitchen": "fff0c8"}
    world("fff2d8" if not night else "0b0f22", 0.6 if not night else 0.3)
    _room_shell(walls.get(variant, "f6e3a8"), "b07a48" if variant != "bedroom" else "9a6a40", night=night, seed=seed)
    if variant == "bedroom":
        bed(-5, 7, 0, r.choice(["e8578c", "3a78c8", "2fb36b"]))
        desk(6, 9.5, 0); chair(6, 8.0, math.pi)
        lamp(-8.5, 9.5, on=True); rug(0, 2, 7, 5, "6b5bd6")
        picture(0, 11.6, 8, 3, 2, "f2c230"); plant(9, 2)
        box((6, 9.6, 3.1), (1.6, 0.6, 1.1), "151515", 0.03); box((6, 9.28, 3.1), (1.4, 0.05, 0.9), "4fa3ff", 0, emit=3)
    elif variant == "kitchen":
        for i in range(5):
            box((1 + i * 1.8, 11.2, 8.5), (1.7, 1.0, 3), "b8794a", 0.06)
            box((1 + i * 1.8, 11.0, 2), (1.7, 1.6, 4), "b8794a", 0.06)
        box((4.6, 10.8, 4.1), (9.2, 2.2, 0.3), "eeeeee", 0.04)
        box((-8, 10.5, 3.6), (2.6, 2.2, 7.2), "dfe6ea", 0.1, metal=0.3, rough=0.3)  # fridge
        table(-3, 3, 5, 3); chair(-5, 1.0, 0); chair(-1, 1.0, 0)
        cyl((-3.4, 2.6, 2.75), 0.6, 0.35, "ffffff", rough=0.2)
        plant(-9, 2)
    else:
        sofa(0, 6, 0, r.choice(["5b6fb5", "b5432f", "4a8f5b"]))
        table(0, 2.5, 3.5, 2, 1.2, "8a5a2e"); rug(0, 3, 9, 6, "b5432f")
        bookshelf(-8.5, 9, 0, seed); lamp(5, 9.5); plant(-9, 2)
        picture(0, 11.6, 8, 4, 2.4, "4a90e2"); picture(5, 11.6, 7.5, 1.6, 2, "e8578c")
    if night:
        point((0, 2, 9), 900, "ffd9a0", 3)
        point((0, -7, 6), 500, "8fa8ff", 4, shadow=False)
    else:
        sun((0.9, 0.0, 2.6), 3.0, "fff1d6")
        point((0, -6, 9), 500, "fff0d0", 3)

def school(time, seed, nf, variant="hallway"):
    r = random.Random(seed); night = time == "night"
    world("e8ecf2" if not night else "080a14", 0.5 if not night else 0.2)
    if variant == "classroom":
        _room_shell("e9eef5", T.wood("c8a070"), w=26, d=18, window=False, night=night, seed=seed)
        if not night: sun((0.9, 0.0, 2.6), 2.5, "fff1d6")
        box((0, 13.6, 6.5), (14, 0.2, 5), "1f4a32", 0.05)
        text("2 + 2 = ?", (0, 13.4, 6.8), 1.1, "ffffff")
        for row in range(3):
            for colx in (-7, -2.5, 2.5, 7):
                desk(colx, 2 + row * 3.5, 0); chair(colx, 0.8 + row * 3.5, math.pi)
        desk(-8, 11, 0); picture(9, 13.7, 8, 2, 2.6, "f2c230")
    else:
        for side in (-1, 1):
            box((side * 7, 20, 6), (0.5, 60, 12), "e9eef5", 0)
            for i in range(20):
                y = -2 + i * 2.6
                box((side * 6.3, y, 2.6), (1.0, 2.4, 5.2), mul(r.choice(["3a78c8", "d64545", "f2c230"]) if seed % 2 else "3a78c8", 1 if i % 2 else 0.92), 0.04, metal=0.4, rough=0.35)
                for k in range(3):
                    box((side * 5.78, y, 4.3 + k * 0.18), (0.04, 1.6, 0.06), "1b2a40", 0)
            for i in range(4):
                picture(side * 6.7, 6 + i * 10, 7.8, 2.4, 1.8, r.choice(["e8578c", "4a90e2", "2fb36b", "f2c230"]), rotz=-side * math.pi / 2)
        for i in range(60):
            pass
        box((0, 20, -0.25), (14, 60, 0.5), T.tiles("e8e4dc", "c9c1b2", 0.4), 0)
        box((0, 20, 12.25), (14, 60, 0.5), "f4f4f4", 0)
        for y in range(0, 50, 8):
            box((0, y, 11.9), (3, 1, 0.2), "ffffff", 0.02, emit=2)
        box((0, 48, 6), (14, 0.5, 12), "c9d8f2", 0)
        box((0, 47.7, 3.2), (3, 0.2, 6.4), "8a5a2e", 0.05)
    point((0, 2, 10), 1500 if not night else 300, "fff6e0" if not night else "7f9fff", 4)
    point((0, 20, 10), 1500 if not night else 200, "fff6e0" if not night else "7f9fff", 4, shadow=False)

def store(time, seed, nf, variant=None):
    r = random.Random(seed); night = time == "night"
    world("f4f4f4" if not night else "0a0d1a", 0.35 if not night else 0.15)
    _room_shell("e8e8e8" if not night else "c8ccd8", T.tiles("eeeeec", "dcdcd8", 0.35), w=30, d=26, h=12, window=False, seed=seed)
    for i, x in enumerate((-9, -3, 3, 9)):
        shelf_unit(x, 12, math.pi / 2, seed + i, w=10)
    box((-9, 1, 1.4), (6, 2, 2.8), "c0392b", 0.08)       # checkout counter
    box((-9, 1, 2.9), (5.8, 1.9, 0.15), "e6e6e6", 0.02)
    box((-10, 1, 3.6), (1.4, 1.0, 1.2), "2b2b2b", 0.05); box((-10, 0.48, 3.7), (1.1, 0.05, 0.6), "33ff88", 0, emit=3)
    for i in range(4):
        box((-12 + i * 1.3, 4, 0.9), (1.1, 1.6, 1.8), "c8c8c8", 0.05, metal=0.6)  # carts
    for y in (2, 10, 18):
        box((0, y, 11.8), (14, 1, 0.2), "ffffff", 0.02, emit=2.5 if not night else 1.2)
    text("OPEN", (0, 21.6, 9), 1.6, "ff3355", emit=4)
    if night:
        point((0, 4, 10), 700, "c8d4ff", 5); point((0, 14, 10), 500, "ffd9a0", 5, shadow=False)
    else:
        point((0, 4, 10), 1100, "ffffff", 5); point((0, 14, 10), 800, "ffffff", 5, shadow=False)

def mansion(time, seed, nf, variant=None):
    r = random.Random(seed); night = time == "night"
    world("1a1208", 0.5)
    _room_shell("e8d8b0", T.tiles("f4f1ea", "1c1c1c", 0.5), w=30, d=24, h=16, window=True, night=night, seed=seed)
    for i in range(-7, 8):
        for j in range(-2, 10):
            if (i + j) % 2: box((i * 2, j * 2, 0.02), (2, 2, 0.04), "1a1a1a", 0, rough=0.15)
    for x in (-10, 10):
        cyl((x, 16, 8), 0.8, 16, "f6f1e4"); cyl((x, 16, 0.4), 1.1, 0.8, "f6f1e4"); cyl((x, 16, 15.6), 1.1, 0.8, "f6f1e4")
    # chandelier
    cyl((0, 6, 15.5), 0.05, 2, "e6b93b", metal=1)
    torus((0, 6, 14), 2.2, 0.15, "e6b93b", metal=1, rough=0.2)
    for k in range(10):
        a = k * math.pi / 5
        sphere((2.2 * math.cos(a), 6 + 2.2 * math.sin(a), 14.3), 0.2, "fff2c8", emit=8)
    point((0, 6, 13), 4000, "ffe0a8", 3)
    point((0, -8, 8), 1500, "ffe8c8", 4, shadow=False)
    # stairs
    for i in range(10):
        box((0, 14 + i * 0.8, 0.4 + i * 0.6), (10, 0.8, 0.6), T.carpet("a82a2a"), 0.03)
    box((0, 3, 0.04), (6, 10, 0.08), "b5432f", 0.02)
    picture(-6, 19.6, 9, 4, 5, "3a2a1a"); picture(6, 19.6, 9, 4, 5, "1a2a3a")
    for x in (-13, 13):
        box((x, 4, 1.5), (1.4, 1.4, 3), "f6f1e4", 0.05); sphere((x, 4, 3.6), 0.9, "e6b93b", metal=1, rough=0.2)
    sun((0.9, 0.0, 2.6), 1.5, "ffe8c8")

from winter import snow, cabin, snow_pine, snowbank, snowman, shovel, sled, lantern, log_cabin
BUILDERS = dict(snow=snow, cabin=cabin, town=town, beach=beach, room=room, school=school, forest=forest, cave=cave, lab=lab,
                city=city, park=park, store=store, void=void, mansion=mansion)

def build(name, time="day", seed=0, nf=100, variant=None):
    f = BUILDERS.get(name, town)
    if variant is None:
        return f(time, seed, nf)
    return f(time, seed, nf, variant)
