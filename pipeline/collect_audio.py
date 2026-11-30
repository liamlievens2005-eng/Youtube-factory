"""usage: python3 collect_audio.py WORK PATH0 PATH1 ...  (Speko wav paths, in shot order)
Copies them to WORK/audio/r{i}.wav and sanity-checks durations against word counts."""
import re, sys, shutil, os, wave, json
work, paths = sys.argv[1], sys.argv[2:]
story = json.load(open(f"{work}/story.json"))
n = len(story["shots"])
if len(paths) != n: sys.exit(f"AUDIO_COUNT_MISMATCH got {len(paths)} need {n}")
os.makedirs(f"{work}/audio", exist_ok=True)
bad = []
for i, p in enumerate(paths):
    dst = f"{work}/audio/r{i}.wav"; shutil.copy(p, dst)
    with wave.open(dst) as w: d = w.getnframes() / w.getframerate()
    words = len(re.sub(r"\[[^\]]*\]\s*", "", story["shots"][i]["text"]).split())
    rate = words / max(d, 0.1)
    flag = "" if 1.2 <= rate <= 4.5 else "  <-- CHECK (order or content may be wrong)"
    if flag: bad.append(i)
    print(f"{i:2d} {d:5.2f}s {words:2d} words{flag}")
print("COLLECT_OK" if not bad else f"COLLECT_WARN {bad}")
