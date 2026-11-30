"""Low-level Blender helpers: materials, primitives, lights, camera, Roblox-style characters."""
import bpy, math, random, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
_mats = {}

def reset(fps=30, res=(540, 960)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.fps = fps
    e = sc.eevee
    e.taa_render_samples = int(os.environ.get("YF_SAMPLES", "3"))
    e.use_soft_shadows = False
    e.shadow_cascade_size = os.environ.get("YF_CASCADE", "1024")
    e.shadow_cube_size = os.environ.get("YF_CUBE", "512")
    e.use_bloom = True
    e.bloom_intensity = 0.06
    e.use_gtao = os.environ.get("YF_AO", "1") == "1"
    e.gtao_distance = 1.5
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "Medium High Contrast"
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    _mats.clear()
    return sc

def hexc(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in srgb)

def col(c):
    return hexc(c) if isinstance(c, str) else c

def mul(c, f):
    c = col(c)
    return tuple(min(1, v * f) for v in c)

def mat(c, rough=0.55, emit=0.0, alpha=1.0, metal=0.0):
    c = col(c)
    key = (tuple(round(x, 4) for x in c), rough, emit, alpha, metal)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new("m%d" % len(_mats))
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
        m.shadow_method = "NONE"
        m.show_transparent_back = False
    _mats[key] = m
    return m

def _parent(o, parent):
    if parent:
        bpy.context.view_layer.update()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()

def box(loc, size, c, bevel=0.06, parent=None, rot=(0, 0, 0), **mk):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = min(bevel, min(size) * 0.45); md.segments = 1 if min(size) < 0.6 else 2
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def cyl(loc, r, h, c, parent=None, rot=(0, 0, 0), verts=24, smooth=True, **mk):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=h, rotation=rot, vertices=verts)
    o = bpy.context.object
    o.data.materials.append(mat(c, **mk))
    if smooth:
        bpy.ops.object.shade_smooth()
    _parent(o, parent)
    return o

def cone(loc, r1, r2, h, c, parent=None, verts=8, **mk):
    bpy.ops.mesh.primitive_cone_add(location=loc, radius1=r1, radius2=r2, depth=h, vertices=verts)
    o = bpy.context.object
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def sphere(loc, r, c, parent=None, seg=16, smooth=True, scale=(1, 1, 1), **mk):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=seg, ring_count=max(8, seg // 2))
    o = bpy.context.object
    o.scale = scale
    o.data.materials.append(mat(c, **mk))
    if smooth:
        bpy.ops.object.shade_smooth()
    _parent(o, parent)
    return o

def torus(loc, r1, r2, c, rot=(0, 0, 0), parent=None, **mk):
    bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=r1, minor_radius=r2, rotation=rot)
    o = bpy.context.object
    o.data.materials.append(mat(c, **mk))
    bpy.ops.object.shade_smooth()
    _parent(o, parent)
    return o

def empty(loc, parent=None):
    bpy.ops.object.empty_add(location=loc)
    o = bpy.context.object
    _parent(o, parent)
    return o

def prism(loc, w, d, h, c, rotz=0, parent=None):
    """Gable roof, ridge along X. loc = centre of base."""
    verts = [(-w/2, -d/2, 0), (w/2, -d/2, 0), (w/2, d/2, 0), (-w/2, d/2, 0), (-w/2, 0, h), (w/2, 0, h)]
    faces = [(0, 1, 5, 4), (3, 4, 5, 2), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    me = bpy.data.meshes.new("roof"); me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("roof", me); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (0, 0, rotz)
    o.data.materials.append(mat(c))
    _parent(o, parent)
    return o

def text(s, loc, size, c, rot=(math.pi / 2, 0, 0), extrude=0.05, emit=0, parent=None):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.data.body = s; o.data.size = size; o.data.extrude = extrude
    o.data.align_x = "CENTER"; o.data.align_y = "CENTER"
    try:
        o.data.font = bpy.data.fonts.load(FONT, check_existing=True)
    except Exception:
        pass
    o.data.materials.append(mat(c, emit=emit))
    _parent(o, parent)
    return o

def world(c, strength=1.0):
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*col(c), 1); bg.inputs[1].default_value = strength
    return bg

def sky_gradient(top, horizon, strength=1.0):
    """World background with a vertical gradient (top colour above, horizon colour near the ground)."""
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.5; ramp.color_ramp.elements[0].color = (*col(horizon), 1)
    ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (*col(top), 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs[1].default_value = strength
    return bg

def sun(rot, energy=3, c="ffffff", angle=0.05):
    bpy.ops.object.light_add(type="SUN", rotation=rot)
    l = bpy.context.object; l.data.energy = energy; l.data.color = col(c); l.data.angle = angle
    return l

def point(loc, energy, c="ffffff", radius=0.5, shadow=True):
    bpy.ops.object.light_add(type="POINT", location=loc)
    l = bpy.context.object; l.data.energy = energy; l.data.color = col(c); l.data.shadow_soft_size = radius
    l.data.use_shadow = shadow
    return l

def spot(loc, rot, energy, c="ffffff", size=0.6, shadow=True):
    bpy.ops.object.light_add(type="SPOT", location=loc, rotation=rot)
    l = bpy.context.object; l.data.energy = energy; l.data.color = col(c); l.data.spot_size = size; l.data.spot_blend = 0.4
    l.data.use_shadow = shadow
    return l

def area(loc, rot, energy, c="ffffff", size=4):
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
    l = bpy.context.object; l.data.energy = energy; l.data.color = col(c); l.data.size = size
    return l

def instances(base, locs, scales=None, rots=None):
    """Linked duplicates of one mesh object — cheap detail."""
    out = []
    for i, p in enumerate(locs):
        o = base.copy(); bpy.context.collection.objects.link(o)
        o.location = p
        if scales: o.scale = scales[i] if isinstance(scales[i], tuple) else (scales[i],) * 3
        if rots: o.rotation_euler = rots[i]
        out.append(o)
    return out

def stars(n=250, r=120, seed=1):
    rnd = random.Random(seed)
    bpy.ops.mesh.primitive_cube_add(size=0.35)
    base = bpy.context.object; base.data.materials.append(mat("fffdf2", emit=6))
    locs, sc = [], []
    for i in range(n):
        th = rnd.uniform(0, 2 * math.pi); ph = rnd.uniform(0.15, 1.3)
        locs.append((r * math.cos(th) * math.cos(ph), r * math.sin(th) * math.cos(ph), r * math.sin(ph)))
        sc.append(rnd.uniform(0.6, 1.6))
    instances(base, locs, sc)
    bpy.data.objects.remove(base)

def camera(loc, target, lens=32):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object; cam.data.lens = lens; cam.data.clip_end = 600
    bpy.context.scene.camera = cam
    tgt = empty(target)
    c = cam.constraints.new("TRACK_TO"); c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    return cam, tgt

def kf(o, attr, frame, val, data=False):
    target = o.data if data else o
    setattr(target, attr, val)
    target.keyframe_insert(attr, frame=frame)

# ---------------- characters (Roblox R6 style) ----------------
SKIN_TONES = ["f5cd30", "f5cd30", "f5cd30", "e8b98a", "c68642", "8d5524", "ffdbac"]

class Char:
    """Blocky character. Faces -Y in local space. (loc) = feet centre.
    outfit keys: shirt, pants, hair, skin, hair_style(short|long|spiky|bald), hat(None|cap|beanie|tophat|crown|helmet),
                 hood(bool), backpack(colour|None), glasses(bool), sash(bool), tie(colour|None), shoes(colour)"""
    def __init__(self, loc, rotz=0, outfit=None, face="smile", scale=1.0, glow="7ffcff"):
        o = dict(shirt="ff8c1a", pants="2f4b8f", hair="a0522d", skin="f5cd30", hair_style="short", hat=None,
                 hood=False, backpack=None, glasses=False, sash=False, tie=None, shoes="2b2b2b", hat_color=None)
        o.update(outfit or {})
        self.o = o
        self.root = empty(loc)
        R = self.root
        x, y, z = loc
        S, P, K = col(o["shirt"]), col(o["pants"]), col(o["skin"])
        self.legL = empty((x - 0.5, y, z + 2), R); box((x - 0.5, y, z + 1.1), (0.98, 1, 1.8), P, 0.05, self.legL)
        box((x - 0.5, y - 0.05, z + 0.12), (1.0, 1.1, 0.25), o["shoes"], 0.05, self.legL)
        self.legR = empty((x + 0.5, y, z + 2), R); box((x + 0.5, y, z + 1.1), (0.98, 1, 1.8), P, 0.05, self.legR)
        box((x + 0.5, y - 0.05, z + 0.12), (1.0, 1.1, 0.25), o["shoes"], 0.05, self.legR)
        self.body = empty((x, y, z + 2), R)
        B = self.body
        self.body_base = self.body.location.copy()
        box((x, y, z + 3), (2, 1, 2), S, 0.06, B)
        box((x, y, z + 2.1), (2.02, 1.02, 0.2), mul(P, 0.8), 0.03, B)  # belt
        if o["sash"]:
            box((x, y - 0.52, z + 3), (0.45, 0.06, 2.6), "c0262d", 0.02, B, rot=(0, 0.75, 0))
            box((x - 0.35, y - 0.53, z + 3.6), (0.18, 0.05, 0.18), "f5c542", 0, B, metal=1, rough=0.3)
        if o["tie"]:
            box((x, y - 0.52, z + 3.2), (0.25, 0.05, 1.3), o["tie"], 0.02, B)
        if o["backpack"]:
            box((x, y + 0.75, z + 3.1), (1.5, 0.55, 1.6), o["backpack"], 0.12, B)
        self.armL = empty((x - 1.5, y, z + 3.9), B); box((x - 1.5, y, z + 3.2), (0.98, 1, 1.5), S, 0.05, self.armL)
        box((x - 1.5, y, z + 2.25), (0.98, 1, 0.5), K, 0.05, self.armL)
        self.armR = empty((x + 1.5, y, z + 3.9), B); box((x + 1.5, y, z + 3.2), (0.98, 1, 1.5), S, 0.05, self.armR)
        box((x + 1.5, y, z + 2.25), (0.98, 1, 0.5), K, 0.05, self.armR)
        self.head = empty((x, y, z + 4.6), B)
        H = self.head; hz = z + 4.6
        box((x, y, hz), (1.2, 1.2, 1.2), K, 0.22, H)
        hc = col(o["hair"]) if o["hair"] else None
        st = o["hair_style"]
        if hc and st != "bald":
            box((x, y + 0.05, hz + 0.55), (1.32, 1.32, 0.35), hc, 0.08, H)
            box((x, y + 0.45, hz + 0.1), (1.32, 0.45, 0.9), hc, 0.08, H)
            if st == "long":
                box((x, y + 0.45, hz - 0.35), (1.4, 0.5, 1.4), hc, 0.1, H)
                box((x - 0.62, y, hz - 0.1), (0.15, 1.1, 1.0), hc, 0.04, H)
                box((x + 0.62, y, hz - 0.1), (0.15, 1.1, 1.0), hc, 0.04, H)
            if st == "spiky":
                for k in range(-2, 3):
                    cone((x + k * 0.25, y + 0.1, hz + 0.85), 0.18, 0, 0.45, hc, H, verts=4)
        if o["hood"]:
            box((x, y + 0.55, hz - 0.1), (1.5, 0.5, 1.4), S, 0.12, H)
        hat = o["hat"]; hatc = o["hat_color"] or ("15151b" if hat == "tophat" else o["shirt"])
        if hat == "tophat":
            box((x, y, hz + 0.65), (1.8, 1.8, 0.12), hatc, 0.03, H)
            box((x, y, hz + 1.25), (1.15, 1.15, 1.2), hatc, 0.05, H)
            box((x, y - 0.03, hz + 0.8), (1.18, 1.18, 0.18), "c0262d", 0.02, H)
        elif hat == "cap":
            box((x, y + 0.05, hz + 0.68), (1.36, 1.36, 0.4), hatc, 0.12, H)
            box((x, y - 0.85, hz + 0.52), (1.1, 0.7, 0.1), hatc, 0.03, H)
        elif hat == "beanie":
            box((x, y + 0.05, hz + 0.65), (1.4, 1.4, 0.55), hatc, 0.2, H)
            sphere((x, y + 0.05, hz + 1.05), 0.2, "ffffff", H)
        elif hat == "crown":
            box((x, y, hz + 0.75), (1.3, 1.3, 0.3), "f2c230", 0.03, H, metal=1, rough=0.25)
            for dx in (-0.5, 0, 0.5):
                cone((x + dx, y - 0.6, hz + 1.05), 0.16, 0, 0.4, "f2c230", H, verts=4, metal=1, rough=0.25)
        elif hat == "helmet":
            sphere((x, y, hz + 0.25), 0.95, hatc, H, scale=(1, 1, 0.9))
        if o["glasses"]:
            fy = y - 0.62
            box((x - 0.25, fy, hz + 0.14), (0.38, 0.05, 0.3), "1a1a1a", 0.02, H)
            box((x + 0.25, fy, hz + 0.14), (0.38, 0.05, 0.3), "1a1a1a", 0.02, H)
            box((x, fy, hz + 0.2), (0.2, 0.05, 0.06), "1a1a1a", 0, H)
        self.face_objs = []
        self.set_face(face, glow)
        self.root.rotation_euler = (0, 0, rotz); self.root.scale = (scale,) * 3

    def set_face(self, face, glow="7ffcff"):
        for ob in self.face_objs:
            bpy.data.objects.remove(ob, do_unlink=True)
        self.face_objs = []
        x, y, z = self.head.location
        R = self.root
        rz, sc = R.rotation_euler.z, R.scale.x
        R.rotation_euler = (0, 0, 0); R.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        # work in the head's unrotated world frame
        hx, hy, hz = self.head.matrix_world.translation
        fy = hy - 0.6
        H = self.head
        blk = "111111"
        def fb(loc, size, c=blk, **k):
            ob = box(loc, size, c, 0.01, H, **k); self.face_objs.append(ob); return ob
        if face in ("blank", "creepy_blank", "angry_glow"):
            for ex in (-0.25, 0.25):
                fb((hx + ex, fy, hz + 0.12), (0.26, 0.06, 0.2), glow, emit=8)
        elif face == "closed":
            for ex in (-0.22, 0.22):
                fb((hx + ex, fy, hz + 0.12), (0.2, 0.06, 0.05))
        else:
            for ex in (-0.22, 0.22):
                fb((hx + ex, fy, hz + 0.14), (0.12, 0.06, 0.24))
                if face in ("surprised", "scared"):
                    fb((hx + ex, fy - 0.005, hz + 0.18), (0.05, 0.05, 0.08), "ffffff")
        if face == "smile":
            fb((hx, fy, hz - 0.25), (0.3, 0.06, 0.08)); fb((hx - 0.2, fy, hz - 0.18), (0.1, 0.06, 0.1)); fb((hx + 0.2, fy, hz - 0.18), (0.1, 0.06, 0.1))
        elif face == "happy":
            fb((hx, fy - 0.005, hz - 0.24), (0.5, 0.05, 0.22)); fb((hx, fy - 0.02, hz - 0.2), (0.4, 0.05, 0.08), "ffffff")
        elif face in ("scared", "surprised"):
            fb((hx, fy, hz - 0.25), (0.22, 0.06, 0.28))
            if face == "scared":
                fb((hx - 0.25, fy, hz + 0.38), (0.24, 0.05, 0.05), rot=(0, -0.4, 0)); fb((hx + 0.25, fy, hz + 0.38), (0.24, 0.05, 0.05), rot=(0, 0.4, 0))
        elif face in ("creepy", "creepy_blank"):
            fb((hx, fy - 0.005, hz - 0.22), (0.78, 0.05, 0.3))
            fb((hx, fy - 0.03, hz - 0.22), (0.68, 0.05, 0.2), "ffffff")
            for k in range(-3, 4):
                fb((hx + k * 0.095, fy - 0.045, hz - 0.22), (0.02, 0.03, 0.2))
        elif face in ("angry", "angry_glow"):
            fb((hx, fy, hz - 0.27), (0.35, 0.06, 0.07))
            fb((hx - 0.25, fy, hz + 0.36), (0.26, 0.05, 0.06), rot=(0, 0.45, 0)); fb((hx + 0.25, fy, hz + 0.36), (0.26, 0.05, 0.06), rot=(0, -0.45, 0))
        elif face == "sad":
            fb((hx, fy, hz - 0.3), (0.3, 0.06, 0.07)); fb((hx - 0.2, fy, hz - 0.37), (0.1, 0.06, 0.1)); fb((hx + 0.2, fy, hz - 0.37), (0.1, 0.06, 0.1))
            fb((hx + 0.22, fy - 0.01, hz - 0.05), (0.06, 0.04, 0.16), "6fc8ff", emit=1)
        elif face in ("blank", "neutral", "closed"):
            fb((hx, fy, hz - 0.25), (0.35, 0.06, 0.06))
        R.rotation_euler = (0, 0, rz); R.scale = (sc,) * 3

    # ---- animation helpers (frames are absolute scene frames) ----
    def _bob(self, f, dz, dx=0):
        b = self.body_base
        self.body.location = (b.x + dx, b.y, b.z + dz); self.body.keyframe_insert("location", frame=f)

    def pose(self, f, armL=(0, 0, 0), armR=(0, 0, 0), legL=(0, 0, 0), legR=(0, 0, 0), head=(0, 0, 0), body=(0, 0, 0)):
        for o, v in ((self.armL, armL), (self.armR, armR), (self.legL, legL), (self.legR, legR), (self.head, head), (self.body, body)):
            o.rotation_euler = v; o.keyframe_insert("rotation_euler", frame=f)

    def walk_cycle(self, f0, f1, period=16, amp=0.7, run=False):
        a = amp * (1.3 if run else 1)
        f = f0; k = 0
        half = max(3, period // 2)
        while f <= f1:
            s = a if k % 2 == 0 else -a
            for o, v in ((self.legL, s), (self.legR, -s), (self.armL, -s), (self.armR, s)):
                o.rotation_euler = (v, 0, 0); o.keyframe_insert("rotation_euler", frame=f)
            self._bob(f, 0)
            if f + half // 2 <= f1:
                self._bob(f + half // 2, 0.18 if run else 0.1)
            f += half; k += 1

    def idle(self, f0, f1, seed=0):
        r = random.Random(seed)
        f = f0
        while f <= f1:
            self._bob(f, 0)
            if f + 20 <= f1:
                self._bob(f + 20, 0.05)
            self.head.rotation_euler = (r.uniform(-0.05, 0.08), 0, r.uniform(-0.25, 0.25)); self.head.keyframe_insert("rotation_euler", frame=f)
            f += 40

    def wave(self, f0, f1):
        f = f0; k = 0
        while f <= f1:
            self.armR.rotation_euler = (0, -2.7, 0.35 if k % 2 else -0.35); self.armR.keyframe_insert("rotation_euler", frame=f)
            f += 7; k += 1

    def point(self, f0):
        self.armR.rotation_euler = (1.55, 0, 0); self.armR.keyframe_insert("rotation_euler", frame=f0)

    def arms_up(self, f0):
        self.armL.rotation_euler = (0, 2.7, 0); self.armL.keyframe_insert("rotation_euler", frame=f0)
        self.armR.rotation_euler = (0, -2.7, 0); self.armR.keyframe_insert("rotation_euler", frame=f0)

    def scared(self, f0, f1):
        self.armL.rotation_euler = (1.9, 0, 0.5); self.armL.keyframe_insert("rotation_euler", frame=f0)
        self.armR.rotation_euler = (1.9, 0, -0.5); self.armR.keyframe_insert("rotation_euler", frame=f0)
        f = f0; k = 0
        while f <= f1:
            self._bob(f, 0, 0.06 if k % 2 else -0.06)
            f += 2; k += 1

    def sit(self, f0):
        for o in (self.legL, self.legR):
            o.rotation_euler = (1.5, 0, 0); o.keyframe_insert("rotation_euler", frame=f0)

    def look(self, f0, f1, yaw=0.6):
        self.head.rotation_euler = (0, 0, 0); self.head.keyframe_insert("rotation_euler", frame=f0)
        self.head.rotation_euler = (0, 0, yaw); self.head.keyframe_insert("rotation_euler", frame=(f0 + f1) // 2)
        self.head.rotation_euler = (0, 0, -yaw); self.head.keyframe_insert("rotation_euler", frame=f1)

    def jump(self, f0, f1):
        mid = (f0 + f1) // 2
        self.root.keyframe_insert("location", frame=f0)
        base = self.root.location.copy()
        self.root.location = base + Vector((0, 0, 2.5)); self.root.keyframe_insert("location", frame=mid)
        self.root.location = base; self.root.keyframe_insert("location", frame=f1)
        self.arms_up(mid)

    def fall(self, f0, f1):
        self.root.rotation_euler = self.root.rotation_euler.copy(); self.root.keyframe_insert("rotation_euler", frame=f0)
        r = self.root.rotation_euler.copy(); r.x = -1.45
        self.root.rotation_euler = r; self.root.keyframe_insert("rotation_euler", frame=f1)
