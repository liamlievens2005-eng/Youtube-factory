# Handoff: move the video factory to Unreal Engine 5 on Liam's PC

Read this first in any new session about the Unreal move. Also read RUNBOOK.md (the current cloud pipeline).

## Who / what
- Owner: Liam. YouTube channel "GalaPuschini": one ~2-min vertical Roblox-style story Short per day, posted via the
  Buffer connector at 16:00 Europe/Brussels. Voices via the Speko connector (narrator Brady J + character voices).
- Today it runs as a daily scheduled task in the cloud: Blender/Eevee on 2 CPUs (~2 h render per video), see RUNBOOK.md.
- Goal: match the look of a reference Short Liam sent ("we shovel its snow"): cinematic Roblox machinima —
  realistic snow + mountains, soft natural light, falling snow, fog, dark creepy scenes, Roblox avatars with
  expressive eyebrow face decals, many object close-ups / first-person shots, yellow bold one-word captions,
  1080x1440 or 1080x1920 at 60 fps.

## Liam's PC
- GPU RTX 5070, 32 GB RAM, Windows. Disk space: not confirmed yet (needs ~100 GB free, SSD preferred).
- To do by Liam before session 1: install Epic Games Launcher + Unreal Engine 5 (latest 5.x), install the Claude
  desktop app, open the chat there, + → "Add folder" (e.g. C:\VideoFactory). Work only inside that folder.
- For daily unattended runs later: open the scheduled task in the desktop app and turn on "Require this computer";
  the PC must be on with the app running at run time.

## Already done in the cloud pipeline (2026-12-01, commit "Cinematic style upgrade")
- 27 face decals incl. eyebrow faces worried/terrified/determined/relieved/suspicious/shocked/embarrassed/evil
  (engine/make_faces.py -> engine/faces/*.png, each with _blink and _talk variants). Reuse these PNGs in Unreal.
- Sets `snow` (variants deep/blizzard/forest) and `cabin` (variant dark) in engine/winter.py; insert/pov cameras,
  colour grades (pipeline/compose.py GRADES), fog/haze, yellow captions (pipeline/caps.py).
- Story JSON format stays the contract (see RUNBOOK.md + stories/example-winter-style.json). The Unreal renderer
  should consume the same story.json and timing.json so voice/caption/music/posting steps are unchanged.

## Plan
1. Session 1 (Liam at the PC): verify UnrealEditor-Cmd.exe runs headless with -ExecutePythonScript; enable the
   Python Editor Script Plugin + Movie Render Queue; make an empty project in C:\VideoFactory\UE; render a 3 s
   test shot (one Roblox-style blocky character, snow plane, sky atmosphere, exponential height fog, Niagara snow)
   to PNG sequence; time it.
2. Character rig: blocky R6-style avatar built from scaled cubes (head/torso/arms/legs) with materials driven by
   the cast outfit hex colours, face as a decal/material swapping engine/faces PNGs per frame (blink/talk).
   Animations as keyed transforms in a Level Sequence (walk, idle, wave, point, shocked, cry, cheer, ...).
3. Sets: snow village/trench/forest + cabin interior first (Liam's reference), then town/school/room/etc. Use free
   Fab assets for snow, rocks, pines, wood if they look right; keep everything stylised (Roblox look).
4. Camera: same shot vocabulary as engine/shot.py (wide/medium/closeup/extreme_closeup/low/high/insert/pov, moves,
   dutch, DOF) as CineCameraActor keys in the sequence.
5. Render with Movie Render Queue (native 60 fps if fast enough, else 30 + interpolation), then reuse
   pipeline/finish.py (captions, music, mix) — Python + ffmpeg on Windows.
6. Wire the daily task: story -> Speko voices -> UE render -> finish -> host on media-<slug> branch -> Buffer post
   -> stories.log -> PushNotification. Keep the cloud Blender pipeline as fallback if the PC is offline.

## Open items / notes
- Today's Buffer queue: 2026-12-01 16:00 "In My Town, Your Height Shows How Loved You Are…"; 2026-12-02 16:00
  "My Forehead Note Said My Best Day Was 4,000 Days Away…" (that one measured ~2x more frame flicker; Liam may
  want to check it). Thursday is free.
- Liam deleted the thought-notes post (street flicker, flat faces). Flicker came from frame interpolation on
  repeating textures; aim for native 60 fps renders in Unreal.
- Liam has not yet said whether future runs should hold back videos that fail a flicker/face check.
