# Unreal Engine 5.8 renderer (Liam's PC)
Same story.json + timing.json contract as the Blender pipeline. Work folder on the PC: Desktop\VideoFactory.
- `run_story.bat` renders jobs\<NEXT.txt>\ -> renders\<job>\shot_###.mov (ProRes Proxy, 1080x1920 @ 60 fps, 4 temporal samples).
  Crash-safe: finished shots go to done.txt; Unreal is restarted for missing shots (ProRes -> DNx -> PNG fallback).
- `scripts/ue_story.py` builds one level + level sequence per shot (sets: town, room living/bedroom/kitchen, school hallway, void;
  props: cake, table, phone, truck(drive), boxes; R6 rig with outfits, `silhouette` cast option for shadow people, face decals
  pre-rotated 90 deg CW in assets/faces_rot, blink/talk swaps, ~20 actions; cameras = engine/shot.py vocabulary).
- `scripts/init_unreal.py` goes in the project's Content/Python (runs the job when VF_SCRIPT is set; -ExecutePythonScript quits too early).
- Finish in the cloud: `python3 unreal/pipeline/compose_ue.py WORK MOVDIR` then `python3 unreal/pipeline/finish_ue.py WORK OUT.mp4`
  (no frame interpolation: native 60 fps).
