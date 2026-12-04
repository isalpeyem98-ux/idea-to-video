# idea-to-video

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/?ref=badge)

An [Agent Skill](https://agentskills.io) that turns **one idea into a short narrated video** with
subtitles, using [Pollinations](https://pollinations.ai) image, speech, video and music models.
Your coding agent writes the storyboard; a small script generates and assembles everything.

![Preview: how bees make honey, 4 scenes made from a one-line idea](examples/preview.gif)

> *"Make a short video about how bees make honey."* → [`examples/honey-slideshow.mp4`](examples/honey-slideshow.mp4)
> (16 s, 4 scenes, narration + subtitles, generated in 35 s for about 0.012 pollen, free-tier models only)

## How it works

```
idea ──► agent writes storyboard.json ──► render.py ──► video.mp4 + video.srt
         (scenes, narration, style)        │
                                           ├─ image per scene   polli gen image   (free tier)
                                           ├─ narration         polli gen audio   (free tier)
                                           ├─ zoom + assemble   ffmpeg
                                           └─ optional: video clips, music        (paid balance)
```

- **Plans before it spends.** `--dry-run` prints the scenes and the estimated cost; nothing is generated until you confirm.
- **Free by default.** The default `slideshow` mode uses only models that work on the free tier.
- **Re-runs are free.** Media is cached per prompt, so editing one scene regenerates only that scene.
- **No keys to paste.** It generates through the Pollinations CLI, so you sign in once with your browser.

## Install

```bash
# 1. the skill (example: Claude Code)
cp -r skills/idea-to-video ~/.claude/skills/

# 2. one-time sign-in, no key to copy (needs Node.js)
npm i -g @pollinations/cli
polli auth login
```

You also need `python3` and `ffmpeg`/`ffprobe` (standard library only, nothing to `pip install`).

## Use

Ask your agent: *"Use idea-to-video to make a 20-second video about a lighthouse keeper."*

Or run the script yourself on a [storyboard](skills/idea-to-video/storyboard.example.json):

```bash
python3 skills/idea-to-video/scripts/render.py storyboard.json --dry-run          # plan + cost
python3 skills/idea-to-video/scripts/render.py storyboard.json -o video.mp4 --yes # generate
```

| Mode | What you get | Cost |
|---|---|---|
| `slideshow` (default) | AI image per scene with a cinematic zoom, narration, subtitles. Free-tier models only | about 0.003 pollen per scene |
| `--mode video` | AI video clip per scene. Every Pollinations video model is paid-only | about 0.05 pollen per scene |
| `--music` | adds a generated music bed (paid) | about 0.04 pollen |

Also: `--burn-subs` (subtitles in the picture), `--voice`, `--image-model`, `--video-model`,
`--tts-model`, `--music-model`, and `--workdir` for the cache folder.

## Storyboard

```json
{
  "title": "How bees make honey",
  "style": "macro nature documentary, golden light, shallow depth of field",
  "voice": "fable",
  "aspect": "16:9",
  "scenes": [
    {"visual": "A honeybee lands on a yellow flower in a sunny meadow",
     "narration": "It starts with a single bee and a single flower."}
  ]
}
```

`style` is added to every scene so they look like one film. `aspect` is `16:9`, `9:16` or `1:1`.
Up to 12 scenes. Writing tips for agents are in [`SKILL.md`](skills/idea-to-video/SKILL.md).

## Examples

| File | Mode | Notes |
|---|---|---|
| [`examples/honey-slideshow.mp4`](examples/honey-slideshow.mp4) | `slideshow` (free) | 4 scenes, subtitles burned in, [`.srt`](examples/honey-slideshow.srt) alongside |
| [`examples/demo.mp4`](examples/demo.mp4) | `--mode video --music` | 2 scenes with AI video clips and a music bed (paid balance) |

Storyboards: [`storyboard.example.json`](skills/idea-to-video/storyboard.example.json) and
[`examples/demo-storyboard.json`](examples/demo-storyboard.json).

## Limits

- Slideshow scenes are stills with motion, not animation. Use `--mode video` for real motion.
- Video clips are 5 seconds, silent, and cannot render readable text. Narration is added separately.
- `9:16` and `1:1` in video mode are cropped from the 16:9 clip.
- Generated media follows the content rules of the underlying Pollinations models.

## Test

```bash
python3 -m unittest discover tests     # offline: no network, no spending
```

## License

MIT
