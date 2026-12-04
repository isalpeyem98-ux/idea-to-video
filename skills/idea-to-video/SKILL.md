---
name: idea-to-video
description: Turn a one-line idea into a finished short video with narration, music and subtitles using Pollinations text-to-video, text-to-speech and music models. Use when the user wants a short video, explainer, story, promo, teaser or social clip made from an idea or topic.
license: MIT
compatibility: Requires python3, ffmpeg/ffprobe and Node.js (for the Pollinations CLI, `polli`) on PATH, network access, and a one-time browser sign-in with `polli auth login`. Default mode uses only free-tier models; video mode needs paid balance.
metadata:
  author: idea-to-video contributors
  version: "1.0"
---

# Idea to video

You write the storyboard; `scripts/render.py` generates and assembles everything.
Result: one MP4 with a scene per beat of the story, spoken narration, an `.srt`
subtitle file and optional background music.

Two modes:

| Mode | Picture | Models | Needs |
|---|---|---|---|
| `slideshow` (default) | one AI image per scene with a slow cinematic zoom | `black-forest-labs/flux.1-schnell` + `openai/tts-1` | free tier, about 0.006 pollen for 2 scenes |
| `video` (`--mode video`) | one 5-second AI video clip per scene | `alibaba/wan-2.2-fast` | paid balance (every Pollinations video model is paid-only), about 0.05 pollen per scene |

Background music (`--music`) is opt-in and needs paid balance (`google/lyria-3-clip-preview`).

## Workflow

1. **Pin down the idea.** If the user gave a topic only, pick sensible defaults
   (tone, 4-6 scenes, 16:9) instead of asking many questions. Ask at most one
   question, and only if the idea is truly ambiguous.
2. **Write `storyboard.json`** (format below). Craft it, because quality lives here.
3. **Show the plan and cost:**
   `python3 scripts/render.py storyboard.json --dry-run`
4. **Get the user's approval before spending.** Default slideshow mode costs a fraction
   of a cent. Offer `--mode video` and `--music` as paid upgrades and say what they cost;
   never pass `--yes` for paid options before the user has agreed.
5. **Render:** `python3 scripts/render.py storyboard.json -o video.mp4 --yes`
   Takes roughly 1-3 minutes. Media is cached in `.idea-to-video/`, so re-running
   after editing one scene only regenerates the changed scene.
6. **Check the result** (`ffprobe` for duration; look at the `.srt`), then give
   the user the path to `video.mp4`.

## Storyboard format

```json
{
  "title": "The last lighthouse keeper",
  "style": "cinematic, moody blue hour, 35mm film grain, shallow depth of field",
  "voice": "onyx",
  "music": "slow ambient piano with distant strings, melancholic",
  "aspect": "16:9",
  "scenes": [
    {"visual": "A weathered lighthouse on a cliff at dusk, waves crashing below",
     "narration": "For forty years, one man kept the light burning."},
    {"visual": "Close-up of an old hand lighting a brass lantern, warm glow on the face",
     "narration": "Every night, the same ritual."}
  ]
}
```

- `style`: appended to every scene prompt. This is what keeps scenes looking like
  one film, so always set it.
- `voice` (openai/tts-1): alloy, echo, fable, onyx, nova, shimmer. `onyx` suits
  serious narration, `nova` is warm and upbeat, `fable` suits stories.
- `music`: optional. Describe genre, instruments and mood. Only used with `--music`.
- `mode`: optional, `slideshow` (default) or `video`. `--mode` on the command line wins.
- `aspect`: `16:9`, `9:16` (shorts/reels) or `1:1`. The clip is cropped to fit.
- 3-8 scenes is the sweet spot; the script allows at most 12.

## Writing good scenes

- Describe **one clear subject, no readable text** per scene. In video mode also add
  one motion (camera move or action); in slideshow mode the zoom provides the motion.
- Aim for **10-20 words** of narration per scene. In slideshow mode a scene lasts as long
  as its narration; in video mode a clip is 5 seconds and the last frame is held if the
  narration runs longer.
- Keep characters consistent by repeating the same short description of them in
  every scene ("a woman in a yellow raincoat") rather than using pronouns.
- Open with a hook, end with a payoff or call to action. Narration should
  carry the story; visuals should show it, not repeat it word for word.
- Avoid real people, brands and copyrighted characters.

## Setup and errors

- Sign in once, no key to copy: `npm i -g @pollinations/cli`, then `polli auth login`
  (opens a browser). For agent-assisted login run `polli --json auth login --no-browser`
  and show the user the verification URL and code it prints.
- "not signed in": run the login above. "needs paid balance" (HTTP 402): video mode and
  music need a paid balance; tell the user, offer top-up at
  https://enter.pollinations.ai/top-up or the free slideshow mode. Do not retry.
- Other failures are retried automatically; if a scene keeps failing, rewrite its
  `visual` prompt.
- Options: `--burn-subs`, `--voice NAME`, `--image-model`, `--video-model`, `--tts-model`,
  `--music-model`. See `references/models.md`.
