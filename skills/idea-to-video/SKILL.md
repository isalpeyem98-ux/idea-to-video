---
name: idea-to-video
description: Turn a one-line idea into a finished short video with narration, music and subtitles using Pollinations text-to-video, text-to-speech and music models. Use when the user wants a short video, explainer, story, promo, teaser or social clip made from an idea or topic.
license: MIT
compatibility: Requires python3, ffmpeg and ffprobe on PATH, network access, and a Pollinations secret key (sk_...) in POLLINATIONS_API_KEY with paid balance (video models are paid-only).
metadata:
  author: idea-to-video contributors
  version: "1.0"
---

# Idea to video

You write the storyboard; `scripts/render.py` generates and assembles everything.
Result: one MP4 with a scene per 5-second clip, spoken narration, optional background
music, and an `.srt` subtitle file.

## Workflow

1. **Pin down the idea.** If the user gave a topic only, pick sensible defaults
   (tone, 4-6 scenes, 16:9) instead of asking many questions. Ask at most one
   question, and only if the idea is truly ambiguous.
2. **Write `storyboard.json`** (format below). Craft it, because quality lives here.
3. **Show the plan and cost:**
   `python3 scripts/render.py storyboard.json --dry-run`
4. **Get the user's approval of the cost.** Generation spends their paid balance:
   about 0.05 pollen per scene plus ~0.04 for music. Never pass `--yes` before
   the user has agreed.
5. **Render:** `python3 scripts/render.py storyboard.json -o video.mp4 --yes`
   Takes roughly 1-3 minutes. Clips are cached in `.idea-to-video/`, so re-running
   after editing one scene only pays for the changed scene.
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
- `music`: optional. Describe genre, instruments and mood. Omit for no music.
- `aspect`: `16:9`, `9:16` (shorts/reels) or `1:1`. The clip is cropped to fit.
- 3-8 scenes is the sweet spot; the script allows at most 12.

## Writing good scenes

- Each clip is **5 seconds, silent, no readable text**. Describe one clear subject
  and one motion (camera move or action). Never ask for on-screen words.
- Narration fits 5 seconds at about **10-14 words**. Longer narration freezes the
  last frame until the speech ends, so split long thoughts across scenes.
- Keep characters consistent by repeating the same short description of them in
  every scene ("a woman in a yellow raincoat") rather than using pronouns.
- Open with a hook, end with a payoff or call to action. Narration should
  carry the story; visuals should show it, not repeat it word for word.
- Avoid real people, brands and copyrighted characters.

## Setup and errors

- Key: create a secret key at https://enter.pollinations.ai/keys and export it
  as `POLLINATIONS_API_KEY`. Never paste it into chat, files or commits.
- `HTTP 402 INSUFFICIENT_BALANCE`: video models are paid-only; the user must top up
  at https://enter.pollinations.ai/top-up. Stop and tell them; do not retry.
- Other failures are retried automatically; if a scene keeps failing, rewrite its
  `visual` prompt (a content filter or odd prompt is the usual cause).
- Options: `--burn-subs` burns subtitles in, `--no-music`, `--voice NAME`,
  `--video-model`, `--tts-model`, `--music-model`. See `references/models.md`.
