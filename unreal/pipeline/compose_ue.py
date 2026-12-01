"""usage: python3 compose_ue.py WORK MOVDIR  -> WORK/seg/###.mp4 from Unreal shot_###.mov (60 fps, 1080x1920):
colour grade per shot (same GRADES as the Blender pipeline) + flash / shake fx, trimmed to the exact shot length."""
import subprocess, sys, os, json
from grades import GRADES
FPS = 60
work, movdir = sys.argv[1], sys.argv[2]
story = json.load(open(f"{work}/story.json")); timing = json.load(open(f"{work}/timing.json"))
sc = timing["scenes"]; n = len(story["shots"])
os.makedirs(f"{work}/seg", exist_ok=True)
ONLY = [int(x) for x in os.environ.get("ONLY", "").split(",") if x]
for i, sh in enumerate(story["shots"]):
    if ONLY and i not in ONLY: continue
    f0 = 0 if i == 0 else round(sc[i]["s"] * FPS)
    f1 = round(timing["total"] * FPS) if i == n - 1 else round(sc[i + 1]["s"] * FPS)
    nf = f1 - f0; dur = nf / FPS
    src = f"{movdir}/shot_{i:03d}.mov"
    if not os.path.exists(src): print("SEG_MISSING", i); continue
    vf = ["scale=1080:1920:flags=lanczos", "unsharp=5:5:0.35:5:5:0.0"]   # Unreal renders 1440x2560 -> supersampled down
    fx = sh.get("fx", [])
    if "shake" in fx:
        vf.append("scale=1166:2074,crop=1080:1920:'43+sin(t*47)*14+sin(t*91)*7':'77+cos(t*53)*14+sin(t*83)*7'")
    g = sh.get("grade", story.get("grade", "cinematic"))
    gv = GRADES.get(g, GRADES["cinematic"])
    if gv: vf.append(gv)
    if "flash" in fx:
        T = float(sh.get("flash_at", 0.62)) * dur
        vf.append(f"eq=brightness='0.55*exp(-pow((t-{T:.3f})/0.09,2))':eval=frame")
    vf.append("format=yuv420p")
    out = f"{work}/seg/{i:03d}.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", ",".join(vf), "-frames:v", str(nf), "-r", str(FPS),
                        "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-an", out])
    got = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=nb_read_frames",
                          "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip() if r.returncode == 0 else "0"
    if got and int(got) < nf:  # pad short clip by holding the last frame
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", f"tpad=stop_mode=clone:stop={nf-int(got)}", "-c:v", "libx264",
                        "-crf", "15", "-preset", "veryfast", out + ".pad.mp4"]); os.replace(out + ".pad.mp4", out)
    print("SEG_OK" if r.returncode == 0 else "SEG_FAIL", i, got, "/", nf)
