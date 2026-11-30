"""Blender entry point: render one shot of a story.
usage: blender -b --python shot.py -- story.json SHOT_INDEX NFRAMES OUTDIR [frame,frame,...]"""
import bpy, sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib3d import *
import props as P
import sets as S

SHOTS = {  # dist, height, lens, target z
    "wide": (21, 8, 26, 3.2), "medium": (15, 5.5, 32, 3.6), "closeup": (7.5, 5.0, 40, 4.7),
    "low": (12, 1.4, 26, 4.2), "high": (13, 17, 30, 1.0), "extreme_closeup": (4.5, 4.8, 45, 4.7),
}

def cam_pos(focus, dist, height, yaw_deg):
    a = math.radians(yaw_deg)
    return (focus[0] + math.sin(a) * dist, focus[1] - math.cos(a) * dist, height)

def setup_camera(spec, nf, chars, shot):
    c = spec.get("camera", {})
    kind = c.get("shot", "medium")
    dist, h, lens, tz = SHOTS.get(kind, SHOTS["medium"])
    fx, fy = c.get("focus", [0, 0])
    focus_char = c.get("on")
    if focus_char and focus_char in chars:
        o = chars[focus_char]
        fx, fy = o.root.location.x, o.root.location.y
        tz = tz * o.root.scale.x if kind in ("closeup", "extreme_closeup") else tz
    if spec.get("set") in ("room", "school", "store", "mansion"):
        if kind == "wide": dist, h, lens = 13, 7, 20
        dist = min(dist, 13); h = min(h, 9)
    yaw = c.get("angle", 0)
    move = c.get("move", "push")
    d0 = d1 = dist; y0 = y1 = yaw; h0 = h1 = h; f0 = [fx, fy]; f1 = [fx, fy]
    if move == "push": d1 = dist * 0.72
    elif move == "pull": d0 = dist * 0.72
    elif move == "orbit": y0, y1 = yaw - 18, yaw + 18
    elif move == "pan": f0 = [fx - 3, fy]; f1 = [fx + 3, fy]
    elif move == "rise": h1 = h + 5
    elif move == "drop": h0 = h + 6
    else: d1 = dist * 0.96
    cam, tgt = camera(cam_pos(f0, d0, h0, y0), (f0[0], f0[1], tz), lens)
    fstop = {"extreme_closeup": 0.12, "closeup": 0.2, "medium": 0.6, "low": 0.8}.get(kind)
    if fstop and c.get("dof", True):
        cam.data.dof.use_dof = True; cam.data.dof.focus_object = tgt; cam.data.dof.aperture_fstop = fstop
    # soft key/fill light from the camera side so faces read clearly (machinima look)
    if c.get("fill", True):
        fl = sun((0, 0, 0), float(c.get("fill_strength", 1.1)), "fff3e6", angle=0.5)
        fl.data.use_shadow = False
        tc = fl.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
        fl.parent = cam
    kf(cam, "location", 1, cam_pos(f0, d0, h0, y0)); kf(cam, "location", nf, cam_pos(f1, d1, h1, y1))
    kf(tgt, "location", 1, (f0[0], f0[1], tz)); kf(tgt, "location", nf, (f1[0], f1[1], tz))
    if move == "track" and focus_char in chars:
        o = chars[focus_char]
        for f in range(1, nf + 1, 10):
            bpy.context.scene.frame_set(f)
            p = o.root.matrix_world.translation
            kf(tgt, "location", f, (p.x, p.y, tz)); kf(cam, "location", f, cam_pos((p.x, p.y), dist, h, yaw))
        bpy.context.scene.frame_set(1)
    if "shake" in spec.get("fx", []):
        r = random.Random(3)
        base = cam.location.copy()
        for f in range(1, nf + 1, 2):
            bpy.context.scene.frame_set(f)
            cam.delta_location = (r.uniform(-0.15, 0.15), 0, r.uniform(-0.15, 0.15)); cam.keyframe_insert("delta_location", frame=f)
        bpy.context.scene.frame_set(1)
    return cam

def place_chars(spec, cast, nf, shot):
    chars = {}
    for k, ch in enumerate(spec.get("chars", [])):
        outfit = dict(cast.get(ch["id"], {}))
        outfit.update(ch.get("outfit", {}))
        x, y = ch.get("x", 0), ch.get("y", 0)
        to = ch.get("to")
        turn = ch.get("turn")
        if turn is None:
            rot = math.atan2(to[0] - x, -(to[1] - y)) if to else 0
        else:
            rot = math.radians(turn)
        c = Char((0, 0, ch.get("z", 0)), 0, outfit, ch.get("face", "smile"), 1.0, ch.get("glow", "7ffcff"))
        c.root.location = (x, y, ch.get("z", 0)); c.root.rotation_euler = (0, 0, rot); c.root.scale = (ch.get("scale", 1),) * 3
        act = ch.get("action", "idle")
        if to:
            kf(c.root, "location", 1, (x, y, ch.get("z", 0)))
            kf(c.root, "location", nf, (to[0], to[1], ch.get("z", 0)))
            for fc in c.root.animation_data.action.fcurves:
                for p in fc.keyframe_points: p.interpolation = "LINEAR"
        if act in ("walk", "run"):
            c.walk_cycle(1, nf, 12 if act == "run" else 16, 0.7, act == "run")
        elif act == "wave": c.wave(1, nf)
        elif act == "point": c.point(1); c.idle(1, nf, k)
        elif act == "arms_up": c.arms_up(1)
        elif act == "scared": c.scared(1, nf)
        elif act == "sit": c.sit(1)
        elif act == "look": c.look(1, nf)
        elif act == "jump": c.jump(1, min(nf, 24))
        elif act == "fall": c.fall(max(1, nf // 3), max(2, nf // 3 + 10))
        else: c.idle(1, nf, k)
        chars[ch["id"] + ("" if ch["id"] not in chars else str(k))] = c
    return chars

def extra_props(spec):
    for p in spec.get("props", []):
        p = dict(p); t = p.pop("type")
        fn = getattr(P, t, None) or getattr(S, t, None)
        if fn:
            try:
                fn(**p)
            except Exception as e:
                print("PROP FAIL", t, e)

def fx(spec, nf):
    f = spec.get("fx", [])
    for kind in ("fireflies", "dust", "snow", "embers", "sparkles", "confetti"):
        if kind in f:
            P.particles(nf, kind, 60, (-12, 12, 1.5, 14), (0.5, 9), 7)   # only behind the stage: never in front of the lens
    if "dark" in f:
        for o in bpy.data.objects:
            if o.type == "LIGHT": o.data.energy *= 0.45
    if "red_alert" in f:
        l = point((0, 0, 9), 0, "ff2233", 4, shadow=False)
        for fr in range(1, nf + 1, 15):
            kf(l, "energy", fr, 4000 if (fr // 15) % 2 == 0 else 200, data=True)
    if "flash" in f:
        l = sun((0.6, 0.2, 0.3), 0, "e8eeff")
        for fr, e in ((1, 0), (8, 0), (10, 25), (13, 0), (16, 18), (20, 0)):
            if fr <= nf: kf(l, "energy", fr, e, data=True)
    if "fade_dark" in f:
        for o in list(bpy.data.objects):
            if o.type == "LIGHT":
                e = o.data.energy
                kf(o, "energy", 1, e, data=True); kf(o, "energy", nf, e * 0.15, data=True)

def main():
    import time; T0 = time.time()
    argv = sys.argv[sys.argv.index("--") + 1:]
    story = json.load(open(argv[0])); i = int(argv[1]); nf = int(argv[2]); out = argv[3]
    frames = argv[4] if len(argv) > 4 else None
    shot = story["shots"][i]
    sc = reset()
    S.build(shot.get("set", "town"), shot.get("time", "day"), shot.get("seed", i), nf, shot.get("variant"))
    extra_props(shot)
    chars = place_chars(shot, story.get("cast", {}), nf, shot)
    fx(shot, nf)
    setup_camera(shot, nf, chars, shot)
    sc.frame_start, sc.frame_end = 1, nf
    print(f"BUILD {time.time()-T0:.1f}s objects={len(bpy.data.objects)} lights={sum(1 for o in bpy.data.objects if o.type=='LIGHT')}")
    os.makedirs(out, exist_ok=True)
    if frames:
        for f in [int(x) for x in frames.split(",")]:
            t = time.time()
            sc.frame_set(f); sc.render.filepath = f"{out}/{f:04d}.jpg"
            bpy.ops.render.render(write_still=True)
            print(f"FRAME {f} {time.time()-t:.2f}s")
    else:
        sc.render.filepath = f"{out}/"
        bpy.ops.render.render(animation=True)

main()
