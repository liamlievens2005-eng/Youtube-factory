# Runbook: make and post one YouTube Short (fully automatic)

You are running unattended. Do every step yourself; do not ask questions. If a step fails twice,
stop, send a PushNotification saying what failed (one line), and end.

Repo: `liamlievens2005-eng/youtube-factory` (clone to /home/claude/youtube-factory).
Channel: YouTube "GalaPuschini" via the **Buffer** connector. Voice: **Speko** connector.

## 0. Setup (≈1 min)
```
cd /home/claude && (test -d youtube-factory || git clone --depth 1 https://github.com/liamlievens2005-eng/youtube-factory)
cd youtube-factory && bash pipeline/setup.sh
SLUG=<short-kebab-title>; WORK=/home/claude/work/$SLUG; mkdir -p $WORK
```

## 1. Write the story → `$WORK/story.json`
Read `stories.log` first and pick a **new** premise (never reuse a title or premise listed there).

Style that works: first-person, "what-if" mystery / creepy-but-not-gory / adventure / funny twist, told like
viral Roblox story Shorts. Hook in the very first line. Strong twist ending that **finishes the story**
(never "part 2", never "follow for more"). Kid-friendly enough for a general audience: no gore, no real people,
no real brands, no copyrighted characters.

Length: **90 seconds** ≈ **220–250 words** split into **22–28 shots** (one sentence or short phrase each, 6–14 words).

Format:
```json
{
 "title": "The Ocean Disappeared Every Night at Midnight… #shorts",   // ≤ 100 chars, ends with #shorts
 "slug": "ocean-disappeared",
 "description": "1–2 sentence teaser. #shorts #story #roblox",
 "tags": ["shorts", "story", "roblox", "animation"],
 "mood": "mysterious",                       // mysterious | creepy | happy | epic
 "cast": { "me": {"shirt":"ff8c1a","pants":"2f4b8f","hair":"a0522d","hood":true},
           "leo": {"shirt":"35b34a","pants":"3a3a44","hair":"2b1d14","hat":"cap","hat_color":"d64545"} },
 "shots": [
  {"text": "Every night at midnight, the ocean in our town disappeared.",
   "set": "beach", "variant": "dry", "time": "night", "seed": 1,
   "chars": [{"id":"me","x":-1.5,"y":0,"face":"surprised","action":"look"},
             {"id":"leo","x":1.8,"y":0.5,"face":"scared","action":"point","turn":-20}],
   "camera": {"shot":"wide","move":"push","angle":10},
   "props": [{"type":"crate","x":5,"y":3}],
   "fx": ["dust"]}
 ]
}
```
### Building blocks
- **set** (+variant): `town`, `beach` (variant `dry` = empty seabed), `room` (`living` | `bedroom` | `kitchen`),
  `school` (`hallway` | `classroom`), `forest`, `cave` (`red` = red glow), `lab` (`alarm` = red light),
  `city`, `park`, `store`, `void` (`red`) — dramatic black stage with spotlight, `mansion`.
- **time**: `day` | `sunset` | `night` (indoor sets mostly ignore it except light level).
- **seed**: any int — changes houses, colours, prop layout. Vary it.
- **cast outfit keys**: shirt, pants, hair (hex or null), skin (hex), hair_style (`short|long|spiky|bald`),
  hat (`cap|beanie|tophat|crown|helmet`), hat_color, hood (bool), backpack (hex), glasses (bool), sash (bool), tie (hex), shoes (hex).
  Give every character a distinct, readable look. Per-shot overrides: `"outfit": {...}` inside a char.
- **chars**: stage is x −7…7, y −4…5; camera looks from −y toward +y. `turn` = degrees (0 = faces camera, ±30 = 3/4, 180 = back).
  `face`: smile, happy, scared, surprised, angry, sad, neutral, closed, creepy, blank (glowing eyes), creepy_blank, angry_glow.
  `glow`: hex colour for glowing eyes. `scale`: 1 normal (0.6 kid, 1.5 giant).
  `action`: idle, walk, run (use with `"to":[x,y]`), wave, point, arms_up, scared (shaking), sit, look, jump, fall.
  1–4 characters per shot; keep them 2.5+ apart.
- **camera**: `shot`: wide | medium | closeup | extreme_closeup | low | high; `move`: push | pull | orbit | pan | rise | drop | track | static;
  `angle`: yaw degrees (−35…35); `on`: character id to frame (closeups/track); `focus`: [x,y].
  Vary shots like a real editor: open wide, mix medium/closeup, use closeups on faces for reactions and the twist.
- **props** (extra, optional): tree, bush, rock, car, lamppost, bench, hydrant, mailbox, sign(text=...), crystal, mushroom, crate, barrel,
  table, chair, sofa, bed, tv, bookshelf, lamp, plant, desk, console, pod, portal, flowers, cloud. Args are the function args
  in `engine/props.py` (always x, y). Use them to add story-specific detail.
- **fx**: fireflies, dust, snow, embers, sparkles, dark, red_alert, flash (lightning), shake, fade_dark.

Change set/time/camera often (every 1–3 shots) so the video never feels static. Re-use the same cast look throughout.

## 2. Voice (Speko)
For every shot, in order, call `mcp__Speko__audio_synthesize` with:
```
{"text": <shot text>, "intent": {"language": "en-US", "optimizeFor": "accuracy"}, "voice": "fable",
 "constraints": {"allowedProviders": {"tts": ["openai:gpt-4o-mini-tts"]}},
 "instructions": "Narrate like a gripping storytelling YouTube Short. Clear, slightly fast, expressive, suspenseful."}
```
(Last shot: add "Slow down slightly for the final twist.") Each result says `saved to <path>.wav` — note the paths **in shot order**. Then:
```
python3 pipeline/collect_audio.py $WORK <path0> <path1> ...    # must print COLLECT_OK (fix any CHECK lines)
python3 pipeline/audio.py $WORK                                 # prints AUDIO_OK total=…  (aim 80–100 s)
```
If total > 105 s or < 75 s, edit the story (trim/add shots), re-voice only the changed shots, re-run.

## 3. Preview and fix (≈3 min)
```
bash pipeline/preview.sh $WORK      # then Read $WORK/preview.jpg
```
Look at every thumbnail: characters visible and framed, faces readable, not too dark, no camera inside walls.
Fix story.json (camera shot/angle/focus, positions, time) and re-preview only if something is clearly wrong.

## 4. Render (≈60–80 min for 90 s)
Start ALL shots in one background Bash call (`run_in_background: true`, `timeout: 7200000`):
```
bash pipeline/render.sh $WORK $(seq 0 $((N-1))) > $WORK/render.log 2>&1; echo RENDER_DONE >> $WORK/render.log
```
Then poll in the foreground: `sleep 540; cat $WORK/render.log` (timeout 600000). After each poll, caption the shots that
finished since last time: `python3 pipeline/compose.py $WORK <ids>` (prints SEG_OK). Never end your turn while it runs.
If the background job dies or a SHOT_FAIL appears, re-run `bash pipeline/render.sh $WORK <missing ids>` (foreground, ≤3 shots per call).
When every shot has SEG_OK:
```
python3 pipeline/finish.py $WORK $WORK/final.mp4      # prints FINISH_OK
```
Grab 4 frames (`ffmpeg -ss T -i $WORK/final.mp4 -frames:v 1 …`) and look at them once.

## 5. Host the file (public raw link) — orphan branch `media`, force-pushed, so the repo stays small
```
cd /home/claude && rm -rf media && git clone --depth 1 --branch media https://github.com/liamlievens2005-eng/youtube-factory media 2>/dev/null \
  || (mkdir media && cd media && git init -q && git checkout -q --orphan media && git remote add origin https://github.com/liamlievens2005-eng/youtube-factory)
cd /home/claude/media && git rm -rq --cached . 2>/dev/null; rm -rf videos; mkdir -p videos
cp $WORK/final.mp4 videos/$SLUG.mp4 && git add -A && git -c user.name=Claude -c user.email=noreply@anthropic.com commit -qm "video $SLUG" && git push -f origin HEAD:media
URL=https://raw.githubusercontent.com/liamlievens2005-eng/youtube-factory/media/videos/$SLUG.mp4
curl -sI $URL | grep -iE "^HTTP/2|content-length"     # must be 200 and the right size
```

## 6. Post (Buffer)
`mcp__Buffer__create_post` with channelId `6b0d20a28541f09ecbf233e0` (GalaPuschini, YouTube), `schedulingType: automatic`,
`mode: shareNow`, `text`: description, `assets: [{"video": {"url": URL, "metadata": {"title": title}}}]`,
`metadata.youtube`: `{"type":"short","title":title,"categoryId":"1","privacy":"public","madeForKids":false,"isAiGenerated":true}`.
If list_channels shows a different id for the YouTube channel, use that. Result must have `"status":"sent"` (or scheduled) and the
right `durationMs`.

## 7. Log and notify
Append one line to `stories.log` on `main`: `YYYY-MM-DD | title | premise in 8 words`, commit, push (`git -c push.negotiate=true push`).
Then `PushNotification`: "New Short posted: <title>". Also try `mcp__Speko__credits_balance_get`; if under $2, add "Speko credit low: $X".

Save each run's story.json to stories/<date>-<slug>.json too (small, useful as examples).
