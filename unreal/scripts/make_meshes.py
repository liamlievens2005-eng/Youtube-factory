"""Rounded-box meshes (100 cm, centred) for the R15 rig: OBJ with normals + per-face 0..1 UVs."""
import numpy as np, sys

def rounded_box(r, n=10):
    V, N, T, F = [], [], [], []
    h = 0.5 - r
    for axis in range(3):
        for sgn in (-1, 1):
            base = len(V)
            u_ax, v_ax = [a for a in range(3) if a != axis]
            for i in range(n + 1):
                for j in range(n + 1):
                    p = np.zeros(3); p[axis] = 0.5 * sgn
                    p[u_ax] = -0.5 + i / n; p[v_ax] = -0.5 + j / n
                    c = np.clip(p, -h, h); d = p - c; L = np.linalg.norm(d)
                    q = c + (d / L * r if L > 1e-9 else 0) if r > 0 else p
                    nn = d / L if L > 1e-9 else np.eye(3)[axis] * sgn
                    V.append(q * 100); N.append(nn); T.append((i / n, j / n))
            for i in range(n):
                for j in range(n):
                    a = base + i * (n + 1) + j; b = a + (n + 1); c_ = b + 1; d_ = a + 1
                    quad = [a, b, c_, d_]
                    # outward winding: flip on half the faces
                    v0, v1, v2 = (np.array(V[k]) for k in quad[:3])
                    if np.dot(np.cross(v1 - v0, v2 - v0), np.array(N[a]) + np.array(N[c_])) < 0:
                        quad = quad[::-1]
                    F.append(quad)
    return V, N, T, F

def write(path, V, N, T, F):
    with open(path, "w") as f:
        for v in V: f.write("v %.4f %.4f %.4f\n" % tuple(v))
        for t in T: f.write("vt %.4f %.4f\n" % t)
        for n in N: f.write("vn %.4f %.4f %.4f\n" % tuple(n))
        for q in F: f.write("f " + " ".join("%d/%d/%d" % (k + 1, k + 1, k + 1) for k in q) + "\n")

if __name__ == "__main__":
    for name, r in (("SM_Bevel", 0.08), ("SM_BevelSoft", 0.16), ("SM_Head", 0.3)):
        V, N, T, F = rounded_box(r, 10 if r < 0.2 else 14)
        assert len(F) == 6 * (10 if r < 0.2 else 14) ** 2
        write(name + ".obj", V, N, T, F)
        mx = np.abs(np.array(V)).max(axis=0)
        print(name, len(V), "verts, extents", mx.round(2))
