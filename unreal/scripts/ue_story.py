"""VideoFactory Unreal renderer: jobs/<JOB>/story.json + timing.json -> one level + level sequence per shot,
rendered by Movie Render Queue at 1080x1920 / 60 fps into renders/<JOB>/.

Run inside the editor by Content/Python/init_unreal.py (env VF_SCRIPT=this file, VF_ROOT, VF_JOB, optional VF_SHOTS="0,5,7").
Story coordinates (same as the Blender engine): x = stage left/right (-7..7), y = depth away from camera (-4..5),
z = up; 1 story unit = 1 Roblox stud = S cm. Unreal: X = y*S (away from camera), Y = x*S (screen right), Z = z*S.
"""
import json, math, os, random, re, time, traceback
import unreal

ROOT = os.environ.get("VF_ROOT", r"C:\VideoFactory")
JOB = os.environ.get("VF_JOB", "test")
ONLY = [int(x) for x in os.environ.get("VF_SHOTS", "").split(",") if x.strip()]
JOBDIR = os.path.join(ROOT, "jobs", JOB)
OUT = os.path.join(ROOT, "renders", JOB)
LOGS = os.path.join(ROOT, "logs")
RESULT = os.path.join(LOGS, "story_result.json")
DONE = os.path.join(OUT, "done.txt")
CODEC = os.environ.get("VF_CODEC", "prores")
ASSETS = os.path.join(ROOT, "assets")
FPS = 60
W, H = [int(v) for v in os.environ.get("VF_RES", "1440x2560").split("x")]
S = 28.0
BASE = "/Game/VF2"
SKY_BRIGHT = float(os.environ.get("VF_SKY", "1.5"))
PKG = "/Game/Jobs/" + re.sub(r"[^A-Za-z0-9_]", "_", JOB)

R = {"job": JOB, "steps": [], "errors": [], "warnings": [], "shots": {}}
T0 = time.time()
KEEP = []


def mem_mb():
    """(this process MB, whole PC % used) via Win32; (0, 0) elsewhere."""
    try:
        import ctypes, ctypes.wintypes as wt
        class PMC(ctypes.Structure):
            _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD)] + [(n, ctypes.c_size_t) for n in (
                "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        class MS(ctypes.Structure):
            _fields_ = [("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD)] + [(n, ctypes.c_ulonglong) for n in (
                "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]
        pmc = PMC(); pmc.cb = ctypes.sizeof(pmc)
        ctypes.windll.kernel32.K32GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        ms = MS(); ms.dwLength = ctypes.sizeof(ms); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        return int(pmc.WorkingSetSize / 2**20), int(ms.dwMemoryLoad)
    except Exception:
        return 0, 0


def save():
    os.makedirs(LOGS, exist_ok=True)
    with open(RESULT, "w") as f:
        json.dump(R, f, indent=1)


def log(m):
    unreal.log("[VF] " + m)
    R["steps"].append("%7.1fs %s" % (time.time() - T0, m))
    save()


def warn(m):
    R["warnings"].append(m)
    if len(R["warnings"]) < 400:
        unreal.log_warning("[VF] " + m)


def fail(m):
    unreal.log_error("[VF] FAIL " + m)
    R["errors"].append(m)
    save()


def quit_editor():
    save()
    try:
        unreal.SystemLibrary.quit_editor()
    except Exception:
        unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")


EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty


# ============================================================ small helpers
def V(x, y, z=0.0):
    """story units -> Unreal cm vector"""
    return unreal.Vector(y * S, x * S, z * S)


def Rot(roll=0.0, pitch=0.0, yaw=0.0):
    return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)


def setp(o, k, v, quiet=False):
    try:
        o.set_editor_property(k, v)
        return True
    except Exception as e:
        if not quiet:
            warn("set %s: %s" % (k, e))
        return False


def lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def LC(hexs, a=1.0):
    h = (hexs or "888888").lstrip("#")
    return unreal.LinearColor(lin(int(h[0:2], 16)), lin(int(h[2:4], 16)), lin(int(h[4:6], 16)), a)


def C8(hexs):
    h = hexs.lstrip("#")
    return unreal.Color(r=int(h[0:2], 16), g=int(h[2:4], 16), b=int(h[4:6], 16), a=255)


# ============================================================ base materials / textures (created once, reused)
def con(a, out, b, inp, alts=()):
    for o, i in [(out, inp)] + list(alts):
        if MEL.connect_material_expressions(a, o, b, i):
            return True
    warn("connect failed %s.%s -> %s.%s" % (a.get_class().get_name(), out, b.get_class().get_name(), inp))
    return False


def expr(m, cls, x, y, **props):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def load_or_none(path):
    return EAL.load_asset(path) if EAL.does_asset_exist(path) else None


def new_mat(name):
    return AT.create_asset(name, BASE, unreal.Material, unreal.MaterialFactoryNew())


def import_tex(path, dest, linear=False):
    name = os.path.splitext(os.path.basename(path))[0]
    p = dest + "/" + name
    if EAL.does_asset_exist(p):
        return EAL.load_asset(p)
    t = unreal.AssetImportTask()
    for k, v in (("filename", path), ("destination_path", dest), ("automated", True), ("replace_existing", True), ("save", True)):
        t.set_editor_property(k, v)
    AT.import_asset_tasks([t])
    a = EAL.load_asset(p)
    if linear and a:
        setp(a, "srgb", False)
        EAL.save_loaded_asset(a)
    return a


def mat_solid():
    m = load_or_none(BASE + "/M_Solid2")
    if m:
        return m
    m = new_mat("M_Solid2")
    col = expr(m, unreal.MaterialExpressionVectorParameter, -600, -200, parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1))
    rough = expr(m, unreal.MaterialExpressionScalarParameter, -600, 0, parameter_name="Roughness", default_value=0.7)
    spec = expr(m, unreal.MaterialExpressionScalarParameter, -600, 120, parameter_name="Specular", default_value=0.35)
    em = expr(m, unreal.MaterialExpressionVectorParameter, -600, 260, parameter_name="Emissive", default_value=unreal.LinearColor(0, 0, 0, 1))
    es = expr(m, unreal.MaterialExpressionScalarParameter, -600, 420, parameter_name="EmissiveStrength", default_value=0.0)
    mul = expr(m, unreal.MaterialExpressionMultiply, -300, 300)
    con(em, "", mul, "A")
    con(es, "", mul, "B")
    MEL.connect_material_property(col, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", MP.MP_SPECULAR)
    MEL.connect_material_property(mul, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    return m


def mat_worldtex():
    """Colour x tiling detail texture projected in world space (no UV stretching on scaled boxes).
    Proj 0 = floors (XY), 1 = walls (X+Y, Z). Scale = cm per texture repeat."""
    m = load_or_none(BASE + "/M_WorldTex")
    if m:
        return m
    m = new_mat("M_WorldTex")
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    xy = expr(m, unreal.MaterialExpressionComponentMask, -1400, -100, r=True, g=True, b=False, a=False)
    con(wp, "", xy, "")
    mx = expr(m, unreal.MaterialExpressionComponentMask, -1400, 50, r=True, g=False, b=False, a=False)
    my = expr(m, unreal.MaterialExpressionComponentMask, -1400, 150, r=False, g=True, b=False, a=False)
    mz = expr(m, unreal.MaterialExpressionComponentMask, -1400, 250, r=False, g=False, b=True, a=False)
    for e in (mx, my, mz):
        con(wp, "", e, "")
    sxy = expr(m, unreal.MaterialExpressionAdd, -1200, 100)
    con(mx, "", sxy, "A")
    con(my, "", sxy, "B")
    wall = expr(m, unreal.MaterialExpressionAppendVector, -1050, 150)
    con(sxy, "", wall, "A")
    con(mz, "", wall, "B")
    proj = expr(m, unreal.MaterialExpressionScalarParameter, -1050, 300, parameter_name="Proj", default_value=0.0)
    lerp = expr(m, unreal.MaterialExpressionLinearInterpolate, -850, 50)
    con(xy, "", lerp, "A")
    con(wall, "", lerp, "B")
    con(proj, "", lerp, "Alpha")
    sc = expr(m, unreal.MaterialExpressionScalarParameter, -850, 250, parameter_name="Scale", default_value=400.0)
    div = expr(m, unreal.MaterialExpressionDivide, -650, 100)
    con(lerp, "", div, "A")
    con(sc, "", div, "B")
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -450, 100, parameter_name="Tex",
             texture=import_tex(os.path.join(ASSETS, "tex", "paint.png"), BASE + "/Tex", linear=True))
    con(div, "", t, "UVs", [("", "Coordinates")])
    colp = expr(m, unreal.MaterialExpressionVectorParameter, -450, -150, parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1))
    mul = expr(m, unreal.MaterialExpressionMultiply, -200, 0)
    con(t, "RGB", mul, "A")
    con(colp, "", mul, "B")
    MEL.connect_material_property(mul, "", MP.MP_BASE_COLOR)
    rough = expr(m, unreal.MaterialExpressionScalarParameter, -450, 350, parameter_name="Roughness", default_value=0.8)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    spec = expr(m, unreal.MaterialExpressionScalarParameter, -450, 450, parameter_name="Specular", default_value=0.35)
    MEL.connect_material_property(spec, "", MP.MP_SPECULAR)
    MEL.recompile_material(m)
    return m


COLOR_TEX = ("checker", "subway", "wallpaper", "brick")   # full-colour textures (sRGB), used with a white tint


def tcol(hexs, tex, scale=400, proj=0, rough=0.8):
    """textured colour material (tex = name in assets/tex)"""
    hexs = (hexs or "888888").lstrip("#").lower()
    name = "T_%s_%s_%d_%d_r%d" % (tex, hexs, int(scale), int(proj), int(rough * 100))
    t = import_tex(os.path.join(ASSETS, "tex", tex + ".png"), BASE + "/Tex", linear=tex not in COLOR_TEX)
    return mi(M["wtex"], name, {"Color": LC(hexs)}, {"Scale": float(scale), "Proj": float(proj), "Roughness": rough}, {"Tex": t})


def mat_face():
    m = load_or_none(BASE + "/M_Face2")
    if m:
        return m
    m = new_mat("M_Face2")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0, parameter_name="Face",
             texture=import_tex(os.path.join(ASSETS, "faces_rot", "smile.png"), BASE + "/Faces"))
    MEL.connect_material_property(t, "RGB", MP.MP_BASE_COLOR)
    MEL.connect_material_property(t, "A", MP.MP_OPACITY_MASK)
    r = expr(m, unreal.MaterialExpressionConstant, -400, 250, r=0.55)
    MEL.connect_material_property(r, "", MP.MP_ROUGHNESS)
    # emissive lift so faces stay readable in dark shots (and glowing faces glow)
    eg = expr(m, unreal.MaterialExpressionScalarParameter, -400, 400, parameter_name="Glow", default_value=0.0)
    me = expr(m, unreal.MaterialExpressionMultiply, -150, 350)
    con(t, "RGB", me, "A")
    con(eg, "", me, "B")
    MEL.connect_material_property(me, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    return m


def mat_hair():
    """strand texture (grey, along mesh UVs) x hair colour; a bit glossy so locks catch the light"""
    m = load_or_none(BASE + "/M_Hair")
    if m:
        return m
    m = new_mat("M_Hair")
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -450, 0, parameter_name="Tex",
             texture=import_tex(os.path.join(ASSETS, "tex", "hair_strands.png"), BASE + "/Tex", linear=True))
    colp = expr(m, unreal.MaterialExpressionVectorParameter, -450, -200, parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1))
    gain = expr(m, unreal.MaterialExpressionScalarParameter, -450, 250, parameter_name="Gain", default_value=1.25)
    mul = expr(m, unreal.MaterialExpressionMultiply, -250, 0)
    con(t, "RGB", mul, "A")
    con(colp, "", mul, "B")
    mul2 = expr(m, unreal.MaterialExpressionMultiply, -100, 50)
    con(mul, "", mul2, "A")
    con(gain, "", mul2, "B")
    MEL.connect_material_property(mul2, "", MP.MP_BASE_COLOR)
    rough = expr(m, unreal.MaterialExpressionScalarParameter, -450, 400, parameter_name="Roughness", default_value=0.5)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    spec = expr(m, unreal.MaterialExpressionConstant, -450, 500, r=0.55)
    MEL.connect_material_property(spec, "", MP.MP_SPECULAR)
    MEL.recompile_material(m)
    return m


def hair_mat(hexs):
    hexs = (hexs or "6b3a1e").lstrip("#").lower()
    t = import_tex(os.path.join(ASSETS, "tex", "hair_strands2.png"), BASE + "/Tex", linear=True)
    return mi(M["hair"], "H2_%s" % hexs, {"Color": LC(hexs)}, {"Roughness": 0.5}, {"Tex": t})


HAIR_MESHES = ("short", "spiky", "messy_bun", "bun", "ponytail", "long", "curly", "messy", "braids", "buzz", "side_part", "quiff",
               "curtains", "wavy", "curly_top", "slick", "afro", "long_framed")


def mat_sky():
    """unlit two-sided gradient dome: warm peach at the horizon to pale blue overhead (the atmosphere alone looked beige)"""
    m = load_or_none(BASE + "/M_SkyGrad")
    if m:
        return m
    m = new_mat("M_SkyGrad")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1200, 0)
    wz = expr(m, unreal.MaterialExpressionComponentMask, -1000, 0, r=False, g=False, b=True, a=False)
    con(wp, "", wz, "")
    hh = expr(m, unreal.MaterialExpressionScalarParameter, -1000, 150, parameter_name="Height", default_value=40000.0)
    dv = expr(m, unreal.MaterialExpressionDivide, -800, 50)
    con(wz, "", dv, "A")
    con(hh, "", dv, "B")
    sat = expr(m, unreal.MaterialExpressionSaturate, -650, 50)
    con(dv, "", sat, "")
    pw = expr(m, unreal.MaterialExpressionPower, -500, 50)
    con(sat, "", pw, "Base")
    ex = expr(m, unreal.MaterialExpressionConstant, -650, 200, r=0.6)
    con(ex, "", pw, "Exp", [("", "Exponent")])
    lo = expr(m, unreal.MaterialExpressionVectorParameter, -500, -250, parameter_name="Bottom", default_value=unreal.LinearColor(1.0, 0.68, 0.42, 1))
    hi = expr(m, unreal.MaterialExpressionVectorParameter, -500, -100, parameter_name="Top", default_value=unreal.LinearColor(0.42, 0.62, 0.95, 1))
    lp = expr(m, unreal.MaterialExpressionLinearInterpolate, -300, -100)
    con(lo, "", lp, "A")
    con(hi, "", lp, "B")
    con(pw, "", lp, "Alpha")
    br = expr(m, unreal.MaterialExpressionScalarParameter, -300, 150, parameter_name="Brightness", default_value=1.5)
    mu = expr(m, unreal.MaterialExpressionMultiply, -120, 0)
    con(lp, "", mu, "A")
    con(br, "", mu, "B")
    MEL.connect_material_property(mu, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    return m


def mat_card():
    """translucent unlit layer sampled in screen space, panned over time (snow / confetti / sparkles)"""
    m = load_or_none(BASE + "/M_Card2")
    if m:
        return m
    m = new_mat("M_Card2")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    sp = expr(m, unreal.MaterialExpressionScreenPosition, -1300, 0)
    til = expr(m, unreal.MaterialExpressionVectorParameter, -1300, 150, parameter_name="Tiling", default_value=unreal.LinearColor(1.7, 3.0, 0, 0))
    tilm = expr(m, unreal.MaterialExpressionComponentMask, -1100, 150, r=True, g=True, b=False, a=False)
    con(til, "", tilm, "")
    mul = expr(m, unreal.MaterialExpressionMultiply, -900, 0)
    con(sp, "ViewportUV", mul, "A", [("", "A")])
    con(tilm, "", mul, "B")
    tm = expr(m, unreal.MaterialExpressionTime, -1300, 350)
    pan = expr(m, unreal.MaterialExpressionVectorParameter, -1300, 450, parameter_name="Pan", default_value=unreal.LinearColor(0.03, -0.35, 0, 0))
    panm = expr(m, unreal.MaterialExpressionComponentMask, -1100, 450, r=True, g=True, b=False, a=False)
    con(pan, "", panm, "")
    mul2 = expr(m, unreal.MaterialExpressionMultiply, -900, 350)
    con(tm, "", mul2, "A")
    con(panm, "", mul2, "B")
    add = expr(m, unreal.MaterialExpressionAdd, -700, 100)
    con(mul, "", add, "A")
    con(mul2, "", add, "B")
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -450, 100, parameter_name="Tex",
             texture=import_tex(os.path.join(ASSETS, "snowflakes.png"), BASE + "/Tex"))
    con(add, "", t, "UVs", [("", "Coordinates")])
    op = expr(m, unreal.MaterialExpressionScalarParameter, -450, 350, parameter_name="Opacity", default_value=0.9)
    mo = expr(m, unreal.MaterialExpressionMultiply, -200, 300)
    con(t, "A", mo, "A")
    con(op, "", mo, "B")
    MEL.connect_material_property(mo, "", MP.MP_OPACITY)
    br = expr(m, unreal.MaterialExpressionScalarParameter, -450, 0, parameter_name="Brightness", default_value=1.5)
    me = expr(m, unreal.MaterialExpressionMultiply, -200, 50)
    con(t, "RGB", me, "A")
    con(br, "", me, "B")
    MEL.connect_material_property(me, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    return m


_MI = {}


def mi(parent, name, vectors=None, scalars=None, textures=None):
    if name in _MI:
        return _MI[name]
    path = BASE + "/MI/" + name
    inst = load_or_none(path)
    if not inst:
        inst = AT.create_asset(name, BASE + "/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(inst, parent)
        for k, v in (vectors or {}).items():
            MEL.set_material_instance_vector_parameter_value(inst, k, v)
        for k, v in (scalars or {}).items():
            MEL.set_material_instance_scalar_parameter_value(inst, k, v)
        for k, v in (textures or {}).items():
            MEL.set_material_instance_texture_parameter_value(inst, k, v)
        MEL.update_material_instance(inst)
    _MI[name] = inst
    return inst


M = {}


def col(hexs, rough=0.7, emit=None, es=0.0):
    hexs = (hexs or "888888").lstrip("#").lower()
    name = "C_%s_r%d" % (hexs, int(rough * 100)) + ("_e%s_%d" % (emit, int(es * 10)) if emit else "")
    v = {"Color": LC(hexs)}
    s = {"Roughness": rough}
    if emit:
        v["Emissive"] = LC(emit)
        s["EmissiveStrength"] = es
    return mi(M["solid"], name, v, s)


FACEDIR = "faces_rot3"


def unpack_faces():
    """faces ship as one zip (faces_rot2.zip); unpack next to it when the zip is newer than the folder"""
    import zipfile
    z = os.path.join(ASSETS, FACEDIR + ".zip"); d = os.path.join(ASSETS, FACEDIR)
    if os.path.exists(z) and (not os.path.isdir(d) or os.path.getmtime(z) > os.path.getmtime(d)):
        with zipfile.ZipFile(z) as f:
            f.extractall(d)
        os.utime(d, None)
        log("faces unpacked: %d files" % len(os.listdir(d)))


def face_mi(name, glow=0.0):
    key = "F4_%s_g%d" % (name, int(glow * 10))
    tex = import_tex(os.path.join(ASSETS, FACEDIR, name + ".png"), BASE + "/Faces4")   # Roblox set (engine/make_faces3.py)
    return mi(M["face"], key, scalars={"Glow": glow}, textures={"Face": tex})


# ============================================================ actor helpers
MESH = {}


MESH_FIX = {}   # custom mesh name -> scale factor so it behaves like the 100 cm BasicShapes cube


def custom_mesh(n):
    """rounded part meshes from assets/mesh/<n>.obj (100 cm, centred); falls back to the plain Cube"""
    p = BASE + "/Mesh/" + n
    m = load_or_none(p)
    if not m:
        t = unreal.AssetImportTask()
        for k, v in (("filename", os.path.join(ASSETS, "mesh", n + ".obj")), ("destination_path", BASE + "/Mesh"),
                     ("destination_name", n), ("automated", True), ("replace_existing", True), ("save", True)):
            setp(t, k, v, quiet=True)
        try:
            AT.import_asset_tasks([t])
            m = load_or_none(p)
            if not m:
                for q in (t.get_editor_property("imported_object_paths") or []):
                    a = EAL.load_asset(q)
                    if isinstance(a, unreal.StaticMesh):
                        m = a
                        break
        except Exception as e:
            warn("mesh import %s: %s" % (n, e))
    if not m:
        warn("mesh %s missing - plain cube" % n)
        MESH_FIX[n] = 1.0
        return mesh("Cube")
    try:
        b = m.get_bounds()
        ext = b.box_extent
        MESH_FIX[n] = 1.0 if n.startswith("SM_Hair") else 50.0 / max(ext.x, ext.y, ext.z, 0.01)
        if n.startswith("SM_Hair"):   # axis check: authored front=-X, up=+Z (ponytail/long hang to -Z)
            log("mesh %s origin %.0f %.0f %.0f extent %.0f %.0f %.0f" % (n, b.origin.x, b.origin.y, b.origin.z, ext.x, ext.y, ext.z))
    except Exception:
        MESH_FIX[n] = 1.0
    return m


def mesh(n):
    if n not in MESH:
        MESH[n] = custom_mesh(n) if n.startswith("SM_") else EAL.load_asset("/Engine/BasicShapes/%s.%s" % (n, n))
    return MESH[n]


def block(shape, loc, size, mat, rot=(0, 0, 0), label=None, shadows=True, raw=False):
    """shape centred at loc (story units unless raw=True: Unreal cm), size in story units (x, y, z) -> Unreal (size_y, size_x, size_z)."""
    L = unreal.Vector(*loc) if raw else V(*loc)
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, L, Rot(*rot))
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh(shape))
    if mat:
        c.set_material(0, mat)
    if not shadows:
        c.set_editor_property("cast_shadow", False)
    fx = MESH_FIX.get(shape, 1.0) / 100.0
    if raw:
        a.set_actor_scale3d(unreal.Vector(size[0] * fx, size[1] * fx, size[2] * fx))
    else:
        a.set_actor_scale3d(unreal.Vector(size[1] * S * fx, size[0] * S * fx, size[2] * S * fx))
    if label:
        a.set_actor_label(label)
    return a


def box(x, y, z0, sx, sy, sz, mat, **k):
    """box with its bottom at z0 (story units); sx along story x, sy along story y"""
    return block("Cube", (x, y, z0 + sz / 2.0), (sx, sy, sz), mat, **k)


def cyl(x, y, z0, d, h, mat, **k):
    return block("Cylinder", (x, y, z0 + h / 2.0), (d, d, h), mat, **k)


def empty(loc_cm, label):
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, loc_cm, Rot())
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    a.set_actor_label(label)
    return a


def attach(child, parent):
    child.attach_to_actor(parent, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, False)


def point_light(x, y, z, cd, color="ffd9a8", radius=30, shadows=False):
    a = EAS.spawn_actor_from_class(unreal.PointLight, V(x, y, z), Rot())
    lc = a.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "intensity", cd)
    setp(lc, "light_color", C8(color))
    setp(lc, "attenuation_radius", radius * S)
    setp(lc, "cast_shadows", shadows)
    return a


def rect_light(x, y, z, cd, w=4, h=4, color="fff1dd", pitch=-90, yaw=0):
    a = EAS.spawn_actor_from_class(unreal.RectLight, V(x, y, z), Rot(pitch=pitch, yaw=yaw))
    lc = a.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "intensity", cd)
    setp(lc, "light_color", C8(color))
    setp(lc, "source_width", w * S, quiet=True)
    setp(lc, "source_height", h * S, quiet=True)
    setp(lc, "attenuation_radius", 40 * S, quiet=True)
    return a


# ============================================================ environment (sky, sun, fog, post)
def environment(time_of_day, indoor, dark=False, fog=None):
    t = time_of_day or "day"
    sun = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 20), Rot())
    sun.set_actor_label("Sun")
    lc = sun.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "contact_shadow_length", 0.03, quiet=True)
    if t == "night":
        sun.set_actor_rotation(Rot(pitch=-38, yaw=35), False)
        setp(lc, "intensity", 0.35)
        setp(lc, "light_color", C8("9fb6ff"))
        setp(lc, "atmosphere_sun_light", False)
    elif t in ("sunset", "golden"):   # golden hour: low warm sun from behind-left, light shafts
        sun.set_actor_rotation(Rot(pitch=-18, yaw=110), False)
        setp(lc, "intensity", 8.0)
        setp(lc, "light_color", C8("ffb878"))
        setp(lc, "atmosphere_sun_light", True)
        setp(lc, "enable_light_shaft_bloom", True, quiet=True)
        setp(lc, "bloom_scale", 0.35, quiet=True)
        setp(lc, "bloom_threshold", 4.0, quiet=True)
        setp(lc, "volumetric_scattering_intensity", 2.5, quiet=True)
    else:
        sun.set_actor_rotation(Rot(pitch=-42, yaw=30), False)
        setp(lc, "intensity", 9.0)
        setp(lc, "light_color", C8("fff4e8"))
        setp(lc, "atmosphere_sun_light", True)
    EAS.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0), Rot()).set_actor_label("Sky")
    if t == "night":
        rim = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 10, 20), Rot(pitch=-18, yaw=200))
        rim.set_actor_label("NightRim")
        rl = rim.light_component
        rl.set_mobility(unreal.ComponentMobility.MOVABLE)
        setp(rl, "intensity", 2.2)
        setp(rl, "light_color", C8("a8c0ff"))
        setp(rl, "cast_shadows", False)
        setp(rl, "atmosphere_sun_light", False, quiet=True)
    sky = EAS.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 10), Rot())
    sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(sky.light_component, "real_time_capture", True)
    setp(sky.light_component, "intensity", {"night": 3.0, "golden": 1.7, "sunset": 1.7}.get(t, 1.0))
    if t == "night":
        setp(sky.light_component, "lower_hemisphere_color", unreal.LinearColor(0.01, 0.012, 0.03, 1), quiet=True)
    if not indoor and t not in ("night", "golden", "sunset"):   # golden hour uses the puffy sphere clouds; the cloud layer turned the sky brown
        try:
            EAS.spawn_actor_from_class(unreal.VolumetricCloud, V(0, 0, 0), Rot())
        except Exception:
            pass
    fogA = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, V(0, 0, 0), Rot())
    fc = fogA.component
    setp(fc, "fog_density", (0.06 if fog else (0.012 if indoor else 0.02)))
    setp(fc, "fog_height_falloff", 0.2)
    golden = t in ("sunset", "golden")
    if golden and not indoor:
        dome = block("Sphere", (0, 0, 0), (6000, 6000, 6000), mi(M["sky"], "SKY_golden_%d" % int(SKY_BRIGHT * 10), scalars={"Brightness": SKY_BRIGHT}), shadows=False, label="SkyDome")
        setp(dome.static_mesh_component, "cast_shadow", False, quiet=True)
        setp(fc, "fog_cutoff_distance", 60000.0, quiet=True)   # keep the haze off the dome
        setp(fc, "fog_density", 0.008)   # thin haze: thicker fog painted the sky beige
        setp(fc, "fog_inscattering_luminance", unreal.LinearColor(1.0, 0.72, 0.5, 1), quiet=True)
        setp(fc, "directional_inscattering_luminance", unreal.LinearColor(1.0, 0.6, 0.3, 1), quiet=True)
        setp(fc, "directional_inscattering_exponent", 6.0, quiet=True)
        try:
            fc.set_volumetric_fog(True)
        except Exception:
            pass
    if t == "night":
        setp(fc, "fog_inscattering_luminance", unreal.LinearColor(0.004, 0.006, 0.015, 1), quiet=True)
    if fog:
        try:
            fc.set_volumetric_fog(True)
        except Exception:
            pass
    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0), Rot())
    setp(ppv, "unbound", True)
    st = ppv.get_editor_property("settings")
    bias = {"night": -0.4, "sunset": 1.0, "golden": 1.0}.get(t, 0.7)
    if dark:
        bias -= 1.3
    for k, v in [("auto_exposure_bias", bias), ("bloom_intensity", 1.4 if golden else 0.7), ("vignette_intensity", 0.45),
                 ("film_grain_intensity", 0.06), ("auto_exposure_speed_up", 20.0), ("auto_exposure_speed_down", 20.0)]:
        try:
            st.set_editor_property("override_" + k, True)
            st.set_editor_property(k, v)
        except Exception as e:
            warn("pp %s: %s" % (k, e))
    ppv.set_editor_property("settings", st)
    return sun


# ============================================================ sets
PASTEL = ["e9dcb5", "bcd6ea", "f1c9c4", "cfe6bf", "f3f0e8", "cdbbe6", "f5d59a", "a9d8d0"]
ROOFS = ["7a2e2a", "3d4250", "5a4636", "2f4a5e", "6b3b5a"]


def house(x, y, rng, night):
    """y = front wall. Scaled to the characters (5.3 studs tall): walls ~2.3x, door ~1.3x their height"""
    w, d, h = rng.uniform(16, 20), 13.0, rng.uniform(11.5, 13.0)
    body = tcol(rng.choice(PASTEL), "siding", 320, 1, 0.85)
    roof = tcol(rng.choice(ROOFS), "shingles", 260, 1, 0.8)
    trim = col("f4f1ea", 0.6)
    box(x, y + d / 2, 0, w, d, h, body)
    box(x, y + d / 2, 0, w + 0.4, d + 0.4, 0.8, col("b9b4aa", 0.9))           # foundation
    box(x, y - 0.1, h - 0.4, w + 0.6, 0.5, 0.5, trim)                         # eave trim
    for side in (-1, 1):  # gable roof: two slabs pitched along depth
        block("Cube", (x, y + d / 2 + side * d * 0.27, h + 2.3), (w + 1.6, d * 0.64, 0.7), roof, rot=(0, side * -33, 0))
    box(x + w * 0.28, y + d * 0.6, h + 1.0, 1.8, 1.8, 5.0, col("8a5a44", 0.9))  # chimney
    dx = x - w * 0.2
    door = col(rng.choice(["b03a2e", "2e5fa8", "3f7a3a", "f2c14e", "6b4a8a"]), 0.6)
    box(dx, y - 0.08, 0.8, 3.6, 0.35, 6.9, door)
    box(dx + 1.2, y - 0.3, 3.9, 0.35, 0.3, 0.35, col("e8c15a", 0.3))          # knob
    box(dx, y - 0.12, 7.7, 4.4, 0.4, 0.45, trim)
    for sd in (-1, 1):
        box(dx + sd * 2.0, y - 0.12, 0.8, 0.4, 0.4, 7.0, trim)
    box(dx, y - 1.4, 0, 5.0, 2.8, 0.8, col("b9b4aa", 0.9))                    # step
    if rng.random() < 0.6:   # porch roof on two columns
        box(dx, y - 1.6, 8.6, 6.4, 3.2, 0.45, roof)
        for sd in (-1, 1):
            cyl(dx + sd * 2.8, y - 3.0, 0.8, 0.6, 7.8, trim)
    winc = "ffd27a" if night else "9cc8e8"
    wm = col(winc, 0.15, emit=("ffc46a" if night else "ffe7b0"), es=(6.0 if night else 0.4))
    wins = [(x + w * 0.22, 3.0), (x + w * 0.22, h - 4.6), (dx, h - 4.6), (x - w * 0.42 + 1.8, h - 4.6)]
    if x - w * 0.42 + 1.8 < dx - 3.5:
        wins.append((x - w * 0.42 + 1.8, 3.0))
    for wx, wz in wins:
        box(wx, y - 0.06, wz, 3.2, 0.25, 3.2, wm)
        box(wx, y - 0.1, wz - 0.3, 3.8, 0.5, 0.3, trim)
        box(wx, y - 0.1, wz + 3.2, 3.8, 0.4, 0.25, trim)
        box(wx, y - 0.1, wz, 0.18, 0.3, 3.2, trim)
        for sd in (-1, 1):   # shutters
            box(wx + sd * 2.1, y - 0.1, wz, 0.7, 0.25, 3.2, col(shade(ROOFS[int(abs(x)) % len(ROOFS)], 1.2), 0.7))
    if night:
        point_light(dx, y - 1.6, 8.2, 30, "ffc98a", radius=16)


AUTUMN = ["d9541e", "e8892a", "f2b33d", "c23b22", "e0a030", "b8452a"]
SUMMER = ["3f7a3a", "4d8a3f", "2f6a3a", "5a9a48"]


def tree(x, y, s, rng, season="autumn"):
    cyl(x, y, 0, 1.1 * s, 7.0 * s, col("5a3f2a", 0.95))
    pal = AUTUMN if season == "autumn" else SUMMER
    for _ in range(11):   # many small textured clumps read as foliage, a few big smooth balls read as plastic
        g = tcol(rng.choice(pal), "grass", 90, 1, 1.0)
        r = rng.uniform(3.0, 4.6) * s
        block("Sphere", (x + rng.uniform(-3.2, 3.2) * s, y + rng.uniform(-2.6, 2.6) * s, rng.uniform(8.0, 13.0) * s),
              (r, r, r * 0.9), g)


def lamppost(x, y, night):
    cyl(x, y, 0, 0.5, 12.0, col("2b2e33", 0.5))
    box(x, y, 11.8, 1.8, 0.8, 0.5, col("2b2e33", 0.5))
    box(x, y, 11.3, 1.1, 0.7, 0.5, col("fff2c8", 0.2, emit="ffe3a0", es=(25.0 if night else 1.0)))
    if night:
        point_light(x, y, 10.8, 80, "ffd9a0", radius=30, shadows=True)


def car(cx, cy, rng, k=1.45):
    cc = col(rng.choice(["c0392b", "2e86c1", "f1c40f", "ecf0f1", "27ae60"]), 0.3)
    box(cx, cy, 0.6 * k, 6.5 * k, 3.0 * k, 1.6 * k, cc)
    box(cx - 0.4 * k, cy, 2.2 * k, 3.8 * k, 2.8 * k, 1.3 * k, cc)
    box(cx - 0.4 * k, cy, 2.3 * k, 3.9 * k, 2.9 * k, 1.0 * k, col("2a3440", 0.1))
    for wx in (-2.2, 2.2):
        for wy in (-1.45, 1.45):
            block("Cylinder", (cx + wx * k, cy + wy * k, 0.65 * k), (1.3 * k, 1.3 * k, 0.5 * k), col("1c1c1c", 0.9), rot=(90, 0, 0))


def sky_dressing(rng, golden):
    """puffy clouds, distant mountains"""
    cm = col("fff4ea", 0.9, emit=("ffd2a8" if golden else "ffffff"), es=(0.5 if golden else 0.25))
    for c in range(7):
        cx, cy, cz = rng.uniform(-260, 260), rng.uniform(260, 420), rng.uniform(70, 130)
        for _ in range(7):
            r = rng.uniform(22, 42)
            block("Sphere", (cx + rng.uniform(-35, 35), cy + rng.uniform(-10, 10), cz + rng.uniform(-8, 12)), (r * 1.4, r, r * 0.8), cm, shadows=False)
    mm = col("8a6fa8" if golden else "7d8fb0", 0.95)
    for m in range(9):
        r = rng.uniform(120, 220)
        block("Sphere", (-450 + m * 110 + rng.uniform(-30, 30), 600 + rng.uniform(0, 80), -r * 0.15), (r * 1.6, r, r * 0.75), mm, shadows=False)


def set_town(spec, night):
    rng = random.Random(spec.get("seed", 1) * 31 + 7)
    season = spec.get("season", "summer" if spec.get("time") in ("night",) else "autumn")
    if "snow" in spec.get("fx", []):
        season = "winter"
    golden = spec.get("time") in ("sunset", "golden")
    box(0, 0, -0.3, 600, 600, 0.3, tcol("7aa850" if season != "autumn" else "8aa84a", "grass", 520, 0, 0.95), label="Grass")
    box(0, -7, -0.25, 600, 8, 0.3, tcol("46484d", "asphalt", 450, 0, 0.85), label="Road")
    for k in range(-30, 31):
        box(k * 6.0, -7, 0.06, 2.6, 0.25, 0.02, col("f2d34a", 0.6))
    box(0, -2.2, -0.15, 600, 2.4, 0.3, tcol("d6d2ca", "concrete", 560, 0, 0.9), label="Sidewalk")
    box(0, -3.45, -0.1, 600, 0.3, 0.35, col("9e9a92", 0.9))
    fence = col("f4f1ea", 0.6)
    for k in range(-12, 13):  # white picket fence in front of the yards (2 studs, knee/hip height)
        fx = k * 8.0
        box(fx + 4, 8.6, 0.6, 7.8, 0.25, 0.3, fence)
        box(fx + 4, 8.6, 1.5, 7.8, 0.25, 0.3, fence)
        for p in range(5):
            box(fx + 0.8 + p * 1.6, 8.6, 0, 0.4, 0.3, 2.2, fence)
    off = rng.uniform(-4, 4)
    for kk in range(-5, 6):
        hx = kk * 24.0 + off
        for bx in (-6.5, 4.5, 8.0):
            block("Sphere", (hx + bx, 11.2, 1.0), (3.2, 2.2, 2.4), col(rng.choice(["3f7a3a", "4d8a3f", "5a9a48"]), 0.9))
        box(hx - 11, 7.6, 0, 0.35, 0.35, 3.6, col("5a3f2a", 0.8))          # mailbox
        box(hx - 11, 7.6, 3.6, 1.2, 1.8, 1.0, col(rng.choice(["2e5fa8", "b03a2e", "2b2b2b"]), 0.4))
        box(hx - 4.8, 4.4, -0.08, 3.4, 8.4, 0.2, tcol("d6d2ca", "concrete", 560, 0, 0.9))   # front path
        house(hx, 13.0, rng, night)
        town_detail(rng, hx, night)
        tree(hx + 12, 9.5 + rng.uniform(-1, 1), rng.uniform(1.0, 1.25), rng, season)
    for kk in range(-8, 9):
        tree(kk * 14 + rng.uniform(-3, 3), 44 + rng.uniform(0, 14), rng.uniform(1.3, 1.8), rng, season)
    for kk in range(-3, 4):
        lamppost(kk * 28 + 6, -1.3, night)
    street_props(rng, night)
    for kk in range(0 if spec.get("nocars") else 3):  # parked cars on the far side of the road
        cx = [-34, -18, 18, 34][(kk + spec.get("seed", 1)) % 4] + kk * 2.0
        car(cx, -9.3, rng)
    if season == "autumn":
        leaf = [col(c, 0.8) for c in AUTUMN]
        for _ in range(26):   # raked leaf piles along the curb and on the lawns
            px, py = rng.uniform(-70, 70), rng.uniform(5.6, 7.6)
            r = rng.uniform(1.6, 3.2)
            block("Sphere", (px, py, 0.0), (r * 1.4, r, r * 0.55), tcol(rng.choice(AUTUMN), "grass", 70, 0, 1.0), shadows=False)
        for _ in range(90):
            box(rng.uniform(-60, 60), rng.uniform(-3.3, 11), 0.0, rng.uniform(0.4, 0.7), rng.uniform(0.3, 0.5), 0.06, rng.choice(leaf), shadows=False)
    if not night:
        sky_dressing(rng, golden)


def room_shell(wall, floor, night, depth=6.0, half=10.0, hgt=12.0, window=True, backdrop=True):
    box(0, -5, -0.3, 2 * half + 2, 24, 0.3, floor, label="Floor")
    box(0, -5, hgt, 2 * half + 2, 24, 0.3, col("f4f1ea", 0.9, emit="f4f1ea", es=(0.05 if night else 0.6)), label="Ceiling", shadows=False)
    for sx in (-1, 1):
        box(sx * (half + 0.25), -5, 0, 0.5, 24, hgt, wall)
    box(0, depth - 0.1, 0, 2 * half, 0.12, 0.6, col("e9e4da", 0.6))  # skirting
    if window:  # back wall with a real opening x -2..2, z 3..7
        wx0, wx1, wz0, wz1 = -2.0, 2.0, 3.0, 7.0
        box((-half + wx0) / 2, depth + 0.25, 0, wx0 + half, 0.5, hgt, wall)
        box((half + wx1) / 2, depth + 0.25, 0, half - wx1, 0.5, hgt, wall)
        box(0, depth + 0.25, 0, wx1 - wx0, 0.5, wz0, wall)
        box(0, depth + 0.25, wz1, wx1 - wx0, 0.5, hgt - wz1, wall)
        fr = col("f4f1ea", 0.5)
        box(0, depth - 0.05, wz0 - 0.25, wx1 - wx0 + 0.6, 0.4, 0.25, fr)
        box(0, depth - 0.05, wz1, wx1 - wx0 + 0.6, 0.4, 0.25, fr)
        for xx in (wx0 - 0.15, 0, wx1 + 0.15):
            box(xx, depth - 0.05, wz0, 0.25, 0.4, wz1 - wz0, fr)
        if backdrop:  # what you see through the window
            skyc = "0b1020" if night else "bfe0ff"
            box(0, depth + 14, -2, 60, 0.3, 30, col(skyc, 0.9, emit=skyc, es=(0.4 if night else 2.2)), shadows=False)
            box(0, depth + 3, -0.3, 30, 8, 0.3, col("6f9a4a" if not night else "1d2a1a", 0.95))
            if not night:
                tree(-4, depth + 8, 1.2, random.Random(4))
                tree(5, depth + 9, 1.4, random.Random(5))
    else:
        box(0, depth + 0.25, 0, 2 * half, 0.5, hgt, wall)


def set_room(spec, night, dark):
    v = spec.get("variant", "living")
    rng = random.Random(spec.get("seed", 1) * 13 + 3)
    if v == "bedroom":
        wall = tcol("cdb8e6", "paint", 400, 1, 0.9)
        floor = tcol("b8916a", "wood", 420, 0, 0.55)
    elif v == "kitchen":
        wall = tcol("ffffff", "wallpaper", 260, 1, 0.9)
        floor = tcol("ffffff", "checker", 260, 0, 0.35)
    else:
        wall = tcol("ead9b8", "paint", 400, 1, 0.9)
        floor = tcol("a3774f", "wood", 420, 0, 0.5)
    room_shell(wall, floor, night)
    lamp_on = night
    if v == "bedroom":
        box(-5.5, 3.0, 0, 5.5, 4.2, 1.4, tcol("7a5642", "wood", 200, 1, 0.6))  # bed frame x -8.25..-2.75, y 0.9..5.1
        box(-5.5, 3.0, 1.4, 5.3, 4.0, 0.55, col("f2f2f2", 0.9))  # mattress top at 1.95
        box(-5.5, 3.3, 1.95, 5.4, 3.4, 0.25, col("ff8fc4", 0.9))  # blanket
        box(-5.5, 5.0, 0, 5.5, 0.4, 4.0, col("6b4a3a", 0.8))  # headboard
        box(-6.8, 4.4, 2.0, 1.8, 1.0, 0.5, col("ffffff", 0.9))  # pillow
        box(5.5, 5.0, 0, 4.5, 1.8, 2.6, col("e8e2d8", 0.6))  # desk
        box(5.5, 5.3, 2.6, 2.0, 0.3, 1.4, col("1c1c22", 0.3, emit="7fb2ff", es=(3.0 if night else 0.8)))  # monitor
        box(5.6, 3.6, 0, 1.6, 1.6, 1.7, col("ff6fa8", 0.7))  # chair
        for px, pc in ((-6.5, "ffcf4a"), (-3.4, "4ac8ff"), (7.8, "8aff7a")):
            box(px, 5.88, 6.5, 2.0, 0.08, 2.6, col(pc, 0.8))
        box(8.5, 4.8, 0, 1.2, 1.2, 4.5, col("e6dcc8", 0.7))  # lamp stand
        box(8.5, 4.8, 4.5, 1.6, 1.6, 1.2, col("fff3c8", 0.5, emit="ffd890", es=(8.0 if lamp_on else 0.3)))
        if lamp_on:
            point_light(8.0, 4.2, 5.2, 14 if dark else 35, "ffcf8f", radius=18, shadows=True)
        bedroom_detail(rng, night)
    elif v == "kitchen":
        kitchen_detail(rng, night, lamp_on)
    else:  # living room
        sofa = col(rng.choice(["3f6fb5", "b5533f", "4f8a5a", "7a5ab5"]), 0.9)
        box(-1.5, 4.6, 0, 7.0, 2.2, 1.6, sofa)
        box(-1.5, 5.5, 1.6, 7.0, 0.6, 2.0, sofa)
        for sx in (-5.2, 2.2):
            box(sx, 4.6, 1.6, 0.6, 2.2, 0.9, sofa)
        box(6.5, 5.3, 0, 4.4, 1.2, 2.2, col("5a3f2a", 0.7))  # tv stand
        box(6.5, 5.5, 2.2, 4.2, 0.25, 2.5, col("111114", 0.2, emit="3a5a8a", es=0.6))  # tv
        box(-1.5, 1.5, 0.0, 9.0, 6.0, 0.06, tcol(rng.choice(["c9a27a", "a9b8c9", "c98a8a"]), "carpet", 150, 0, 0.98))  # rug
        box(-8.5, 5.0, 0, 1.4, 1.4, 1.6, col("b5683f", 0.8))  # plant pot
        block("Sphere", (-8.5, 5.0, 2.8), (2.4, 2.4, 2.6), col("3f7a3a", 0.9))
        for px, pc in ((-6.2, "e0a020"), (4.6, "2f9ed6")):
            box(px, 5.88, 6.2, 2.4, 0.08, 1.8, col(pc, 0.8))
        box(8.4, 3.0, 0, 1.0, 1.0, 5.0, col("2b2b2b", 0.5))
        box(8.4, 3.0, 5.0, 1.8, 1.8, 1.0, col("fff3c8", 0.5, emit="ffd890", es=(8.0 if lamp_on else 0.5)))
        if lamp_on:
            point_light(8.0, 2.6, 5.4, 30, "ffcf8f", radius=18)
        living_detail(rng, night)
    if night:
        rect_light(0, 5.4, 5.5, 18 if not dark else 8, 4, 4, "8fa8ff", pitch=-15, yaw=180)
    # ceiling lights
    for lx in (-4.5, 4.5):
        box(lx, 0.5, 11.85, 3.0, 3.0, 0.15, col("fffaf0", 0.5, emit="fff4e0", es=(4.0 if not dark else 0.2)), shadows=False)
        if not (night and dark):
            rect_light(lx, 0.5, 11.7, 6 if night else 14, 3, 3, "fff1dd")


def set_school(spec, night, dark):
    rng = random.Random(spec.get("seed", 1) * 17 + 5)
    wall = tcol("e6e2d6", "paint", 400, 1, 0.9)
    floor = tcol("d8d3c8", "tiles", 320, 0, 0.3)
    room_shell(wall, floor, night, depth=5.0, half=16.0, hgt=11.0, window=False)
    c1, c2 = rng.choice([("2e6fbf", "c0392b"), ("2f8a5a", "e0a020"), ("5a4fc7", "2e9ec2")])
    x = -15.2
    k = 0
    while x < 15:
        if k % 9 == 4:  # classroom door
            box(x + 1.4, 4.75, 0, 3.0, 0.3, 7.5, col("8a5a3a", 0.7))
            box(x + 1.4, 4.6, 4.5, 1.4, 0.1, 2.0, col("bfe0ff", 0.1, emit="bfe0ff", es=0.8))
            x += 3.6
        else:
            c = c1 if (k // 3) % 2 == 0 else c2
            box(x + 0.7, 4.6, 0, 1.36, 0.8, 6.6, tcol(c, "metal", 220, 1, 0.4))
            for vz in (5.4, 5.7, 6.0):
                box(x + 0.7, 4.17, vz, 0.8, 0.05, 0.08, col("1c1c1c", 0.5))
            box(x + 1.1, 4.16, 3.3, 0.1, 0.06, 0.5, col("c0c0c0", 0.2))
            x += 1.42
        k += 1
    for px, pc in ((-9, "ffcf4a"), (6, "ff6fa8"), (12, "6fd3ff")):
        box(px, 4.9, 7.6, 2.6, 0.1, 1.8, col(pc, 0.8))
    box(0, 4.9, 7.4, 7.0, 0.1, 2.2, col("f4f1ea", 0.8))  # banner
    for lx in (-9, -3, 3, 9):
        box(lx, -1.0, 10.85, 3.5, 1.2, 0.12, col("ffffff", 0.5, emit="f0f6ff", es=6.0), shadows=False)
        rect_light(lx, -1.0, 10.7, 12, 3.5, 1.2, "f0f6ff")


def set_void(spec, night, dark):
    v = spec.get("variant", "")
    box(0, 0, -0.3, 200, 200, 0.3, col("101014", 0.6))
    a = EAS.spawn_actor_from_class(unreal.SpotLight, V(0, -4, 18), Rot(pitch=-70, yaw=0))
    setp(a.light_component, "intensity", 600)
    setp(a.light_component, "light_color", C8("ff6a5a" if v == "red" else "ffffff"))
    setp(a.light_component, "outer_cone_angle", 28, quiet=True)



# ============================================================ set dressing (detail kits)
def books_row(x0, x1, y, z, rng, depth=0.9, hmax=1.5):
    x = x0
    while x < x1 - 0.3:
        w = rng.uniform(0.22, 0.42); h = rng.uniform(0.9, hmax)
        lean = rng.random() < 0.08
        block("Cube", (x + w / 2, y, z + h / 2), (w, depth * rng.uniform(0.75, 1.0), h),
              col(rng.choice(["b03a2e", "2e5fa8", "3f7a3a", "e0a020", "6b4a8a", "e8e2d8", "2b2b2b", "d9541e", "4ac8c0"]), 0.7),
              rot=((8 if lean else 0), 0, 0), shadows=False)
        x += w + (0.05 if rng.random() < 0.85 else 0.5)


def bookshelf(x, y, rng, w=4.0, h=8.0, d=1.4):
    wood = tcol("8a6448", "wood", 160, 1, 0.6)
    box(x, y, 0, w, d, 0.3, wood); box(x, y, h - 0.3, w, d, 0.3, wood)
    for sd in (-1, 1):
        box(x + sd * (w / 2 - 0.15), y, 0, 0.3, d, h, wood)
    box(x, y + d / 2 - 0.08, 0, w, 0.12, h, wood)
    for k in range(1, 4):
        z = k * h / 4
        box(x, y, z - 0.12, w - 0.3, d, 0.18, wood)
        if rng.random() < 0.8:
            books_row(x - w / 2 + 0.35, x + w / 2 - 0.35, y, z + 0.06, rng, d * 0.8)
        else:
            block("Sphere", (x - 0.8, y, z + 0.55), (0.9, 0.9, 0.9), col(rng.choice(["e84a8a", "4ac8ff", "ffcf4a"]), 0.4))
            box(x + 0.6, y, z + 0.06, 1.0, 0.8, 0.9, col("d6c2a0", 0.8))
    books_row(x - w / 2 + 0.35, x + w / 2 - 0.35, y, 0.35, rng, d * 0.8, 1.4)


def curtains(x0, x1, y, z0, z1, color):
    c = tcol(color, "carpet", 60, 1, 0.98)
    box((x0 + x1) / 2, y - 0.3, z1 + 0.25, x1 - x0 + 3.2, 0.2, 0.2, col("6b4a3a", 0.6))   # rod
    for sd, xx in ((-1, x0 - 0.7), (1, x1 + 0.7)):
        for k in range(4):   # folds
            box(xx + sd * (k * 0.3 - 0.45), y - 0.45 - (k % 2) * 0.15, z0 - 1.0, 0.45, 0.35, z1 - z0 + 1.2, c, shadows=False)


def frame(x, y, z, w, h, rng, wall_y_side=-1):
    box(x, y + wall_y_side * 0.05, z, w, 0.15, h, col(rng.choice(["2b2b2b", "c9a26a", "f4f1ea"]), 0.4), shadows=False)
    box(x, y + wall_y_side * 0.12, z + 0.25, w - 0.5, 0.05, h - 0.5,
        col(rng.choice(["7fb2e8", "f2c14e", "8ac07a", "e88a8a", "c9b6e6"]), 0.8), shadows=False)


def plant(x, y, z, rng, s=1.0):
    box(x, y, z, 1.1 * s, 1.1 * s, 1.1 * s, col(rng.choice(["b5683f", "e8e2d8", "4a6b8a"]), 0.7))
    for _ in range(6):
        r = rng.uniform(0.6, 0.95) * s
        block("Sphere", (x + rng.uniform(-0.5, 0.5) * s, y + rng.uniform(-0.4, 0.4) * s, z + 1.4 * s + rng.uniform(0, 1.0) * s),
              (r, r, r * 1.2), tcol(rng.choice(["3f7a3a", "4d8a3f", "5a9a48"]), "grass", 40, 0, 1.0), shadows=False)


def clock(x, y, z, facing=-1):
    block("Cylinder", (x, y, z), (1.7, 1.7, 0.25), col("f4f1ea", 0.5), rot=(0, 90, 0))
    block("Cylinder", (x, y + facing * 0.1, z), (1.9, 1.9, 0.12), col("2b2b2b", 0.4), rot=(0, 90, 0))
    box(x, y + facing * 0.2, z, 0.08, 0.05, 0.6, col("1c1c1c", 0.5), shadows=False)
    box(x + 0.22, y + facing * 0.2, z - 0.02, 0.45, 0.05, 0.08, col("1c1c1c", 0.5), shadows=False)


def mug(x, y, z, rng):
    block("Cylinder", (x, y, z + 0.3), (0.5, 0.5, 0.6), col(rng.choice(["e84a4a", "4a8ae8", "f4f1ea", "f2c14e"]), 0.4), shadows=False)


def clutter_floor(rng, xs, ys, n=6):
    for _ in range(n):
        x, y = rng.uniform(*xs), rng.uniform(*ys)
        k = rng.random()
        if k < 0.35:   # toy blocks
            for j in range(rng.randint(2, 4)):
                box(x + j * 0.55, y, 0, 0.5, 0.5, 0.5, col(rng.choice(["e84a4a", "4a8ae8", "f2c14e", "4ac06a"]), 0.6), shadows=False)
        elif k < 0.55:
            block("Sphere", (x, y, 0.5), (1.0, 1.0, 1.0), col(rng.choice(["e84a4a", "4a8ae8", "ff8a3d"]), 0.4))
        elif k < 0.8:   # shoes
            for j in (-0.3, 0.3):
                box(x + j, y, 0, 0.45, 1.0, 0.4, col(rng.choice(["f2f2f2", "2b2b2b", "e84a4a"]), 0.6), shadows=False)
        else:   # backpack
            box(x, y, 0, 1.3, 0.8, 1.6, col(rng.choice(["2e5fa8", "e84a8a", "3f7a3a"]), 0.8))
            box(x, y - 0.45, 0.3, 1.0, 0.15, 0.8, col("1c1c1c", 0.8), shadows=False)


def pendant_lamp(x, y, z_ceiling, on):
    cyl(x, y, z_ceiling - 2.6, 0.08, 2.6, col("2b2b2b", 0.5))
    block("Cone", (x, y, z_ceiling - 3.0), (2.2, 2.2, 1.2), col("3f8a7a", 0.5))
    block("Sphere", (x, y, z_ceiling - 3.5), (0.6, 0.6, 0.6), col("fff3c8", 0.2, emit="ffe0a0", es=(12.0 if on else 2.0)), shadows=False)


def kitchen_detail(rng, night, lamp_on):
    wood = tcol("f4f1ea", "wood", 220, 1, 0.5)
    top = tcol("3a3d44", "concrete", 120, 0, 0.25)
    # back-wall counter run with sink under the window, stove on the left
    box(-1.0, 5.0, 0, 13.0, 1.9, 3.0, col("e9eef0", 0.5))
    box(-1.0, 4.95, 3.0, 13.4, 2.1, 0.25, top)
    for k in range(-3, 3):   # cabinet doors + handles
        dx = k * 2.15 + 0.1
        box(dx, 4.02, 0.35, 1.95, 0.08, 2.4, col("dfe6e8", 0.45), shadows=False)
        box(dx + 0.7, 3.94, 2.2, 0.12, 0.1, 0.6, col("b8b8b8", 0.2), shadows=False)
    box(-1.0, 5.85, 3.25, 13.4, 0.1, 3.6, tcol("ffffff", "subway", 90, 1, 0.3), shadows=False)   # backsplash
    box(0, 4.9, 3.0, 3.2, 1.5, 0.3, col("c8ccd0", 0.15))                     # sink
    box(0, 4.9, 3.05, 2.8, 1.2, 0.3, col("2a2e33", 0.2))
    cyl(0, 5.6, 3.2, 0.25, 1.6, col("d0d4d8", 0.1)); box(0, 5.25, 4.6, 0.25, 0.9, 0.2, col("d0d4d8", 0.1))   # faucet
    for k in range(4):   # dish rack with plates
        block("Cylinder", (2.4 + k * 0.32, 4.8, 4.0), (1.3, 1.3, 0.08), col(rng.choice(["f4f1ea", "e8c8a0", "a8c8e8"]), 0.3), rot=(90, 0, 0))
    box(2.9, 4.8, 3.25, 1.8, 1.2, 0.15, col("c0c0c0", 0.3))
    box(-5.4, 4.6, 3.25, 3.0, 1.9, 0.12, col("1c1c1c", 0.2))                  # stove top
    for bx in (-6.1, -4.7):
        for by in (4.1, 5.1):
            block("Cylinder", (bx, by, 3.4), (0.8, 0.8, 0.06), col("3a3a3a", 0.3), shadows=False)
    box(-5.4, 4.0, 0.5, 2.6, 0.1, 2.0, col("2a2e33", 0.1), shadows=False)     # oven door glass
    box(-5.4, 3.92, 2.3, 2.0, 0.12, 0.15, col("b8b8b8", 0.2), shadows=False)
    box(-5.0, 4.6, 3.5, 1.3, 1.3, 1.0, col("c0392b", 0.3))                    # pot on the stove
    # upper cabinets
    for k in (-6.2, -4.0, 2.0, 4.2):
        box(k, 5.4, 7.6, 2.1, 1.0, 2.8, wood)
        box(k, 4.88, 7.75, 1.8, 0.05, 2.5, col("e9e2d6", 0.4), shadows=False)
        box(k + 0.7, 4.82, 8.0, 0.1, 0.08, 0.5, col("b8b8b8", 0.2), shadows=False)
    # open shelf with jars over the sink side
    box(-1.0, 5.6, 7.2, 3.0, 0.8, 0.15, wood)
    for k in range(5):
        block("Cylinder", (-2.2 + k * 0.6, 5.6, 7.65), (0.45, 0.45, 0.8 + rng.uniform(-0.2, 0.3)),
              col(rng.choice(["f2c14e", "e84a4a", "8ac07a", "f4f1ea", "c98a5a"]), 0.3), shadows=False)
    # fridge with magnets + photos
    box(8.0, 4.4, 0, 3.0, 2.6, 9.0, col("e8ecef", 0.2))
    box(8.0, 3.08, 6.0, 2.9, 0.05, 0.06, col("9aa0a6", 0.3), shadows=False)
    for hz in (4.0, 7.0):
        box(6.9, 3.0, hz - 1.0, 0.15, 0.15, 1.8, col("b8b8b8", 0.2), shadows=False)
    for _ in range(7):
        box(8.0 + rng.uniform(-1.1, 1.1), 3.06, rng.uniform(3.0, 8.4), rng.uniform(0.3, 0.9), 0.06, rng.uniform(0.3, 0.9),
            col(rng.choice(["e84a4a", "4a8ae8", "f2c14e", "ffffff", "8ac07a"]), 0.6), shadows=False)
    # washing machine (round door)
    box(-8.6, 4.6, 0, 2.6, 2.4, 3.2, col("f2f2f2", 0.3))
    block("Cylinder", (-8.6, 3.38, 1.5), (1.9, 1.9, 0.12), col("9aa0a6", 0.2), rot=(0, 90, 0))
    block("Cylinder", (-8.6, 3.33, 1.5), (1.4, 1.4, 0.1), col("33465a", 0.05), rot=(0, 90, 0))
    box(-8.6, 3.38, 2.8, 2.2, 0.06, 0.35, col("d0d0d0", 0.3), shadows=False)
    box(-8.6, 4.6, 3.2, 2.4, 2.0, 1.2, col("e8c8a0", 0.9))                    # laundry basket on top
    # walls: clock, frames, plant, curtains
    clock(-6.5, 5.75, 10.2)
    curtains(-2.0, 2.0, 5.9, 3.0, 7.0, "e8a0a0")
    plant(5.6, 4.9, 3.25, rng, 0.7)
    for k in range(3):
        mug(-2.6 + k * 0.6, 4.6, 3.25, rng)
    # small table + chairs on the right, pendant light over it
    box(6.0, -0.5, 0, 0.4, 0.4, 2.6, col("6b4a3a", 0.6)); box(6.0, -0.5, 2.6, 3.6, 3.0, 0.25, tcol("a3774f", "wood", 140, 0, 0.5))
    for cxy in ((4.0, -0.5), (8.0, -0.5)):
        box(cxy[0], cxy[1], 0, 1.3, 1.3, 1.6, tcol("8a6448", "wood", 140, 0, 0.6))
        box(cxy[0] + (0.55 if cxy[0] > 6 else -0.55), cxy[1], 1.6, 0.2, 1.3, 2.0, tcol("8a6448", "wood", 140, 0, 0.6))
    block("Sphere", (6.0, -0.5, 3.1), (1.4, 1.4, 0.6), col("e8e2d8", 0.4))
    for k in range(3):
        block("Sphere", (5.6 + k * 0.4, -0.5 + (k % 2) * 0.3, 3.4), (0.5, 0.5, 0.5), col(rng.choice(["e84a4a", "f2c14e", "8ac07a"]), 0.3), shadows=False)
    pendant_lamp(6.0, -0.5, 12.0, lamp_on)
    box(0, 2.6, -0.05, 4.0, 1.6, 0.08, tcol("6f8aa8", "carpet", 60, 0, 0.98), shadows=False)   # mat at the sink


def bedroom_detail(rng, night):
    bookshelf(-9.0, 2.5, rng, 2.2, 7.5, 1.3)
    box(-1.7, 4.4, 0, 1.6, 1.4, 2.0, tcol("7a5642", "wood", 120, 1, 0.6))       # nightstand
    box(-1.7, 4.4, 2.0, 0.8, 0.5, 0.6, col("e84a4a", 0.4))                       # alarm clock
    block("Sphere", (-1.6, 4.5, 2.9), (0.4, 0.4, 0.4), col("fff3c8", 0.2, emit="ffd890", es=(6 if night else 0.5)), shadows=False)
    block("Sphere", (-4.2, 3.6, 2.6), (1.1, 0.9, 1.1), col("b07a4a", 0.95))      # teddy on the bed
    for sx in (-0.35, 0.35):
        block("Sphere", (-4.2 + sx, 3.6, 3.25), (0.35, 0.3, 0.35), col("b07a4a", 0.95), shadows=False)
    box(5.5, 5.7, 4.2, 4.0, 0.6, 0.15, tcol("8a6448", "wood", 120, 1, 0.6))     # shelf over the desk
    books_row(3.7, 6.2, 5.7, 4.3, rng, 0.5, 1.2)
    plant(7.0, 5.6, 4.35, rng, 0.5)
    for k in range(4):   # pencils / notebook on the desk
        box(4.2 + k * 0.25, 4.4, 2.6, 0.12, 1.1, 0.12, col(rng.choice(["f2c14e", "e84a4a", "4a8ae8"]), 0.5), shadows=False)
    box(6.6, 4.4, 2.6, 1.4, 1.0, 0.1, col("f4f1ea", 0.8), shadows=False)
    curtains(-2.0, 2.0, 5.9, 3.0, 7.0, "7fa8d8")
    for k in range(12):   # fairy lights along the top of the back wall
        block("Sphere", (-9 + k * 1.6, 5.8, 10.6 - 0.35 * math.sin(k * 0.9)), (0.25, 0.25, 0.25),
              col("fff0c0", 0.2, emit=rng.choice(["ffd890", "ff9ac0", "9ad8ff"]), es=(20 if night else 4)), shadows=False)
    box(0, 1.0, -0.05, 7.0, 5.0, 0.08, tcol(rng.choice(["c9a2d8", "a2c8d8", "e8c0a0"]), "carpet", 120, 0, 0.98), shadows=False)
    clutter_floor(rng, (-1.5, 3.0), (2.4, 3.4), 3)
    box(8.6, 1.5, 0, 1.6, 1.6, 1.8, col("e8c8a0", 0.9))                           # laundry basket
    frame(-6.5, 5.85, 8.6, 1.8, 1.4, rng)


def living_detail(rng, night):
    bookshelf(-9.0, 2.0, rng, 2.4, 8.0, 1.4)
    for k, c in enumerate(("f2c14e", "e8e2d8")):   # cushions
        box(-3.6 + k * 4.0, 4.9, 1.6, 1.6, 0.6, 1.4, col(c, 0.95), rot=(0, 0, 8 - k * 16))
    box(-1.5, 2.2, 0, 3.6, 1.8, 1.2, tcol("6b4a3a", "wood", 120, 0, 0.5))          # coffee table
    mug(-2.4, 2.0, 1.2, rng); mug(-0.6, 2.4, 1.2, rng)
    box(-1.4, 1.9, 1.2, 1.0, 0.4, 0.15, col("1c1c1c", 0.4), shadows=False)          # remote
    books_row(-1.0, 0.0, 2.2, 1.2, rng, 1.0, 0.3)
    for k in range(3):
        frame(-6.0 + k * 2.3, 5.85, 7.6 + (k % 2) * 0.8, 1.8, 1.4, rng)
    curtains(-2.0, 2.0, 5.9, 3.0, 7.0, "c98a5a")
    plant(8.6, 5.0, 0, rng, 1.0)
    clock(4.2, 5.75, 9.6)
    clutter_floor(rng, (3.0, 7.0), (0.0, 2.0), 2)


def town_detail(rng, hx, night, house_w=18.0):
    """per-house yard dressing: flower bed, bins, bike or hoop, porch light, window boxes"""
    for k in range(7):
        block("Sphere", (hx + 0.6 + k * 1.0 + rng.uniform(-0.2, 0.2), 12.3, 0.4), (0.8, 0.8, 0.7),
              col(rng.choice(["e84a8a", "f2c14e", "ffffff", "c04ae8", "e8443a"]), 0.6), shadows=False)
    box(hx + 3.6, 12.3, 0, 7.4, 1.2, 0.3, tcol("6b4a3a", "concrete", 80, 0, 0.95), shadows=False)   # soil
    k = rng.random()
    if k < 0.4:   # wheelie bins at the curb
        for j, c in enumerate(("2f6a3a", "2b2b2b")):
            bx = hx + 7.0 + j * 1.9
            box(bx, 7.0, 0, 1.6, 1.6, 2.8, col(c, 0.6))
            box(bx, 7.0, 2.8, 1.8, 1.8, 0.25, col(c, 0.5))
    elif k < 0.7:   # bike on its stand
        for wx in (-1.1, 1.1):
            block("Cylinder", (hx + 6.0 + wx, 9.8, 0.95), (1.8, 1.8, 0.15), col("1c1c1c", 0.7), rot=(0, 90, 0))
        bc = col(rng.choice(["e84a4a", "4a8ae8", "4ac06a"]), 0.3)
        block("Cube", (hx + 6.0, 9.8, 1.5), (2.4, 0.15, 0.15), bc, rot=(0, -20, 0))
        box(hx + 6.8, 9.8, 1.0, 0.15, 0.15, 1.6, bc)
        box(hx + 5.2, 9.8, 2.0, 0.6, 0.3, 0.15, col("2b2b2b", 0.6))
    else:   # basketball hoop on a pole
        cyl(hx + 9.5, 10.5, 0, 0.35, 9.0, col("6a6a6a", 0.4))
        box(hx + 9.5, 10.2, 8.5, 3.0, 0.2, 2.0, col("f4f1ea", 0.4))
        block("Cylinder", (hx + 9.5, 9.6, 8.6), (1.4, 1.4, 0.1), col("e8742c", 0.4))
    if rng.random() < 0.6:   # window flower box on the ground-floor window
        box(hx + house_w * 0.22, 12.6, 2.3, 3.6, 0.8, 0.6, col("8a5a44", 0.8))
        for j in range(5):
            block("Sphere", (hx + house_w * 0.22 - 1.4 + j * 0.7, 12.6, 3.0), (0.6, 0.6, 0.5),
                  col(rng.choice(["e84a8a", "f2c14e", "c04ae8"]), 0.6), shadows=False)
    if rng.random() < 0.5:   # chalk drawing on the sidewalk
        for j in range(4):
            box(hx + rng.uniform(-6, 6), -2.2 + rng.uniform(-0.7, 0.7), 0.0, rng.uniform(0.8, 2.0), 0.12, 0.02,
                col(rng.choice(["ff9ac0", "9ad8ff", "fff08a", "b0ff9a"]), 0.9), rot=(0, 0, rng.uniform(0, 180)), shadows=False)


def street_props(rng, night):
    for x in (-20.0, 22.0):   # hydrants
        cyl(x, -1.6, 0, 0.9, 1.8, col("d0342c", 0.4)); block("Sphere", (x, -1.6, 1.9), (0.9, 0.9, 0.7), col("d0342c", 0.4))
        box(x, -1.6, 1.0, 1.4, 0.4, 0.3, col("d0342c", 0.4))
    cyl(-30, -1.2, 0, 0.25, 8.0, col("8a8a8a", 0.3))   # street sign
    box(-30, -1.2, 7.6, 3.2, 0.12, 0.8, col("2f6a3a", 0.4))
    box(-30, -1.2, 6.6, 0.12, 3.2, 0.8, col("2f6a3a", 0.4))


def build_set(spec):
    s = spec.get("set", "town")
    t = spec.get("time", "day")
    night = t == "night"
    dark = "dark" in spec.get("fx", [])
    indoor = s in ("room", "school", "store", "mansion", "cabin", "lab", "cave")
    sun = environment(t, indoor and s != "void", dark, "fog" in spec.get("fx", []))
    if s == "room":
        set_room(spec, night, dark)
    elif s == "school":
        set_school(spec, night, dark)
    elif s == "void":
        set_void(spec, night, dark)
    else:
        if s != "town":
            warn("set '%s' not built in Unreal yet - using town" % s)
        set_town(spec, night)
    return indoor


# ============================================================ props
def prop_cake(x, y, z=None, s=1.0, candles=8, **_):
    tz = 2.35 if z is None else z
    box(x, y, 0, 4.2, 2.0, tz, col("8a6448", 0.6))  # table under it
    cyl(x, y, tz, 2.2 * s, 0.12, col("f2f2f2", 0.4))
    cyl(x, y, tz + 0.12, 1.9 * s, 0.75 * s, col("ff9ec8", 0.6))
    cyl(x, y, tz + 0.87 * s, 1.5 * s, 0.6 * s, col("fff4f8", 0.6))
    n = min(int(candles), 16)
    for k in range(n):
        a = 2 * math.pi * k / n
        cx, cy = x + math.cos(a) * 0.55 * s, y + math.sin(a) * 0.55 * s
        cyl(cx, cy, tz + 1.47 * s, 0.08, 0.4, col(["4ac8ff", "ffcf4a", "8aff7a"][k % 3], 0.5), shadows=False)
        block("Sphere", (cx, cy, tz + 1.95 * s), (0.12, 0.12, 0.2), col("ffb347", 0.3, emit="ffb347", es=40.0), shadows=False)
    point_light(x, y, tz + 2.6, 12, "ffb070", radius=8)


def prop_table(x, y, **_):
    box(x, y, 2.1, 4.4, 3.0, 0.25, col("8a6448", 0.6))
    for dx in (-1.9, 1.9):
        for dy in (-1.2, 1.2):
            box(x + dx, y + dy, 0, 0.3, 0.3, 2.1, col("6a4a32", 0.7))


def prop_phone(x, y, z=2.35, buzz=False, **_):
    p = box(x, y, z, 0.9, 1.8, 0.1, col("15151a", 0.2), label="Phone")
    scr = box(x, y, z + 0.1, 0.8, 1.6, 0.02, col("111111", 0.2, emit="9ad0ff", es=4.0), label="PhoneScreen", shadows=False)
    attach(scr, p)
    for k in range(4):  # notification bubbles
        n = box(x, y + 0.55 - k * 0.32, z + 0.13, 0.7, 0.24, 0.01, col("ffffff", 0.3, emit="ffffff", es=3.0), shadows=False)
        attach(n, p)
    p.set_actor_rotation(Rot(yaw=-15), False)
    if buzz:
        PROPS_ANIM.append(("buzz", p))
    return p


def prop_truck(x, y, drive=0.0, **_):
    root = empty(V(x, y, 0), "Truck")
    parts = []
    white = col("f2f0ea", 0.5)
    parts.append(box(x - 1.5, y, 1.0, 12.0, 5.2, 6.4, white))                      # cargo box
    parts.append(box(x - 1.5, y - 2.62, 3.2, 10.0, 0.06, 1.2, col("e8742c", 0.5)))  # side stripe
    parts.append(box(x - 1.5, y - 2.63, 1.9, 10.0, 0.06, 0.4, col("2b5fb8", 0.5)))
    parts.append(box(x + 6.2, y, 1.0, 3.4, 5.0, 4.2, col("d64545", 0.4)))          # cab
    parts.append(box(x + 7.0, y, 3.0, 1.6, 4.6, 1.8, col("2a3440", 0.1)))          # windscreen
    parts.append(box(x - 1.5, y, 0.6, 15.0, 4.6, 0.5, col("2b2b2b", 0.7)))         # chassis
    for wx in (-5.5, -3.2, 6.0):
        for wy in (-2.4, 2.4):
            parts.append(block("Cylinder", (x + wx, y + wy, 1.0), (2.0, 2.0, 0.9), col("161616", 0.9), rot=(90, 0, 0)))
    for p_ in parts:
        attach(p_, root)
    if drive:
        PROPS_ANIM.append(("drive", root, float(drive)))
    return root


def prop_boxes(x, y, n=6, **_):
    rng = random.Random(int(x * 10 + y))
    cb = col("c08a50", 0.85)
    tape = col("e6d2a0", 0.6)
    k = 0
    for i in range(n):
        bx = x + (i % 3) * 1.7 + rng.uniform(-0.2, 0.2)
        by = y + (i // 3) * 1.7
        h = rng.uniform(1.2, 1.7)
        box(bx, by, 0, 1.5, 1.5, h, cb, rot=(0, 0, rng.uniform(-12, 12)))
        box(bx, by, h - 0.02, 0.35, 1.52, 0.04, tape)
        if i % 2 == 0:
            box(bx + 0.1, by, h, 1.2, 1.2, 1.1, cb, rot=(0, 0, rng.uniform(-20, 20)))


CUR = {}
def prop_oak(x, y, s=1.0, **_):
    """the giant old oak: thick trunk, roots, wide orange canopy"""
    rng = random.Random(11)
    bark = tcol("5a3f2a", "wood", 220, 1, 0.95)
    cyl(x, y, 0, 3.4 * s, 13 * s, bark)
    for a in range(5):
        an = a * 1.256
        block("Cube", (x + math.cos(an) * 2.0 * s, y + math.sin(an) * 2.0 * s, 0.4 * s), (3.0 * s, 1.0 * s, 0.9 * s), bark, rot=(0, 0, math.degrees(an)))
    for sd in (-1, 1):
        block("Cube", (x + sd * 3.5 * s, y, 13.5 * s), (8 * s, 1.4 * s, 1.4 * s), bark, rot=(sd * 30, 0, 0))
    for _ in range(11):
        r = rng.uniform(7, 10) * s
        block("Sphere", (x + rng.uniform(-8, 8) * s, y + rng.uniform(-4, 4) * s, rng.uniform(15, 22) * s), (r, r, r * 0.85),
              col(rng.choice(AUTUMN), 0.85))


def prop_leaf(x, y, z=6.0, fall=0.0, **_):
    """glowing golden leaf; fall = studs it drops over the shot (sways side to side)"""
    a = block("Cube", (x, y, z), (0.9, 0.6, 0.08), col("ffc23a", 0.4, emit="ffb020", es=12.0), shadows=False)
    if fall:
        PROPS_ANIM.append(("fall", a, float(fall)))
    return a


def prop_kite(x, y, z=14.0, color="e8443a", hand=None, rise=0.0, sway=0.25, flat=False, **_):
    """diamond kite with a bow tail; hand=[x,y,z] draws the string from there; rise = studs it climbs over the shot;
    flat = lying on the ground"""
    if flat:
        k = block("Cube", (x, y, 0.08), (2.2, 2.2, 0.12), col(color, 0.5), rot=(0, 0, 45))
        for j, c2 in enumerate((color, "ffd23a", color, "3aa0ff", color)):
            box(x + 1.8 + j * 0.75, y + 0.25 * (j % 2), 0.0, 0.3, 0.5, 0.12, col(c2, 0.6))
        return k
    k = block("Cube", (x, y, z), (2.2, 0.12, 2.2), col(color, 0.5, emit=color, es=0.3), rot=(45, 0, 0), shadows=False)
    for j, c2 in enumerate((color, "ffd23a", color, "3aa0ff", color)):   # tail of little bows
        t = block("Cube", (x + 0.25 * (j % 2), y, z - 2.0 - j * 0.75), (0.5, 0.12, 0.3), col(c2, 0.6), shadows=False)
        attach(t, k)
    if hand:
        a, b = V(*hand), V(x, y, z - 1.4)
        r = unreal.MathLibrary.find_look_at_rotation(a, b)
        L = unreal.MathLibrary.vector_distance(a, b)
        st = block("Cube", ((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2), (L, 0.6, 0.6), col("f4f1ea", 0.6),
                   rot=(0, r.pitch, r.yaw), raw=True, shadows=False)
    if rise or sway:
        PROPS_ANIM.append(("fall", k, -float(rise), float(sway)))
    return k


def prop_vase(x, y, z=0.0, broken=False, **_):
    """on a little side table; broken = glued back together a bit crooked"""
    box(x, y, 0, 2.4, 2.0, 2.6, tcol("8a6448", "wood", 200, 1, 0.6))
    z = max(z, 2.6)
    vm = col("3a7bd5", 0.25)
    cyl(x, y, z, 1.2, 1.1, vm)
    if broken:   # upper half glued on askew, with a white glue seam
        block("Cylinder", (x + 0.12, y, z + 1.55), (1.15, 1.15, 0.9), vm, rot=(0, 9, 0))
        block("Cylinder", (x + 0.22, y, z + 2.25), (0.7, 0.7, 0.6), vm, rot=(0, 9, 0))
        cyl(x, y, z + 1.05, 1.24, 0.1, col("f4f1ea", 0.4))
    else:
        cyl(x, y, z + 1.1, 1.2, 0.9, vm)
        cyl(x, y, z + 2.0, 0.7, 0.6, vm)


PROPS = {"kite": prop_kite, "vase": prop_vase, "truck": prop_truck, "boxes": prop_boxes, "cake": prop_cake, "table": prop_table, "phone": prop_phone,
         "oak": prop_oak, "leaf": prop_leaf}
PROPS_ANIM = []


# ============================================================ characters
SKIN = "f5d6bc"   # light, slightly pink (owner reference 2026-12-02)


class Rig:
    pass


PRINTS = ["volze", "dino", "star", "bolt", "heart", "stripe"]


def part(shape, loc, size, mat, parent, label=None):
    a = block(shape, loc, size, mat, raw=True, label=label)
    attach(a, parent)
    return a


def shade(hexs, f):
    h = (hexs or "888888").lstrip("#")
    return "".join("%02x" % max(0, min(255, int(int(h[i:i + 2], 16) * f))) for i in (0, 2, 4))


def build_char(cid, outfit, ch, k):
    """R15-style rig: root > hips > knees, root > waist > shoulders > elbows, waist > neck. Rounded parts."""
    o = dict(outfit)
    o.update(ch.get("outfit", {}))
    if o.get("silhouette"):
        blk = "0a0a0e"
        for k_ in ("skin", "shirt", "jacket", "pants", "shoes", "hat_color"):
            o[k_] = blk
        o["hair"] = blk if o.get("hair_style", "short") != "bald" else None
        o["top"] = "tshirt"
        o["print"] = None
    rig = Rig()
    rig.id = cid
    sc = float(ch.get("scale", 1.0))
    top = o.get("top", "tshirt")
    shirt_h = o.get("shirt", "3b6fd6")
    jacket_h = o.get("jacket", shirt_h) if top in ("jacket", "hoodie", "suit") else shirt_h
    pants_h = o.get("pants", "333344")
    skin = col(o.get("skin", SKIN), 0.55)
    shirt = col(shirt_h, 0.8)
    jacket = col(jacket_h, 0.8)
    pants = col(pants_h, 0.85)
    cuff = col(shade(jacket_h, 0.72), 0.8)
    pcuff = col(shade(pants_h, 0.7), 0.85)
    shoes = col(o.get("shoes", "2a2a2a"), 0.55)
    sole = col("f2f2f2", 0.6)
    L = "%s%d_" % (cid, k)
    root = empty(unreal.Vector(0, 0, 0), L + "Root")
    rig.root = root
    U = S
    B, BS = "SM_Bevel", "SM_BevelSoft"
    legs, knees = {}, {}
    for side in (-1, 1):   # side -1 = character's right (screen left)
        y = side * 0.5 * U
        hip = empty(unreal.Vector(0, y, 2 * U), L + "Hip%d" % side)
        attach(hip, root)
        part(B, (0, y, 1.52 * U), (0.96 * U, 0.96 * U, 0.98 * U), pants, hip)
        kn = empty(unreal.Vector(0, y, 1.05 * U), L + "Knee%d" % side)
        attach(kn, hip)
        part(B, (0, y, 0.66 * U), (0.92 * U, 0.92 * U, 0.82 * U), pants, kn)
        part(B, (0, y, 0.3 * U), (0.98 * U, 0.98 * U, 0.12 * U), pcuff, kn)
        part(BS, (-0.08 * U, y, 0.13 * U), (1.14 * U, 0.98 * U, 0.26 * U), shoes, kn)
        part(B, (-0.08 * U, y, 0.03 * U), (1.16 * U, 1.0 * U, 0.07 * U), sole, kn)
        legs[side], knees[side] = hip, kn
    part(B, (0, 0, 2.2 * U), (1.0 * U, 2.0 * U, 0.45 * U), pants, root, L + "LowerTorso")
    waist = empty(unreal.Vector(0, 0, 2.3 * U), L + "Waist")
    attach(waist, root)
    female = bool(o.get("female"))
    rig.female = female
    if female:   # chest + narrow waist over the normal hips (slimmer silhouette than the guys)
        torso = part(B, (0, 0, 3.55 * U), (0.95 * U, 1.9 * U, 0.95 * U), jacket, waist, L + "Torso")
        part(B, (0, 0, 2.85 * U), (0.82 * U, 1.45 * U, 0.75 * U), jacket, waist)
        part(B, (0, 0, 2.42 * U), (0.86 * U, 1.5 * U, 0.14 * U), cuff, waist)
        part("Cube", (-0.47 * U, 0, 3.98 * U), (2, 0.75 * U, 0.12 * U), skin, waist)   # neckline
    else:
        torso = part(B, (0, 0, 3.2 * U), (U, 2 * U, 1.65 * U), jacket, waist, L + "Torso")
        part(B, (0, 0, 2.42 * U), (1.03 * U, 2.03 * U, 0.14 * U), cuff, waist)   # hem
    if top in ("jacket", "hoodie"):
        part("Cube", (-0.52 * U, 0, 3.2 * U), (2, 0.5 * U if top == "jacket" else 0.1 * U, 1.6 * U),
             shirt if top == "jacket" else col("ffffff", 0.6), waist)
        if top == "hoodie":
            part(BS, (-0.52 * U, 0, 2.75 * U), (3, 1.2 * U, 0.45 * U), cuff, waist)
            part(BS, (0.25 * U, 0, 3.95 * U), (0.6 * U, 1.7 * U, 0.35 * U), jacket, waist)   # hood on the back
    if o.get("tie"):
        part("Cube", (-0.52 * U, 0, 3.35 * U), (2, 0.22 * U, 1.2 * U), col(o["tie"], 0.5), waist)
    if top == "dress":
        part(BS, (0, 0, 1.75 * U), (1.3 * U, 2.3 * U, 0.95 * U), shirt, root)
    pr = o.get("print", "auto")
    if pr == "auto" and top in ("tshirt", "hoodie"):
        pr = PRINTS[(sum(map(ord, cid)) + k * 0) % len(PRINTS)]
    if pr and pr != "auto" and os.path.exists(os.path.join(ASSETS, "prints_rot", pr + ".png")):
        a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(-0.515 * U, 0, 3.3 * U), Rot(pitch=90))
        c = a.static_mesh_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh("Plane"))
        c.set_material(0, mi(M["face"], "P_" + pr, scalars={"Glow": 0.0},
                             textures={"Face": import_tex(os.path.join(ASSETS, "prints_rot", pr + ".png"), BASE + "/Prints")}))
        c.set_editor_property("cast_shadow", False)
        a.set_actor_scale3d(unreal.Vector((0.95 if female else 1.25) * U / 100.0, (0.95 if female else 1.25) * U / 100.0, 1))
        attach(a, waist)
        if female:
            a.set_actor_relative_location(unreal.Vector(-0.49 * U, 0, 3.5 * U), False, False)
    arms, elbows = {}, {}
    sleeve = jacket if top != "tshirt" else shirt
    for side in (-1, 1):
        y = side * 1.5 * U
        sh = empty(unreal.Vector(0, y, 3.85 * U), L + "Shoulder%d" % side)
        attach(sh, waist)
        short = top in ("tshirt", "dress", "overalls")
        part(B, (0, y, 3.45 * U), (0.96 * U, 0.96 * U, 0.9 * U), sleeve, sh)
        el = empty(unreal.Vector(0, y, 3.0 * U), L + "Elbow%d" % side)
        attach(el, sh)
        if short:
            part(B, (0, y, 3.08 * U), (1.02 * U, 1.02 * U, 0.16 * U), cuff, sh)
            part(B, (0, y, 2.6 * U), (0.9 * U, 0.9 * U, 0.85 * U), skin, el)
        else:
            part(B, (0, y, 2.6 * U), (0.94 * U, 0.94 * U, 0.85 * U), sleeve, el)
            part(B, (0, y, 2.24 * U), (0.98 * U, 0.98 * U, 0.14 * U), cuff, el)
        part(BS, (0, y, 2.0 * U), (0.86 * U, 0.86 * U, 0.42 * U), skin, el)
        arms[side], elbows[side] = sh, el
    neck = empty(unreal.Vector(0, 0, 4 * U), L + "Neck")
    attach(neck, waist)
    part(B, (0, 0, 4.05 * U), (0.55 * U, 0.6 * U, 0.2 * U), skin, neck)
    hs = 1.2 * U
    hz = 4 * U + hs / 2 + 0.5
    head = part("SM_Head", (0, 0, hz), (hs, hs * 0.92, hs), skin, neck, L + "Head")   # narrower head (owner 2026-12-02)
    rig.head = head
    hair = o.get("hair")
    hstyle = o.get("hair_style", "short")
    if hair and hstyle in HAIR_MESHES and not o.get("hood") and not o.get("hat"):
        part("SM_Hair4_" + hstyle, (0, 0, hz), (hs, hs * 0.92, hs), hair_mat(hair), neck, L + "Hair")
    elif hair and hstyle != "bald" and not o.get("hood"):
        hm = col(hair, 0.7)
        hd = col(shade(hair, 0.8), 0.75)
        parts = [((2, 0, hz + hs / 2 + 1.5), (hs * 1.1, hs * 1.14, 7), hm),
                 ((-hs / 2 + 1.5, -hs * 0.12, hz + hs / 2 - 3.5), (5, hs * 0.75, 8), hm),      # swept fringe
                 ((-hs / 2 + 1.8, hs * 0.3, hz + hs / 2 - 2.0), (5, hs * 0.45, 5), hd),
                 ((hs * 0.2, 0, hz + 2), (hs * 0.72, hs * 1.15, hs * 0.78), hm),
                 ((hs * 0.05, 0, hz + hs / 2 + 4.5), (hs * 0.7, hs * 0.8, 3.5), hd)]              # top tuft
        for sd in (-1, 1):
            parts.append(((-hs * 0.18, sd * hs * 0.55, hz + 1.5), (hs * 0.35, 4, hs * 0.5), hm))   # sideburns
        if hstyle in ("long", "ponytail"):
            parts.append(((hs * 0.4, 0, hz - hs * 0.5), (hs * 0.35, hs * 1.12, hs * 1.3), hm))
        if hstyle == "long":
            for sd in (-1, 1):
                parts.append(((0, sd * hs * 0.57, hz - hs * 0.25), (hs * 0.78, 5, hs * 1.05), hm))
        if hstyle == "bun":
            parts.append(((hs * 0.62, 0, hz + hs * 0.32), (hs * 0.4, hs * 0.42, hs * 0.42), hm))
        if hstyle == "ponytail":
            parts.append(((hs * 0.66, 0, hz - hs * 0.15), (hs * 0.34, hs * 0.32, hs * 0.95), hm))
            parts.append(((hs * 0.6, 0, hz + hs * 0.25), (hs * 0.22, hs * 0.36, hs * 0.16), col("e84a8a", 0.5)))
        if hstyle == "spiky":
            for sx in (-1, 0, 1):
                parts.append(((0, sx * hs * 0.3, hz + hs * 0.72), (hs * 0.32, hs * 0.26, hs * 0.38), hm))
        for (px, py, pz), sz, m_ in parts:
            part(BS, (px, py, pz), sz, m_, neck)
    if o.get("hood"):
        hm = col(o.get("jacket", o.get("shirt", "333333")), 0.9)
        for (px, py, pz), sz in [((hs * 0.15, 0, hz + hs * 0.56), (hs * 1.2, hs * 1.25, 6)),
                                 ((hs * 0.56, 0, hz), (6, hs * 1.25, hs * 1.15)),
                                 ((0, hs * 0.58, hz), (hs * 1.15, 5, hs * 1.15)),
                                 ((0, -hs * 0.58, hz), (hs * 1.15, 5, hs * 1.15))]:
            part(BS, (px, py, pz), sz, hm, neck)
    hat = o.get("hat")
    if hat == "cap":
        hc = col(o.get("hat_color", "d64545"), 0.8)
        part(BS, (1, 0, hz + hs / 2 + 3), (hs * 1.12, hs * 1.14, 8), hc, neck)
        part(BS, (-hs * 0.62, 0, hz + hs / 2 + 0.5), (hs * 0.55, hs * 0.9, 2), hc, neck)
    elif hat == "beanie":
        part(BS, (1, 0, hz + hs / 2 + 3), (hs * 1.12, hs * 1.14, 11), col(o.get("hat_color", "222222"), 0.9), neck)
    if o.get("glasses"):
        part("Cube", (-hs / 2 - 0.8, 0, hz + 3), (1, hs * 0.85, 4), col("111111", 0.3), neck)
    # face planes (one per expression variant, hidden ones pushed inside the head)
    rig.face_front = unreal.Vector(-hs / 2 - 0.35, 0, hs / 2 + 0.5)   # relative to neck
    rig.face_hidden = unreal.Vector(-hs / 2 + 4.0, 0, hs / 2 + 0.5)
    rig.faces = {}
    rig.face_size = hs * 0.96
    rig.neck, rig.arms, rig.legs, rig.torso, rig.scale = neck, arms, legs, torso, sc
    rig.waist, rig.elbows, rig.knees = waist, elbows, knees
    rig.glow = 1.2 if ch.get("glow") else 0.0
    rig.silhouette = bool(o.get("silhouette"))
    return rig


def face_plane(rig, name):
    if getattr(rig, "female", False) and not name.startswith("f_") and os.path.exists(os.path.join(ASSETS, FACEDIR, "f_" + name + ".png")):
        name = "f_" + name   # girls: lashes + blush set
    if name in rig.faces:
        return rig.faces[name]
    if not os.path.exists(os.path.join(ASSETS, FACEDIR, name + ".png")):
        base = re.sub(r"_(blink|talk2|talk|lookl|lookr)$", "", name)
        if name != base:
            return face_plane(rig, base)
        warn("face %s missing - using smile" % name)
        return face_plane(rig, "smile")
    glow = rig.glow or (1.0 if name.startswith(("blank", "creepy_blank", "angry_glow")) else (0.18 if CUR.get("night") else 0.0))
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), Rot(pitch=90))
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh("Plane"))
    c.set_material(0, face_mi(name, glow))
    c.set_editor_property("cast_shadow", False)
    a.set_actor_scale3d(unreal.Vector(rig.face_size / 100.0, rig.face_size / 100.0, 1))
    a.attach_to_actor(rig.neck, "", unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.KEEP_WORLD,
                      unreal.AttachmentRule.KEEP_WORLD, False)
    a.set_actor_relative_location(rig.face_hidden, False, False)
    a.set_actor_relative_rotation(Rot(pitch=90), False, False)
    if re.sub(r"_(blink|talk2|talk|lookl|lookr)$", "", name) in ("blank", "creepy_blank", "angry_glow"):
        gh = (rig.spec.get("glow") or ("ff3030" if name.startswith("angry") else ("e8fbff" if getattr(rig, "silhouette", False) else "7ffcff"))).lstrip("#")
        sc = rig.face_size / 100.0
        for sd in (-1, 1):
            e = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), Rot())
            ec = e.static_mesh_component
            ec.set_mobility(unreal.ComponentMobility.MOVABLE)
            ec.set_static_mesh(mesh("Sphere"))
            ec.set_material(0, col(gh, 0.2, emit=gh, es=40.0))
            ec.set_editor_property("cast_shadow", False)
            e.attach_to_actor(a, "", unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.SNAP_TO_TARGET,
                              unreal.AttachmentRule.KEEP_WORLD, False)
            e.set_actor_relative_location(unreal.Vector(9, sd * 19, 1.5), False, False)
            e.set_actor_relative_scale3d(unreal.Vector(0.075 / sc, 0.045 / sc, 0.02))
    rig.faces[name] = a
    return a


# ============================================================ animation keys
class Track:
    """collects keys for one actor: loc/rot per frame (relative to parent). Missing channels use rest values."""

    def __init__(self, actor, rest_loc, rest_rot=(0, 0, 0)):
        self.actor, self.rest_loc, self.rest_rot = actor, rest_loc, rest_rot
        self.keys = {}
        self.const = False

    def key(self, f, loc=None, rot=None):
        f = int(round(f))
        lo, ro = self.keys.get(f, (None, None))
        self.keys[f] = (loc if loc is not None else lo, rot if rot is not None else ro)


def rest_tracks(rig):
    """locations relative to each pivot's parent (see build_char)"""
    U = S
    t = {"root": Track(rig.root, None), "waist": Track(rig.waist, (0, 0, 2.3 * U)), "neck": Track(rig.neck, (0, 0, 1.7 * U))}
    for sd in (-1, 1):
        t["arm%d" % sd] = Track(rig.arms[sd], (0, sd * 1.5 * U, 1.55 * U))
        t["elbow%d" % sd] = Track(rig.elbows[sd], (0, 0, -0.85 * U))
        t["leg%d" % sd] = Track(rig.legs[sd], (0, sd * 0.5 * U, 2 * U))
        t["knee%d" % sd] = Track(rig.knees[sd], (0, 0, -0.95 * U))
    return t


def act(rig, T, name, f0, f1, nf, k, start, yaw, to=None):
    """keyframe one action between frames f0..f1 (60 fps). Rotations are (roll, pitch, yaw) degrees.
    Shoulder/hip pivots: pitch -90 = forward, roll -90*side = sideways out; elbow pitch - = forearm forward,
    knee pitch + = shin back; neck pitch + = look down; waist yaw = torso twist. Sequencer auto tangents ease between keys."""
    U = S
    R_, Lf = T["arm-1"], T["arm1"]   # character's right / left arm
    rnd = random.Random(k * 31 + f0)
    span = max(1, f1 - f0)

    def arms(f, r, l, er=None, el=None):
        R_.key(f, rot=r)
        Lf.key(f, rot=l)
        if er is not None:
            elbows(f, er, el if el is not None else er)

    def elbows(f, r, l):
        T["elbow-1"].key(f, rot=r if isinstance(r, tuple) else (0, r, 0))
        T["elbow1"].key(f, rot=l if isinstance(l, tuple) else (0, l, 0))

    def legs(f, hr, hl, kr=0, kl=0):
        T["leg-1"].key(f, rot=(0, hr, 0))
        T["leg1"].key(f, rot=(0, hl, 0))
        T["knee-1"].key(f, rot=(0, kr, 0))
        T["knee1"].key(f, rot=(0, kl, 0))

    def waist(f, twist=0, bend=0, roll=0):
        T["waist"].key(f, rot=(roll, bend, twist))

    def head(f, pitch=0, yaw_=0, roll=0):
        T["neck"].key(f, rot=(roll, pitch, yaw_))

    def bob(f, dz, dx=0.0, pitch=0.0, dy=0.0):
        T["root"].key(f, loc=(start[0] + dx, start[1] + dy, start[2] + dz), rot=(0, pitch, yaw))

    def rest(f, x=None):
        loc = x or start
        T["root"].key(f, loc=(loc[0], loc[1], start[2]), rot=(0, 0, yaw))
        legs(f, 0, 0, 0, 0)
        arms(f, (0, 0, 0), (0, 0, 0), -8, -8)
        waist(f)
        head(f)

    if name in ("walk", "run"):
        # stride matched to ground speed (leg length 2 studs) so feet don't slide; knees fold on the swing
        run = name == "run"
        tgt = to or start
        dist_u = math.hypot(tgt[0] - start[0], tgt[1] - start[1]) / U
        secs = max(span / 60.0, 0.05)
        v = dist_u / secs
        Lg = 2.0
        A = 40.0 if run else 26.0
        per = 4 * Lg * math.sin(math.radians(A)) / max(v, 0.3) * 60.0
        lo, hi = (24.0, 38.0) if run else (40.0, 70.0)
        per = min(hi, max(lo, per))
        A = math.degrees(math.asin(min(0.95, v * per / 60.0 / (4 * Lg))))
        A = max(22.0 if run else 14.0, min(50.0, A))
        Kn = 95.0 if run else 45.0
        lean = 12.0 if run else 3.0
        step = max(2, int(per / 12))
        f = f0
        while True:
            th = 2 * math.pi * (f - f0) / per
            sn, cs = math.sin(th), math.cos(th)
            u = min(1.0, (f - f0) / span)
            bounce = abs(math.sin(th))
            T["root"].key(f, loc=(start[0] + (tgt[0] - start[0]) * u, start[1] + (tgt[1] - start[1]) * u,
                                  start[2] + (0.12 + 0.3 * bounce if run else 0.07 * bounce) * U - (0.12 * U if run else 0)),
                          rot=(0, lean, yaw))
            legs(f, A * sn - (8 if run else 0), -A * sn - (8 if run else 0),
                 Kn * max(0.0, -cs) + (18 if run else 6), Kn * max(0.0, cs) + (18 if run else 6))
            if run:   # pumping arms, elbows ~90 degrees
                arms(f, (8, -A * 1.35 * sn - 10, 0), (-8, A * 1.35 * sn - 10, 0),
                     (0, -88 - 12 * max(0.0, -sn), 0), (0, -88 - 12 * max(0.0, sn), 0))
            else:
                arms(f, (3, -A * 0.9 * sn, 0), (-3, A * 0.9 * sn, 0),
                     (0, -14 - 16 * max(0.0, -sn), 0), (0, -14 - 16 * max(0.0, sn), 0))
            waist(f, (9 if run else 5) * sn)
            head(f, -lean * 0.6 + (2.5 if run else 1.0) * bounce, -(4 if run else 2) * sn)
            if f >= f1:
                break
            f = min(f1, f + step)
        if f1 < nf:   # settle into a standing pose after arriving
            e = min(nf, f1 + 14)
            rest(e, tgt)
        return
    if name == "wave":
        rest(f0)
        f = f0 + 10
        i = 0
        while f < f1:   # right arm raised out to the side, forearm swinging in the frontal plane
            arms(f, (125, -10, 0), (0, 0, 0), (12 if i % 2 else -28, -15, 0), -8)
            f += 11
            i += 1
        head(f0 + 6, 0, 0, -6)
        waist(f0 + 6, 0, 0, 3)
        return
    if name == "point":
        rest(f0)
        arms(f0 + 10, (0, -88, -8), (0, -5, 0), -4, -10)
        arms(f1, (0, -86, -8), (0, -5, 0), -4, -10)
        waist(f0 + 10, -8)
        head(f0 + 10, -3, 6)
        return
    if name == "arms_up":
        rest(f0)
        f = f0 + 10
        i = 0
        while f <= f1:
            w = 8 if i % 2 else -8
            arms(f, (160 + w, 0, 0), (-160 + w, 0, 0), -15, -15)
            f += 14
            i += 1
        head(f0 + 10, -12)
        return
    if name == "cheer":
        f = f0
        i = 0
        while f <= f1:
            up = i % 2 == 0
            arms(f, (165 if up else 135, 0, 0), (-165 if up else -135, 0, 0), -10 if up else -45, -10 if up else -45)
            bob(f, 0.45 * U if up else 0)
            legs(f, 0 if up else -25, 0 if up else -25, 0 if up else 45, 0 if up else 45)
            f += 10
            i += 1
        head(f0, -10)
        return
    if name == "jump":
        f = f0
        while f + 48 <= f1 + 1:
            bob(f, 0)
            legs(f, 0, 0, 0, 0)
            bob(f + 10, -0.35 * U, pitch=10)                  # crouch
            legs(f + 10, -40, -40, 70, 70)
            arms(f + 10, (10, 30, 0), (-10, 30, 0), -20, -20)
            bob(f + 24, 1.7 * U)                              # up
            legs(f + 24, -10, -10, 25, 25)
            arms(f + 24, (150, 0, 0), (-150, 0, 0), -10, -10)
            bob(f + 38, -0.25 * U, pitch=6)                   # land
            legs(f + 38, -30, -30, 55, 55)
            arms(f + 38, (25, -20, 0), (-25, -20, 0), -30, -30)
            rest(f + 48)
            f += 52
        return
    if name in ("scared", "nervous"):
        a = 1.2 if name == "scared" else 0.6
        f = f0
        i = 0
        while f <= f1:
            bob(f, -0.1 * U if name == "scared" else 0, dy=(a if i % 2 else -a))
            f += 3
            i += 1
        if name == "scared":
            arms(f0 + 8, (25, -75, 0), (-25, -75, 0), -70, -70)
            arms(f1, (28, -80, 0), (-28, -80, 0), -75, -75)
            legs(f0 + 8, -12, -12, 22, 22)
            waist(f0 + 8, 0, 8)
            head(f0 + 8, 8)
        else:
            arms(f0 + 8, (8, -30, 10), (-8, -30, -10), -60, -60)
            for j, f in enumerate(range(f0 + 8, f1, 24)):
                head(f, 4, (12 if j % 2 else -12))
        return
    if name == "sit":
        bob(f0, -0.05 * U)
        legs(f0, -88, -88, 88, 88)
        arms(f0, (0, -30, 0), (0, -30, 0), -40, -40)
        for j, f in enumerate(range(f0 + 40, f1, 70)):   # breathing while seated
            waist(f, 0, 3 if j % 2 else 0)
        return
    if name == "look":
        head(f0, 0, 0)
        head(f0 + span * 0.3, -2, 35)
        waist(f0 + span * 0.3, 10)
        head(f0 + span * 0.65, -2, -35)
        waist(f0 + span * 0.65, -10)
        head(f1, 0, 0)
        waist(f1, 0)
        return
    if name == "fall":
        bob(f0, 0)
        T["root"].key(min(f1, f0 + 20), loc=(start[0], start[1] + 0.5 * U, start[2]), rot=(0, -80, yaw))
        arms(min(f1, f0 + 20), (40, -150, 0), (-40, -150, 0), -20, -20)
        legs(min(f1, f0 + 20), -15, 10, 30, 10)
        return
    if name in ("sad", "cry"):
        bob(f0, 0, pitch=4)
        head(f0, 22)
        waist(f0, 0, 6)
        if name == "cry":   # hands to face
            arms(f0 + 10, (-18, -48, 0), (18, -48, 0), -125, -125)
            for j, f in enumerate(range(f0 + 10, f1, 8)):
                bob(f, (0.03 * U if j % 2 else 0), pitch=6)
        else:
            arms(f0, (0, 4, 0), (0, 4, 0), -6, -6)
        return
    if name == "shocked":
        bob(f0, 0)
        bob(f0 + 8, 0.35 * U, dx=0.25 * U, pitch=-6)
        bob(f0 + 18, 0, dx=0.3 * U, pitch=-3)
        arms(f0, (0, 0, 0), (0, 0, 0), -8, -8)
        arms(f0 + 8, (55, -30, 0), (-55, -30, 0), -55, -55)
        arms(f1, (50, -25, 0), (-50, -25, 0), -50, -50)
        waist(f0 + 8, 0, -6)
        head(f0 + 8, -12)
        return
    if name == "facepalm":
        arms(f0 + 10, (-15, -55, 0), (0, 0, 0), (0, -120, 0), -8)
        head(f0 + 10, 20)
        waist(f0 + 10, 0, 6)
        return
    if name == "shrug":
        for j, f in enumerate(range(f0, f1, 30)):
            up = j % 2 == 0
            arms(f, (22 if up else 8, -8, 0), (-22 if up else -8, -8, 0), (0, -85 if up else -20, 25 if up else 0), (0, -85 if up else -20, -25 if up else 0))
            head(f, 0, 0, 10 if up else 0)
        return
    if name == "angry":
        bob(f0, 0, pitch=5)
        for j, f in enumerate(range(f0, f1, 6)):
            arms(f, (14 + (4 if j % 2 else 0), -10, 0), (-14 - (4 if j % 2 else 0), -10, 0), -75, -75)
        legs(f0, -5, 8, 10, 0)
        head(f0, 6)
        return
    if name == "think":
        arms(f0 + 10, (-10, -35, 0), (5, -25, 0), (0, -120, 0), (0, -95, 0))   # hand to chin, other arm across
        head(f0 + 10, -6, 12, 8)
        head(f1, -8, 8, 10)
        waist(f0 + 10, 5, 0, -2)
        return
    if name == "laugh":
        arms(f0, (0, -25, 0), (0, -25, 0), -70, -70)
        for j, f in enumerate(range(f0, f1, 8)):
            head(f, -14 if j % 2 else -6)
            bob(f, 0.05 * U if j % 2 else 0)
            waist(f, 0, -6 if j % 2 else 4)
        return
    if name == "hug":
        rest(f0)
        arms(f0 + 14, (-30, -70, 0), (30, -70, 0), (0, -35, -25), (0, -35, 25))
        arms(f1, (-32, -72, 0), (32, -72, 0), (0, -38, -28), (0, -38, 28))
        return
    if name == "talk":
        for j, f in enumerate(range(f0, f1, 20)):
            a = -25 - 25 * rnd.random()
            if j % 2:
                arms(f, (0, a, 0), (0, -5, 0), -45 - 20 * rnd.random(), -8)
            else:
                arms(f, (0, -5, 0), (0, a, 0), -8, -45 - 20 * rnd.random())
            head(f, (4 if j % 2 else -2), rnd.uniform(-8, 8))
            waist(f, rnd.uniform(-4, 4))
        return
    # idle: breathing + slow weight shift
    for j, f in enumerate(range(f0, f1 + 1, 45)):
        bob(f, (0.02 * U if j % 2 else 0))
        arms(f, (2, (3 if j % 2 else -2), 0), (-2, (-2 if j % 2 else 3), 0), -10 if j % 2 else -6, -6 if j % 2 else -10)
        waist(f, 0, 0, 1.5 if (j // 2) % 2 else -1.5)
        legs(f, 0, 0, 4 if (j // 2) % 2 else 0, 0 if (j // 2) % 2 else 4)


def face_states(nf, face, face_to, face_at, talk, blink, seed, look=None):
    r = random.Random(seed)
    sw = int(nf * face_at) if face_to else nf + 1
    if talk is True:
        talk = (0.05, 0.92)
    glowy = {"blank", "creepy_blank", "angry_glow", "cool"}
    blinks = set()
    f = r.randint(30, 120)
    while f < nf:
        for q in range(8):
            blinks.add(f + q)
        f += r.randint(130, 250)
    out = []
    for fr in range(nf):
        base = face if fr < sw else face_to
        v = base
        if talk and talk[0] * nf <= fr <= talk[1] * nf and (fr // 6) % 4 != 3:
            v = base + ("_talk", "_talk2", "_talk")[(fr // 6) % 4 % 3]   # varied mouth shapes, short closes
        elif blink and fr in blinks and base not in glowy:
            v = base + "_blink"
        elif look in ("l", "r") or (look == "around" and (fr // 70) % 3):
            v = base + ("_lookl" if look == "l" or (look == "around" and (fr // 70) % 3 == 1) else "_lookr")
        out.append(v)
    return out


# ============================================================ sequencer helpers
def channels(sec):
    for fn in ("get_all_channels", "get_channels"):
        f = getattr(sec, fn, None)
        if f:
            try:
                return f()
            except TypeError:
                pass
    raise RuntimeError("no channels")


_INTERP = {"ok": None}


def add_key(ch, f, v, constant=False):
    if constant and _INTERP["ok"] is not False:
        try:
            ch.add_key(unreal.FrameNumber(int(f)), float(v), 0.0, unreal.MovieSceneTimeUnit.DISPLAY_RATE,
                       unreal.MovieSceneKeyInterpolation.CONSTANT)
            _INTERP["ok"] = True
            return
        except Exception as e:
            if _INTERP["ok"] is None:
                warn("constant keys unsupported (%s) - using step pairs" % e)
            _INTERP["ok"] = False
    ch.add_key(unreal.FrameNumber(int(f)), float(v))


def write_track(seq, tr, nf, scale=(1, 1, 1)):
    if not tr.keys:
        return
    b = seq.add_possessable(tr.actor)
    t = b.add_track(unreal.MovieScene3DTransformTrack)
    sec = t.add_section()
    sec.set_range(0, nf)
    ch = channels(sec)
    last_loc = tr.rest_loc
    last_rot = tr.rest_rot
    frames = sorted(tr.keys)
    for f in frames:
        lo, ro = tr.keys[f]
        lo = lo if lo is not None else last_loc
        ro = ro if ro is not None else last_rot
        last_loc, last_rot = lo, ro
        vals = list(lo) + [ro[0], ro[1], ro[2]] + list(scale)
        for i, v in enumerate(vals):
            add_key(ch[i], max(0, min(nf, f)), v, tr.const)
    return b


def write_face_track(seq, actor, nf, vis_frames, front, hidden, scale):
    """vis_frames: list of (frame, visible) changes"""
    b = seq.add_possessable(actor)
    t = b.add_track(unreal.MovieScene3DTransformTrack)
    sec = t.add_section()
    sec.set_range(0, nf)
    ch = channels(sec)
    prev = None
    for f, vis in vis_frames:
        p = front if vis else hidden
        vals = [p.x, p.y, p.z, 0, 90, 0, scale, scale, 1]
        if _INTERP["ok"] is False and prev is not None and f > 0:   # hold previous value until this frame
            pp = front if prev else hidden
            for i, v in enumerate([pp.x, pp.y, pp.z, 0, 90, 0, scale, scale, 1]):
                ch[i].add_key(unreal.FrameNumber(int(f) - 1), float(v))
        for i, v in enumerate(vals):
            add_key(ch[i], f, v, True)
        prev = vis


# ============================================================ camera
SHOTS = {"wide": (21, 8, 26, 3.2), "medium": (15, 5.5, 32, 3.6), "closeup": (7.5, 5.0, 40, 4.7),
         "low": (11, 1.0, 22, 4.0), "high": (13, 17, 30, 1.0), "aerial": (34, 30, 24, 2.0), "extreme_closeup": (4.5, 4.7, 45, 4.5)}


def cam_pos(f, d, h, yaw):
    a = math.radians(yaw)
    return (f[0] + math.sin(a) * d, f[1] - math.cos(a) * d, h)


def build_camera(spec, nf, chars, indoor, paths):
    c = spec.get("camera", {})
    kind = c.get("shot", "medium")
    move = c.get("move", "push")
    dutch = float(c.get("dutch", 0))
    cam = EAS.spawn_actor_from_class(unreal.CineCameraActor, V(0, -10, 5), Rot())
    cam.set_actor_label("ShotCam")
    cc = cam.get_cine_camera_component()
    fb = cc.get_editor_property("filmback")
    fb.set_editor_property("sensor_width", 20.25)
    fb.set_editor_property("sensor_height", 36.0)
    cc.set_editor_property("filmback", fb)
    focus = EAS.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 4), Rot())
    focus.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    focus.set_actor_label("FocusTarget")
    keys = []  # (frame, cam_story_pos, target_story_pos)
    if kind in ("insert", "pov"):
        if kind == "insert":
            f = c.get("focus", [0, 0, 2])
            f = (f[0], f[1], f[2] if len(f) > 2 else 2)
            d = float(c.get("dist", 3.2))
            a = math.radians(c.get("angle", 0))
            el = float(c.get("height", 0.6))
            frm = (f[0] + math.sin(a) * d, f[1] - math.cos(a) * d, f[2] + el)
            to = f
            lens = c.get("lens", 35)
            fstop = 1.4
        else:
            on = c.get("on")
            if on and on in chars:
                st = paths[on][0]
                frm = (st[0], st[1] - 0.5, 4.7)
            else:
                frm = tuple(c.get("from", [0, -4, 4.6]))
            to = tuple(c.get("to", [0, 6, 4]))
            lens = c.get("lens", 24)
            fstop = 4.0
        k = {"push": 0.7, "pull": 1.3}.get(move, 0.95)
        frm1 = tuple(to[i] + (frm[i] - to[i]) * k for i in range(3))
        if move == "pull":
            frm, frm1 = tuple(to[i] + (frm[i] - to[i]) * 0.75 for i in range(3)), frm
        keys = [(0, frm, to), (nf, frm1, to)]
        if kind == "pov":
            r = random.Random(5)
            keys = [(f_, tuple(frm[i] + (frm1[i] - frm[i]) * f_ / nf + (r.uniform(-0.05, 0.05) if i != 1 else 0) for i in range(3)), to)
                    for f_ in range(0, nf + 1, 12)]
    elif kind in ("track_front", "ots", "top"):
        on = c.get("on")
        p = paths.get(on, ((0, 0, 0), (0, 0, 0)))
        sc_ = chars[on].scale if on in chars else 1.0
        fstop = 2.8
        if kind == "track_front":   # camera runs backwards in front of the subject, low, looking back at them
            (x0, y0, _), (x1, y1, _) = p
            dx, dy = x1 - x0, y1 - y0
            Ln = math.hypot(dx, dy)
            ux, uy = (dx / Ln, dy / Ln) if Ln > 0.01 else (0.0, -1.0)
            d = float(c.get("dist", 7.5))
            hh = float(c.get("height", 2.2))
            side = float(c.get("side", 0.8))
            for j in range(13):
                u = j / 12.0
                px, py = x0 + dx * u, y0 + dy * u
                keys.append((int(round(u * nf)), (px + ux * d - uy * side, py + uy * d + ux * side, hh), (px, py, 3.4 * sc_)))
            lens = c.get("lens", 28)
        elif kind == "ots":   # over the subject's shoulder onto the person they look at
            tb = c.get("at") or (chars[on].spec.get("look_at") if on in chars else None)
            pa = p[0]
            pb = paths[tb][0] if tb in paths else (pa[0], pa[1] - 4, 0)
            vx, vy = pa[0] - pb[0], pa[1] - pb[1]
            Ln = math.hypot(vx, vy) or 1.0
            vx, vy = vx / Ln, vy / Ln
            sd = float(c.get("side", 1))
            back = 3.6
            for j, b_ in ((0, back), (nf, back * 0.88)):
                keys.append((j, (pa[0] + vx * b_ + vy * 2.0 * sd, pa[1] + vy * b_ - vx * 2.0 * sd, 5.0 * sc_), (pb[0], pb[1], 4.4)))
            lens = c.get("lens", 35)
            fstop = 2.0
        else:   # straight down
            fx, fy = p[0][0], p[0][1]
            hh = float(c.get("height", 24))
            for j, hz_ in ((0, hh), (nf, hh * 0.85)):
                keys.append((j, (fx, fy - 0.4, hz_), (fx, fy, 0)))
            lens = c.get("lens", 28)
            fstop = 8.0
    else:
        dist, h, lens, tz = SHOTS.get(kind, SHOTS["medium"])
        fx, fy = (c.get("focus", [0, 0]) + [0, 0])[:2]
        if len(c.get("focus", [])) > 2:   # explicit look-at height (e.g. a kite high in the sky)
            tz = float(c["focus"][2])
        on = c.get("on")
        if on and on in paths:
            fx, fy = paths[on][0][0], paths[on][0][1]
            sc = chars[on].scale
            if kind in ("closeup", "extreme_closeup"):
                tz *= sc
        if indoor:
            if kind == "wide":
                dist, h, lens = 13, 7, 20
            dist = min(dist, 13)
            h = min(h, 9)
        yaw = float(c.get("angle", 0))
        d0 = d1 = dist
        y0 = y1 = yaw
        h0 = h1 = h
        f0 = [fx, fy]
        f1 = [fx, fy]
        if move == "push":
            d1 = dist * 0.72
        elif move == "pull":
            d0 = dist * 0.72
        elif move == "orbit":
            y0, y1 = yaw - 18, yaw + 18
        elif move == "pan":
            f0 = [fx - 3, fy]
            f1 = [fx + 3, fy]
        elif move == "rise":
            h1 = h + 5
        elif move == "drop":
            h0 = h + 6
        elif move == "snap":
            d0 = dist * 1.6
        elif move in ("hold", "static"):
            pass
        else:
            d1 = dist * 0.96
        steps = 8
        for i in range(steps + 1):
            u = i / steps
            fr = int(round(u * nf))
            if move == "snap":
                us = min(1.0, fr / 12.0)
                d = d0 + (dist - d0) * (1 - (1 - us) ** 3) if fr <= 12 else dist + (dist * 0.92 - dist) * ((fr - 12) / max(1, nf - 12))
            else:
                d = d0 + (d1 - d0) * u
            yy = y0 + (y1 - y0) * u
            hh = h0 + (h1 - h0) * u
            ff = [f0[0] + (f1[0] - f0[0]) * u, f0[1] + (f1[1] - f0[1]) * u]
            if move == "track" and on in paths:
                p = paths[on]
                ff = [p[0][0] + (p[1][0] - p[0][0]) * u, p[0][1] + (p[1][1] - p[0][1]) * u]
            keys.append((fr, cam_pos(ff, d, hh, yy), (ff[0], ff[1], tz)))
        if move == "snap":
            keys.insert(1, (4, cam_pos(f0, d0 + (dist - d0) * 0.6, h0, y0), (fx, fy, tz)))
            keys.insert(2, (8, cam_pos(f0, d0 + (dist - d0) * 0.9, h0, y0), (fx, fy, tz)))
            keys = sorted({k_[0]: k_ for k_ in keys}.values())
        fstop = {"extreme_closeup": 1.4, "closeup": 1.6, "medium": 2.8, "low": 2.8}.get(kind, 6.0)
    setp(cc, "current_focal_length", float(lens))
    setp(cc, "current_aperture", float(fstop))
    try:
        fs = cc.get_editor_property("focus_settings")
        fs.set_editor_property("focus_method", unreal.CameraFocusMethod.TRACKING)
        tfs = fs.get_editor_property("tracking_focus_settings")
        tfs.set_editor_property("actor_to_track", focus)
        fs.set_editor_property("tracking_focus_settings", tfs)
        cc.set_editor_property("focus_settings", fs)
    except Exception as e:
        warn("focus: %s" % e)
    keys = handheld(keys, nf, float(c.get("shake", 0.07)), sum(map(ord, str(spec.get("text", "")))) % 1000)
    ct = Track(cam, None)
    ft = Track(focus, None)
    for fr, cp, tp in keys:
        r = unreal.MathLibrary.find_look_at_rotation(V(*cp), V(*tp))
        ct.key(fr, loc=(V(*cp).x, V(*cp).y, V(*cp).z), rot=(dutch, r.pitch, r.yaw))
        ft.key(fr, loc=(V(*tp).x, V(*tp).y, V(*tp).z), rot=(0, 0, 0))
    cp0, tp0 = keys[0][1], keys[0][2]
    cam.set_actor_location(V(*cp0), False, False)
    r0 = unreal.MathLibrary.find_look_at_rotation(V(*cp0), V(*tp0))
    cam.set_actor_rotation(Rot(dutch, r0.pitch, r0.yaw), False)
    return cam, ct, ft, r0


def handheld(keys, nf, amp, seed):
    """resample camera keys every 6 frames and add a slow handheld sway (story units)"""
    if amp <= 0 or len(keys) < 2:
        return keys
    keys = sorted(keys, key=lambda k_: k_[0])
    ph = [seed * 0.37 + i * 1.7 for i in range(6)]
    out = []
    j = 0
    for f in list(range(0, nf, 6)) + [nf]:
        while j < len(keys) - 2 and keys[j + 1][0] <= f:
            j += 1
        (fa, ca, ta), (fb, cb, tb) = keys[j], keys[j + 1]
        u = 0.0 if fb == fa else max(0.0, min(1.0, (f - fa) / float(fb - fa)))
        cp = [ca[i] + (cb[i] - ca[i]) * u for i in range(3)]
        tp = [ta[i] + (tb[i] - ta[i]) * u for i in range(3)]
        w = lambda i: math.sin(f * 0.043 + ph[i]) + 0.45 * math.sin(f * 0.117 + ph[i] * 2.1)
        cp = (cp[0] + amp * w(0), cp[1] + amp * 0.5 * w(1), cp[2] + amp * w(2))
        tp = (tp[0] + amp * 0.7 * w(3), tp[1], tp[2] + amp * 0.7 * w(4))
        out.append((f, cp, tp))
    return out


def fill_light(rot, t, indoor):
    a = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, -20, 10), Rot(pitch=rot.pitch - 12, yaw=rot.yaw + 15))
    a.set_actor_label("CameraFill")
    lc = a.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "intensity", {"night": 1.8}.get(t, 2.2 if indoor else 2.6))
    setp(lc, "light_color", C8("aab8ff" if t == "night" else "fff1e2"))
    setp(lc, "cast_shadows", False)
    setp(lc, "atmosphere_sun_light", False, quiet=True)
    setp(lc, "affects_world", True, quiet=True)


CARD_FX = {"snow": ("snowflakes", [(110, 1.0, 0.55, 0.75), (300, 1.8, 0.4, 0.8), (900, 3.0, 0.3, 0.7)], 1.5),
           "confetti": ("confetti", [(120, 1.2, 0.45, 1.0), (350, 2.0, 0.32, 0.95)], 1.2),
           "sparkles": ("sparkles", [(130, 0.7, 0.10, 0.3), (380, 1.1, 0.07, 0.22)], 2.0),
           "leaves": ("leaves", [(200, 0.5, 0.14, 0.55)], 1.0)}


def card_fx(cam, rot0, name):
    texname, layers, bright = CARD_FX[name]
    tex = import_tex(os.path.join(ASSETS, texname + ".png"), BASE + "/Tex")
    cl = cam.get_actor_location()
    fwd = unreal.MathLibrary.get_forward_vector(rot0)
    for i, (d, til, speed, op) in enumerate(layers):
        inst = mi(M["card"], "FX3_%s_%d" % (name, i),
                  {"Tiling": unreal.LinearColor(til, til * H / W, 0, 0),
                   "Pan": unreal.LinearColor(0.02 * (1 if i % 2 else -1), -speed, 0, 0)},
                  {"Opacity": op, "Brightness": bright}, {"Tex": tex})
        size = d * 4.0
        loc = cl + fwd * d
        a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, loc, Rot(roll=0, pitch=rot0.pitch + 90, yaw=rot0.yaw))
        c = a.static_mesh_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh("Plane"))
        c.set_material(0, inst)
        c.set_editor_property("cast_shadow", False)
        a.set_actor_scale3d(unreal.Vector(size / 100.0, size / 100.0, 1))
        attach(a, cam)


# ============================================================ one shot
def frame_ranges(timing, n):
    sc = timing["scenes"]
    out = []
    for i in range(n):
        f0 = 0 if i == 0 else round(sc[i]["s"] * FPS)
        f1 = round(timing["total"] * FPS) if i == n - 1 else round(sc[i + 1]["s"] * FPS)
        out.append((f0, f1))
    return out


def _acts(c):
    a = c.get("action", "idle")
    return [x.split("@")[0] for x in ([a] if isinstance(a, str) else a)]


def space_out(specs, keep_id=None, min_d=3.0, hug_d=2.4, walk_d=2.7):
    """R6 bodies are 2 studs wide: push standing characters apart so they never overlap; hug partners end at hug_d;
    nobody stands on a walker's path. keep_id (the camera's subject) stays put when possible."""
    pos = {k: [c.get("x", 0.0), c.get("y", 0.0)] for k, c in enumerate(specs)}
    walker = {k: c.get("to") for k, c in enumerate(specs) if c.get("to")}
    hugger = {k for k, c in enumerate(specs) if "hug" in _acts(c)}
    for _ in range(40):
        moved = False
        for a in range(len(specs)):
            for b in range(a + 1, len(specs)):
                if a in walker or b in walker:
                    continue
                pa, pb = pos[a], pos[b]
                dx, dy = pb[0] - pa[0], pb[1] - pa[1]
                d = math.hypot(dx, dy)
                pair_hug = a in hugger and b in hugger and (specs[a].get("look_at") == specs[b]["id"] or specs[b].get("look_at") == specs[a]["id"])
                need = hug_d if pair_hug else min_d
                if pair_hug and d > hug_d + 0.05 and d < 4.5:
                    need = hug_d   # pull hug partners in, too
                if abs(d - need) < 0.02 or (not pair_hug and d >= need):
                    continue
                if d < 1e-3:
                    dx, dy, d = 1.0, 0.0, 1.0
                ux, uy = dx / d, dy / d
                delta = need - d
                wa = 0.0 if specs[a]["id"] == keep_id else (1.0 if specs[b]["id"] == keep_id else 0.5)
                wb = 1.0 - wa
                pa[0] -= ux * delta * wa; pa[1] -= uy * delta * wa
                pb[0] += ux * delta * wb; pb[1] += uy * delta * wb
                moved = True
        for w, to in walker.items():   # keep walk/run paths clear
            x0, y0 = specs[w].get("x", 0.0), specs[w].get("y", 0.0)
            for k in pos:
                if k == w or k in walker:
                    continue
                px, py = pos[k]
                vx, vy = to[0] - x0, to[1] - y0
                L2 = vx * vx + vy * vy or 1.0
                t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / L2))
                cx, cy = x0 + vx * t, y0 + vy * t
                d = math.hypot(px - cx, py - cy)
                if d < walk_d:
                    nx, ny = (px - cx, py - cy) if d > 1e-3 else (-vy, vx)
                    nn = math.hypot(nx, ny) or 1.0
                    pos[k][0] = cx + nx / nn * walk_d
                    pos[k][1] = cy + ny / nn * walk_d
                    moved = True
        if not moved:
            break
    for k, c in enumerate(specs):
        if k not in walker:
            c["x"], c["y"] = round(pos[k][0], 3), round(pos[k][1], 3)
    return specs


def build_shot(story, i, nf):
    spec = story["shots"][i]
    cast = story.get("cast", {})
    lvl = "%s/L_%03d" % (PKG, i)
    LES.new_level(lvl)
    CUR["night"] = spec.get("time") == "night"
    _MI_cache_keep = len(_MI)
    indoor = build_set(spec)
    for p in spec.get("props", []):
        p = dict(p)
        t = p.pop("type")
        fn = PROPS.get(t)
        if fn:
            try:
                fn(**p)
            except Exception as e:
                warn("shot %d prop %s: %s" % (i, t, e))
        else:
            warn("shot %d prop '%s' not built in Unreal yet" % (i, t))
    # characters
    chars, tracks, paths, faces = {}, {}, {}, {}
    specs = space_out([dict(c) for c in spec.get("chars", [])], spec.get("camera", {}).get("on"))
    R["shots"].setdefault(str(i), {})["spacing"] = [(c["id"], round(c.get("x", 0), 2), round(c.get("y", 0), 2)) for c in specs]
    for k, ch in enumerate(specs):
        cid = ch["id"]
        if spec.get("speaker") == cid and "talk" not in ch:
            ch = dict(ch, talk=True)
        if (spec.get("camera", {}).get("shot") == "pov" and spec.get("camera", {}).get("on") == cid):
            paths[cid] = ((ch.get("x", 0), ch.get("y", 0), 0), (ch.get("x", 0), ch.get("y", 0), 0))
            continue
        outfit = {kk: vv for kk, vv in cast.get(cid, {}).items() if kk != "voice"}
        rig = build_char(cid, outfit, ch, k)
        x, y, z = ch.get("x", 0), ch.get("y", 0), ch.get("z", 0)
        to = ch.get("to")
        acts = ch.get("action", "idle")
        acts = [acts] if isinstance(acts, str) else acts
        rig.sitting = any(a.split("@")[0] == "sit" for a in acts)
        if ch.get("turn") is not None:
            yaw = -float(ch["turn"])
        elif to:
            yaw = math.degrees(math.atan2(-(to[0] - x), -(to[1] - y)))
        else:
            yaw = 0.0
        rig.yaw = yaw
        rig.spec = ch
        start = (y * S, x * S, z * S)
        tgt = (to[1] * S, to[0] * S, z * S) if to else None
        paths[cid] = ((x, y, z), (to[0], to[1], z) if to else (x, y, z))
        chars[cid] = rig
        tracks[cid] = (rest_tracks(rig), start, tgt)
    # look_at: cheat 55% toward the partner
    for cid, rig in chars.items():
        tg = rig.spec.get("look_at")
        if tg and tg in paths and not rig.spec.get("to") and rig.spec.get("turn") is None:
            (x, y, _), (ox, oy, _) = paths[cid][0], paths[tg][0]
            ang = math.degrees(math.atan2(-(ox - x), -(oy - y)))
            if ang > 180:
                ang -= 360
            if ang < -180:
                ang += 360
            hugging = "hug" in _acts(rig.spec) and tg in chars and "hug" in _acts(chars[tg].spec)
            rig.yaw = ang * float(rig.spec.get("cheat", 0.92 if hugging else 0.55))
    cam_spec = spec.get("camera", {})
    close_on = cam_spec.get("on") if cam_spec.get("shot") in ("closeup", "extreme_closeup") else None
    for cid, rig in chars.items():
        if cid == close_on and rig.spec.get("look_at") and rig.spec.get("turn") is None:
            rig.yaw *= 0.5
    for k, (cid, rig) in enumerate(chars.items()):
        T, start, tgt = tracks[cid]
        ch = rig.spec
        sc = rig.scale
        rig.root.set_actor_location(unreal.Vector(*start), False, False)
        rig.root.set_actor_rotation(Rot(yaw=rig.yaw), False)
        rig.root.set_actor_scale3d(unreal.Vector(sc, sc, sc))
        T["root"].key(0, loc=start, rot=(0, 0, rig.yaw))
        acts = ch.get("action", "idle")
        acts = [acts] if isinstance(acts, str) else acts
        parsed = []
        for a_ in acts:
            nm, _, fr = a_.partition("@")
            parsed.append([nm, float(fr) if fr else (0.0 if not parsed else None)])
        for j, p in enumerate(parsed):
            if p[1] is None:
                p[1] = j / len(parsed)
        for j, (nm, fr) in enumerate(parsed):
            a0 = int(fr * nf)
            a1 = nf if j == len(parsed) - 1 else max(a0 + 1, int(parsed[j + 1][1] * nf))
            act(rig, T, nm, a0, a1, nf, k, start, rig.yaw, tgt if nm in ("walk", "run") else None)
        if ch.get("talk") and not any(p[0] in ("talk", "walk", "run") for p in parsed):
            tr = ch["talk"] if isinstance(ch["talk"], list) else [0.05, 0.92]
            act(rig, T, "talk", int(tr[0] * nf), int(tr[1] * nf), nf, k + 7, start, rig.yaw)
        if cid == close_on:   # keep raised arms from swinging across the lens in close shots
            for nm_ in ("arm-1", "arm1", "elbow-1", "elbow1"):
                tr_ = T[nm_]
                tr_.keys = {f: (lo, tuple(v * 0.4 for v in ro) if ro else ro) for f, (lo, ro) in tr_.keys.items()}
        states = face_states(nf, ch.get("face", "smile"), ch.get("face_to"), ch.get("face_at", 0.5),
                             ch.get("talk"), ch.get("blink", True), seed=k * 17 + nf, look=ch.get("look"))
        names = sorted(set(states))
        planes = {n_: face_plane(rig, n_) for n_ in names}
        vis = {}
        prev = None
        for fr, v in enumerate(states):
            if v != prev:
                for n_ in names:
                    vis.setdefault(n_, []).append((fr, n_ == v))
                prev = v
        faces[cid] = (planes, vis)
    cam, ct, ft, rot0 = build_camera(spec, nf, chars, indoor, paths)
    fill_light(rot0, spec.get("time", "day"), indoor)
    for name in CARD_FX:
        if name in spec.get("fx", []):
            card_fx(cam, rot0, name)
    # sequence
    seq = AT.create_asset("SEQ_%03d" % i, PKG, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(FPS, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(nf)
    cb = write_track(seq, ct, nf)
    write_track(seq, ft, nf)
    for cid, (T, start, tgt) in tracks.items():
        sc = chars[cid].scale
        for nm, tr in T.items():
            if nm == "root":
                write_track(seq, tr, nf, (sc, sc, sc))
            elif tr.keys:
                if 0 not in tr.keys:
                    tr.key(0, loc=tr.rest_loc, rot=tr.rest_rot)
                tr.keys = {f: (lo if lo is not None else tr.rest_loc, ro) for f, (lo, ro) in tr.keys.items()}
                write_track(seq, tr, nf)
        planes, vis = faces[cid]
        rig = chars[cid]
        for n_, a in planes.items():
            write_face_track(seq, a, nf, vis.get(n_, [(0, False)]), rig.face_front, rig.face_hidden, rig.face_size / 100.0)
    for it in PROPS_ANIM:
        kind, a = it[0], it[1]
        if kind == "drive":
            tr = Track(a, None)
            L0 = a.get_actor_location()
            for f in range(0, nf + 1, max(1, nf // 6)):
                u = f / nf
                tr.key(f, loc=(L0.x, L0.y + it[2] * S * u * u, L0.z), rot=(0, 0, 0))
            tr.key(nf, loc=(L0.x, L0.y + it[2] * S, L0.z), rot=(0, 0, 0))
            write_track(seq, tr, nf)
        if kind == "fall":
            tr = Track(a, None)
            L0 = a.get_actor_location()
            for f in range(0, nf + 1, 6):
                u = f / float(nf)
                amp = it[3] if len(it) > 3 else 1.0
                if len(it) > 3:   # kite: gentle sway, keeps its 45 degree roll, no spin
                    tr.key(f, loc=(L0.x, L0.y + math.sin(u * 7) * amp * S, L0.z - it[2] * S * u + math.sin(u * 11) * 0.3 * amp * S),
                           rot=(45 + math.sin(u * 7) * 12 * amp, 0, 0))
                    continue
                tr.key(f, loc=(L0.x + math.sin(u * 9) * 0.6 * S, L0.y + math.sin(u * 4.5) * 1.5 * S, L0.z - it[2] * S * u),
                       rot=(math.sin(u * 9) * 35, 0, u * 200))
            sc3 = a.get_actor_scale3d()
            write_track(seq, tr, nf, (sc3.x, sc3.y, sc3.z))
        if kind == "buzz":
            tr = Track(a, None)
            L0 = a.get_actor_location()
            r = random.Random(i)
            for f in range(0, nf + 1, 2):
                on = (f // 40) % 3 != 2
                j = (r.uniform(-1.2, 1.2) if on else 0)
                tr.key(f, loc=(L0.x + j, L0.y + (r.uniform(-1.2, 1.2) if on else 0), L0.z), rot=(0, 0, -15 + (j * 2 if on else 0)))
            sc3 = a.get_actor_scale3d()
            write_track(seq, tr, nf, (sc3.x, sc3.y, sc3.z))
    del PROPS_ANIM[:]
    try:
        cut = seq.add_track(unreal.MovieSceneCameraCutTrack)
    except Exception:
        cut = seq.add_master_track(unreal.MovieSceneCameraCutTrack)
    cs = cut.add_section()
    cs.set_range(0, nf)
    try:
        bid = unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, cb)
    except Exception:
        bid = seq.get_binding_id(cb)
    cs.set_camera_binding_id(bid)
    LES.save_current_level()
    EAL.save_loaded_asset(seq)
    return lvl, seq


# ============================================================ render
def output_setting(cfg):
    """ProRes Proxy .mov per shot if available (small enough to copy back), else PNG frames."""
    order = {"prores": ("MoviePipelineAppleProResOutput", "MoviePipelineAvidDNxOutput"),
             "dnx": ("MoviePipelineAvidDNxOutput", "MoviePipelineAppleProResOutput"), "png": ()}.get(CODEC, ())
    for cls_name in order:
        cls = getattr(unreal, cls_name, None)
        if not cls:
            continue
        o = cfg.find_or_add_setting_by_class(cls)
        if cls_name.endswith("ProResOutput"):
            enum = getattr(unreal, "AppleProResEncoderCodec", None)
            if enum:
                for n in dir(enum):
                    if "PROXY" in n.upper():
                        setp(o, "codec", getattr(enum, n))
                        break
        R["output"] = cls_name
        return "mov"
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    R["output"] = "png"
    return "png"


def render(jobs):
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    q.delete_all_jobs()
    os.makedirs(OUT, exist_ok=True)
    for i, lvl, seq in jobs:
        job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
        job.set_editor_property("job_name", "shot_%03d" % i)
        job.set_editor_property("sequence", unreal.SoftObjectPath(seq))
        job.set_editor_property("map", unreal.SoftObjectPath(lvl + "." + lvl.split("/")[-1]))
        cfg = job.get_configuration()
        out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
        dp = unreal.DirectoryPath()
        dp.set_editor_property("path", OUT.replace("\\", "/"))
        out.set_editor_property("output_directory", dp)
        out.set_editor_property("output_resolution", unreal.IntPoint(W, H))
        setp(out, "use_custom_frame_rate", True)
        setp(out, "output_frame_rate", unreal.FrameRate(FPS, 1))
        setp(out, "override_existing_output", True)
        setp(out, "zero_pad_frame_numbers", 4)
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
        kind = output_setting(cfg)
        out.set_editor_property("file_name_format", ("shot_%03d" % i) if kind == "mov" else ("shot_%03d/{frame_number}" % i))
        aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
        setp(aa, "spatial_sample_count", 1)
        setp(aa, "temporal_sample_count", int(os.environ.get("VF_TSAMPLES", "6")))
        setp(aa, "engine_warm_up_count", 40)
        setp(aa, "render_warm_up_count", 24)
        try:
            cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
        except Exception:
            pass
        try:   # higher-quality render settings (only used while rendering)
            cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
            for k_, v_ in (("r.MotionBlurQuality", 4), ("r.BloomQuality", 5), ("r.Tonemapper.Quality", 5),
                           ("r.Shadow.Virtual.ResolutionLodBiasDirectional", -1.5), ("r.Lumen.Reflections.DownsampleFactor", 1),
                           ("r.SSR.Quality", 4), ("r.AmbientOcclusionLevels", 3), ("r.ShadowQuality", 5),
                           ("r.Lumen.ScreenProbeGather.DownsampleFactor", 8), ("r.ViewDistanceScale", 3)):
                try:
                    cv.add_or_update_console_variable(k_, float(v_))
                except Exception:
                    m_ = dict(cv.get_editor_property("console_variables"))
                    m_[k_] = float(v_)
                    cv.set_editor_property("console_variables", m_)
        except Exception as e:
            warn("cvars: %s" % e)
    R["t_render_start"] = time.time()
    log("render: %d jobs -> %s (%s)" % (len(jobs), OUT, R.get("output")))

    def on_job(job, success=None, *a):
        try:
            nm = job.get_editor_property("job_name")
            with open(DONE, "a") as f:
                f.write(nm.split("_")[-1] + "\n")
            R["shots_done"] = R.get("shots_done", 0) + 1
            log("job done %s (%d/%d) mem %dMB pc %d%%" % ((job.get_editor_property("job_name"), R["shots_done"], len(jobs)) + mem_mb()))
        except Exception:
            pass

    def on_finished(executor, success):
        dt = time.time() - R["t_render_start"]
        R.update(render_success=bool(success), render_seconds=round(dt, 1), total_seconds=round(time.time() - T0, 1))
        log("RENDER_DONE success=%s in %.1fs" % (success, dt))
        quit_editor()

    def on_error(executor, pipeline, is_fatal, error_text):
        fail("MRQ error (fatal=%s): %s" % (is_fatal, error_text))

    ex = sub.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
    ex.on_executor_finished_delegate.add_callable_unique(on_finished)
    ex.on_executor_errored_delegate.add_callable_unique(on_error)
    try:
        ex.on_individual_job_finished_delegate.add_callable_unique(on_job)
    except Exception:
        pass
    KEEP.extend([ex, on_finished, on_error, on_job])


def main():
    try:
        story = json.load(open(os.path.join(JOBDIR, "story.json"), encoding="utf-8"))
        timing = json.load(open(os.path.join(JOBDIR, "timing.json"), encoding="utf-8"))
        n = len(story["shots"])
        fr = frame_ranges(timing, n)
        R["frames"] = {i: b - a for i, (a, b) in enumerate(fr)}
        log("job %s: %d shots, %.1fs, %d frames" % (JOB, n, timing["total"], sum(R["frames"].values())))
        R["proRes"] = bool(getattr(unreal, "MoviePipelineAppleProResOutput", None))
        if EAL.does_directory_exist(PKG):
            EAL.delete_directory(PKG)
        M["solid"] = mat_solid()
        unpack_faces()
        M["face"] = mat_face()
        M["hair"] = mat_hair()
        M["card"] = mat_card()
        M["sky"] = mat_sky()
        M["wtex"] = mat_worldtex()
        log("base materials ok")
        jobs = []
        shots = ONLY or list(range(n))
        if os.environ.get("VF_SKIP_DONE") and os.path.exists(DONE):
            done = {int(x) for x in open(DONE).read().split() if x.strip().isdigit()}
            shots = [i for i in shots if i not in done]
            log("resume: %d shots already done, %d to render" % (len(done), len(shots)))
        for i in shots:
            nf = fr[i][1] - fr[i][0]
            try:
                lvl, seq = build_shot(story, i, nf)
                jobs.append((i, lvl, seq.get_path_name()))
                del seq
                unreal.SystemLibrary.collect_garbage()   # drop the previous shot's world before building the next
                R["shots"][str(i)] = {"frames": nf, "built": True}
                log("built shot %d (%d frames) mem %dMB pc %d%%" % ((i, nf) + mem_mb()))
            except Exception:
                fail("shot %d: %s" % (i, traceback.format_exc()))
        EAL.save_directory(BASE, only_if_is_dirty=True, recursive=True)
        R["build_seconds"] = round(time.time() - T0, 1)
        if not jobs:
            return quit_editor()
        if os.environ.get("VF_NORENDER"):
            return quit_editor()
        render(jobs)
    except Exception:
        fail(traceback.format_exc())
        quit_editor()


main()
