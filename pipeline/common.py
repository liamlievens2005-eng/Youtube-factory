import json, os
FPS = 30
def load(work):
    story = json.load(open(os.path.join(work, "story.json")))
    tpath = os.path.join(work, "timing.json")
    timing = json.load(open(tpath)) if os.path.exists(tpath) else None
    return story, timing
def frame_range(timing, i):
    S = timing["scenes"]; n = len(S)
    f0 = 0 if i == 0 else round(S[i]["s"] * FPS)
    f1 = round(timing["total"] * FPS) if i == n - 1 else round(S[i + 1]["s"] * FPS)
    return f0, f1
