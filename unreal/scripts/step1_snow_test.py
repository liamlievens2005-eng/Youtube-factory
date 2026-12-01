"""VideoFactory step 1 (UNREAL_PLAN.md): build a 3 s snow test shot and render it with Movie Render Queue.

Run by run_step1.ps1 as:  UnrealEditor-Cmd.exe SnowTest.uproject -ExecutePythonScript=step1_snow_test.py
Env: VF_ROOT (work folder), VF_MODE = build | render.
Writes logs/step1_result.json (probe info, timings, errors) and renders/step1/snowtest.####.png, then quits.
"""
import json, math, os, time, traceback
import unreal

ROOT = os.environ.get("VF_ROOT", r"C:\VideoFactory")
MODE = os.environ.get("VF_MODE", "build")
LOGS = os.path.join(ROOT, "logs")
OUT = os.path.join(ROOT, "renders", "step1")
ASSETS = os.path.join(ROOT, "assets")
RESULT = os.path.join(LOGS, "step1_result.json")
FPS, SECONDS = 60, 3
NFR = FPS * SECONDS
W, H = 1080, 1920
PKG = "/Game/Step1"
LEVEL = PKG + "/L_SnowTest"
SEQ = PKG + "/SEQ_SnowTest"

R = {"mode": MODE, "steps": [], "errors": []}
T0 = time.time()
KEEP = []  # keep executor + callbacks alive


def save():
    os.makedirs(LOGS, exist_ok=True)
    with open(RESULT, "w") as f:
        json.dump(R, f, indent=1)


def log(msg):
    unreal.log("[VF] " + msg)
    R["steps"].append("%6.1fs %s" % (time.time() - T0, msg))
    save()


def fail(msg):
    unreal.log_error("[VF] FAIL " + msg)
    R["errors"].append(msg)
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


# ---------------------------------------------------------------- probe
def probe():
    R["engine"] = unreal.SystemLibrary.get_engine_version()
    R["has_mrq"] = hasattr(unreal, "MoviePipelineQueueSubsystem")
    R["has_niagara"] = hasattr(unreal, "NiagaraActor")
    names = []
    try:
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        for a in ar.get_assets_by_path("/Niagara", recursive=True):
            try:
                cls = str(a.asset_class_path.asset_name)
            except Exception:
                cls = str(a.asset_class)
            if cls in ("NiagaraSystem", "NiagaraEmitter"):
                names.append("%s %s" % (cls, a.package_name))
    except Exception as e:
        names.append("asset registry error: %s" % e)
    R["niagara_assets"] = names[:300]
    log("probe: engine %s, MRQ=%s, Niagara=%s, %d niagara assets"
        % (R["engine"], R["has_mrq"], R["has_niagara"], len(names)))


def preflight():
    import re
    try:
        src = open(__file__).read()
    except Exception:
        return True
    names = sorted(set(re.findall(r"unreal\.([A-Z][A-Za-z0-9_]+)", src)))
    optional = {"MovieSceneSequenceExtensions", "VolumetricCloud", "MoviePipelineGameOverrideSetting", "AssetRegistryHelpers"}
    missing = [n for n in names if not hasattr(unreal, n) and n not in optional]
    R["unreal_optional_missing"] = [n for n in optional if not hasattr(unreal, n)]
    R["unreal_classes_missing"] = missing
    if missing:
        fail("missing unreal classes: " + ", ".join(missing))
    return not missing


# ---------------------------------------------------------------- helpers
def srgb(hexs):
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(lin(int(hexs[0:2], 16)), lin(int(hexs[2:4], 16)), lin(int(hexs[4:6], 16)), 1.0)


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def con(a, out, b, inp, alts=()):
    for o, i in [(out, inp)] + list(alts):
        if MEL.connect_material_expressions(a, o, b, i):
            return True
    R["errors"].append("connect failed: %s.%s -> %s.%s" % (a.get_class().get_name(), out, b.get_class().get_name(), inp))
    return False


def new_material(name):
    return AT.create_asset(name, PKG, unreal.Material, unreal.MaterialFactoryNew())


def make_solid_material():
    m = new_material("M_Solid")
    col = expr(m, unreal.MaterialExpressionVectorParameter, -500, -200,
               parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1))
    rough = expr(m, unreal.MaterialExpressionScalarParameter, -500, 0, parameter_name="Roughness", default_value=0.7)
    spec = expr(m, unreal.MaterialExpressionScalarParameter, -500, 150, parameter_name="Specular", default_value=0.3)
    MEL.connect_material_property(col, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", MP.MP_SPECULAR)
    MEL.recompile_material(m)
    return m


def import_texture(path, dest):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", path)
    t.set_editor_property("destination_path", dest)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    name = os.path.splitext(os.path.basename(path))[0]
    return EAL.load_asset(dest + "/" + name)


def make_face_material(tex):
    m = new_material("M_Face")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    # UV = TexCoord * UVScale + UVOffset  (UVScale -1 flips an axis if the plane's UVs come out mirrored)
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1100, 0)
    sc = expr(m, unreal.MaterialExpressionVectorParameter, -1100, 120, parameter_name="UVScale",
              default_value=unreal.LinearColor(1, 1, 0, 0))
    scm = expr(m, unreal.MaterialExpressionComponentMask, -900, 120, r=True, g=True, b=False, a=False)
    con(sc, "", scm, "")
    of = expr(m, unreal.MaterialExpressionVectorParameter, -1100, 260, parameter_name="UVOffset",
              default_value=unreal.LinearColor(0, 0, 0, 0))
    ofm = expr(m, unreal.MaterialExpressionComponentMask, -900, 260, r=True, g=True, b=False, a=False)
    con(of, "", ofm, "")
    mul = expr(m, unreal.MaterialExpressionMultiply, -750, 0)
    con(uv, "", mul, "A")
    con(scm, "", mul, "B")
    rot = expr(m, unreal.MaterialExpressionAdd, -600, 0)
    con(mul, "", rot, "A")
    con(ofm, "", rot, "B")
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0, parameter_name="Face", texture=tex)
    con(rot, "", t, "UVs", [("", "Coordinates")])
    MEL.connect_material_property(t, "RGB", MP.MP_BASE_COLOR)
    MEL.connect_material_property(t, "A", MP.MP_OPACITY_MASK)
    r = expr(m, unreal.MaterialExpressionConstant, -400, 250, r=0.55)
    MEL.connect_material_property(r, "", MP.MP_ROUGHNESS)
    MEL.recompile_material(m)
    return m


def make_snow_card_material(tex):
    """Translucent unlit layer: flakes sampled in screen space (orientation-proof), panned downward over time."""
    m = new_material("M_SnowCard")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    sp = expr(m, unreal.MaterialExpressionScreenPosition, -1300, 0)
    til = expr(m, unreal.MaterialExpressionVectorParameter, -1300, 150, parameter_name="Tiling",
               default_value=unreal.LinearColor(1.7, 3.0, 0, 0))
    tilm = expr(m, unreal.MaterialExpressionComponentMask, -1100, 150, r=True, g=True, b=False, a=False)
    con(til, "", tilm, "")
    mul = expr(m, unreal.MaterialExpressionMultiply, -900, 0)
    con(sp, "ViewportUV", mul, "A", [("", "A")])
    con(tilm, "", mul, "B")
    tm = expr(m, unreal.MaterialExpressionTime, -1300, 350)
    pan = expr(m, unreal.MaterialExpressionVectorParameter, -1300, 450, parameter_name="Pan",
               default_value=unreal.LinearColor(0.03, -0.35, 0, 0))
    panm = expr(m, unreal.MaterialExpressionComponentMask, -1100, 450, r=True, g=True, b=False, a=False)
    con(pan, "", panm, "")
    mul2 = expr(m, unreal.MaterialExpressionMultiply, -900, 350)
    con(tm, "", mul2, "A")
    con(panm, "", mul2, "B")
    add = expr(m, unreal.MaterialExpressionAdd, -700, 100)
    con(mul, "", add, "A")
    con(mul2, "", add, "B")
    t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -450, 100, parameter_name="Flakes", texture=tex)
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


_mi_cache = {}


def mi(parent, name, vectors=None, scalars=None):
    key = name
    if key in _mi_cache:
        return _mi_cache[key]
    inst = AT.create_asset(name, PKG + "/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(inst, parent)
    for k, v in (vectors or {}).items():
        MEL.set_material_instance_vector_parameter_value(inst, k, v)
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(inst, k, v)
    MEL.update_material_instance(inst)
    _mi_cache[key] = inst
    return inst


def color_mi(solid, hexs, rough=0.7):
    return mi(solid, "MI_%s_r%d" % (hexs, int(rough * 100)), {"Color": srgb(hexs)}, {"Roughness": rough})


MESH = {}


def mesh(n):
    if n not in MESH:
        MESH[n] = EAL.load_asset("/Engine/BasicShapes/%s.%s" % (n, n))
    return MESH[n]


def block(shape, loc, size_cm, mat, rot=(0, 0, 0), label=None, shadows=True):
    """Spawn a basic shape. size_cm = (x, y, z) extents in cm (basic shapes are 100 cm)."""
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc),
                                   unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh(shape))
    if mat:
        c.set_material(0, mat)
    c.set_editor_property("cast_shadow", shadows)
    a.set_actor_scale3d(unreal.Vector(size_cm[0] / 100.0, size_cm[1] / 100.0, size_cm[2] / 100.0))
    if label:
        a.set_actor_label(label)
    return a


def empty(loc, label):
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(0, 0, 0))
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    a.set_actor_label(label)
    return a


def attach(child, parent):
    child.attach_to_actor(parent, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, False)


def setp(obj, name, value):
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception as e:
        R["errors"].append("set %s: %s" % (name, e))
        return False


# ---------------------------------------------------------------- scene
def build_environment(solid):
    snow = color_mi(solid, "eef3fa", 0.85)
    rockm = color_mi(solid, "4a4d55", 0.9)
    pine = color_mi(solid, "1f3a2c", 0.9)
    bark = color_mi(solid, "4a3222", 0.9)

    block("Plane", (0, 0, 0), (4000000, 4000000, 100), snow, label="SnowGround")
    # snow drifts around the character
    for i, (x, y, sx, sy, sz) in enumerate([(300, -500, 900, 500, 120), (700, 450, 1200, 700, 160),
                                             (-150, 650, 600, 400, 90), (1400, -200, 1500, 900, 220)]):
        block("Sphere", (x, y, -sz * 0.25), (sx, sy, sz), snow, label="Drift%d" % i)
    # distant mountains (aerial perspective from SkyAtmosphere + fog gives the haze)
    for i, (x, y, s, h) in enumerate([(45000, -25000, 45000, 30000), (55000, 7000, 60000, 40000), (47000, 35000, 40000, 25000),
                                       (70000, -55000, 70000, 45000), (80000, 45000, 75000, 50000)]):
        block("Cone", (x, y, h / 2.0 - 300), (s, s, h), snow, label="Mountain%d" % i)
    # pines
    import random
    rnd = random.Random(3)
    for i in range(14):
        x = rnd.uniform(900, 3500)
        y = rnd.uniform(-1800, 1800)
        if abs(y) < 350 and x < 1500:
            continue
        s = rnd.uniform(0.8, 1.6)
        block("Cylinder", (x, y, 60 * s), (35 * s, 35 * s, 120 * s), bark, label="PineTrunk%d" % i)
        for k, (w, z, hh) in enumerate([(260, 220, 260), (200, 360, 220), (130, 480, 180)]):
            block("Cone", (x, y, z * s), (w * s, w * s, hh * s), pine, label="Pine%d_%d" % (i, k))
            block("Cone", (x, y, z * s + hh * s * 0.33), (w * s * 0.55, w * s * 0.55, hh * s * 0.45), snow,
                  label="PineSnow%d_%d" % (i, k))
    for i in range(5):
        x, y = rnd.uniform(400, 2500), rnd.uniform(-1500, 1500)
        block("Sphere", (x, y, 20), (rnd.uniform(80, 200), rnd.uniform(80, 200), rnd.uniform(60, 120)), rockm,
              label="Rock%d" % i)


def build_lighting():
    sun = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500),
                                     unreal.Rotator(roll=0, pitch=-18, yaw=40))
    sun.set_actor_label("Sun")
    lc = sun.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "atmosphere_sun_light", True)
    setp(lc, "intensity", 8.0)
    setp(lc, "light_color", unreal.Color(r=255, g=236, b=214, a=255))
    EAS.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)).set_actor_label("SkyAtmosphere")
    sky = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), unreal.Rotator(0, 0, 0))
    sky.set_actor_label("SkyLight")
    sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(sky.light_component, "real_time_capture", True)
    try:
        EAS.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)).set_actor_label("Clouds")
    except Exception as e:
        R["errors"].append("clouds: %s" % e)
    fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    fog.set_actor_label("HeightFog")
    fc = fog.component
    setp(fc, "fog_density", 0.035)
    setp(fc, "fog_height_falloff", 0.12)
    try:
        fc.set_volumetric_fog(True)
    except Exception:
        setp(fc, "enable_volumetric_fog", True)
    setp(fc, "volumetric_fog_extinction_scale", 1.5)
    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    ppv.set_actor_label("PostProcess")
    setp(ppv, "unbound", True)
    s = ppv.get_editor_property("settings")
    for k, v in [("auto_exposure_bias", 1.0), ("bloom_intensity", 0.6), ("vignette_intensity", 0.55),
                 ("film_grain_intensity", 0.12), ("color_saturation", unreal.Vector4(0.9, 0.95, 1.05, 0.92))]:
        try:
            s.set_editor_property("override_" + k, True)
            s.set_editor_property(k, v)
        except Exception as e:
            R["errors"].append("pp %s: %s" % (k, e))
    ppv.set_editor_property("settings", s)


def build_character(solid, face_mat):
    """Blocky R6-style avatar facing -X (toward the camera). Returns dict of animatable actors."""
    S = 28.0
    skin = color_mi(solid, "f2c49a", 0.6)
    jacket = color_mi(solid, "2f5fa8", 0.75)
    pants = color_mi(solid, "2b2b33", 0.8)
    hat = color_mi(solid, "23232a", 0.9)
    hair = color_mi(solid, "3a2418", 0.8)
    root = empty((0, 0, 0), "Me_Root")
    parts = []
    for side in (-1, 1):
        parts.append(block("Cube", (0, side * S / 2, S), (S, S * 0.98, 2 * S), pants, label="Me_Leg%d" % side))
    parts.append(block("Cube", (0, 0, 3 * S), (S, 2 * S, 2 * S), jacket, label="Me_Torso"))
    arms = {}
    for side in (-1, 1):
        piv = empty((0, side * 1.5 * S, 4 * S - 4), "Me_Shoulder%d" % side)
        attach(piv, root)
        arm = block("Cube", (0, side * 1.5 * S, 3 * S), (S * 0.98, S * 0.98, 2 * S), jacket, label="Me_Arm%d" % side)
        hand = block("Cube", (0, side * 1.5 * S, 2 * S + 6), (S * 1.0, S * 1.0, 12), skin, label="Me_Hand%d" % side)
        attach(arm, piv)
        attach(hand, piv)
        arms[side] = piv
    neck = empty((0, 0, 4 * S), "Me_Neck")
    attach(neck, root)
    hs = 1.25 * S
    head = block("Cube", (0, 0, 4 * S + hs / 2 + 1), (hs, hs, hs), skin, label="Me_Head")
    face = block("Plane", (-hs / 2 - 0.4, 0, 4 * S + hs / 2 + 1), (hs * 0.95, hs * 0.95, 100), face_mat,
                 rot=(0, 90, 0), label="Me_Face", shadows=False)
    beanie = block("Cube", (2, 0, 4 * S + hs + 6), (hs * 1.08, hs * 1.08, 16), hat, label="Me_Beanie")
    fringe = block("Cube", (-hs / 2 + 2, 0, 4 * S + hs - 2), (6, hs * 1.02, 8), hair, label="Me_Hair")
    for a in (head, face, beanie, fringe):
        attach(a, neck)
    for a in parts:
        attach(a, root)
    return {"root": root, "neck": neck, "arm_r": arms[1], "arm_l": arms[-1], "head": head}


def build_camera(focus_actor):
    cam = EAS.spawn_actor_from_class(unreal.CineCameraActor, unreal.Vector(-520, 150, 150), unreal.Rotator(0, 0, 0))
    cam.set_actor_label("ShotCam")
    cc = cam.get_cine_camera_component()
    fb = cc.get_editor_property("filmback")
    fb.set_editor_property("sensor_width", 18.0)
    fb.set_editor_property("sensor_height", 32.0)
    cc.set_editor_property("filmback", fb)
    setp(cc, "current_focal_length", 22.0)
    setp(cc, "current_aperture", 2.0)
    try:
        fs = cc.get_editor_property("focus_settings")
        fs.set_editor_property("focus_method", unreal.CameraFocusMethod.TRACKING)
        tfs = fs.get_editor_property("tracking_focus_settings")
        tfs.set_editor_property("actor_to_track", focus_actor)
        fs.set_editor_property("tracking_focus_settings", tfs)
        cc.set_editor_property("focus_settings", fs)
    except Exception as e:
        R["errors"].append("focus tracking: %s" % e)
    return cam


def build_snow_cards(cam, mat):
    """Four screen-filling flake layers at different depths (near layers big+fast, far ones small+slow)."""
    layers = [(110, 1.0, 1.0, 0.75), (260, 1.8, 0.75, 0.8), (600, 3.0, 0.55, 0.75), (1600, 5.0, 0.38, 0.65)]
    cl = cam.get_actor_location()
    cr = cam.get_actor_rotation()
    fwd = unreal.MathLibrary.get_forward_vector(cr)
    for i, (d, til, speed, op) in enumerate(layers):
        inst = mi(mat, "MI_SnowLayer%d" % i,
                  {"Tiling": unreal.LinearColor(til, til * H / W, 0, 0),
                   "Pan": unreal.LinearColor(0.02 * (1 if i % 2 else -1), -speed * 0.55, 0, 0)},
                  {"Opacity": op})
        size = d * 4.0  # oversized: UVs are screen-space so size only needs to cover the frame
        loc = cl + fwd * d
        card = block("Plane", (loc.x, loc.y, loc.z), (size, size, 100), inst,
                     rot=(cr.roll, cr.pitch + 90, cr.yaw), label="SnowLayer%d" % i, shadows=False)
        attach(card, cam)


# ---------------------------------------------------------------- sequence
def channels(section):
    for fn in ("get_all_channels", "get_channels"):
        f = getattr(section, fn, None)
        if f:
            try:
                return f()
            except TypeError:
                pass
    raise RuntimeError("no channel accessor")


def key_transform(seq, actor, keys):
    """keys: [(frame, (x,y,z), (roll,pitch,yaw))] in the actor's parent space."""
    b = seq.add_possessable(actor)
    tr = b.add_track(unreal.MovieScene3DTransformTrack)
    sec = tr.add_section()
    sec.set_range(0, NFR)
    ch = channels(sec)
    for f, l, r in keys:
        for i, v in enumerate([l[0], l[1], l[2], r[0], r[1], r[2], 1.0, 1.0, 1.0]):
            ch[i].add_key(unreal.FrameNumber(int(f)), float(v))
    return b


def look_rot(src, dst):
    r = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*src), unreal.Vector(*dst))
    return (0.0, r.pitch, r.yaw)


def build_sequence(rig, cam):
    seq = AT.create_asset("SEQ_SnowTest", PKG, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(FPS, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(NFR)
    # camera: slow push-in + slight arc toward the face
    tgt = (0, 0, 128)
    c0, c1 = (-560, 170, 150), (-330, 70, 138)
    cb = key_transform(seq, cam, [(0, c0, look_rot(c0, tgt)), (NFR, c1, look_rot(c1, tgt))])
    # character: breathing bob + small turn toward camera
    key_transform(seq, rig["root"], [(f, (0, 0, 1.5 * math.sin(f / FPS * 2 * math.pi * 0.6)), (0, 0, -18 + 18 * min(1, f / 90.0)))
                                     for f in range(0, NFR + 1, 15)])
    # head: look around (worried), then settle on camera
    key_transform(seq, rig["neck"], [(0, (0, 0, 112), (0, -4, 25)), (50, (0, 0, 112), (0, -6, 25)),
                                     (80, (0, 0, 112), (0, 2, -8)), (NFR, (0, 0, 112), (0, 0, 0))])
    # right arm waves from frame 70
    wave = [(0, 0), (70, 0), (85, -150), (100, -125), (115, -155), (130, -125), (145, -150), (NFR, -145)]
    key_transform(seq, rig["arm_r"], [(f, (0, 42, 108), (roll, 0, 0)) for f, roll in wave])
    # camera cut
    try:
        cut = seq.add_track(unreal.MovieSceneCameraCutTrack)
    except Exception:
        cut = seq.add_master_track(unreal.MovieSceneCameraCutTrack)
    cs = cut.add_section()
    cs.set_range(0, NFR)
    try:
        bid = unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, cb)
    except Exception:
        bid = seq.get_binding_id(cb)
    cs.set_camera_binding_id(bid)
    return seq


# ---------------------------------------------------------------- render
def render():
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    q.delete_all_jobs()
    job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.set_editor_property("job_name", "step1_snowtest")
    job.set_editor_property("sequence", unreal.SoftObjectPath(SEQ + ".SEQ_SnowTest"))
    job.set_editor_property("map", unreal.SoftObjectPath(LEVEL + ".L_SnowTest"))
    cfg = job.get_configuration()
    out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    dp = unreal.DirectoryPath()
    dp.set_editor_property("path", OUT.replace("\\", "/"))
    out.set_editor_property("output_directory", dp)
    out.set_editor_property("output_resolution", unreal.IntPoint(W, H))
    out.set_editor_property("file_name_format", "snowtest.{frame_number}")
    out.set_editor_property("zero_pad_frame_numbers", 4)
    setp(out, "use_custom_frame_rate", True)
    setp(out, "output_frame_rate", unreal.FrameRate(FPS, 1))
    setp(out, "override_existing_output", True)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    setp(aa, "spatial_sample_count", 1)
    setp(aa, "temporal_sample_count", 1)
    setp(aa, "engine_warm_up_count", 60)
    setp(aa, "render_warm_up_count", 32)
    try:
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
    except Exception as e:
        R["errors"].append("game override: %s" % e)

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".png"):
            os.remove(os.path.join(OUT, f))
    R["t_render_start"] = time.time()
    log("render: MRQ PIE executor, %dx%d @ %d fps, %d frames -> %s" % (W, H, FPS, NFR, OUT))

    def on_finished(executor, success):
        dt = time.time() - R["t_render_start"]
        n = len([f for f in os.listdir(OUT) if f.endswith(".png")])
        R.update(render_success=bool(success), render_seconds=round(dt, 1), frames=n,
                 seconds_per_frame=round(dt / max(n, 1), 2),
                 est_minutes_for_120s_video=round(dt / max(n, 1) * 120 * FPS / 60.0, 1),
                 total_seconds=round(time.time() - T0, 1))
        log("RENDER_DONE success=%s frames=%d in %.1fs (%.2f s/frame)" % (success, n, dt, dt / max(n, 1)))
        quit_editor()

    def on_error(executor, pipeline, is_fatal, error_text):
        fail("MRQ error (fatal=%s): %s" % (is_fatal, error_text))

    ex = sub.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
    ex.on_executor_finished_delegate.add_callable_unique(on_finished)
    ex.on_executor_errored_delegate.add_callable_unique(on_error)
    KEEP.extend([ex, on_finished, on_error])


# ---------------------------------------------------------------- main
def build():
    if EAL.does_directory_exist(PKG):
        EAL.delete_directory(PKG)
    LES.new_level(LEVEL)
    log("new level " + LEVEL)
    solid = make_solid_material()
    face_tex = import_texture(os.path.join(ASSETS, "faces", "worried.png"), PKG + "/Faces")
    import_texture(os.path.join(ASSETS, "faces", "determined.png"), PKG + "/Faces")
    flakes = import_texture(os.path.join(ASSETS, "snowflakes.png"), PKG + "/Tex")
    face_mat = make_face_material(face_tex)
    snow_mat = make_snow_card_material(flakes)
    log("materials ok")
    build_environment(solid)
    build_lighting()
    rig = build_character(solid, face_mat)
    cam = build_camera(rig["head"])
    build_snow_cards(cam, snow_mat)
    log("scene ok")
    build_sequence(rig, cam)
    log("sequence ok")
    LES.save_current_level()
    EAL.save_directory(PKG, only_if_is_dirty=False, recursive=True)
    R["build_seconds"] = round(time.time() - T0, 1)
    log("saved")


def main():
    try:
        probe()
        if not preflight():
            return quit_editor()
        if not R["has_mrq"]:
            fail("MoviePipelineQueueSubsystem missing (Movie Render Queue plugin not enabled)")
            return quit_editor()
        if MODE == "build":
            build()
        else:
            LES.load_level(LEVEL)
            log("loaded " + LEVEL)
        render()
    except Exception:
        fail(traceback.format_exc())
        quit_editor()


main()
