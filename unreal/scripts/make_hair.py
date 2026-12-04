"""Detailed hair meshes + strand texture for the R15 rig.
Coordinates are head-local Unreal cm: the head is the 100 cm cube centred at 0, front = -X, side = Y, up = +Z.
OBJ axes: written through to_obj() (UE -> OBJ), see AXES below.  Output: assets/mesh/SM_Hair4_<style>.obj, assets/tex/hair_strands.png
Each style = a closed lumpy cap (locks + jagged hairline, sunk inside the head where there is no hair) + tube pieces
(curls, flyaways, ponytail, braids, spikes). UV v runs along the strands so the strand texture follows the hair flow."""
import numpy as np, os, sys
from PIL import Image, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"
rng = np.random.default_rng(7)

# UE (x fwd-back, y side, z up) -> OBJ. Measured on UE 5.8: OBJ(a, b, c) imports as UE(a, -b, c) (handedness flip)
AXES = os.environ.get("HAIR_AXES", "x,-y,z")


def to_obj(p):
    m = {"x": p[0], "y": p[1], "z": p[2], "-x": -p[0], "-y": -p[1], "-z": -p[2]}
    return [m[a] for a in AXES.split(",")]


class Mesh:
    def __init__(self):
        self.V, self.T, self.F = [], [], []

    def add(self, V, T, F):
        b = len(self.V)
        self.V += list(V); self.T += list(T); self.F += [[i + b for i in f] for f in F]

    def write(self, path):
        V = np.array(self.V); F = self.F
        N = np.zeros_like(V)
        for f in F:   # area-weighted vertex normals
            a, b, c = V[f[0]], V[f[1]], V[f[2]]
            n = np.cross(b - a, c - a)
            for i in f: N[i] += n
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        with open(path, "w") as fh:
            for v in V: fh.write("v %.3f %.3f %.3f\n" % tuple(to_obj(v)))
            for t in self.T: fh.write("vt %.4f %.4f\n" % tuple(t))
            for n in N: fh.write("vn %.4f %.4f %.4f\n" % tuple(to_obj(n)))
            for f in F: fh.write("f " + " ".join("%d/%d/%d" % (i + 1, i + 1, i + 1) for i in f) + "\n")
        return len(V), len(F)


def grid_faces(nu, nv, base=0, wrap_u=True):
    F = []
    for i in range(nu if wrap_u else nu - 1):
        for j in range(nv - 1):
            a = base + i * nv + j; b = base + ((i + 1) % nu) * nv + j
            F.append([a, b, b + 1, a + 1])
    return F


def head_r(d):
    """distance from centre to the rounded-cube head surface along unit dir d (superellipse approx)"""
    p = 4.0
    return 50.0 / (np.abs(d[..., 0]) ** p + np.abs(d[..., 1]) ** p + np.abs(d[..., 2]) ** p) ** (1 / p) * 1.02


def cap(cov, lock_n=22, lock_a=2.2, puff=1.10, nu=160, nv=90):
    """closed hair cap. cov(az, el) -> hair depth in 'coverage units' >0 where hair (1 = full), <=0 none.
    az: 0 = back (+X), pi = front (-X); el: -pi/2..pi/2 (up = +pi/2). Locks = ridges along the flow (meridians)."""
    az = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    el = np.linspace(np.pi / 2 - 1e-3, -np.pi / 2 + 1e-3, nv)
    A, E = np.meshgrid(az, el, indexing="ij")
    d = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1)
    r0 = head_r(d)
    c = cov(A, E)
    k = np.clip(c, -1, 1)
    ridge = np.abs(np.sin(A * lock_n / 2 + 0.6 * np.sin(E * 3 + A * 2))) ** 0.6     # locks along the flow
    jitter = rng.normal(0, 0.25, A.shape[0])[:, None]
    hair = r0 * puff + lock_a * (ridge + jitter) * np.clip(k * 3, 0, 1) * (0.6 + 0.4 * np.cos(E))
    inside = r0 * 0.9
    w = np.clip((k + 0.06) / 0.12, 0, 1); w = w * w * (3 - 2 * w)                 # smooth sink at the hairline
    R = inside + (hair - inside) * w
    V = (d * R[..., None]).reshape(-1, 3)
    T = np.stack([A / (2 * np.pi) * 6, (np.pi / 2 - E) / np.pi * 2], -1).reshape(-1, 2)
    m = Mesh(); m.add(V, T, grid_faces(nu, nv)); return m


def tube(path, radius, sides=10, flat=1.0, twist=0.0, cap_ends=True, uv_rep=1.0):
    """tube along polyline path (N,3); radius scalar or (N,); flat squashes the side axis (locks)."""
    P = np.asarray(path, float); n = len(P)
    rad = np.full(n, radius) if np.isscalar(radius) else np.asarray(radius, float)
    Tg = np.gradient(P, axis=0); Tg /= np.maximum(np.linalg.norm(Tg, axis=1, keepdims=True), 1e-9)
    up = np.array([0, 0, 1.0]) if abs(Tg[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N0 = np.cross(Tg[0], up); N0 /= np.linalg.norm(N0)
    Ns = [N0]
    for i in range(1, n):   # parallel transport frames
        v = np.cross(Tg[i - 1], Tg[i]); s = np.linalg.norm(v)
        Nn = Ns[-1]
        if s > 1e-8:
            v /= s; ang = np.arccos(np.clip(np.dot(Tg[i - 1], Tg[i]), -1, 1))
            Nn = Nn * np.cos(ang) + np.cross(v, Nn) * np.sin(ang) + v * np.dot(v, Nn) * (1 - np.cos(ang))
        Ns.append(Nn / np.linalg.norm(Nn))
    V, T = [], []
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); L /= max(L[-1], 1e-6)
    for i in range(n):
        B = np.cross(Tg[i], Ns[i])
        for s in range(sides):
            a = 2 * np.pi * s / sides + twist * L[i]
            V.append(P[i] + rad[i] * (np.cos(a) * Ns[i] * flat + np.sin(a) * B))
            T.append((s / sides * 0.5, L[i] * uv_rep))
    F = []
    for i in range(n - 1):
        for s in range(sides):
            a = i * sides + s; b = i * sides + (s + 1) % sides
            F.append([a, a + sides, b + sides, b])
    m = Mesh(); m.add(V, T, F)
    if cap_ends:
        for i, sgn in ((0, -1), (n - 1, 1)):
            c = len(m.V); m.V.append(P[i] + Tg[i] * sgn * rad[i] * 0.3); m.T.append((0.25, L[i] * uv_rep))
            for s in range(sides):
                a = i * sides + s; b = i * sides + (s + 1) % sides
                m.F.append([a, b, c] if sgn < 0 else [b, a, c])
    return m


def curl_path(start, axis, turns=2.5, r=4.0, length=18.0, n=60, drift=None):
    """helix around axis direction starting at start"""
    axis = np.asarray(axis, float); axis /= np.linalg.norm(axis)
    u = np.cross(axis, [0, 0, 1.0] if abs(axis[2]) < 0.9 else [1.0, 0, 0]); u /= np.linalg.norm(u); w = np.cross(axis, u)
    t = np.linspace(0, 1, n)
    rr = r * (1 - 0.35 * t)
    P = [np.asarray(start) + axis * length * ti + rr[i] * (np.cos(2 * np.pi * turns * ti) * u + np.sin(2 * np.pi * turns * ti) * w)
         for i, ti in enumerate(t)]
    return np.array(P)


def taper(n, r0, r1=0.25, tip=0.75):
    t = np.linspace(0, 1, n)
    return r0 * np.where(t < tip, 1 - (1 - r1 / r0 * 1.8) * t / tip * 0.3, (1 - (t - tip) / (1 - tip)) * 0.7 + r1 / r0)


def merge(*ms):
    out = Mesh()
    for m in ms: out.add(m.V, m.T, m.F)
    return out


def hairline(front_z, side_z, back_z, bang_pts=0, bang_depth=0.0):
    """coverage function: hair where z (sin el) is above a hairline that varies front->side->back, jagged fringe."""
    def cov(A, E):
        fb = np.cos(A)                               # +1 back, -1 front
        side = np.sin(A) ** 2
        z_line = np.where(fb < 0, front_z * (-fb) + side_z * (1 + fb), back_z * fb + side_z * (1 - fb))
        z_line = z_line * (1 - side) + side_z * side if False else z_line
        if bang_pts:
            front = np.clip(-fb, 0, 1) ** 2
            z_line = z_line - bang_depth * front * np.abs(np.sin(A * bang_pts / 2)) ** 0.5
        z = np.sin(E)
        return (z - z_line) * 4
    return cov


def face_frame_locks(n=2, wave=True):
    ms = []
    for sd in (-1, 1):
        for k in range(n):
            x0 = -38 + k * 5; y0 = sd * (46 + k * 2)
            t = np.linspace(0, 1, 30)
            P = np.stack([x0 - 4 * t, y0 + sd * (2 * np.sin(t * 7) if wave else 0), 30 - 70 * t], -1)
            ms.append(tube(P, taper(30, 2.0, 0.4), sides=7, uv_rep=2))
    return merge(*ms)


def flyaways(center, count, spread, rlen=(10, 18), seed=1):
    r_ = np.random.default_rng(seed); ms = []
    for _ in range(count):
        dirv = r_.normal(0, 1, 3) + np.array(spread); dirv /= np.linalg.norm(dirv)
        P = curl_path(np.asarray(center) + dirv * 4, dirv, turns=r_.uniform(1.0, 2.2), r=r_.uniform(1.5, 3.0),
                      length=r_.uniform(*rlen), n=40)
        ms.append(tube(P, taper(40, 0.9, 0.25), sides=6, uv_rep=2))
    return merge(*ms)


def messy_bun(c, size=26, seed=3):
    """bun built from looping curls around a core + flyaway curls (reference: mom's messy bun)"""
    r_ = np.random.default_rng(seed)
    ms = []
    core = tube(np.array([c + np.array([0, 0, -size * 0.45]), c + np.array([0, 0, size * 0.45])]),
                size * 0.5, sides=16, uv_rep=1)
    ms.append(core)
    for k in range(14):
        ax = r_.normal(0, 1, 3); ax /= np.linalg.norm(ax)
        st = c + r_.normal(0, size * 0.18, 3) - ax * size * 0.4
        P = curl_path(st, ax, turns=r_.uniform(1.0, 1.8), r=size * r_.uniform(0.28, 0.42), length=size * 0.8, n=50)
        ms.append(tube(P, taper(50, size * 0.13, 1.0, 0.85), sides=8, uv_rep=2))
    ms.append(flyaways(c, 9, [0.4, 0, 0.5], (size * 0.4, size * 0.8), seed + 1))
    return merge(*ms)


def lock_curtain(z_top, z_bot, az0, az1, n, depth=1.0, seed=5, thick=6.0, curl=0.0):
    """hanging locks over the back/sides (long hair)"""
    r_ = np.random.default_rng(seed); ms = []
    for k in range(n):
        az = az0 + (az1 - az0) * (k + 0.5) / n + r_.uniform(-0.04, 0.04)
        d = np.array([np.cos(az), np.sin(az), 0])
        t = np.linspace(0, 1, 26)
        rr = 56 + 6 * np.sin(t * np.pi) * depth
        zb = z_bot + r_.uniform(-8, 8)
        P = np.stack([d[0] * rr, d[1] * rr, z_top + (zb - z_top) * t], -1)
        if curl:
            P[:, :2] += np.stack([np.cos(t * 12 + k), np.sin(t * 12 + k)], -1) * curl * t[:, None]
        P[:, :2] += d[:2] * (t[:, None] ** 2) * 8
        ms.append(tube(P, taper(26, thick, 0.8, 0.8), sides=8, flat=0.35, uv_rep=3))
    return merge(*ms)


def ponytail(seed=9):
    r_ = np.random.default_rng(seed); ms = []
    base = np.array([58.0, 0, 20])
    for k in range(9):
        off = r_.normal(0, 3.0, 3); off[0] = abs(off[0])
        t = np.linspace(0, 1, 34)
        P = np.stack([base[0] + 14 * t + 6 * np.sin(t * 3) + off[0], off[1] * (1 + t) + 3 * np.sin(t * 5 + k),
                      base[2] - 95 * t ** 1.1 + off[2]], -1)
        ms.append(tube(P, taper(34, 6.5, 0.6, 0.7), sides=8, flat=0.7, uv_rep=3))
    ms.append(tube(np.array([[52.0, 0, 20], [62.0, 0, 20]]), 9.5, sides=14, uv_rep=0.2))   # band
    ms.append(flyaways(base + [8, 0, -60], 4, [0.5, 0, -0.4], (8, 14), seed + 2))
    return merge(*ms)


def braid(side, length=110):
    ms = []
    t = np.linspace(0, 1, 90)
    x0, y0, z0 = 8.0, side * 52.0, 10.0
    for k in range(3):
        ph = 2 * np.pi * k / 3
        P = np.stack([x0 + 4 * np.sin(t * 22 + ph) + 6 * t, y0 + side * 4 * np.cos(t * 22 + ph) * 0.6 + side * 6 * t,
                      z0 - length * t], -1)
        ms.append(tube(P, taper(90, 4.2, 1.2, 0.92), sides=8, uv_rep=4))
    ms.append(tube(np.array([[x0 + 6, y0 + side * 6, z0 - length * 0.9], [x0 + 6, y0 + side * 6, z0 - length * 0.9 - 4]]),
                   4.8, sides=10, uv_rep=0.2))
    return merge(*ms)


def spikes(n=9, seed=11):
    r_ = np.random.default_rng(seed); ms = []
    for k in range(n):
        az = np.pi * 0.15 + k * (np.pi * 1.7) / n
        el = r_.uniform(0.6, 1.2)
        d = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
        st = d * 48
        tipd = d + np.array([0.5, 0, 0.3]); tipd /= np.linalg.norm(tipd)
        t = np.linspace(0, 1, 12)
        P = st[None] + tipd[None] * (t[:, None] * r_.uniform(20, 30))
        ms.append(tube(P, 9 * (1 - t) + 0.4, sides=7, uv_rep=1.5))
    return merge(*ms)


def curls_cover(n=60, seed=13):
    r_ = np.random.default_rng(seed); ms = []
    for k in range(n):
        az = r_.uniform(0, 2 * np.pi); el = r_.uniform(0.0, 1.35)
        if np.cos(az) < -0.3 and el < 0.55: continue   # keep the face clear
        d = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
        P = curl_path(d * 54, d, turns=1.3, r=4.0, length=6, n=24)
        ms.append(tube(P, 2.6, sides=7, uv_rep=1))
    return merge(*ms)



def side_sweep(n=9, part_y=-18.0, seed=41, length=1.0):
    """locks from a side part sweeping across the forehead to the other side (side part / emo fringe)"""
    r_ = np.random.default_rng(seed); ms = []
    for k in range(n):
        t = np.linspace(0, 1, 24)
        x0 = -30 + k * 5.5
        P = np.stack([x0 - 28 * t - 4 * t ** 2, part_y + (-part_y * 2 + 30) * t * length + r_.uniform(-3, 3), 58 - 22 * t ** 1.5 * length], -1)
        ms.append(tube(P, taper(24, 4.5, 0.6, 0.75), sides=7, flat=0.45, uv_rep=2))
    return merge(*ms)


def middle_part(n=6, seed=43):
    ms = []
    for sd in (-1, 1):
        for k in range(n):
            t = np.linspace(0, 1, 24)
            x0 = -44 + k * 6
            P = np.stack([x0 - 12 * t, sd * (4 + 50 * t ** 0.8), 58 - 40 * t ** 1.4], -1)
            ms.append(tube(P, taper(24, 4.2, 0.6, 0.75), sides=7, flat=0.45, uv_rep=2))
    return merge(*ms)


def quiff_tuft(n=7, seed=47):
    r_ = np.random.default_rng(seed); ms = []
    for k in range(n):
        y0 = -24 + k * 8 + r_.uniform(-2, 2)
        t = np.linspace(0, 1, 22)
        P = np.stack([-46 + 34 * t ** 1.3, y0 * (1 - 0.3 * t), 50 + 26 * np.sin(t * np.pi * 0.75)], -1)
        ms.append(tube(P, taper(22, 7.5, 1.0, 0.7), sides=8, uv_rep=2))
    return merge(*ms)


def top_curls(n=40, seed=53, el_min=0.55, size=4.0, r_out=54):
    r_ = np.random.default_rng(seed); ms = []
    for k in range(n):
        az = r_.uniform(0, 2 * np.pi); el = r_.uniform(el_min, 1.45)
        d = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
        P = curl_path(d * r_out, d, turns=1.4, r=size, length=size * 1.5, n=24)
        ms.append(tube(P, size * 0.65, sides=7, uv_rep=1))
    return merge(*ms)


STYLES = {
    # cov(front_z, side_z, back_z) in sin(el): front higher = more forehead visible
    "short":    lambda: merge(cap(hairline(0.50, 0.05, -0.30, 9, 0.18), lock_n=26, lock_a=2.4, puff=1.07),
                              flyaways([-10, 0, 56], 3, [0, 0, 1], (5, 9), 21)),
    "spiky":    lambda: merge(cap(hairline(0.55, 0.10, -0.20, 7, 0.15), lock_n=18, lock_a=3.0, puff=1.08), spikes()),
    "messy_bun": lambda: merge(cap(hairline(0.48, -0.05, -0.30, 0, 0), lock_n=30, lock_a=1.6, puff=1.06),
                               messy_bun(np.array([28.0, 0, 64]), 34), face_frame_locks(2)),
    "bun":      lambda: merge(cap(hairline(0.48, -0.05, -0.30, 0, 0), lock_n=30, lock_a=1.6, puff=1.06),
                              messy_bun(np.array([46.0, 0, 46]), 24, 4), face_frame_locks(1)),
    "ponytail": lambda: merge(cap(hairline(0.45, -0.05, -0.35, 11, 0.22), lock_n=30, lock_a=1.8, puff=1.06),
                              ponytail(), face_frame_locks(1)),
    "long":     lambda: merge(cap(hairline(0.42, -0.10, -0.40, 11, 0.24), lock_n=30, lock_a=2.0, puff=1.08),
                              lock_curtain(10, -95, -np.pi * 0.62, np.pi * 0.62, 26, thick=9.0), face_frame_locks(2)),
    "curly":    lambda: merge(cap(hairline(0.48, -0.05, -0.35, 0, 0), lock_n=40, lock_a=3.0, puff=1.12), curls_cover()),
    "messy":    lambda: merge(cap(hairline(0.52, 0.0, -0.30, 13, 0.20), lock_n=22, lock_a=3.6, puff=1.10),
                              flyaways([0, 0, 52], 10, [0, 0, 0.8], (8, 16), 31)),
    "braids":   lambda: merge(cap(hairline(0.48, -0.05, -0.35, 0, 0), lock_n=34, lock_a=1.4, puff=1.05),
                              braid(-1), braid(1)),
    "buzz":     lambda: cap(hairline(0.62, 0.15, -0.25, 0, 0), lock_n=70, lock_a=0.5, puff=1.025),
    "side_part": lambda: merge(cap(hairline(0.55, 0.05, -0.30, 0, 0), lock_n=34, lock_a=1.6, puff=1.07), side_sweep(),
                               flyaways([-20, -10, 56], 3, [0, 0, 1], (5, 9), 61)),
    "quiff":    lambda: merge(cap(hairline(0.58, 0.20, -0.25, 0, 0), lock_n=40, lock_a=1.0, puff=1.04), quiff_tuft()),
    "curtains": lambda: merge(cap(hairline(0.45, -0.05, -0.35, 0, 0), lock_n=34, lock_a=1.8, puff=1.08), middle_part()),
    "wavy":     lambda: merge(cap(hairline(0.48, -0.15, -0.45, 9, 0.18), lock_n=26, lock_a=3.0, puff=1.10),
                              lock_curtain(5, -40, -np.pi * 0.55, np.pi * 0.55, 14, thick=7.0, curl=4.0, seed=71),
                              flyaways([0, 0, 50], 6, [0, 0, 0.8], (8, 14), 73)),
    "curly_top": lambda: merge(cap(hairline(0.50, 0.25, -0.20, 0, 0), lock_n=50, lock_a=1.0, puff=1.04), top_curls()),
    "slick":    lambda: cap(hairline(0.62, 0.10, -0.30, 0, 0), lock_n=44, lock_a=1.2, puff=1.06),
    "afro":     lambda: merge(cap(hairline(0.50, -0.10, -0.40, 0, 0), lock_n=60, lock_a=3.0, puff=1.32),
                              top_curls(160, 59, 0.0, 5.0, 64)),
    "long_framed": lambda: merge(cap(hairline(0.47, -0.10, -0.40, 0, 0), lock_n=36, lock_a=2.2, puff=1.08),
                                 lock_curtain(10, -100, -np.pi * 0.6, np.pi * 0.6, 28, thick=9.0), face_frame_locks(3),
                                 middle_part(4, 45)),
}


def strand_texture(path, w=512, h=1024):
    """grey strand texture (multiplied by the hair colour): fine strands along v, darker gaps, root shading, sheen band"""
    r_ = np.random.default_rng(2)
    x = np.arange(w)
    img = np.zeros((h, w))
    for k in range(1400):   # strands = thin vertical lines with slight waviness, varied brightness
        x0 = r_.uniform(0, w); amp = r_.uniform(0, 3); fr = r_.uniform(1, 4); b = r_.uniform(-0.35, 0.35)
        wdt = r_.uniform(0.6, 2.2)
        yy = np.arange(h)
        xs = (x0 + amp * np.sin(yy / h * 2 * np.pi * fr + k)) % w
        dx = np.minimum(np.abs(x[None, :] - xs[:, None]), w - np.abs(x[None, :] - xs[:, None]))
        img += b * np.exp(-(dx / wdt) ** 2)
    img = 0.74 + img * 0.62
    noise = Image.fromarray((r_.random((h // 16, w // 16)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    img *= 0.85 + 0.3 * (np.asarray(noise) / 255.0)
    v = np.linspace(0, 1, h)[:, None]
    img *= 1 + 0.18 * np.exp(-((v - 0.3) / 0.08) ** 2) + 0.12 * np.exp(-((v - 0.8) / 0.06) ** 2)   # sheen bands
    img = np.clip(img, 0, 1.25) / 1.25
    Image.fromarray((img * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.4)).save(path)


if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "mesh"), exist_ok=True); os.makedirs(os.path.join(OUT, "tex"), exist_ok=True)
    for name, fn in STYLES.items():
        m = fn()
        V = np.array(m.V)
        assert np.isfinite(V).all() and len(m.F) > 100, name
        nv, nf = m.write(os.path.join(OUT, "mesh", "SM_Hair4_%s.obj" % name))
        lo, hi = V.min(0), V.max(0)
        print("%-10s %6d verts %6d faces  x %.0f..%.0f  y %.0f..%.0f  z %.0f..%.0f" % (name, nv, nf, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    strand_texture(os.path.join(OUT, "tex", "hair_strands2.png"))
    print("HAIR_OK")
