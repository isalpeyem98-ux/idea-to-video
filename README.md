# idea-to-video

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/?ref=badge)

An [Agent Skill](https://agentskills.io) that turns a one-line idea into a short,
narrated video with music and subtitles, using [Pollinations](https://pollinations.ai)
text-to-video, text-to-speech and music models.

> "Make a 30-second video about how bees make honey."

The agent writes a storyboard (scenes, narration, style, music); `render.py` generates
the clips, voice and soundtrack in parallel and stitches them together with ffmpeg.

## Install

Copy the skill folder into your agent's skills directory, for example for Claude Code:

```bash
cp -r skills/idea-to-video ~/.claude/skills/
```

Requirements: `python3`, `ffmpeg`/`ffprobe`, and Node.js for the Pollinations CLI.
Sign in once, with nothing to copy or paste:

```bash
npm i -g @pollinations/cli
polli auth login      # opens a browser
```

## Use

Ask your agent: *"Use idea-to-video to make a 20-second video about a lighthouse keeper."*
The skill shows the plan and estimated cost first and only generates after you agree.

| Mode | What you get | Cost |
|---|---|---|
| `slideshow` (default) | AI image per scene with a cinematic zoom, narration, subtitles. Free-tier models only | under 0.01 pollen for a short video |
| `--mode video` | AI video clip per scene. Video models are paid-only on Pollinations | about 0.05 pollen per scene |
| `--music` | adds a generated music bed (paid) | about 0.04 pollen |

Or run the script yourself:

```bash
python3 skills/idea-to-video/scripts/render.py storyboard.json --dry-run
python3 skills/idea-to-video/scripts/render.py storyboard.json -o video.mp4 --yes
python3 skills/idea-to-video/scripts/render.py storyboard.json --mode video --music -o video.mp4 --yes
```

Generated media is cached in `.idea-to-video/`, so tweaking one scene only regenerates that scene.

## Examples

Both were made from [`examples/demo-storyboard.json`](examples/demo-storyboard.json):

- [`examples/demo-slideshow.mp4`](examples/demo-slideshow.mp4): default free `slideshow` mode, with narration and subtitles.
- [`examples/demo.mp4`](examples/demo.mp4): `--mode video --music`, with AI video clips and a music bed (paid balance).

## License

MIT
