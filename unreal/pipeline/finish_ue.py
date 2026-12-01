"""usage: python3 finish_ue.py WORK OUT.mp4  (Unreal version: shots are already native 1080x1920 @ 60 fps, no interpolation)
Joins shot segments, upscales to 1080x1920, motion-interpolates to 60 fps, burns word captions, mixes narration + music."""
import subprocess, sys, os, random, json
from PIL import Image
from common import load
from caps import Captioner
work, out = sys.argv[1], sys.argv[2]
story, timing = load(work)
n = len(story["shots"]); D = round(timing["total"], 2)
segs = [f"{work}/seg/{i:03d}.mp4" for i in range(n)]
missing = [s for s in segs if not os.path.exists(s)]
if missing: sys.exit("MISSING " + " ".join(missing))
open(f"{work}/list.txt", "w").write("".join(f"file '{os.path.abspath(s)}'\n" for s in segs))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{work}/list.txt", "-c", "copy", f"{work}/video.mp4"], check=True)
# audio: narration + mood score (ducked under the voices) + sound effects
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound.py"), work], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{work}/voice.wav", "-i", f"{work}/music.wav", "-i", f"{work}/sfx.wav", "-filter_complex",
                "[0]aresample=44100,volume=2.0,asplit=2[v][key];[1]volume=0.5[m];"
                "[m][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[md];"
                "[2]volume=0.8[fx];[v][md][fx]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]",
                "-map", "[a]", "-ar", "44100", f"{work}/mix.wav"], check=True)
# video: 1080p60 + captions
W, H, FPS = 1080, 1920, 60
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", f"{work}/video.mp4", "-vf",
                        "fps=60,scale=1080:1920:flags=lanczos",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-i", f"{work}/mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "20", "-maxrate", "5800k", "-bufsize", "11600k", "-preset", "veryfast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
import caps as _caps
if story.get("caption_color"):
    h = story["caption_color"].lstrip("#"); _caps.CAP_RGB = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
cap = Captioner(timing["words"], W, H)
fsz = W * H * 3; k = 0
while True:
    buf = dec.stdout.read(fsz)
    if len(buf) < fsz: break
    im = Image.frombuffer("RGB", (W, H), buf)
    im = cap.apply(im.copy(), k / FPS)
    enc.stdin.write(im.tobytes()); k += 1
enc.stdin.close(); enc.wait(); dec.wait()
d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
print("FINISH_OK", out, d, "frames", k)
