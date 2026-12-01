"""Winter sets: `snow` (snowed-in mountain village) and `cabin` (log-cabin interior), plus winter props.
Same stage contract as sets.py: characters stand near the origin, camera looks from -Y to +Y."""
import math, random
from lib3d import *
from props import tree, rock, fence
import textures as T

# ---------------- props ----------------
def snow_pine(x, y, s=1.0, seed=0, night=False):
    g = empty((x, y, 0))
    box((x, y, 1.0 * s), (0.6 * s, 0.6 * s, 2.0 * s), "4a3220", 0.05, g)
    green = mul("1f4d32", 0.6 if night else 1)
    snowc = T.snow()
    for i, (rr, hh) in enumerate(((2.6, 2.4), (2.0, 2.2), (1.4, 2.0), (0.8, 1.6))):
        z = (1.8 + i * 1.55) * s
        cone((x, y, z), rr * s, 0, hh * s, green, g, verts=9)
        cone((x, y, z + 0.35 * s), rr * 0.82 * s, 0, hh * 0.82 * s, snowc, g, verts=9)
    return g

def snowbank(x, y, w=4.0, h=1.4, d=2.5, seed=0):
    r = random.Random(seed); m = T.snow()
    for k in range(4):
        ico((x + r.uniform(-w / 3, w / 3), y + r.uniform(-d / 4, d / 4), 0), r.uniform(0.7, 1.0) * w / 2.2, m,
            scale=(1, d / w * 1.4, h / (w / 2.2)))

def snowman(x, y, s=1.0, rotz=0, scarf="d63a3a"):
    m = T.snow()
    sphere((x, y, 1.1 * s), 1.2 * s, m); sphere((x, y, 2.75 * s), 0.85 * s, m); sphere((x, y, 4.0 * s), 0.6 * s, m)
    for k in (-0.2, 0.2):
        sphere((x + k * s, y - 0.55 * s, 4.15 * s), 0.07 * s, "151515")
    cone((x, y - 0.55 * s, 4.0 * s), 0.09 * s, 0, 0.5 * s, "ff7a1f", rot=(-math.pi / 2, 0, 0))
    torus((x, y, 3.5 * s), 0.6 * s, 0.13 * s, scarf)
    for k in (2.5, 2.9, 3.2):
        sphere((x, y - 0.8 * s, k * s), 0.07 * s, "151515")
    for sx in (-1, 1):
        cyl((x + sx * 1.3 * s, y, 3.0 * s), 0.06 * s, 1.6 * s, "5a3a22", rot=(0, sx * 1.1, 0), verts=6)

def shovel(x, y, z=0, rotz=0, lean=0.25, c="2f6fd6"):
    g = empty((x, y, z))
    cyl((x, y, z + 2.2), 0.08, 3.4, "8a5a2e", g, verts=8)
    box((x, y, z + 4.0), (0.6, 0.12, 0.12), "1d1d22", 0.03, g)
    box((x, y, z + 0.4), (1.1, 0.12, 1.0), c, 0.06, g, metal=0.6, rough=0.35)
    box((x, y - 0.03, z + 0.55), (0.9, 0.06, 0.4), T.snow(), 0.05, g)
    g.rotation_euler = (lean, 0, rotz)
    return g

def sled(x, y, rotz=0, c="d63a3a"):
    g = empty((x, y, 0))
    box((x, y, 0.55), (1.4, 3.2, 0.15), c, 0.05, g)
    for sx in (-0.6, 0.6):
        box((x + sx, y, 0.2), (0.12, 3.4, 0.12), "c8ccd4", 0.04, g, metal=1, rough=0.3)
        cyl((x + sx, y - 1.75, 0.45), 0.25, 0.12, "c8ccd4", g, rot=(0, math.pi / 2, 0), verts=10)
    g.rotation_euler = (0, 0, rotz)
    return g

def lantern(x, y, z=0, on=True):
    box((x, y, z + 0.1), (0.6, 0.6, 0.2), "2a2a2e", 0.03, metal=0.8)
    box((x, y, z + 0.65), (0.5, 0.5, 0.9), "ffd27a", 0.05, emit=6 if on else 0, alpha=1)
    box((x, y, z + 1.2), (0.6, 0.6, 0.15), "2a2a2e", 0.03, metal=0.8)
    torus((x, y, z + 1.45), 0.22, 0.04, "2a2a2e", rot=(math.pi / 2, 0, 0))
    if on: point((x, y - 0.3, z + 0.8), 140, "ffb35a", 0.3, shadow=False)

def mountains(seed=0, night=False, y0=260):
    """Jagged ridge: clusters of uneven peaks, far away so the haze softens them."""
    r = random.Random(seed); m = T.snowcap()
    for i in range(11):
        x = -380 + i * 75 + r.uniform(-20, 20); h = r.uniform(60, 120); w = r.uniform(60, 95)
        y = y0 + r.uniform(0, 80)
        for k in range(3):
            hh = h * r.uniform(0.55, 1.0) if k else h
            cone((x + r.uniform(-25, 25) * (k > 0), y + r.uniform(-10, 10), hh / 2 - 8), w * r.uniform(0.6, 1.0), w * 0.04, hh, m,
                 verts=r.choice([9, 11, 13]), rot=(r.uniform(-0.12, 0.12), r.uniform(-0.12, 0.12), r.uniform(0, 3)))

def snowfall(nf, n=110, area=(-14, 14, -3, 22), zr=(0, 12), seed=0, heavy=False, wind=1.2):
    """Looping snowfall: each flake falls repeatedly through the shot (never freezes)."""
    r = random.Random(seed)
    base = sphere((0, 0, -100), 0.09 if not heavy else 0.11, "ffffff", seg=6, emit=0.6)
    fall = 90 if not heavy else 55            # frames for a full drop
    for i in range(n):
        o = base.copy(); bpy.context.collection.objects.link(o)
        x, y = r.uniform(area[0], area[1]), r.uniform(area[2], area[3])
        ph = r.uniform(0, 1); dz = zr[1] - zr[0]
        f = 1 - int(ph * fall)
        while f < nf + fall:
            o.location = (x, y, zr[1]); o.keyframe_insert("location", frame=f)
            o.location = (x + wind * r.uniform(0.5, 1.5) * (2 if heavy else 1), y + r.uniform(-0.5, 0.5), zr[0]); o.keyframe_insert("location", frame=f + fall)
            f += fall
        if o.animation_data:
            for fc in o.animation_data.action.fcurves:
                for p in fc.keyframe_points: p.interpolation = "LINEAR"
    bpy.data.objects.remove(base)

def log_cabin(x, yf, w=14, d=10, night=False, seed=0, door="3f6fa8"):
    """Log cabin with a thick snow roof. (x, yf) = centre of the front wall."""
    r = random.Random(seed); H = 6.0; cy = yf + d / 2
    logs = T.wood("7a4a2a", True, 1.6)
    box((x, cy, H / 2), (w, d, H), logs, 0)
    for zz in range(1, 12):   # protruding log ends + horizontal logs
        cyl((x, yf - 0.15, zz * 0.52), 0.26, w + 0.6, mul("7a4a2a", 0.9 + 0.1 * (zz % 2)), rot=(0, math.pi / 2, 0), verts=10)
    box((x, cy, 0.4), (w + 0.4, d + 0.4, 0.8), T.rockface("55565c", "7d7f86"), 0.05)
    # roof: two slabs + thick snow
    for sx in (-1, 1):
        a = 0.5
        box((x + sx * w / 4.2, cy, H + 1.6), (w / 2 + 1.6, d + 2.2, 0.4), "4a2c1c", 0.04, rot=(0, -sx * a, 0))
        box((x + sx * w / 4.2, cy, H + 2.15), (w / 2 + 1.8, d + 2.6, 0.9), T.snow(), 0.4, rot=(0, -sx * a, 0))
    for k in range(7):   # snow drip overhang
        sphere((x - w / 2 - 0.6 + k * (w + 1.2) / 6, yf - 1.2, H + 0.55), 0.35, T.snow(), scale=(1.4, 1, 0.7))
    box((x + w / 3, cy + 1, H + 3.6), (1.4, 1.4, 3.4), T.rockface("5d5f66", "8a8c92"), 0.05)        # chimney
    box((x + w / 3, cy + 1, H + 5.4), (1.6, 1.6, 0.4), T.snow(), 0.15)
    # door + porch
    box((x - 1.5, yf - 0.2, 2.6), (2.4, 0.3, 4.4), door, 0.05)
    box((x - 1.5, yf - 0.2, 4.95), (2.9, 0.35, 0.3), "4a2c1c", 0.03)
    sphere((x - 0.6, yf - 0.45, 2.5), 0.13, "e6b93b", metal=1, rough=0.25)
    box((x - 1.5, yf - 1.6, 0.25), (5, 2.8, 0.5), "5a3a22", 0.04)
    box((x - 1.5, yf - 1.6, 0.55), (5, 2.8, 0.15), T.snow(), 0.06)
    for wx in (x + 3.2,):
        box((wx, yf - 0.2, 3.3), (3.0, 0.3, 2.4), "3a2618", 0.05)
        box((wx, yf - 0.32, 3.3), (2.5, 0.1, 1.9), "ffcf7a" if night else "1a2a3a", 0, emit=3.5 if night else 0.2)
        box((wx, yf - 0.4, 3.3), (0.12, 0.1, 1.9), "3a2618", 0); box((wx, yf - 0.4, 3.3), (2.5, 0.1, 0.12), "3a2618", 0)
        box((wx, yf - 0.45, 2.05), (3.2, 0.5, 0.25), T.snow(), 0.1)
    if night:
        point((x + 3.2, yf - 2, 3.3), 300, "ffb35a", 2, shadow=False)

# ---------------- sets ----------------
def snow(time, seed, nf, variant=None):
    """Snowed-in mountain village. variant: None (village), "deep" (a dug trench between snow walls),
    "blizzard" (heavy snow, grey sky), "forest" (snowy pine woods)."""
    r = random.Random(seed); night = time == "night"
    filmic("Medium High Contrast", -0.35 if time == "day" else 0.15)
    if variant == "blizzard":
        sky_gradient("9aa4b4", "d8dde4", 0.9)
        sun((0.7, 0.2, 0.8), 1.4, "e8eef8", angle=0.5)
    elif time == "day":
        sky_gradient("2a6fd0", "c9e2ff", 1.0)
        sun((0.6, 0.1, 0.75), 3.6, "fff6ea", angle=0.1)
        for i in range(5):
            from sets import fluffy_cloud
            fluffy_cloud(-90 + i * 45 + r.uniform(-8, 8), r.uniform(150, 190), r.uniform(80, 110), 2.4, seed + i)
    elif time == "sunset":
        sky_gradient("4b4a8a", "ffb08a", 1.0)
        sun((1.35, 0.05, 0.5), 2.6, "ffc29a")
    else:
        sky_gradient("030614", "15224a", 1.0)
        stars(seed=seed + 1)
        sphere((40, 140, 70), 7, "eef2ff", emit=5)
        sun((0.8, 0.2, -0.7), 1.4, "9fb8ff", angle=0.2)
    box((0, 120, -0.5), (900, 500, 1), T.snow(), 0)                            # snow field
    mountains(seed, night)
    if variant == "deep":
        # trench path: tall snow walls left/right and behind, like a dug-out path
        for sx in (-1, 1):
            box((sx * 9.5, 8, 2.6), (8, 50, 6), T.snow(), 1.2)
            for k in range(8):
                sphere((sx * 5.8, -10 + k * 5 + r.uniform(-1, 1), 5.2), r.uniform(1.6, 2.4), T.snow(), scale=(1, 1.6, 0.7))
        box((0, 26, 3.4), (30, 8, 7.5), T.snow(), 1.5)
        shovel(-4.6, 4.5, 0, 0.3, 0.3)
        for i in range(10):
            snow_pine(r.uniform(-60, 60), r.uniform(40, 90), r.uniform(1.0, 1.6), seed + i, night)
        if night: point((0, 0, 9), 700, "9fb8ff", 6, shadow=False)
    elif variant == "forest":
        for i in range(70):
            x = r.uniform(-50, 50); y = r.uniform(-10, 80)
            if abs(x) < 7 and y < 12: continue
            snow_pine(x, y, r.uniform(0.9, 1.7), seed + i, night)
        for i in range(8):
            snowbank(r.uniform(-14, 14), r.uniform(4, 14), r.uniform(2.5, 5), 1.2, 2.5, seed + i)
        for i in range(5):
            rock(r.uniform(-12, 12), r.uniform(3, 12), 0.7, "6a6d75", seed=i)
    else:
        # village street: packed path, cabins behind, fences, lamp glow
        box((0, 0, 0.02), (300, 6.5, 0.06), T.snow("d9e2ec", "eef3f8", 0.6), 0)
        doors = ["3f6fa8", "8a2f2f", "2f6b4a", "6b4a8a"]
        for i, x in enumerate((-36, -12, 12, 36)):
            log_cabin(x + r.uniform(-1.5, 1.5), 12 + r.uniform(-1, 2), 14, 10, night, seed + i, doors[(i + seed) % 4])
            snowbank(x + 8, 7.5, 4, 1.4, 2.2, seed + i)
            snow_pine(x + 10, 20, 1.4, seed + i, night)
        for i in range(30):
            snow_pine(r.uniform(-120, 120), r.uniform(34, 80), r.uniform(1.2, 2.2), 50 + i, night)
        fence(-30, -8, 5.2, 1.3, "6b4a2a", 1.4); fence(8, 30, 5.2, 1.3, "6b4a2a", 1.4)
        for xx in (-18, 18):
            box((xx, -3.6, 3.2), (0.25, 0.25, 6.4), "2a2a2e", 0.03, metal=0.6)
            lantern(xx, -3.6, 6.4, on=(time != "day"))
        if r.random() < 0.6: snowman(r.choice([-7, 7]), 4.2, 0.9)
        if r.random() < 0.5: sled(r.choice([-9, 9]), 1.5, 0.4)
        for i in range(6):
            snowbank(r.uniform(-16, 16), r.uniform(-7, -4), r.uniform(2, 3.5), 0.9, 1.6, 30 + i)
    snowfall(nf, 150 if variant == "blizzard" else 90, seed=seed, heavy=variant == "blizzard")
    if variant == "blizzard":
        snowfall(nf, 60, (-8, 8, -6, 2), (0, 9), seed + 9, heavy=True)
    if night and variant != "deep":
        point((0, -6, 8), 500, "9fb8ff", 5, shadow=False)
    haze = {"day": "9cc4ee", "sunset": "e9b8a2", "night": "1a2547"}.get(time, "9cc4ee")
    if variant == "blizzard": mist("d6dbe2", 6, 70, 0.92, "LINEAR")
    else: mist(haze, 40, 320, {"day": 0.36, "sunset": 0.36}.get(time, 0.55))

def cabin(time, seed, nf, variant=None):
    """Log-cabin interior: plank walls, fireplace, frosted window, blue door. variant "dark" = lantern-lit, no fire."""
    r = random.Random(seed); night = time == "night" or variant == "dark"
    filmic("Medium High Contrast", 0.35 if night else 0.2)
    world("0a0e1a" if night else "cfd8e6", 0.25 if night else 0.5)
    w, d, h = 22, 16, 11
    cy, L = (d - 24) / 2, d + 20
    planks = T.wood("8a6a4a", True, 1.4); floorw = T.wood("6e5038", True, 1.0)
    box((0, d - 4, h / 2), (w, 0.5, h), planks, 0)
    box((-w / 2, cy, h / 2), (0.5, L, h), planks, 0); box((w / 2, cy, h / 2), (0.5, L, h), planks, 0)
    box((0, cy, -0.25), (w, L, 0.5), floorw, 0)
    box((0, cy, h + 0.25), (w, L, 0.5), "5a4030", 0)
    for xx in (-7, 0, 7):   # ceiling beams
        box((xx, cy, h - 0.4), (0.8, L, 0.8), "4a3020", 0.05)
    # window with snow outside
    wx = -5
    box((wx, d - 4.15, 6.5), (5, 0.4, 4.2), "4a3020", 0.05)
    box((wx, d - 4.35, 6.5), (4.3, 0.2, 3.5), "1c2a4a" if night else "dfeeff", 0, emit=0.5 if night else 2.2)
    box((wx, d - 4.5, 6.5), (0.15, 0.1, 3.5), "4a3020", 0); box((wx, d - 4.5, 6.5), (4.3, 0.1, 0.15), "4a3020", 0)
    box((wx, d - 4.5, 4.6), (4.4, 0.4, 0.5), T.snow(), 0.1)
    # blue door, slightly open, cold light through the gap
    box((7, d - 4.2, 3.4), (3.0, 0.25, 6.8), "5a87b8", 0.05)
    for zz in (1.6, 5.2): box((7, d - 4.4, zz), (3.0, 0.12, 0.25), "3e6690", 0.02)
    sphere((5.9, d - 4.45, 3.3), 0.14, "c8a050", metal=1, rough=0.3)
    # fireplace (stone) on the right wall
    fx, fy = 9.2, 4
    box((fx, fy, 2.6), (1.6, 5.4, 5.2), T.rockface("6a6a70", "9a9aa0"), 0.08)
    box((fx, fy, 8.2), (1.2, 3.6, 6.0), T.rockface("6a6a70", "9a9aa0"), 0.05)
    box((fx - 0.5, fy, 1.6), (1.0, 2.8, 2.4), "141010", 0)
    box((fx - 0.2, fy, 5.4), (2.2, 6.0, 0.35), "4a3020", 0.04)   # mantel
    lit = variant != "dark"
    if lit:
        for k in range(3):
            box((fx - 0.6, fy - 0.6 + k * 0.6, 0.65), (0.4, 1.4, 0.35), "4a2a18", 0.1, rot=(0.3 * (k - 1), 0, 0))
        fire = cone((fx - 0.6, fy, 0.9), 0.55, 0, 1.4, "ff9a2a", verts=7, emit=12)
        cone((fx - 0.6, fy - 0.4, 0.9), 0.35, 0, 1.0, "ffd06a", verts=7, emit=14)
        fl = point((fx - 2.2, fy, 2.2), 1400, "ff9440", 1.0)
        rr = random.Random(seed)
        for f in range(1, nf + 1, 4):
            kf(fl, "energy", f, rr.uniform(1050, 1650), data=True)
    # furniture
    from props import table, chair, rug, bed
    table(-2.5, 3, 4.5, 2.6, 2.4, "6b4a30"); chair(-4.8, 1.4, 0, "5a3a22"); chair(-0.3, 1.4, 0, "5a3a22")
    lantern(-2.5, 3, 2.45, on=True)
    rug(1, 0, 8, 5, "8a2f2f")
    bed(-8, 7, 0, "4a6a8a")
    for k in range(3):   # shelf with jars
        box((-9.5, 8.5 + k * 0.01, 4.5 + k * 1.5), (0.6, 4, 0.15), "4a3020", 0.02)
    shovel(9.8, 9.5, 0.4, -math.pi / 2, 0.0)
    box((9.85, 9.5, 4.2), (0.1, 0.4, 0.4), "2a2a2e", 0)   # hook
    if night:
        point((0, -7, 6), 160, "6f86c8", 4, shadow=False)
        point((-2.5, 2.5, 4.0), 420, "ffb35a", 2)
    else:
        sun((0.9, 0.0, 2.6), 1.6, "dfeaff")
        point((0, -6, 8), 320, "e8eeff", 3, shadow=False)
    from props import particles
    particles(nf, "dust", 30, (-8, 8, -2, 10), (1, 9), seed)
