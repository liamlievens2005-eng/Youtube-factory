"""Low-level Blender helpers: materials, primitives, lights, camera, Roblox-style characters."""
import bpy, bmesh, math, random, os
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
_mats = {}

def reset(fps=30, res=(int(os.environ.get("YF_W", "720")), int(os.environ.get("YF_H", "1280")))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.fps = fps
    e = sc.eevee
    e.taa_render_samples = int(os.environ.get("YF_SAMPLES", "3"))
    e.use_soft_shadows = os.environ.get("YF_SOFT", "0") == "1"
    try: bpy.context.preferences.system.anisotropic_filter = "FILTER_16"
    except Exception: pass
    e.shadow_cascade_size = os.environ.get("YF_CASCADE", "1024")
    e.shadow_cube_size = os.environ.get("YF_CUBE", "512")
    e.use_bloom = True
    e.bloom_intensity = 0.06
    e.use_gtao = os.environ.get("YF_AO", "1") == "1"
    e.gtao_distance = 0.5
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "Medium Contrast"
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
    if isinstance(c, bpy.types.Material):
        c = tuple(c.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
    c = col(c)
    return tuple(min(1, v * f) for v in c)

def mat(c, rough=0.55, emit=0.0, alpha=1.0, metal=0.0):
    if isinstance(c, bpy.types.Material):
        return c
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
        o.parent = parent
        if "wl" in parent:   # empties remember their world position at creation (unrotated) -> no costly depsgraph update
            from mathutils import Matrix
            o.matrix_parent_inverse = Matrix.Translation(Vector(parent["wl"])).inverted()
        else:
            bpy.context.view_layer.update()
            o.matrix_parent_inverse = parent.matrix_world.inverted()

def _obj(bm, name, loc, rot=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
        if hasattr(me, "use_auto_smooth"): me.use_auto_smooth = True; me.auto_smooth_angle = 0.8
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    return o

def box(loc, size, c, bevel=0.06, parent=None, rot=(0, 0, 0), **mk):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = _obj(bm, "box", loc, rot)
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = min(bevel, min(size) * 0.45); md.segments = 1 if min(size) < 0.6 else 2
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def cyl(loc, r, h, c, parent=None, rot=(0, 0, 0), verts=24, smooth=True, **mk):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=h)
    o = _obj(bm, "cyl", loc, rot, smooth)
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def cone(loc, r1, r2, h, c, parent=None, verts=8, rot=(0, 0, 0), **mk):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r1, radius2=max(r2, 0.0001), depth=h)
    o = _obj(bm, "cone", loc, rot)
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def sphere(loc, r, c, parent=None, seg=16, smooth=True, scale=(1, 1, 1), **mk):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(8, seg // 2), radius=r)
    o = _obj(bm, "sph", loc, (0, 0, 0), smooth); o.scale = scale
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def ico(loc, r, c, parent=None, sub=2, scale=(1, 1, 1), **mk):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    o = _obj(bm, "ico", loc, (0, 0, 0), True); o.scale = scale
    o.data.materials.append(mat(c, **mk))
    _parent(o, parent)
    return o

def torus(loc, r1, r2, c, rot=(0, 0, 0), parent=None, **mk):
    bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=r1, minor_radius=r2, rotation=rot)
    o = bpy.context.object
    o.data.materials.append(mat(c, **mk))
    for p in o.data.polygons: p.use_smooth = True
    _parent(o, parent)
    return o

def empty(loc, parent=None):
    o = bpy.data.objects.new("e", None); bpy.context.collection.objects.link(o)
    o.location = loc
    _parent(o, parent)
    o["wl"] = tuple(loc)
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

def text(s, loc, size, c, rot=(math.pi / 2, 0, 0), extrude=0.05, emit=0, parent=None, font=None):
    cu = bpy.data.curves.new("txt", "FONT"); cu.body = s; cu.size = size; cu.extrude = extrude
    cu.align_x = "CENTER"; cu.align_y = "CENTER"
    try:
        cu.font = bpy.data.fonts.load(font or FONT, check_existing=True)
    except Exception:
        pass
    o = bpy.data.objects.new("txt", cu); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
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
    base = box((0, 0, -100), (0.35, 0.35, 0.35), "fffdf2", 0, emit=6)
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

# ---------------- characters (Roblox style) ----------------
SKIN_TONES = ["efc7a0", "efc7a0", "e3b48c", "d19a6e", "b27a52", "7d4f33", "f5cd30"]
FACE_DIR = os.path.join(HERE, "faces")
SIGN_FONT = os.path.join(HERE, "fonts", "ComicRelief-Bold.ttf")
_imgmats = {}

def mat_image(path, clip=True):
    if path in _imgmats: return _imgmats[path]
    m = bpy.data.materials.new("img%d" % len(_imgmats)); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(path, check_existing=True)
    tex.interpolation = "Cubic"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"]); nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.6
    m.blend_method = "CLIP" if clip else "BLEND"; m.alpha_threshold = 0.5; m.shadow_method = "NONE"
    _imgmats[path] = m
    return m

def mat_pattern(base, pc, kind, scale=6.0):
    """Procedural clothing pattern: stripes | hstripes | plaid | dots | flowers."""
    key = ("pat", base, pc, kind, scale)
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new("pat%d" % len(_mats)); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.7
    tc = nt.nodes.new("ShaderNodeTexCoord"); mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (*col(base), 1); mix.inputs[2].default_value = (*col(pc), 1)
    if kind in ("stripes", "hstripes"):
        t = nt.nodes.new("ShaderNodeTexWave"); t.wave_type = "BANDS"; t.bands_direction = "Z" if kind == "hstripes" else "X"
        t.inputs["Scale"].default_value = scale * 0.5
        ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"; ramp.color_ramp.elements[1].position = 0.5
        nt.links.new(tc.outputs["Object"], t.inputs["Vector"]); nt.links.new(t.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    elif kind == "plaid":
        t = nt.nodes.new("ShaderNodeTexChecker"); t.inputs["Scale"].default_value = scale
        t.inputs["Color1"].default_value = (1, 1, 1, 1); t.inputs["Color2"].default_value = (0, 0, 0, 1)
        nt.links.new(tc.outputs["Object"], t.inputs["Vector"]); nt.links.new(t.outputs["Fac"], mix.inputs["Fac"])
    else:  # dots / flowers
        t = nt.nodes.new("ShaderNodeTexVoronoi"); t.inputs["Scale"].default_value = scale * (1.2 if kind == "dots" else 0.8)
        ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].color = (1, 1, 1, 1); ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
        ramp.color_ramp.elements[1].position = 0.22 if kind == "dots" else 0.3
        nt.links.new(tc.outputs["Object"], t.inputs["Vector"]); nt.links.new(t.outputs["Distance"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    _mats[key] = m
    return m

def arc_mesh(name, r, a0, a1, z0, z1, seg=16):
    """Partial cylinder (facing -Y at angle 0) with UVs: u along the arc, v along height."""
    verts, faces, uvs = [], [], []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        x, y = math.sin(a) * r, -math.cos(a) * r
        verts += [(x, y, z0), (x, y, z1)]
    for i in range(seg):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv.data[li].uv = ((vi // 2) / seg, vi % 2)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    return o

def rbox(loc, size, c, parent=None, r=0.1, rot=(0, 0, 0), **mk):
    """Rounded Roblox part. c = hex colour or a material."""
    is_mat = isinstance(c, bpy.types.Material)
    o = box(loc, size, "ffffff" if is_mat else c, 0, parent, rot, **({} if is_mat else mk))
    if is_mat: o.data.materials[0] = c
    md = o.modifiers.new("b", "BEVEL"); md.width = min(r, min(size) * 0.45); md.segments = 3; md.harden_normals = True
    for p in o.data.polygons: p.use_smooth = True
    if hasattr(o.data, "use_auto_smooth"): o.data.use_auto_smooth = True
    return o

class Char:
    """Roblox-style character. Faces -Y in local space. (loc) = feet centre.
    outfit keys: shirt, pants, hair (hex|None), skin, hair_style (short|long|bun|curly|ponytail|spiky|buzz|bald),
      top (tshirt|long|jacket|hoodie|overalls|suit|dress), jacket (hex, for jacket/suit/hoodie overlay),
      pattern (stripes|hstripes|plaid|dots|flowers) + pattern_color, pants_pattern + pants_pattern_color,
      hat (cap|beanie|tophat|crown|helmet|bow), hat_color, hood (bool), backpack (hex), glasses (bool), sash (bool),
      tie (hex), necklace (bool), shoes (hex), sign (text shown on a paper note stuck to the forehead), sign_color"""
    def __init__(self, loc, rotz=0, outfit=None, face="smile", scale=1.0, glow="7ffcff"):
        o = dict(shirt="ff8c1a", pants="2f4b8f", hair="5a3825", skin="f2c49a", hair_style="short", hat=None, top="tshirt",
                 jacket=None, pattern=None, pattern_color="ffffff", pants_pattern=None, pants_pattern_color="ffffff",
                 hood=False, backpack=None, glasses=False, sash=False, tie=None, necklace=False, shoes="2b2b2b",
                 hat_color=None, sign=None, sign_color="ffd93b")
        o.update(outfit or {})
        if o["skin"] in ("f1d2b6", "efc7a0"): o["skin"] = "f2c49a"
        self.o = o
        self.root = empty(loc)
        R = self.root
        x, y, z = loc
        K = col(o["skin"])
        shirt_m = mat_pattern(o["shirt"], o["pattern_color"], o["pattern"]) if o["pattern"] else mat(o["shirt"], rough=0.7)
        pants_m = mat_pattern(o["pants"], o["pants_pattern_color"], o["pants_pattern"], 4) if o["pants_pattern"] else mat(o["pants"], rough=0.7)
        top = o["top"]
        # legs
        self.legL = empty((x - 0.5, y, z + 2), R); self.legR = empty((x + 0.5, y, z + 2), R)
        for L, lx in ((self.legL, x - 0.5), (self.legR, x + 0.5)):
            rbox((lx, y, z + 1.15), (0.98, 1, 1.9), pants_m, L, 0.08)
            rbox((lx, y - 0.04, z + 0.14), (1.0, 1.08, 0.28), o["shoes"], L, 0.08)
            if top == "dress":
                rbox((lx, y, z + 0.9), (0.9, 0.9, 1.4), K, L, 0.08)
        self.body = empty((x, y, z + 2), R); B = self.body
        self.body_base = self.body.location.copy()
        rbox((x, y, z + 3), (2, 1, 2), shirt_m, B, 0.1)
        if top == "dress":
            rbox((x, y, z + 1.6), (2.15, 1.15, 1.2), shirt_m, B, 0.12)
        jc = o["jacket"]
        if top in ("jacket", "suit", "hoodie") and jc:
            for sx in (-1, 1):
                rbox((x + sx * 0.62, y - 0.02, z + 3), (0.78, 1.06, 2.02), jc, B, 0.1)
            if top == "suit":
                for sx in (-1, 1):
                    box((x + sx * 0.25, y - 0.53, z + 3.75), (0.32, 0.06, 0.45), jc, 0.02, B, rot=(0, sx * 0.5, 0))
            if top == "hoodie":
                rbox((x, y + 0.45, z + 4.15), (1.7, 0.4, 0.5), jc, B, 0.15)
                for sx in (-0.25, 0.25): cyl((x + sx, y - 0.56, z + 3.55), 0.04, 0.6, "eeeeee", B)
        if top == "overalls":
            rbox((x, y - 0.03, z + 2.6), (1.5, 1.04, 1.2), pants_m, B, 0.06)
            for sx in (-0.55, 0.55): box((x + sx, y - 0.52, z + 3.45), (0.28, 0.05, 1.1), pants_m, 0.02, B)
            for sx in (-0.55, 0.55): cyl((x + sx, y - 0.56, z + 3.1), 0.09, 0.05, "e8c040", B, rot=(math.pi / 2, 0, 0), metal=1)
            rbox((x, y - 0.53, z + 2.75), (0.7, 0.05, 0.5), mul(o["pants"], 1.15), B, 0.03)
        if top in ("tshirt", "long", "suit", "jacket"):
            for sx in (-1, 1):   # collar
                box((x + sx * 0.28, y - 0.52, z + 3.88), (0.5, 0.06, 0.28), mul(o["shirt"] if top != "suit" else "ffffff", 1.08), 0.02, B, rot=(0, sx * 0.45, 0))
        if top in ("jacket", "long") and not o["tie"]:
            for k in range(3): cyl((x, y - 0.53, z + 3.5 - k * 0.45), 0.08, 0.05, "2b4fa8" if top == "jacket" else mul(o["shirt"], 0.7), B, rot=(math.pi / 2, 0, 0))
        if top in ("jacket", "overalls"):
            for sx in (-0.55, 0.55): rbox((x + sx, y - 0.53, z + 2.45), (0.6, 0.05, 0.45), mul(jc or o["shirt"], 0.92), B, 0.03)
        if o["sash"]:
            box((x, y - 0.52, z + 3), (0.45, 0.06, 2.6), "c0262d", 0.02, B, rot=(0, 0.75, 0))
            box((x - 0.35, y - 0.53, z + 3.6), (0.18, 0.05, 0.18), "f5c542", 0, B, metal=1, rough=0.3)
        if o["tie"]:
            box((x, y - 0.53, z + 3.2), (0.25, 0.05, 1.3), o["tie"], 0.02, B)
        if o["necklace"]:
            for k in range(11):
                a = math.radians(-60 + k * 12)
                sphere((x + math.sin(a) * 0.55, y - 0.53, z + 3.95 - math.cos(a) * 0.35 + 0.1), 0.07, "f8f4ec", B, seg=8, rough=0.2)
        if o["backpack"]:
            rbox((x, y + 0.78, z + 3.1), (1.5, 0.55, 1.6), o["backpack"], B, 0.18)
        # arms (pivot at shoulder)
        sleeve = {"tshirt": 0.75, "overalls": 0.75, "dress": 0.6}.get(top, 1.55)
        arm_m = mat(jc, rough=0.7) if (jc and top in ("jacket", "suit", "hoodie")) else shirt_m
        self.armL = empty((x - 1.5, y, z + 3.9), B); self.armR = empty((x + 1.5, y, z + 3.9), B)
        for A, ax in ((self.armL, x - 1.5), (self.armR, x + 1.5)):
            rbox((ax, y, z + 3.0), (0.96, 0.98, 1.95), K, A, 0.08)
            rbox((ax, y, z + 3.97 - sleeve / 2), (1.0, 1.02, sleeve), arm_m, A, 0.08)
        # head
        self.head = empty((x, y, z + 4.62), B); H = self.head; hz = z + 4.62
        hd = cyl((x, y, hz), 0.62, 1.18, K, H, verts=32)
        md = hd.modifiers.new("b", "BEVEL"); md.width = 0.22; md.segments = 4; md.limit_method = "ANGLE"
        self.face_obj = arc_mesh("face", 0.64, -72, 72, hz - 0.58, hz + 0.58)
        self.face_obj.location = (x, y, 0)
        _parent(self.face_obj, H)
        self.face_obj.data.materials.append(mat_image(os.path.join(FACE_DIR, "smile.png")))
        self.face_obj.material_slots[0].link = "OBJECT"
        self.face_obj.material_slots[0].material = mat_image(os.path.join(FACE_DIR, "smile.png"))
        self.decals = {}
        self.glow_objs = []
        self._hair(x, y, hz, o, H)
        if o["glasses"]:
            for sx in (-0.24, 0.24):
                torus((x + sx, y - 0.66, hz + 0.08), 0.15, 0.025, "1a1a1a", parent=H, rot=(math.pi / 2, 0, 0))
            box((x, y - 0.66, hz + 0.1), (0.18, 0.03, 0.03), "1a1a1a", 0, H)
        if o["sign"]:
            self._sign(x, y, hz, o["sign"], o["sign_color"], H)
        self.set_face(face, glow)
        self.root.rotation_euler = (0, 0, rotz); self.root.scale = (scale,) * 3

    def _hair(self, x, y, hz, o, H):
        st, hc = o["hair_style"], o["hair"]
        hat = o["hat"]; hatc = o["hat_color"] or ("15151b" if hat == "tophat" else o["shirt"])
        if hc and st not in ("bald",):
            hcm = mat(hc, rough=0.75)
            if st == "buzz":
                c = cyl((x, y + 0.04, hz + 0.42), 0.645, 0.4, hcm, H, verts=32)
            elif st == "curly":
                r = random.Random(int(x * 10 + y))
                for k in range(26):
                    a = r.uniform(0, 2 * math.pi); h = r.uniform(0.25, 0.75)
                    if math.sin(a) < -0.2: continue  # keep face and sign clear
                    sphere((x + math.cos(a) * 0.62, y + math.sin(a) * 0.62, hz + h - 0.1), 0.24, hcm, H, seg=10)
                sphere((x, y + 0.05, hz + 0.55), 0.58, hcm, H, seg=16, scale=(1.1, 1.1, 0.55))
            else:
                cap = cyl((x, y + 0.03, hz + 0.5), 0.67, 0.45, hcm, H, verts=32)
                m2 = cap.modifiers.new("b", "BEVEL"); m2.width = 0.2; m2.segments = 3
                rbox((x, y + 0.38, hz + 0.05), (1.32, 0.6, 1.0), hcm, H, 0.25)        # back
                rbox((x - 0.1, y - 0.52, hz + 0.55), (1.0, 0.3, 0.32), hcm, H, 0.14, rot=(0, -0.15, 0))  # fringe
                if st == "long":
                    rbox((x, y + 0.4, hz - 0.55), (1.45, 0.55, 1.6), hcm, H, 0.25)
                    for sx in (-0.66, 0.66): rbox((x + sx, y - 0.05, hz - 0.15), (0.2, 1.05, 1.25), hcm, H, 0.08)
                elif st == "bun":
                    sphere((x, y + 0.2, hz + 0.95), 0.38, hcm, H, seg=16)
                elif st == "ponytail":
                    rbox((x, y + 0.75, hz - 0.1), (0.4, 0.45, 1.3), hcm, H, 0.18, rot=(0.3, 0, 0))
                elif st == "spiky":
                    for k in range(-2, 3):
                        cone((x + k * 0.26, y + 0.05, hz + 0.95), 0.2, 0, 0.55, hcm, H, verts=6)
        if o["hood"]:
            rbox((x, y + 0.5, hz - 0.05), (1.55, 0.55, 1.45), o["shirt"], H, 0.25)
        if hat == "tophat":
            cyl((x, y, hz + 0.65), 0.95, 0.1, hatc, H); cyl((x, y, hz + 1.25), 0.6, 1.15, hatc, H)
            cyl((x, y, hz + 0.82), 0.62, 0.18, "c0262d", H)
        elif hat == "cap":
            sphere((x, y + 0.04, hz + 0.5), 0.68, hatc, H, seg=20, scale=(1, 1, 0.62))
            rbox((x, y - 0.8, hz + 0.47), (1.0, 0.75, 0.08), hatc, H, 0.03)
        elif hat == "beanie":
            sphere((x, y + 0.04, hz + 0.45), 0.7, hatc, H, seg=20, scale=(1, 1, 0.78))
            sphere((x, y + 0.04, hz + 1.05), 0.17, "ffffff", H)
        elif hat == "crown":
            cyl((x, y, hz + 0.72), 0.62, 0.3, "f2c230", H, metal=1, rough=0.25)
            for k in range(6):
                a = k * math.pi / 3
                cone((x + math.sin(a) * 0.55, y - math.cos(a) * 0.55, hz + 1.02), 0.13, 0, 0.35, "f2c230", H, verts=4, metal=1, rough=0.25)
        elif hat == "helmet":
            sphere((x, y, hz + 0.25), 0.9, hatc, H, scale=(1, 1, 0.9))
        elif hat == "bow":
            for sx in (-0.22, 0.22): sphere((x + sx + 0.3, y - 0.2, hz + 0.68), 0.18, hatc or "ff5a9a", H, seg=10, scale=(1.3, 0.6, 1))

    def _sign(self, x, y, hz, txt, c, H):
        card = box((x, y - 0.72, hz + 0.66), (1.6, 0.04, 1.12), c, 0.02, H, rot=(0.08, 0, -0.06), rough=0.9)
        card.visible_shadow = False
        words = txt.split(); lines = []; cur = ""
        for w in words:
            if len(cur) + len(w) + 1 > 9 and cur: lines.append(cur); cur = w
            else: cur = (cur + " " + w).strip()
        if cur: lines.append(cur)
        size = min(0.46, 1.0 / max(1, len(lines)) * 1.0, 1.45 / max(4, max(len(l) for l in lines)) * 2.0)
        t = text("\n".join(lines), (x, y - 0.75, hz + 0.66), size, "141414", rot=(math.pi / 2 + 0.08, 0, -0.06), extrude=0, parent=H, font=SIGN_FONT)
        t.data.space_line = 0.85; t.visible_shadow = False

    def _decal(self, img):
        """One face-decal object per image (copies share the mesh, material is per object)."""
        if img in self.decals: return self.decals[img]
        p = os.path.join(FACE_DIR, f"{img}.png")
        if not os.path.exists(p): p = os.path.join(FACE_DIR, "smile.png")
        if not self.decals:
            ob = self.face_obj
        else:
            ob = self.face_obj.copy(); bpy.context.collection.objects.link(ob)
            ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = mat_image(p)
        self.decals[img] = ob
        return ob

    def animate_face(self, nf, face, face_to=None, face_at=0.5, talk=None, blink=True, seed=0):
        """Per-frame face: base expression (optionally switching to face_to at face_at), mouth flaps while talking
        (talk = True or (start_fraction, end_fraction)), natural blinks every 2-4 s."""
        r = random.Random(seed)
        sw = int(nf * face_at) if face_to else nf + 1
        if talk is True: talk = (0.05, 0.92)
        glowy = {"blank", "creepy_blank", "angry_glow", "cool"}
        blinks = set()
        f = r.randint(15, 60)
        while f < nf:
            for k in range(4): blinks.add(f + k)
            f += r.randint(65, 125)
        states = []
        for fr in range(1, nf + 1):
            base = face if fr < sw else face_to
            v = base
            if talk and talk[0] * nf <= fr <= talk[1] * nf and ((fr // 4) % 2 == 0):
                v = base + "_talk"
            elif blink and fr in blinks and base not in glowy:
                v = base + "_blink"
            states.append(v)
        names = sorted(set(states))
        for n in names: self._decal(n)
        prev = None
        for fr, v in enumerate(states, start=1):
            if v != prev:
                for n, ob in self.decals.items():
                    ob.hide_render = (n != v); ob.keyframe_insert("hide_render", frame=fr)
                prev = v
        for n, ob in self.decals.items():
            if n not in names:
                ob.hide_render = True; ob.keyframe_insert("hide_render", frame=1)

    def set_face(self, face, glow="7ffcff"):
        self._decal(face)
        for n, ob in self.decals.items(): ob.hide_render = (n != face)
        for ob in self.glow_objs: bpy.data.objects.remove(ob, do_unlink=True)
        self.glow_objs = []
        if face in ("blank", "creepy_blank", "angry_glow"):
            R = self.root; rz, sc = R.rotation_euler.z, R.scale.x
            R.rotation_euler = (0, 0, 0); R.scale = (1, 1, 1); bpy.context.view_layer.update()
            hx, hy, hz = self.head.matrix_world.translation
            for a in (-26, 26):
                ar = math.radians(a)
                ob = sphere((hx + math.sin(ar) * 0.64, hy - math.cos(ar) * 0.64, hz + 0.08), 0.11, glow, self.head, seg=10, scale=(1, 0.45, 1.35), emit=9)
                self.glow_objs.append(ob)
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
        self.armR.rotation_euler = (-1.55, 0, 0); self.armR.keyframe_insert("rotation_euler", frame=f0)

    def arms_up(self, f0):
        self.armL.rotation_euler = (0, 2.7, 0); self.armL.keyframe_insert("rotation_euler", frame=f0)
        self.armR.rotation_euler = (0, -2.7, 0); self.armR.keyframe_insert("rotation_euler", frame=f0)

    def scared(self, f0, f1):
        self.armL.rotation_euler = (-1.9, 0, -0.5); self.armL.keyframe_insert("rotation_euler", frame=f0)
        self.armR.rotation_euler = (-1.9, 0, 0.5); self.armR.keyframe_insert("rotation_euler", frame=f0)
        f = f0; k = 0
        while f <= f1:
            self._bob(f, 0, 0.06 if k % 2 else -0.06)
            f += 2; k += 1

    def sit(self, f0):
        for o in (self.legL, self.legR):
            o.rotation_euler = (-1.5, 0, 0); o.keyframe_insert("rotation_euler", frame=f0)

    # ----- emotional body language (forward = negative X rotation on arms/legs; +X on head = look down) -----
    def _k(self, o, f, rot):
        o.rotation_euler = rot; o.keyframe_insert("rotation_euler", frame=f)

    def sad(self, f0, f1):
        for f in (f0, f1):
            self._k(self.head, f, (0.38, 0, 0.05 if f == f0 else -0.05))
            self._k(self.body, f, (0.14, 0, 0))
            self._k(self.armL, f, (-0.25, 0, -0.18)); self._k(self.armR, f, (-0.25, 0, 0.18))

    def cry(self, f0, f1):
        self._k(self.head, f0, (0.3, 0, 0)); self._k(self.body, f0, (0.12, 0, 0))
        self._k(self.armL, f0, (-2.15, 0, -0.85)); self._k(self.armR, f0, (-2.15, 0, 0.85))
        f = f0; k = 0
        while f <= f1:
            self._bob(f, 0.05 if k % 2 else -0.02); f += 3; k += 1

    def cheer(self, f0, f1):
        f = f0; k = 0
        while f <= f1:
            a = 2.9 if k % 2 == 0 else 2.3
            self._k(self.armL, f, (0, a, 0)); self._k(self.armR, f, (0, -a, 0))
            self._bob(f, 0.35 if k % 2 == 0 else 0); f += 7; k += 1
        self._k(self.head, f0, (-0.15, 0, 0))

    def shocked(self, f0, f1):
        self._k(self.body, f0, (0, 0, 0)); self._k(self.head, f0, (0, 0, 0))
        self._k(self.armL, f0, (0, 0, 0)); self._k(self.armR, f0, (0, 0, 0))
        f2 = min(f1, f0 + 5)
        self._k(self.body, f2, (-0.2, 0, 0)); self._k(self.head, f2, (-0.15, 0, 0))
        self._k(self.armL, f2, (-1.0, 1.0, 0)); self._k(self.armR, f2, (-1.0, -1.0, 0))
        self._bob(f0, 0); self._bob(f2, 0.25); self._bob(min(f1, f2 + 4), 0)

    def facepalm(self, f0, f1):
        self._k(self.armR, f0, (0, 0, 0)); f2 = min(f1, f0 + 8)
        self._k(self.armR, f2, (-2.25, 0, 1.0)); self._k(self.head, f2, (0.28, 0, 0.1))
        self._k(self.head, f1, (0.32, 0, -0.1))

    def shrug(self, f0, f1):
        m = min(f1, f0 + 8)
        for o in (self.armL, self.armR): self._k(o, f0, (0, 0, 0))
        self._k(self.head, f0, (0, 0, 0))
        self._k(self.armL, m, (-0.9, 0.7, -0.3)); self._k(self.armR, m, (-0.9, -0.7, 0.3))
        self._k(self.head, m, (0, 0.28, 0)); self._bob(f0, 0); self._bob(m, 0.15)

    def nervous(self, f0, f1):
        f = f0; k = 0
        while f <= f1:
            self._k(self.head, f, (0.05, 0, (0.5 if k % 2 else -0.5)))
            self._bob(f, 0, 0.05 if k % 2 else -0.05); f += 9; k += 1
        self._k(self.armL, f0, (-1.0, 0, -0.7)); self._k(self.armR, f0, (-1.0, 0, 0.7))

    def angry(self, f0, f1):
        self._k(self.body, f0, (0.12, 0, 0)); self._k(self.head, f0, (0.1, 0, 0))
        f = f0; k = 0
        while f <= f1:
            a = -1.6 if k % 2 else -1.3
            self._k(self.armL, f, (a, 0, -0.35)); self._k(self.armR, f, (a, 0, 0.35)); f += 4; k += 1

    def think(self, f0, f1):
        self._k(self.armR, f0, (-2.3, 0, 0.75)); self._k(self.armL, f0, (-0.9, 0, -0.9))
        self._k(self.head, f0, (-0.08, 0.22, 0.15)); self._k(self.head, f1, (-0.12, 0.25, -0.1))

    def laugh(self, f0, f1):
        self._k(self.armL, f0, (-0.8, 0, -0.6)); self._k(self.armR, f0, (-0.8, 0, 0.6))
        f = f0; k = 0
        while f <= f1:
            self._k(self.head, f, (-0.3 if k % 2 else -0.15, 0, 0)); self._bob(f, 0.12 if k % 2 else 0); f += 4; k += 1

    def hug(self, f0, f1):
        m = min(f1, f0 + 10)
        self._k(self.armL, f0, (0, 0, 0)); self._k(self.armR, f0, (0, 0, 0))
        self._k(self.armL, m, (-1.45, 0, -0.75)); self._k(self.armR, m, (-1.45, 0, 0.75))

    def talk_gesture(self, f0, f1):
        f = f0; k = 0
        while f <= f1:
            self._k(self.armR, f, (-0.5 - 0.35 * (k % 2), 0, 0.25)); self._k(self.head, f, (0.06 * (k % 2), 0, 0.08 * ((k % 3) - 1)))
            f += 12; k += 1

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


def mist(color="dfe6f0", start=25, depth=160, amount=0.75, falloff="QUADRATIC"):
    """Distance haze via the compositor's mist pass (cheap atmospheric depth)."""
    sc = bpy.context.scene
    if sc.world is None: world("ffffff", 0.5)
    sc.view_layers[0].use_pass_mist = True
    ms = sc.world.mist_settings; ms.start = start; ms.depth = depth; ms.falloff = falloff
    sc.use_nodes = True; nt = sc.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    rl = nt.nodes.new("CompositorNodeRLayers"); comp = nt.nodes.new("CompositorNodeComposite")
    mul_ = nt.nodes.new("CompositorNodeMath"); mul_.operation = "MULTIPLY"; mul_.inputs[1].default_value = amount
    mix = nt.nodes.new("CompositorNodeMixRGB"); mix.inputs[2].default_value = (*col(color), 1)
    nt.links.new(rl.outputs["Mist"], mul_.inputs[0]); nt.links.new(mul_.outputs[0], mix.inputs[0])
    nt.links.new(rl.outputs["Image"], mix.inputs[1]); nt.links.new(mix.outputs[0], comp.inputs["Image"])

def filmic(look="Medium High Contrast", exposure=0.0):
    v = bpy.context.scene.view_settings
    try:
        v.view_transform = "Filmic"; v.look = look
    except Exception:
        pass
    v.exposure = exposure
