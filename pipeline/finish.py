"""usage: python3 finish.py WORK OUT.mp4  -> joins segments, adds narration + ambient music, loudness-normalises."""
import subprocess, sys, os, random
from common import load
work, out = sys.argv[1], sys.argv[2]
story, timing = load(work)
n = len(story["shots"]); D = round(timing["total"], 2)
segs = [f"{work}/seg/{i:03d}.mp4" for i in range(n)]
missing = [s for s in segs if not os.path.exists(s)]
if missing: sys.exit("MISSING " + " ".join(missing))
open(f"{work}/list.txt", "w").write("".join(f"file '{os.path.abspath(s)}'\n" for s in segs))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{work}/list.txt", "-c", "copy", f"{work}/video.mp4"], check=True)
r = random.Random(story.get("slug", "x")); root = r.choice([49, 55, 58.3, 61.7, 65.4])
mood = story.get("mood", "mysterious")
trem = "0.25" if mood != "happy" else "1.5"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={root}:d={D}", "-f", "lavfi", "-i", f"sine=f={root*1.5}:d={D}",
                "-f", "lavfi", "-i", f"sine=f={root*2}:d={D}", "-filter_complex",
                f"[0][1][2]amix=inputs=3,tremolo=f={trem}:d=0.6,lowpass=f=420,volume=0.35,afade=t=in:d=2,afade=t=out:st={D-2}:d=2[m]",
                "-map", "[m]", "-ar", "44100", f"{work}/music.wav"], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{work}/video.mp4", "-i", f"{work}/voice.wav", "-i", f"{work}/music.wav", "-filter_complex",
                "[1]aresample=44100,volume=2.2[v];[2]volume=0.45[m];[v][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
print("FINISH_OK", out, d)
