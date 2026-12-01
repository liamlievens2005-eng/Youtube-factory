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
    fx, fy = c.get("focus", [0, 0])[:2]
    if kind in ("insert", "pov"):
        return setup_special_camera(c, kind, nf, chars, spec)
    focus_char = c.get("on")
    if focus_char and focus_char in chars:
        o = chars[focus_char]
        fx, fy = o.root.location.x, o.root.location.y
        tz = tz * o.root.scale.x if kind in ("closeup", "extreme_closeup") else tz
    if spec.get("set") in ("room", "school", "store", "mansion", "cabin"):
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
    elif move == "snap": d0 = dist * 1.6
    elif move == "hold": pass
    else: d1 = dist * 0.96
    cam, tgt = camera(cam_pos(f0, d0, h0, y0), (f0[0], f0[1], tz), lens)
    fstop = {"extreme_closeup": 0.4, "closeup": 0.45, "medium": 0.7, "low": 0.9}.get(kind)   # wide enough that a face leaning/shaking stays sharp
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
    if move == "snap":   # fast punch-in over 6 frames, then a slow creep
        kf(cam, "location", min(nf, 7), cam_pos(f0, dist, h0, y0))
        kf(cam, "location", nf, cam_pos(f1, dist * 0.92, h1, y1))
    tilt = c.get("dutch", 0)
    if tilt:   # dutch angle: camera up-vector follows the (tilted) target's Z axis
        cam.constraints[0].use_target_z = True
        tgt.rotation_euler = (0, math.radians(tilt), 0)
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

def setup_special_camera(c, kind, nf, chars, spec):
    """insert: object close-up. focus [x, y, z], dist (default 3.2), angle, lens 50, very shallow focus.
    pov: first-person view. from [x, y, z] (eye position, z~4.6) or on=<char id> (looks out of their eyes),
    to [x, y, z] = what they look at. Handheld sway; moves push/pull/pan/hold work as usual."""
    move = c.get("move", "push")
    if kind == "insert":
        f = c.get("focus", [0, 0, 2]); f = list(f) + [2.0] * (3 - len(f))
        d = float(c.get("dist", 3.2)); a = math.radians(c.get("angle", 0)); el = float(c.get("height", 0.6))
        frm = (f[0] + math.sin(a) * d, f[1] - math.cos(a) * d, f[2] + el); to = tuple(f); lens = c.get("lens", 35); fst = 0.35
    else:
        to = c.get("to", [0, 12, 4.4]); to = list(to) + [4.4] * (3 - len(to))
        if c.get("on") in chars:
            o = chars[c["on"]]; p = o.root.location; s_ = o.root.scale.x
            frm = (p.x, p.y, 4.7 * s_)
            for ob in o.root.children_recursive: ob.hide_render = True
        else:
            frm = c.get("from", [0, -2, 4.6]); frm = list(frm) + [4.6] * (3 - len(frm))
        lens = c.get("lens", 24); fst = 1.2; to = tuple(to)
    vx, vy, vz = to[0] - frm[0], to[1] - frm[1], to[2] - frm[2]
    k0, k1 = 0.0, 0.0
    if move == "push": k1 = 0.28
    elif move == "pull": k0 = 0.28
    elif move == "snap": k0 = -0.6
    p0 = (frm[0] + vx * k0, frm[1] + vy * k0, frm[2] + vz * k0); p1 = (frm[0] + vx * k1, frm[1] + vy * k1, frm[2] + vz * k1)
    t0 = to; t1 = to
    if move == "pan":
        side = (vy, -vx); n_ = math.hypot(*side) or 1; side = (side[0] / n_ * 2.5, side[1] / n_ * 2.5)
        t0 = (to[0] - side[0], to[1] - side[1], to[2]); t1 = (to[0] + side[0], to[1] + side[1], to[2])
    cam, tgt = camera(p0, t0, lens)
    kf(cam, "location", 1, p0); kf(tgt, "location", 1, t0)
    if move == "snap": kf(cam, "location", min(nf, 7), frm)
    kf(cam, "location", nf, p1); kf(tgt, "location", nf, t1)
    if c.get("dof", True):
        cam.data.dof.use_dof = True; cam.data.dof.focus_object = tgt; cam.data.dof.aperture_fstop = fst
    if kind == "pov" or "shake" in spec.get("fx", []):
        r = random.Random(5); amp = 0.05 if kind == "pov" else 0.15
        for f_ in range(1, nf + 1, 6 if kind == "pov" else 2):
            cam.delta_location = (r.uniform(-amp, amp), 0, r.uniform(-amp, amp)); cam.keyframe_insert("delta_location", frame=f_)
    tilt = c.get("dutch", 0)
    if tilt:
        cam.constraints[0].use_target_z = True; tgt.rotation_euler = (0, math.radians(tilt), 0)
    if c.get("fill", True):
        fl = sun((0, 0, 0), float(c.get("fill_strength", 0.8)), "fff3e6", angle=0.5); fl.data.use_shadow = False
        tc = fl.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"; fl.parent = cam
    return cam

ACTIONS = {"walk", "run", "wave", "point", "arms_up", "scared", "sit", "look", "jump", "fall", "idle", "sad", "cry", "cheer",
           "shocked", "facepalm", "shrug", "nervous", "angry", "think", "laugh", "hug", "talk"}

def _do_action(c, act, f0, f1, nf, k):
    if act in ("walk", "run"): c.walk_cycle(f0, f1, 12 if act == "run" else 16, 0.7, act == "run")
    elif act == "wave": c.wave(f0, f1)
    elif act == "point": c.point(f0); c.idle(f0, f1, k)
    elif act == "arms_up": c.arms_up(f0)
    elif act == "scared": c.scared(f0, f1)
    elif act == "sit": c.sit(f0)
    elif act == "look": c.look(f0, f1)
    elif act == "jump": c.jump(f0, min(f1, f0 + 24))
    elif act == "fall": c.fall(f0, min(f1, f0 + 10))
    elif act == "talk": c.talk_gesture(f0, f1); c.idle(f0, f1, k)
    elif act in ("sad", "cry", "cheer", "shocked", "facepalm", "shrug", "nervous", "angry", "think", "laugh", "hug"):
        getattr(c, act)(f0, f1)
    else: c.idle(f0, f1, k)

def place_chars(spec, cast, nf, shot):
    """chars[i]: id, x, y, z, turn | look_at (other char id), scale, face, face_to + face_at (0-1), talk (true or [from,to]),
    action: name | "name@0.4" | list of those (each runs from its start fraction to the next one's)."""
    chars = {}; specs = spec.get("chars", [])
    for k, ch in enumerate(specs):
        if spec.get("speaker") and ch.get("id") == spec["speaker"] and "talk" not in ch: ch = dict(ch, talk=True)
        outfit = {kk: vv for kk, vv in cast.get(ch["id"], {}).items() if kk != "voice"}
        outfit.update(ch.get("outfit", {}))
        x, y = ch.get("x", 0), ch.get("y", 0)
        to = ch.get("to")
        c = Char((0, 0, ch.get("z", 0)), 0, outfit, ch.get("face", "smile"), 1.0, ch.get("glow", "7ffcff"))
        turn = ch.get("turn")
        rot = math.radians(turn) if turn is not None else (math.atan2(to[0] - x, -(to[1] - y)) if to else 0)
        c.root.location = (x, y, ch.get("z", 0)); c.root.rotation_euler = (0, 0, rot); c.root.scale = (ch.get("scale", 1),) * 3
        c._spec = ch
        if to:
            kf(c.root, "location", 1, (x, y, ch.get("z", 0)))
            kf(c.root, "location", nf, (to[0], to[1], ch.get("z", 0)))
            for fc in c.root.animation_data.action.fcurves:
                for p in fc.keyframe_points: p.interpolation = "LINEAR"
        acts = ch.get("action", "idle")
        if isinstance(acts, str): acts = [acts]
        parsed = []
        for a_ in acts:
            name, _, frac = a_.partition("@")
            parsed.append((name, float(frac) if frac else (0.0 if not parsed else None)))
        n = len(parsed)
        for i_, (name, frac) in enumerate(parsed):
            if frac is None: frac = i_ / n
            parsed[i_] = (name, frac)
        for i_, (name, frac) in enumerate(parsed):
            f0 = max(1, int(frac * nf) + 1); f1 = nf if i_ == n - 1 else max(f0 + 1, int(parsed[i_ + 1][1] * nf))
            _do_action(c, name, f0, f1, nf, k)
        if ch.get("talk") and "talk" not in [p_[0] for p_ in parsed] and not to:
            t = ch["talk"] if isinstance(ch["talk"], list) else [0.05, 0.92]
            c.talk_gesture(int(t[0] * nf) + 1, int(t[1] * nf))
        c.animate_face(nf, ch.get("face", "smile"), ch.get("face_to"), ch.get("face_at", 0.5),
                       ch.get("talk"), ch.get("blink", True), seed=k * 17 + nf)
        key = ch["id"] if ch["id"] not in chars else ch["id"] + str(k)
        chars[key] = c
    for key, c in chars.items():   # turn towards another character
        tgt = c._spec.get("look_at")
        if tgt and tgt in chars and not c._spec.get("to"):
            o = chars[tgt].root.location; p = c.root.location
            ang = math.atan2(o.x - p.x, -(o.y - p.y))
            # "cheat to camera": face the partner ~55% of the way, so the audience still sees the face
            if ang > math.pi: ang -= 2 * math.pi
            c.root.rotation_euler = (0, 0, ang * float(c._spec.get("cheat", 0.55)))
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
    if "fog" in f:
        mist(spec.get("fog_color", "aab4c4"), 4, 60, 0.85, "LINEAR")
    if "haze" in f:
        mist(spec.get("fog_color", "c8d6e8"), 25, 200, 0.5)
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
