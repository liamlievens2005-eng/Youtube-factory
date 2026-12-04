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

Style that works (reference: viral Roblox story Shorts like "Heads Up"): first-person or "this kid…" narration,
a simple high-concept hook in the first line (e.g. "Everyone in my town wakes up with a note on their head that predicts their day"),
lots of characters with distinct looks, fast cuts, frequent close-ups on funny/scared faces, a satisfying twist ending that
**finishes the story** (never "part 2", never "follow for more"). Kid-friendly for a general audience: no gore, no real people,
no real brands, no copyrighted characters.

Format:
```json
{
 "title": "The Ocean Disappeared Every Night at Midnight… #shorts",   // ≤ 100 chars, ends with #shorts
 "slug": "ocean-disappeared",
 "description": "1–2 sentence teaser. #shorts #story #roblox",
 "tags": ["shorts", "story", "roblox", "animation"],
 "mood": "mysterious",                       // default music mood (see per-shot "mood")
 "cast": { "me": {"shirt":"ff8c1a","pants":"2f4b8f","hair":"a0522d","hood":true},
           "mom": {"shirt":"c7417b","pants":"333344","hair":"3b2414","hair_style":"bun","voice":"mtV3PLomLvma8XKmZIju"},
           "leo": {"shirt":"35b34a","pants":"3a3a44","hair":"2b1d14","hat":"cap","hat_color":"d64545"} },
 "shots": [
  {"text": "[whispers] Every night at midnight, the ocean in our town disappeared.",   // [tags] are voiced, never captioned
   "mood": "mysterious",
   "set": "beach", "variant": "dry", "time": "night", "seed": 1,
   "chars": [{"id":"me","x":-1.5,"y":0,"face":"surprised","action":"look"},
             {"id":"leo","x":1.8,"y":0.5,"face":"scared","action":"point","turn":-20}],
   "camera": {"shot":"wide","move":"push","angle":10},
   "props": [{"type":"crate","x":5,"y":3}],
   "fx": ["dust"]}
 ]
}
```
### Make the audience FEEL it (most important — the channel owner's main feedback)
The story must be *acted*, not read. For every shot decide the emotion first, then make face, body, camera, voice and music agree:
- **Faces change inside the shot**: `face` → `face_to` at `face_at` (e.g. smile → surprised at 0.4 on the twist word).
  Mouths move automatically while someone talks and everyone blinks. Never leave a character "smile" during bad news.
- **Bodies act**: use the emotion actions — `sad`, `cry`, `cheer`, `shocked`, `facepalm`, `shrug`, `nervous`, `angry`, `think`,
  `laugh`, `hug`, `talk` — and chain them: `"action": ["idle", "shocked@0.4", "cry@0.7"]`.
- **Characters look at each other** in conversations: `"look_at": "<other id>"` (no `turn`).
- **Reaction shots**: after every big line/reveal, cut to an `extreme_closeup` of the person it hits (shot text can be short,
  e.g. "My stomach dropped."). At least 6 reaction close-ups per video.
- **Camera sells the beat**: `"move": "snap"` (fast punch-in) on shocks and reveals, `"dutch": 12` (tilted frame) when something
  is wrong or creepy, slow `push` on sad/heartfelt moments, `orbit` on wonder, `fx: shake`/`flash` on big hits (they get an impact sound).
- **Dialogue in character voices**: when a character speaks, set `"speaker": "<cast id>"` on that shot and give the cast member a
  `"voice"`. The shot text is then only their line (no "she said"), voiced by them, and their mouth/arms animate automatically.
  Aim for 6–10 dialogue shots per video, alternating with narration. **Every story is told by a male main character ("me", a boy/young man); narration and his lines use Max `wjSx1htPXMhP5clAfXOT`** (owner's choice, 2026-12-02).
- **Voice acting tags** (eleven_v3) in `text`, 1 per emotional shot, not every shot: `[whispers]`, `[nervous laugh]`, `[laughs]`,
  `[sighs]`, `[gasps]`, `[crying]`, `[excited]`, `[shouting]`, `[sarcastic]`, `[sad]`, `[angry]`, `[scared]`. Use "…" for pauses.
  Tags are stripped from captions automatically.
- **Music follows the story**: set `"mood"` on the shots where the feeling changes — `happy`, `funny`, `calm`, `wonder`,
  `mysterious`, `tense`, `sad`, `action` (it carries forward until changed; changes crossfade). Optional explicit sound effects:
  `"sfx": [{"type": "impact|whoosh|chime|pop", "at": 0.3}]`. Whooshes on set changes, hits on shake/flash/snap, chimes on
  sparkles/confetti and pops on forehead signs are added automatically.
- **Emotional arc** (see project doc story-craft.md): a want, a cost/bad person, a low point (sad music, cry, slow push)
  ~70% in, then the payoff (wonder/happy, cheer/hug, confetti). Give the audience one warm moment to care about someone.

Character looks (2026-12-04, owner): girls get `"female": true` (slim waist, lashes + blush face set). Hair styles: short, spiky,
messy, curly, buzz, side_part, quiff, curtains, wavy, curly_top, slick, afro (guys) / long, long_framed, ponytail, bun, messy_bun,
braids (girls). Natural hair colours only, vary them: 151212 black, 2b1d14 dark brown, 4a2e1c brown, 6b4226 chestnut, 8a5a3a light
brown, b5552a ginger, 7a3b2a auburn, c9a46a dirty blonde, e0c282 blonde, b8b0a0 ash. Skin default is light (f5d6bc); vary with
e.g. e8bf9a, c98f66, 8d5a3b for diversity.

Character voice palette (ElevenLabs library ids, use as cast `"voice"`):
kid girl Claire `B4wUDSZmHFnxqY60nxXm` (sassy: Fena `BlgEcC0TfWpBak7FmvHW`) · kid boy Valf `loY1uopAz31XyhAEhNSa` ·
little boy Teddy `XjGYkUkzth8BPs29fmcV` · teen boy Aaron `B6uUx2p7cRgxseOUyP6P` · mom Jordan `mtV3PLomLvma8XKmZIju` ·
dad `gfRt6Z3Z8aTbpLfexQ7N` · grandma Carol `5u41aNhyCU6hXOcjPPv0` / Rachel `0rEo3eAjssGDUCXHYENf` ·
villain man Silas `WzVKtqQpTUUQ2JNx8YxI` · villain woman Juliet `Zcmn5ok6KSaf2Tikziif` · monster Lord Nyx `KjuWmOt9t4c5YfNrJTvn`.
The narrator "me" is always male and uses Max `wjSx1htPXMhP5clAfXOT` (set it as cast me.voice too). Aaron sounds close to Max, so prefer
another voice for other teen boys. Never give two characters the same voice.

Style reference (owner's request): cinematic Roblox-machinima look — use the eyebrow faces, colour `grade`s, insert/pov
shots and moody lighting; see `stories/example-winter-style.json` for all of them in five shots.

### Building blocks
- **set** (+variant): `snow` (snowed-in mountain village with log cabins; variants `deep` = path dug between tall snow walls,
  `blizzard` = heavy snow + white-out haze, `forest` = snowy pine woods), `cabin` (log-cabin interior with fireplace, frosted
  window, blue door, hanging shovel; variant `dark` = no fire, lantern-lit), `town`, `beach` (variant `dry` = empty seabed), `room` (`living` | `bedroom` | `kitchen`),
  `school` (`hallway` | `classroom`), `forest`, `cave` (`red` = red glow), `lab` (`alarm` = red light),
  `city`, `park`, `store`, `void` (`red`) — dramatic black stage with spotlight, `mansion`.
- **time**: `day` | `sunset` | `night` (indoor sets mostly ignore it except light level).
- **seed**: any int — changes houses, colours, prop layout. Vary it.
- **cast outfit keys** (Roblox-style avatars): shirt, pants (hex), skin (default light beige f2c49a; others e3b48c, d19a6e, b27a52, 7d4f33),
  hair (hex or null), hair_style (`short|long|bun|curly|ponytail|spiky|buzz|bald`),
  top (`tshirt|long|jacket|hoodie|overalls|suit|dress`) with jacket (hex, for jacket/suit/hoodie),
  pattern (`stripes|hstripes|plaid|dots|flowers`) + pattern_color, pants_pattern + pants_pattern_color,
  hat (`cap|beanie|tophat|crown|helmet|bow`) + hat_color, hood, backpack (hex), glasses, sash, tie (hex), necklace, shoes (hex),
  **sign** (short text on a yellow paper note stuck to the forehead, e.g. "You will get wet"; sign_color).
  Make every character readable at a glance: bold colours, one pattern or accessory each. Per-shot overrides: `"outfit": {...}` inside a char.
- **chars**: stage is x −7…7, y −4…5; camera looks from −y toward +y. `turn` = degrees (0 = faces camera, ±30 = 3/4, 180 = back).
  `face`: smile, happy, grin, smirk, wink, cool (sunglasses), neutral, annoyed, angry, scared, surprised, sad, crying, sleepy,
  closed, creepy, blank (glowing eyes), creepy_blank, angry_glow, and the eyebrow faces **worried, terrified, determined,
  relieved, suspicious, shocked, embarrassed, evil** (use these a lot — they read best). Change faces to match every beat.
  `glow`: hex colour for glowing eyes. `scale`: 1 normal (0.6 kid, 1.5 giant).
  `face_to` + `face_at` (0–1): expression change mid-shot. `look_at`: id of another character to face.
  `action`: idle, walk, run (use with `"to":[x,y]`), wave, point, arms_up, scared (shaking), sit, look, jump, fall,
  sad, cry, cheer, shocked, facepalm, shrug, nervous, angry, think, laugh, hug, talk — or a list `["idle","shocked@0.4"]`.
  `talk`: true or [from,to] fractions (automatic for the shot's `speaker`).
  1–4 characters per shot (crowd shots up to 6); keep them 2.5+ apart. For walk/run, move them roughly toward the camera
  or sideways with the camera angled to see their face (e.g. walk from [-5,2] to [2,-1] with angle -15 or more), never straight away.
- **camera**: `shot`: wide | medium | closeup | extreme_closeup | low | high | **insert** | **pov**; `move`: push | pull | orbit | pan | rise | drop | track | static | hold (no movement) | snap (fast punch-in); `dutch`: tilt degrees;
  `insert` = object close-up: `"focus": [x, y, z]`, `"dist"` (≈3–5), `"angle"`, e.g. the shovel on the cabin wall `{"shot":"insert","focus":[9.8,9.3,1.2],"dist":5,"angle":-35}`.
  `pov` = first person: `"on": "<char id>"` (that character is hidden; we see through their eyes) or `"from": [x,y,z]`, plus `"to": [x,y,z]` (what they look at). Handheld sway is automatic.
  Use 2–4 insert/pov shots per video (an object that matters, a door, what the hero sees) — the reference style cuts to them often.
  `angle`: yaw degrees (−35…35); `on`: character id to frame (closeups/track); `focus`: [x,y].
  Edit like the reference: about half the shots `closeup`/`extreme_closeup` with `on` set to the character the line is about
  (background blurs automatically), the rest `medium`, `low` or `wide`. Never two identical framings in a row.
  `town` (suburban street with big detailed houses) is the best-looking set — use it as home base.
- **props** (extra, optional): tree, bush, rock, car, lamppost, bench, hydrant, mailbox, sign(txt=...), crystal, mushroom, crate, barrel,
  table, chair, sofa, bed, tv, bookshelf, lamp, plant, desk, console, pod, portal, flowers, cloud,
  ufo (x,y,z,s), cake (x,y,z,s,candles), balloons (x,y,n,seed), gift (x,y,c,ribbon), glowbox (x,y,z,s). Args are the function args
  in `engine/props.py` (always x, y). Use them to add story-specific detail.
- **fx**: fireflies, dust, snow, embers, sparkles, confetti, dark, red_alert, flash (lightning), shake, fade_dark,
  fog (thick, close; `"fog_color"`), haze (light distance haze). The `snow` set already has looping snowfall + distance haze.
- **grade** (colour look, per shot or story-wide; default `cinematic`): cinematic, cold, warm, dark, night, horror, dream, none.
  Winter stories: story `"grade": "cold"`, `warm` inside the cabin by the fire, `dark`/`horror` when something is wrong, `night` at night.
- **winter props**: snow_pine(x,y,s), snowbank(x,y,w,h,d), snowman(x,y,s), shovel(x,y,z,rotz,lean), sled(x,y,rotz), lantern(x,y,z), log_cabin(x,yf).
- Captions are yellow with a dark outline (reference style); story `"caption_color": "ffffff"` overrides.

Change set/time/camera often (every 1–3 shots) so the video never feels static. Re-use the same cast look throughout.

## 2. Voice (Speko) — narrator "Max" + character voices
For every shot, in order, call `mcp__Speko__audio_synthesize` with:
```
{"text": <shot text incl. [tags]>, "intent": {"language": "en-US", "optimizeFor": "accuracy"},
 "voice": <cast[speaker].voice if the shot has "speaker", else "wjSx1htPXMhP5clAfXOT" (Max)>, "model": "eleven_v3",
 "constraints": {"allowedProviders": {"tts": ["elevenlabs:eleven_v3"]}}}
```
If eleven_v3 fails, retry that shot once, then fall back to `eleven_multilingual_v2` (same constraint form) with the [tags] removed. Each result says `saved to <path>.wav` — note the
paths **in shot order**. Then:
```
python3 pipeline/collect_audio.py $WORK <path0> <path1> ...    # must print COLLECT_OK (fix any CHECK lines)
python3 pipeline/audio.py $WORK                                 # prints AUDIO_OK total=…  (aim 110–130 s)
```
If total > 135 s or < 105 s, adjust `tempo`/`gap` (0.9–1.0 / 0.3–0.6) or trim/add shots, re-voice only changed shots, re-run.

## 3. Preview and fix (≈3 min)
```
bash pipeline/preview.sh $WORK      # then Read $WORK/preview.jpg
```
Look at every thumbnail: characters visible and framed, faces readable, not too dark, no camera inside walls.
Fix story.json (camera shot/angle/focus, positions, time) and re-preview only if something is clearly wrong.

## 4. Render (≈2 h for 2 min; rendered at 720×1280/30fps, upscaled to 1080×1920 and interpolated to 60 fps at the end).
Background commands are limited to 2 h, so render in THREE parts of about N/3 shots. Part 1 (`run_in_background: true`, `timeout: 7200000`):
```
bash pipeline/render.sh $WORK $(seq 0 10) > $WORK/render1.log 2>&1; echo RENDER_DONE >> $WORK/render1.log
```
Poll in the foreground: `sleep 540; tail -3 $WORK/render1.log` (timeout 600000); after each poll encode finished shots with
`python3 pipeline/compose.py $WORK <ids>` (prints SEG_OK). When a part prints RENDER_DONE start the next part
(render2.log: shots 11–21, render3.log: 22–end; adjust to N). Never end your turn while a render runs. If a job dies or
SHOT_FAIL appears, re-run `bash pipeline/render.sh $WORK <missing ids>` (foreground, ≤2 shots per call). When all shots have SEG_OK:
```
python3 pipeline/finish.py $WORK $WORK/final.mp4      # ≈8 min: 1080p60 + captions + audio; prints FINISH_OK
```
Grab 4 frames (`ffmpeg -ss T -i $WORK/final.mp4 -frames:v 1 …`) and look at them once.

## 5. Host the file (public raw link) — one orphan branch per video: `media-<SLUG>`
Never touch other `media*` branches except to delete ones older than 3 days (their posts are already published).
GitHub rejects files over 100 MB — finish.py caps the bitrate so a 2-min video is ~70 MB; check with `ls -la`.
```
cd /home/claude && rm -rf media && mkdir media && cd media && git init -q && git checkout -q --orphan media-$SLUG \
  && git remote add origin https://github.com/liamlievens2005-eng/youtube-factory
mkdir videos && cp $WORK/final.mp4 videos/$SLUG.mp4 && git add -A \
  && git -c user.name=Claude -c user.email=noreply@anthropic.com commit -qm "video $SLUG" && git push -f origin HEAD:media-$SLUG
URL=https://raw.githubusercontent.com/liamlievens2005-eng/youtube-factory/media-$SLUG/videos/$SLUG.mp4
curl -sI $URL | grep -iE "^HTTP/2|content-length"     # must be 200 and the right size
# clean up: list remote media-* branches and delete the ones whose story date (stories.log) is more than 3 days old:
git ls-remote --heads origin 'media-*'      # then: git push origin --delete media-<old-slug>
```

## 6. Post (Buffer) — TWO videos per day, published at 16:00 and 20:00 Europe/Brussels
`mcp__Buffer__create_post` with channelId `6b0d20a28541f09ecbf233e0` (GalaPuschini, YouTube), `schedulingType: automatic`,
`text`: description, `assets: [{"video": {"url": URL, "metadata": {"title": title}}}]`,
`metadata.youtube`: `{"type":"short","title":title,"categoryId":"1","privacy":"public","madeForKids":false,"isAiGenerated":true}`.
Call `mcp__Buffer__list_posts` (status scheduled, this channel) and `get_account` (currentTime). Use `mode: customScheduled`
with `dueAt` = the EARLIEST free slot among 16:00 and 20:00 Europe/Brussels (`+01:00` in winter, `+02:00` in summer), starting
today, that is at least 10 minutes in the future and not already taken by a scheduled post. Never put two posts in one slot
and never more than 2 on one day (YouTube via Buffer allows only 2 per day).
Result must have `"status":"scheduled"` and the right `durationMs`.
If list_channels shows a different id for the YouTube channel, use that.

## 7. Log and notify
Append one line to `stories.log` on `main`: `YYYY-MM-DD | title | premise in 8 words`, commit, push (`git -c push.negotiate=true push`).
Then `PushNotification`: "New video posted: <title>" (or "New video scheduled for <day time>: <title>"). Also try `mcp__Speko__credits_balance_get`; if under $2, add "Speko credit low: $X".

Save each run's story.json to stories/<date>-<slug>.json too (small, useful as examples).
