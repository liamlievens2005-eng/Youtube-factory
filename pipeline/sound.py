"""usage: python3 sound.py WORK  -> WORK/music.wav (mood score that follows each shot's "mood") and WORK/sfx.wav.
Moods: happy, funny, mysterious, tense, sad, wonder, action, calm. Shot fx/camera add sound effects:
scene change -> soft whoosh, shake/flash/snap -> impact hit, sparkles/confetti -> chime, sign on screen -> paper pop."""
import sys, json, math, random
import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter, butter
from common import load

SR = 44100
work = sys.argv[1]
story, timing = load(work)
T = timing["total"]; N = int(T * SR) + SR

def note_hz(n):  # MIDI -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)

def env(n, a=0.005, d=0.6, sustain=0.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * (sustain + (1 - sustain) * np.exp(-t / d))
    rel = int(0.03 * SR)
    if n > rel: e[-rel:] *= np.linspace(1, 0, rel)
    return e

def piano(m, dur, vel=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; f = note_hz(m)
    w = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in ((1, 1), (2, 0.45), (3, 0.22), (4, 0.12), (5, 0.06)))
    return vel * w * env(n, 0.004, 0.45 + 0.6 * (60 / max(m, 30)), 0.02)

def pluck(m, dur, vel=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; f = note_hz(m)
    w = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return vel * w * env(n, 0.002, 0.12)

def bell(m, dur, vel=0.4):
    n = int(dur * SR); t = np.arange(n) / SR; f = note_hz(m)
    w = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.76 * t) + 0.25 * np.sin(2 * np.pi * f * 5.4 * t)
    return vel * w * env(n, 0.002, 0.9)

def pad(ms, dur, vel=0.18):
    n = int(dur * SR); t = np.arange(n) / SR
    w = sum(np.sin(2 * np.pi * note_hz(m) * t + 0.3 * np.sin(2 * np.pi * 0.2 * t)) + 0.3 * np.sin(2 * np.pi * note_hz(m) * 1.003 * t) for m in ms)
    e = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6).clip(0)
    return vel * w / len(ms) * e

def bass(m, dur, vel=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; f = note_hz(m)
    return vel * (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)) * env(n, 0.01, 0.35, 0.3)

def noise_hit(dur, vel=0.2, hp=6000):
    n = int(dur * SR); x = np.random.RandomState(1).randn(n)
    b, a = butter(2, hp / (SR / 2), "high"); x = lfilter(b, a, x)
    return vel * x * env(n, 0.001, 0.04)

def kick(vel=0.6):
    n = int(0.25 * SR); t = np.arange(n) / SR
    f = 50 + 90 * np.exp(-t / 0.03)
    return vel * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.12)

CH = {  # chord progressions (MIDI roots + quality) per mood
    "happy": ([60, 67, 69, 65], "maj", 112), "funny": ([60, 65, 67, 60], "maj", 124),
    "wonder": ([65, 60, 69, 67], "maj7", 96), "calm": ([60, 65, 57, 67], "maj", 80),
    "mysterious": ([57, 53, 60, 55], "min", 88), "tense": ([50, 50, 51, 50], "min", 104),
    "sad": ([57, 53, 48, 55], "min", 68), "action": ([50, 48, 46, 48], "min", 140),
}
def chord(root, q):
    if q == "maj": return [root, root + 4, root + 7]
    if q == "maj7": return [root, root + 4, root + 7, root + 11]
    return [root, root + 3, root + 7]

def render_mood(mood, dur, seed=0):
    prog, q, bpm = CH.get(mood, CH["mysterious"])
    beat = 60 / bpm; bar = beat * 4
    out = np.zeros(int(dur * SR) + SR)
    r = random.Random(seed)
    nbars = int(dur / bar) + 2
    def add(sig, at):
        i = int(at * SR)
        if i >= len(out): return
        j = min(len(out), i + len(sig)); out[i:j] += sig[: j - i]
    for b in range(nbars):
        root = prog[b % len(prog)]; ch = chord(root, q if not (mood == "mysterious" and b % 4 == 1) else "maj"); t0 = b * bar
        if mood in ("happy", "funny"):
            add(bass(root - 24, beat * 0.9), t0); add(bass(root - 17, beat * 0.9), t0 + 2 * beat)
            for k in range(8):
                m = ch[k % len(ch)] + (12 if k % 4 == 3 else 0)
                add((pluck if mood == "funny" else piano)(m, beat * 0.6, 0.22), t0 + k * beat / 2)
            for k in range(4): add(noise_hit(0.05, 0.05), t0 + k * beat + beat / 2)
            if mood == "funny":
                for k in (0, 2): add(kick(0.25), t0 + k * beat)
        elif mood == "wonder":
            add(pad([m - 12 for m in ch], bar + 0.6, 0.12), t0)
            for k in range(8): add(bell(ch[k % len(ch)] + 12, beat * 2, 0.09), t0 + k * beat / 2)
        elif mood == "calm":
            add(pad([m - 12 for m in ch], bar + 0.6, 0.1), t0)
            for k in range(4): add(piano(ch[k % len(ch)], beat * 2, 0.16), t0 + k * beat)
        elif mood == "mysterious":
            add(pad([m - 12 for m in ch], bar + 0.6, 0.12), t0)
            for k in range(8):
                if r.random() < 0.8: add(bell(ch[(k * 2) % len(ch)] + 12, beat * 1.5, 0.07), t0 + k * beat / 2)
        elif mood == "tense":
            for k in range(8): add(bass(root - 24, beat * 0.45, 0.32), t0 + k * beat / 2)
            add(pad([root + 13, root + 14], bar + 0.6, 0.07), t0)
            for k in range(4): add(noise_hit(0.04, 0.04, 8000), t0 + k * beat)
        elif mood == "sad":
            add(pad([m - 12 for m in ch], bar + 0.6, 0.08), t0)
            for k, m in enumerate([ch[0], ch[1], ch[2], ch[1]]): add(piano(m, beat * 2.2, 0.2), t0 + k * beat)
            if b % 2 == 1: add(piano(ch[2] + 12, beat * 3, 0.12), t0 + 2.5 * beat)
        elif mood == "action":
            for k in range(8): add(bass(root - 24, beat * 0.4, 0.38), t0 + k * beat / 2)
            for k in range(4): add(kick(0.45), t0 + k * beat)
            for k in range(8): add(noise_hit(0.04, 0.07), t0 + k * beat / 2)
            add(pad([m for m in ch], bar, 0.07), t0)
    return out[: int(dur * SR)]

# ---- assemble the score by mood segments (crossfaded) ----
shots = story["shots"]; sc = timing["scenes"]
def shot_span(i):
    s0 = 0 if i == 0 else sc[i]["s"]; s1 = T if i == len(shots) - 1 else sc[i + 1]["s"]; return s0, s1
default = story.get("mood", "mysterious")
segs = []
for i, sh in enumerate(shots):
    m = sh.get("mood") or (segs[-1][0] if segs else default)
    s0, s1 = shot_span(i)
    if segs and segs[-1][0] == m: segs[-1][2] = s1
    else: segs.append([m, s0, s1])
music = np.zeros(N); XF = 0.8
for k, (m, s0, s1) in enumerate(segs):
    a = max(0, s0 - XF / 2); b = min(T, s1 + XF / 2)
    seg = render_mood(m, b - a, seed=k)
    n = len(seg); fade = int(XF * SR)
    e = np.ones(n)
    if k > 0: e[:fade] = np.linspace(0, 1, min(fade, n))
    if k < len(segs) - 1: e[-fade:] = np.linspace(1, 0, min(fade, n))
    i = int(a * SR); music[i:i + n] += seg * e
fade = int(1.5 * SR); music[:fade] *= np.linspace(0, 1, fade); end = int(T * SR); music[end - 2 * SR:end] *= np.linspace(1, 0, 2 * SR); music[end:] = 0
music /= max(1e-6, np.abs(music).max()); music *= 0.6

# ---- sound effects ----
sfx = np.zeros(N); rs = np.random.RandomState(7)
def put(sig, at, vol=1.0):
    i = int(max(0, at) * SR); j = min(N, i + len(sig)); sfx[i:j] += vol * sig[: j - i]
def whoosh(d=0.45):
    n = int(d * SR); x = rs.randn(n); out = np.zeros(n); seg = 512
    for k in range(0, n, seg):
        fc = 300 + 3500 * (k / n) ** 0.7; b, a = butter(2, [fc / (SR / 2), min(0.99, fc * 1.8 / (SR / 2))], "band")
        out[k:k + seg] = lfilter(b, a, x[k:k + seg])
    return out * np.sin(np.pi * np.arange(n) / n) * 0.35
def impact():
    n = int(0.9 * SR); t = np.arange(n) / SR
    low = np.sin(2 * np.pi * np.cumsum(40 + 80 * np.exp(-t / 0.05)) / SR) * np.exp(-t / 0.35)
    return 0.8 * low + 0.25 * rs.randn(n) * np.exp(-t / 0.05)
def chime():
    return sum(bell(m, 1.2, 0.18) for m in (84, 88, 91)) / 2
def pop():
    n = int(0.08 * SR); t = np.arange(n) / SR
    return 0.4 * np.sin(2 * np.pi * (900 - 4000 * t) * t) * np.exp(-t / 0.02)
prev_set = None
for i, sh in enumerate(shots):
    s0, s1 = shot_span(i); key = (sh.get("set"), sh.get("time"), sh.get("variant"))
    if prev_set is not None and key != prev_set: put(whoosh(), s0 - 0.25, 0.5)
    prev_set = key
    fx = sh.get("fx", []); cam = sh.get("camera", {})
    if "shake" in fx or "flash" in fx or cam.get("move") == "snap": put(impact(), s0, 0.7)
    if "sparkles" in fx or "confetti" in fx: put(chime(), s0 + 0.1, 0.5)
    if any((c.get("outfit") or {}).get("sign") for c in sh.get("chars", [])): put(pop(), s0 + 0.05, 0.6)
    for snd in sh.get("sfx", []):   # explicit: [{"type": "impact|whoosh|chime|pop", "at": 0.3}]
        f = {"impact": impact, "whoosh": whoosh, "chime": chime, "pop": pop}.get(snd.get("type"))
        if f: put(f(), s0 + snd.get("at", 0) * (s1 - s0), 0.7)
sfx = np.clip(sfx, -1, 1)
wavfile.write(f"{work}/music.wav", SR, (music * 32767).astype(np.int16))
wavfile.write(f"{work}/sfx.wav", SR, (sfx * 32767).astype(np.int16))
print("SOUND_OK", " ".join(f"{m}:{s0:.0f}-{s1:.0f}s" for m, s0, s1 in segs))
