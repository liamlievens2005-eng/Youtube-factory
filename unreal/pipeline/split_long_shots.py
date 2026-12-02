"""Split shots longer than MAXD into two camera setups (reference cuts every ~2.2 s). Rewrites story.json + timing.json."""
import json, copy, sys
MAXD = 3.3
st, tm = json.load(open("story.json")), json.load(open("timing.json"))
S, sc, T = st["shots"], tm["scenes"], tm["total"]
out, scenes = [], []
for i, sh in enumerate(S):
    s0 = sc[i]["s"]; s1 = sc[i + 1]["s"] if i + 1 < len(S) else T
    out.append(sh); scenes.append(dict(sc[i]))
    if s1 - s0 <= MAXD:
        continue
    mid = (s0 + s1) / 2
    b = copy.deepcopy(sh); b.pop("speaker", None) if False else None
    for c in b["chars"]:   # walkers/runners continue from halfway
        if c.get("to"):
            c["x"], c["y"] = (c["x"] + c["to"][0]) / 2, (c["y"] + c["to"][1]) / 2
    for p in b.get("props", []):   # kites keep climbing from halfway
        if p.get("rise"):
            p["z"] += p["rise"] / 2; p["rise"] /= 2
            if "hand" in p: p.pop("hand")
        if p.get("fall"):
            p["z"] -= p["fall"] / 2; p["fall"] /= 2
    cam = sh["camera"]; k = cam.get("shot")
    main = (sh.get("speaker") if sh.get("speaker") in [c["id"] for c in sh["chars"]] else (sh["chars"][0]["id"] if sh["chars"] else None))
    if k in ("closeup", "extreme_closeup", "ots"):
        b["camera"] = {"shot": "medium", "move": "push", "angle": -cam.get("angle", 8) or -10, "focus": [sh["chars"][0]["x"], sh["chars"][0]["y"]]}
    elif main and not any(c.get("to") for c in b["chars"] if c["id"] == main):
        b["camera"] = {"shot": "closeup", "on": main, "move": "push", "angle": 10}
    elif main:
        b["camera"] = {"shot": "track_front", "on": main}
    else:
        b["camera"] = dict(cam, angle=cam.get("angle", 0) + 35, move="push")
    b["fx"] = [f for f in b.get("fx", []) if f in ("leaves",)]
    b.pop("mood", None)
    out.append(b)
    scenes[-1]["e"] = mid
    scenes.append({"s": mid, "e": s1, "i": len(out) - 1})
    print("split", i, round(s1 - s0, 2), "->", b["camera"])
for j, s in enumerate(scenes): s["i"] = j
st["shots"], tm["scenes"] = out, scenes
json.dump(st, open("story.json", "w"), indent=1); json.dump(tm, open("timing.json", "w"))
print(len(S), "->", len(out))
