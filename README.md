# idea-to-video

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/?ref=badge)

An [Agent Skill](https://agentskills.io) that turns a one-line idea into a short,
narrated video with music and subtitles, using [Pollinations](https://pollinations.ai)
text-to-video, text-to-speech and music models.

> "Make a 30-second video about how bees make honey."

The agent writes a storyboard (scenes, narration, style, music); `render.py` generates
the clips, voice and soundtrack in parallel and stitches them together with ffmpeg.

## Example

[`examples/demo.mp4`](examples/demo.mp4) was generated from [`examples/demo-storyboard.json`](examples/demo-storyboard.json): 2 scenes, narration, music and subtitles, for about 0.14 pollen.

## Install

Copy the skill folder into your agent's skills directory, for example for Claude Code:

```bash
cp -r skills/idea-to-video ~/.claude/skills/
```

Requirements: `python3`, `ffmpeg`/`ffprobe`, and a Pollinations secret key with paid
balance (video models are paid-only), exported as `POLLINATIONS_API_KEY`.
Create one at https://enter.pollinations.ai/keys.

## Use

Ask your agent: *"Use idea-to-video to make a 20-second video about a lighthouse keeper."*
The skill shows the plan and estimated cost first and only spends after you agree.
A 5-scene video costs roughly 0.25-0.30 pollen.

Or run the script yourself:

```bash
python3 skills/idea-to-video/scripts/render.py storyboard.json --dry-run
python3 skills/idea-to-video/scripts/render.py storyboard.json -o video.mp4 --yes
```

Generated clips are cached in `.idea-to-video/`, so tweaking one scene only regenerates that scene.

## License

MIT
