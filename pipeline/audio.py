"""usage: python3 audio.py WORK   (needs WORK/audio/r{i}.wav for every shot, i = 0..n-1)
Writes WORK/voice.wav and WORK/timing.json (word timings for captions, shot boundaries)."""
import subprocess, json, wave, re, sys, os
from common import load
work = sys.argv[1]
story, _ = load(work)
GAP = float(story.get("gap", 0.3)); t = 0.15; tempo = float(story.get("tempo", 1.0)); words = []; scenes = []; parts = []
for i, sh in enumerate(story["shots"]):
    raw = f"{work}/audio/r{i}.wav"; out = f"{work}/audio/s{i}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
                    f"silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,atempo={tempo},aresample=44100",
                    "-ac", "1", out], check=True)
    with wave.open(out) as w: d = w.getnframes() / w.getframerate()
    ws = re.sub(r"\[[^\]]*\]\s*", "", sh["text"]).split()
    wts = [len(re.sub(r"[^\w']", "", x)) + 2 + (3 if re.search(r"[.,!?;:]$", x) else 0) for x in ws]
    tot = sum(wts); c = t
    for x, wt in zip(ws, wts):
        dd = d * wt / tot; words.append({"w": re.sub(r"[^\w'?!]", "", x), "s": c, "e": c + dd}); c += dd
    scenes.append({"s": t, "e": t + d + GAP, "i": i}); parts.append((out, d)); t += d + GAP
total = t + 0.9
inputs = []; flt = []
for k, (p, d) in enumerate(parts):
    inputs += ["-i", p]; ms = int(scenes[k]["s"] * 1000); flt.append(f"[{k}:a]adelay={ms}|{ms}[a{k}]")
mix = "".join(f"[a{k}]" for k in range(len(parts))) + f"amix=inputs={len(parts)}:normalize=0,apad,atrim=0:{total:.2f}[o]"
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(flt) + ";" + mix, "-map", "[o]", "-ar", "44100", f"{work}/voice.wav"], check=True)
json.dump({"words": words, "scenes": scenes, "total": total}, open(f"{work}/timing.json", "w"), indent=1)
print(f"AUDIO_OK total={total:.1f}s shots={len(parts)}")
