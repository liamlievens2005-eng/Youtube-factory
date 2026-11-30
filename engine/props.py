"""Detail props. All take a world position (x, y) on the ground (z=0 unless given) and optional rotation."""
import bpy, math, random
from lib3d import *
from lib3d import _parent

def _grp(x, y, z=0, rotz=0):
    g = empty((x, y, z)); return g

def _finish(g, rotz):
    g.rotation_euler = (0, 0, rotz); return g

def tree(x, y, s=1.0, kind="round", seed=0, night=False, z=0):
    r = random.Random(seed)
    g = _grp(x, y, z)
    trunk = "6b4423"
    leaf = r.choice(["3f9b3a", "4caf50", "2e7d32", "5aa832"]) if kind != "autumn" else r.choice(["e07b24", "c9471b", "e8a43a"])
    if night: leaf = mul(leaf, 0.7)
    if kind == "pine":
        box((x, y, z + 1.2 * s), (0.6 * s, 0.6 * s, 2.4 * s), trunk, 0.05, g)
        for i, (rr, hh) in enumerate(((2.2, 2.2), (1.7, 2.0), (1.1, 1.8))):
            cone((x, y, z + (2.4 + i * 1.5) * s), rr * s, 0, hh * s, mul("2e6b35", 0.7 if night else 1), g, verts=8)
    elif kind == "palm":
        for i in range(6):
            box((x + i * 0.12 * s, y, z + (0.5 + i) * s), (0.55 * s, 0.55 * s, 1.0 * s), "8a6a3e", 0.08, g)
        top = (x + 0.75 * s, y, z + 6.2 * s)
        for k in range(6):
            a = k * math.pi / 3
            box((top[0] + math.cos(a) * 1.4 * s, top[1] + math.sin(a) * 1.4 * s, top[2] - 0.3 * s), (2.8 * s, 0.7 * s, 0.15 * s), "3d9b3a", 0.05, g, rot=(0, 0.35, a))
    else:
        import textures as T
        cyl((x, y, z + 1.8 * s), 0.38 * s, 3.6 * s, trunk, g, verts=10)
        for k in range(3):
            a = k * 2.1 + r.uniform(0, 1)
            cyl((x + math.cos(a) * 0.6 * s, y + math.sin(a) * 0.6 * s, z + 3.6 * s), 0.14 * s, 1.6 * s, trunk, g, rot=(math.sin(a) * 0.6, -math.cos(a) * 0.6, 0), verts=8)
        lm = T.leaves(mul(leaf, 1.0) if not night else mul(leaf, 0.6))
        n = 7 + r.randint(0, 3)
        for i in range(n):
            ox, oy, oz = r.uniform(-1.4, 1.4) * s, r.uniform(-1.2, 1.2) * s, r.uniform(-0.6, 1.6) * s
            ico((x + ox, y + oy, z + 5.0 * s + oz), r.uniform(1.3, 1.9) * s, lm, g)
    return g

def bush(x, y, s=1.0, c="3f9b3a", flowers=None, seed=0):
    import textures as T
    r = random.Random(seed)
    g = _grp(x, y); lm = T.leaves(c)
    for i in range(4):
        ico((x + r.uniform(-0.9, 0.9) * s, y + r.uniform(-0.3, 0.3) * s, r.uniform(0.5, 0.9) * s), r.uniform(0.7, 1.0) * s, lm, g)
    if flowers:
        for i in range(8):
            sphere((x + r.uniform(-1.1, 1.1) * s, y - r.uniform(0.4, 0.9) * s, r.uniform(0.6, 1.3) * s), 0.14, flowers, g, seg=8)
    return g

def rock(x, y, s=1.0, c="7d7d86", seed=0, z=0):
    r = random.Random(seed)
    return box((x, y, z + 0.35 * s), (r.uniform(0.8, 1.6) * s, r.uniform(0.8, 1.4) * s, r.uniform(0.5, 1.0) * s), mul(c, r.uniform(0.8, 1.1)), 0.25 * s,
               rot=(r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), r.uniform(0, 3)))

def car(x, y, rotz=0, c="d63a3a", night=False):
    g = _grp(x, y)
    box((x, y, 0.9), (4.4, 2.0, 1.0), c, 0.25, g, rough=0.3)
    box((x - 0.2, y, 1.75), (2.4, 1.8, 0.8), mul(c, 0.95), 0.25, g, rough=0.3)
    box((x - 0.2, y, 1.75), (2.5, 1.7, 0.6), "9fd6f5", 0.1, g, rough=0.05, metal=0.2)
    for dx in (-1.4, 1.4):
        for dy in (-1.0, 1.0):
            cyl((x + dx, y + dy, 0.5), 0.5, 0.35, "1b1b1b", g, rot=(math.pi / 2, 0, 0))
            cyl((x + dx, y + dy * 1.03, 0.5), 0.25, 0.37, "b8b8b8", g, rot=(math.pi / 2, 0, 0), metal=0.8)
    for dy in (-0.65, 0.65):
        box((x + 2.2, y + dy, 1.0), (0.1, 0.45, 0.25), "fff3c4", 0.02, g, emit=6 if night else 1)
        box((x - 2.2, y + dy, 1.0), (0.1, 0.45, 0.25), "e0242c", 0.02, g, emit=4 if night else 0.5)
    return _finish(g, rotz)

def lamppost(x, y, night=False, rotz=0):
    g = _grp(x, y)
    cyl((x, y, 2.6), 0.15, 5.2, "33363d", g, metal=0.6, rough=0.4)
    box((x + 0.5, y, 5.2), (1.2, 0.25, 0.2), "33363d", 0.04, g)
    box((x + 0.95, y, 5.0), (0.6, 0.6, 0.3), "fff1c4", 0.05, g, emit=8 if night else 0.5)
    if night:
        point((x + 0.95, y, 4.6), 250, "ffcf86", 0.4, shadow=False)
    return _finish(g, rotz)

def bench(x, y, rotz=0):
    g = _grp(x, y)
    for k in range(3):
        box((x, y - 0.3 + k * 0.3, 1.0), (3.0, 0.25, 0.12), "a0643a", 0.03, g)
    for k in range(2):
        box((x, y + 0.45, 1.4 + k * 0.35), (3.0, 0.1, 0.25), "a0643a", 0.03, g)
    for dx in (-1.3, 1.3):
        box((x + dx, y, 0.5), (0.15, 0.9, 1.0), "33363d", 0.02, g, metal=0.5)
    return _finish(g, rotz)

def hydrant(x, y):
    g = _grp(x, y)
    cyl((x, y, 0.5), 0.3, 1.0, "d22d2d", g); sphere((x, y, 1.05), 0.3, "d22d2d", g)
    cyl((x, y, 0.65), 0.12, 0.85, "d22d2d", g, rot=(0, math.pi / 2, 0))
    return g

def mailbox(x, y, c="2f5fb3"):
    g = _grp(x, y)
    box((x, y, 0.6), (0.15, 0.15, 1.2), "555555", 0, g)
    box((x, y, 1.4), (0.6, 1.0, 0.55), c, 0.15, g, metal=0.3)
    return g

def fence(x0, x1, y, h=1.4, c="f2efe6", step=0.9):
    n = int(abs(x1 - x0) / step)
    base = box((x0, y, h / 2), (0.25, 0.15, h), c, 0.04)
    locs = [(x0 + i * step, y, h / 2) for i in range(1, n + 1)]
    instances(base, locs)
    for zz in (h * 0.35, h * 0.8):
        box(((x0 + x1) / 2, y, zz), (abs(x1 - x0), 0.1, 0.15), c, 0.02)

def flowers(x, y, w=3, d=1.5, seed=0):
    r = random.Random(seed)
    box((x, y, 0.15), (w, d, 0.3), "6b4423", 0.05)
    for i in range(int(w * d * 4)):
        cx, cy = x + r.uniform(-w / 2, w / 2), y + r.uniform(-d / 2, d / 2)
        box((cx, cy, 0.45), (0.08, 0.08, 0.4), "3f9b3a", 0)
        box((cx, cy, 0.7), (0.22, 0.22, 0.18), r.choice(["ff5a7a", "ffd23f", "ffffff", "b36bff", "ff8c1a"]), 0.04)

def cloud(x, y, z, s=1.0, seed=0, c="ffffff"):
    r = random.Random(seed)
    for i in range(4):
        box((x + i * 2.2 * s, y + r.uniform(-1, 1), z + (i % 2) * 0.9 * s), (3.5 * s, 3.0 * s, 2.2 * s), c, 0.8 * s)

def sign(x, y, txt, rotz=0, c="c99a5b", tc="ffffff", w=4.0, z=2.6):
    g = _grp(x, y)
    box((x, y + 0.05, z / 2), (0.3, 0.3, z), "6b4423", 0.04, g)
    box((x, y, z), (w, 0.25, 1.3), c, 0.06, g)
    text(txt, (x, y - 0.17, z), min(0.75, w / max(4, len(txt)) * 1.6), tc, parent=g)
    return _finish(g, rotz)

def crystal(x, y, z=0, s=1.0, c="5dffe3", seed=0):
    r = random.Random(seed)
    for i in range(3):
        box((x + r.uniform(-0.4, 0.4) * s, y + r.uniform(-0.4, 0.4) * s, z + 0.8 * s), (0.45 * s, 0.45 * s, r.uniform(1.2, 2.2) * s), c, 0.08,
            rot=(r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), r.uniform(0, 3)), emit=6, rough=0.1)

def mushroom(x, y, s=1.0, c="d83a3a"):
    cyl((x, y, 0.3 * s), 0.15 * s, 0.6 * s, "f2ead8")
    sphere((x, y, 0.65 * s), 0.45 * s, c, scale=(1, 1, 0.55))

def crate(x, y, z=0, s=1.0, rotz=0):
    o = box((x, y, z + 0.6 * s), (1.2 * s, 1.2 * s, 1.2 * s), "b8823f", 0.06, rot=(0, 0, rotz))
    box((x, y, z + 0.6 * s), (1.25 * s, 1.25 * s, 0.18 * s), "8a5a22", 0.03, rot=(0, 0, rotz))
    return o

def barrel(x, y, c="7a4a2a"):
    cyl((x, y, 0.75), 0.6, 1.5, c)
    for zz in (0.3, 1.2):
        cyl((x, y, zz), 0.62, 0.12, "3a3a3a", metal=0.6)

# ---------- furniture ----------
def table(x, y, w=4, d=2.4, h=2.4, c="a0643a", rotz=0):
    import textures as T
    g = _grp(x, y)
    box((x, y, h), (w, d, 0.25), T.wood(c), 0.06, g)
    for dx in (-w / 2 + 0.3, w / 2 - 0.3):
        for dy in (-d / 2 + 0.3, d / 2 - 0.3):
            box((x + dx, y + dy, h / 2), (0.25, 0.25, h), mul(c, 0.8), 0.03, g)
    return _finish(g, rotz)

def chair(x, y, rotz=0, c="a0643a"):
    g = _grp(x, y)
    box((x, y, 1.5), (1.4, 1.4, 0.2), c, 0.04, g)
    box((x, y + 0.65, 2.4), (1.4, 0.15, 1.6), c, 0.04, g)
    for dx in (-0.55, 0.55):
        for dy in (-0.55, 0.55):
            box((x + dx, y + dy, 0.75), (0.15, 0.15, 1.5), mul(c, 0.8), 0.02, g)
    return _finish(g, rotz)

def sofa(x, y, rotz=0, c="5b6fb5"):
    g = _grp(x, y)
    box((x, y, 0.8), (5.0, 2.2, 1.0), c, 0.25, g)
    box((x, y + 0.9, 1.9), (5.0, 0.6, 1.6), c, 0.25, g)
    for dx in (-2.3, 2.3):
        box((x + dx, y, 1.5), (0.6, 2.2, 1.0), mul(c, 0.9), 0.2, g)
    for dx in (-1.2, 1.2):
        box((x + dx, y + 0.1, 1.5), (2.0, 1.6, 0.4), mul(c, 1.15), 0.2, g)
    return _finish(g, rotz)

def bed(x, y, rotz=0, c="e8578c"):
    g = _grp(x, y)
    box((x, y, 0.6), (3.4, 5.4, 0.8), "8a5a2e", 0.08, g)
    box((x, y, 1.15), (3.2, 5.2, 0.4), "f4f4f4", 0.15, g)
    box((x, y - 0.6, 1.4), (3.25, 3.8, 0.2), c, 0.08, g)
    box((x, y + 2.0, 1.55), (2.2, 0.9, 0.4), "ffffff", 0.18, g)
    box((x, y + 2.75, 1.6), (3.4, 0.3, 2.2), "8a5a2e", 0.06, g)
    return _finish(g, rotz)

def tv(x, y, z=3.2, rotz=0, on=True, c="4fa3ff"):
    g = _grp(x, y)
    box((x, y, z), (4.0, 0.25, 2.3), "151515", 0.05, g, rough=0.2)
    box((x, y - 0.14, z), (3.7, 0.05, 2.0), c if on else "0a0a0a", 0, g, emit=3 if on else 0)
    return _finish(g, rotz)

def bookshelf(x, y, rotz=0, seed=0):
    r = random.Random(seed)
    g = _grp(x, y)
    box((x, y, 3.0), (3.2, 1.0, 6.0), "7a4a2a", 0.05, g)
    for k in range(4):
        zz = 0.9 + k * 1.4
        box((x, y - 0.1, zz - 0.5), (3.0, 0.9, 0.12), "5b3720", 0, g)
        bx = x - 1.35
        while bx < x + 1.3:
            w = r.uniform(0.15, 0.32); h = r.uniform(0.7, 1.05)
            box((bx + w / 2, y - 0.2, zz - 0.45 + h / 2), (w, 0.6, h), r.choice(["c0392b", "2e86de", "27ae60", "f39c12", "8e44ad", "ecf0f1"]), 0.02, g)
            bx += w + 0.03
    return _finish(g, rotz)

def lamp(x, y, z=0, on=True):
    cyl((x, y, z + 1.6), 0.08, 3.2, "33363d", metal=0.5)
    cone((x, y, z + 3.4), 0.7, 0.4, 0.8, "fff0c8", verts=16, emit=4 if on else 0)
    if on:
        point((x, y, z + 3.2), 150, "ffd9a0", 0.4, shadow=False)

def rug(x, y, w=6, d=4, c="b5432f"):
    import textures as T
    box((x, y, 0.03), (w, d, 0.06), T.carpet(c), 0.02)
    box((x, y, 0.04), (w - 0.6, d - 0.6, 0.06), T.carpet(mul(c, 1.25)), 0.02)

def plant(x, y, z=0):
    cyl((x, y, z + 0.5), 0.45, 1.0, "c46a3a")
    for k in range(5):
        a = k * 1.25
        box((x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, z + 1.5), (0.25, 0.25, 1.3), "3f9b3a", 0.05, rot=(math.cos(a) * 0.4, math.sin(a) * 0.4, 0))

def picture(x, y, z, w=2, h=1.5, c="4a90e2", rotz=0):
    g = _grp(x, y, z)
    box((x, y, z), (w, 0.12, h), "8a5a2e", 0.03, g)
    box((x, y - 0.07, z), (w - 0.3, 0.02, h - 0.3), c, 0, g)
    return _finish(g, rotz)

def desk(x, y, rotz=0):
    g = _grp(x, y)
    box((x, y, 1.9), (2.6, 1.7, 0.18), "c89b63", 0.03, g)
    box((x, y + 0.2, 1.3), (2.4, 1.2, 0.7), "6d7a8a", 0.03, g)
    for dx in (-1.1, 1.1):
        box((x + dx, y, 0.95), (0.12, 1.5, 1.9), "4a4f58", 0.02, g, metal=0.5)
    return _finish(g, rotz)

def locker_row(x0, y, n=8, c="3a78c8"):
    for i in range(n):
        x = x0 + i * 1.25
        box((x, y, 2.6), (1.2, 1.0, 5.2), mul(c, 1 if i % 2 else 0.92), 0.04, metal=0.4, rough=0.35)
        for k in range(3):
            box((x, y - 0.52, 4.3 + k * 0.18), (0.8, 0.04, 0.06), "1b2a40", 0)
        box((x + 0.4, y - 0.53, 2.8), (0.08, 0.05, 0.4), "c8c8c8", 0, metal=1)

def shelf_unit(x, y, rotz=0, seed=0, w=6):
    r = random.Random(seed)
    g = _grp(x, y)
    box((x, y, 2.5), (w, 1.4, 5.0), "d8d8d8", 0.04, g)
    for k in range(4):
        zz = 0.6 + k * 1.2
        box((x, y - 0.1, zz), (w - 0.1, 1.3, 0.1), "bbbbbb", 0, g)
        bx = x - w / 2 + 0.3
        while bx < x + w / 2 - 0.4:
            s = r.uniform(0.3, 0.6)
            box((bx + s / 2, y - 0.25, zz + s * 0.7), (s, 0.8, s * 1.4), r.choice(["e74c3c", "f1c40f", "2ecc71", "3498db", "e67e22", "9b59b6", "ffffff"]), 0.05, g)
            bx += s + 0.08
    return _finish(g, rotz)

def console(x, y, rotz=0, c="27e0ff"):
    g = _grp(x, y)
    box((x, y, 1.1), (3.0, 1.5, 2.2), "3a3f4a", 0.08, g, metal=0.6, rough=0.35)
    box((x, y - 0.3, 2.4), (2.6, 0.2, 1.4), "111111", 0.03, g, rot=(0.4, 0, 0))
    box((x, y - 0.42, 2.42), (2.3, 0.05, 1.15), c, 0, g, rot=(0.4, 0, 0), emit=4)
    r = random.Random(int(x * 10 + y))
    for i in range(6):
        box((x - 1.1 + i * 0.44, y - 0.76, 1.9), (0.22, 0.05, 0.22), r.choice(["ff3355", "33ff88", "ffd23f", "27e0ff"]), 0.02, g, emit=5)
    return _finish(g, rotz)

def pod(x, y, glow="8ff3ff", h=9.2, r=2.2):
    cyl((x, y, 0.5), r + 0.2, 1, "5c5c70", metal=0.7, rough=0.3)
    cyl((x, y, h + 1.5), r + 0.2, 1, "5c5c70", metal=0.7, rough=0.3)
    cyl((x, y, 1 + h / 2), r, h, glow, rough=0.05, alpha=0.18, emit=0.3)
    point((x, y, h), 700, glow, 1.0, shadow=False)

def portal(x, y, z=4, r=3.2, c="b14dff", rotz=0):
    t = torus((x, y, z), r, 0.4, c, rot=(math.pi / 2, 0, rotz), emit=8)
    disk = cyl((x, y, z), r - 0.2, 0.1, mul(c, 0.6), rot=(math.pi / 2, 0, rotz), alpha=0.6, emit=3)
    point((x, y - 1.5, z), 1500, c, 2.0, shadow=False)
    return t, disk

# ---------- particles (animated) ----------
def particles(nf, kind="fireflies", n=40, area=(-15, 15, -8, 15), zr=(0.5, 8), seed=0):
    r = random.Random(seed)
    if kind == "fireflies":
        c, emit, size = "f5ff7a", 10, 0.12
    elif kind == "dust":
        c, emit, size = "fff3d6", 1.5, 0.07
    elif kind == "snow":
        c, emit, size = "ffffff", 0.5, 0.12
    elif kind == "embers":
        c, emit, size = "ff7a1f", 10, 0.1
    elif kind == "confetti":
        c, emit, size = None, 2, 0.22
    else:  # sparkles
        c, emit, size = "8ffcff", 10, 0.1
    bases = [box((0, 0, -100), (size, size * 0.3 if kind == "confetti" else size, size), cc, 0, emit=emit)
             for cc in (["ff4d6d", "ffd23f", "4dc3ff", "7aff5a", "b36bff"] if kind == "confetti" else [c])]
    base = bases[0]
    for i in range(n):
        o = bases[i % len(bases)].copy(); bpy.context.collection.objects.link(o)
        if kind == "confetti":
            o.location = (r.uniform(area[0], area[1]), r.uniform(area[2], area[3]), zr[1] + r.uniform(0, 4)); o.keyframe_insert("location", frame=1)
            o.rotation_euler = (r.uniform(0, 3), r.uniform(0, 3), 0); o.keyframe_insert("rotation_euler", frame=1)
            o.location = (o.location.x + r.uniform(-1, 1), o.location.y, zr[0]); o.keyframe_insert("location", frame=nf)
            o.rotation_euler = (r.uniform(6, 12), r.uniform(6, 12), 0); o.keyframe_insert("rotation_euler", frame=nf)
            continue
        x, y, z = r.uniform(area[0], area[1]), r.uniform(area[2], area[3]), r.uniform(*zr)
        if kind == "snow":
            o.location = (x, y, zr[1]); o.keyframe_insert("location", frame=1)
            o.location = (x + r.uniform(-1, 1), y, zr[0]); o.keyframe_insert("location", frame=nf)
        else:
            for f in range(1, nf + 1, 30):
                o.location = (x + r.uniform(-0.8, 0.8), y + r.uniform(-0.8, 0.8), z + r.uniform(-0.6, 0.6) + (0.02 * f if kind == "embers" else 0))
                o.keyframe_insert("location", frame=f)
    for b in bases: bpy.data.objects.remove(b)

def ufo(x, y, z=14, s=1.0, c="b8c4d0"):
    g = _grp(x, y, z)
    sphere((x, y, z), 5.5 * s, c, g, seg=32, scale=(1, 1, 0.22), metal=0.8, rough=0.25)
    sphere((x, y, z + 0.9 * s), 2.4 * s, "8ff3ff", g, seg=24, scale=(1, 1, 0.7), alpha=0.5, emit=1.5, rough=0.05)
    for k in range(12):
        a = k * math.pi / 6
        sphere((x + math.cos(a) * 4.9 * s, y + math.sin(a) * 4.9 * s, z - 0.2 * s), 0.3 * s, ["ff4d6d", "ffd23f", "7aff5a", "4dc3ff"][k % 4], g, seg=8, emit=10)
    cone((x, y, z - 6 * s), 5.0 * s, 1.2 * s, 11 * s, "c8f8ff", g, verts=32, alpha=0.12, emit=0.8)
    point((x, y, z - 2 * s), 3000 * s, "a8f0ff", 4 * s, shadow=False)
    return g

def cake(x, y, z=2.6, s=1.0, candles=12):
    g = _grp(x, y, z)
    cyl((x, y, z + 0.45 * s), 1.2 * s, 0.9 * s, "f7e1c4", g, verts=32)
    cyl((x, y, z + 0.92 * s), 1.22 * s, 0.12 * s, "ff8ac8", g, verts=32)
    cyl((x, y, z + 1.3 * s), 0.85 * s, 0.7 * s, "f7e1c4", g, verts=32)
    cyl((x, y, z + 1.67 * s), 0.87 * s, 0.1 * s, "ff8ac8", g, verts=32)
    for k in range(min(candles, 12)):
        a = k * 2 * math.pi / min(candles, 12)
        cx, cy = x + math.cos(a) * 0.55 * s, y + math.sin(a) * 0.55 * s
        cyl((cx, cy, z + 1.95 * s), 0.05 * s, 0.45 * s, ["4dc3ff", "ffd23f", "ff4d6d"][k % 3], g, verts=8)
        sphere((cx, cy, z + 2.25 * s), 0.07 * s, "ffcf5a", g, seg=8, scale=(1, 1, 1.6), emit=4)
    point((x, y, z + 2.6 * s), 25, "ffb347", 0.5, shadow=False)
    return g

def balloons(x, y, n=5, seed=0, z=6):
    r = random.Random(seed)
    for k in range(n):
        bx, by, bz = x + r.uniform(-1.6, 1.6), y + r.uniform(-0.6, 0.6), z + r.uniform(0, 2.2)
        sphere((bx, by, bz), 0.75, r.choice(["ff4d6d", "ffd23f", "4dc3ff", "7aff5a", "b36bff", "ff8ac8"]), seg=16, scale=(1, 1, 1.18), rough=0.2)
        cyl((bx, by, (bz + z - 4) / 2), 0.015, bz - (z - 4), "eeeeee", verts=6)

def gift(x, y, z=0, s=1.0, c="4dc3ff", ribbon="ff4d6d"):
    box((x, y, z + 0.6 * s), (1.2 * s, 1.2 * s, 1.2 * s), c, 0.05)
    box((x, y, z + 0.6 * s), (0.25 * s, 1.24 * s, 1.24 * s), ribbon, 0.02)
    box((x, y, z + 0.6 * s), (1.24 * s, 0.25 * s, 1.24 * s), ribbon, 0.02)

def glowbox(x, y, z=2.2, s=1.0, c="8ffcff"):
    box((x, y, z), (1.4 * s, 1.4 * s, 1.4 * s), "2b2f3a", 0.1, metal=0.7, rough=0.3)
    box((x, y, z), (1.45 * s, 1.0 * s, 1.0 * s), c, 0.05, emit=8)
    point((x, y, z + 1), 600, c, 1.0, shadow=False)
