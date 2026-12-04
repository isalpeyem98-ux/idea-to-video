#!/usr/bin/env python3
"""Render a storyboard into a short narrated video with Pollinations models.

Two modes:
  slideshow (default)  one AI image per scene with a slow cinematic zoom.
                       Uses only models available to free users.
  video                one 5-second AI video clip per scene (paid balance only).
Both add text-to-speech narration (free) and write an .srt subtitle file.
Background music is opt-in with --music (music models need paid balance).

Generation goes through the Pollinations CLI (`polli`), so users sign in once with
`polli auth login`; nobody pastes a secret key. Needs: python3, ffmpeg, node (for polli).

    python3 render.py storyboard.json -o video.mp4 --dry-run   # show plan + cost
    python3 render.py storyboard.json -o video.mp4 --yes       # generate
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

DEFAULT_IMAGE_MODEL = "black-forest-labs/flux.1-schnell"  # free tier
DEFAULT_TTS_MODEL = "openai/tts-1"  # free tier
DEFAULT_VIDEO_MODEL = "alibaba/wan-2.2-fast"  # paid, 5 s silent clips
DEFAULT_MUSIC_MODEL = "google/lyria-3-clip-preview"  # paid, 30 s clip
CLIP_SECONDS = 5
IMAGE_PRICE = 0.002
TTS_PRICE_PER_SCENE = 0.001  # rough upper bound for one sentence
VIDEO_PRICE_PER_SECOND = 0.01
MUSIC_PRICE = 0.04
FPS = 24
SIZES = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (720, 720)}
MAX_SCENES = 12
INSTALL_HINT = ("Sign in once with the Pollinations CLI: `npm i -g @pollinations/cli` then "
                "`polli auth login` (opens a browser; no key to copy).")


class RenderError(Exception):
    pass


def polli_cmd():
    if shutil.which("polli"):
        return ["polli"]
    if shutil.which("npx"):
        return ["npx", "-y", "@pollinations/cli"]
    raise RenderError("The Pollinations CLI is missing. Install Node.js, then run "
                      "`npm i -g @pollinations/cli`. " + INSTALL_HINT)


def explain_failure(kind, text):
    low = text.lower()
    tail = text.strip()[-300:]
    if "401" in low or "not logged in" in low or "unauthorized" in low or "api key" in low:
        return f"{kind}: not signed in. {INSTALL_HINT}"
    if "402" in low or "balance" in low:
        return (f"{kind}: this model needs paid balance (top up at "
                f"https://enter.pollinations.ai/top-up) or use the default free slideshow mode. {tail}")
    return f"{kind}: {tail}"


def gen(kind, args, out_path, timeout=420, retries=2):
    """Run `polli gen <kind> ...` and write the result to out_path atomically."""
    tmp = os.path.join(os.path.dirname(out_path), "tmp_" + os.path.basename(out_path))
    cmd = polli_cmd() + ["gen", *args, "--output", tmp]
    last = None
    for _ in range(retries + 1):
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            last = RenderError(f"{kind}: timed out after {timeout}s")
            continue
        out = (proc.stderr or "") + (proc.stdout or "")
        if proc.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1000:
            with open(tmp, "rb") as f:
                if f.read(1) != b"{":
                    os.replace(tmp, out_path)
                    return out_path
        if os.path.exists(tmp):
            os.remove(tmp)
        last = RenderError(explain_failure(kind, out))
        low = out.lower()
        if any(s in low for s in ("401", "402", "balance", "not logged in", "unauthorized")):
            break  # retrying cannot fix auth or balance
    raise last


def run(cmd, cwd=None):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RenderError(f"{cmd[0]} failed:\n{proc.stderr[-1500:]}")
    return proc.stdout


def duration_of(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", path])
    return float(out.strip())


def cache_path(workdir, kind, key, text, ext):
    digest = hashlib.sha1(f"{key}|{text}".encode()).hexdigest()[:16]
    return os.path.join(workdir, kind, f"{digest}.{ext}")


def cached(workdir, kind, key, text, ext, producer):
    """Return the cached file for this exact prompt, generating it only once."""
    path = cache_path(workdir, kind, key, text, ext)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        producer(path)
    return path


def load_storyboard(path):
    with open(path, encoding="utf-8") as f:
        sb = json.load(f)
    scenes = sb.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise RenderError("storyboard needs a non-empty 'scenes' list")
    if len(scenes) > MAX_SCENES:
        raise RenderError(f"at most {MAX_SCENES} scenes (got {len(scenes)}); shorten the idea")
    for i, s in enumerate(scenes, 1):
        if not str(s.get("visual", "")).strip():
            raise RenderError(f"scene {i} has no 'visual' prompt")
        if not str(s.get("narration", "")).strip():
            raise RenderError(f"scene {i} has no 'narration'")
    if sb.get("aspect", "16:9") not in SIZES:
        raise RenderError(f"aspect must be one of {', '.join(SIZES)}")
    return sb


def visual_prompt(sb, scene):
    style = str(sb.get("style", "")).strip()
    text = str(scene["visual"]).strip().lstrip("- ")
    return f"{text}. {style}" if style else text


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard")
    ap.add_argument("-o", "--output", default="video.mp4")
    ap.add_argument("--mode", choices=["slideshow", "video"], default=None,
                    help="slideshow (free, default) or video (paid video clips); overrides 'mode' in the storyboard")
    ap.add_argument("--music", action="store_true", help="add background music from the storyboard's 'music' prompt (paid)")
    ap.add_argument("--workdir", default=".idea-to-video", help="cache for generated media (re-runs are free)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and cost, spend nothing")
    ap.add_argument("--yes", action="store_true", help="confirm spending without asking")
    ap.add_argument("--burn-subs", action="store_true", help="burn subtitles into the picture")
    ap.add_argument("--image-model", default=DEFAULT_IMAGE_MODEL)
    ap.add_argument("--video-model", default=DEFAULT_VIDEO_MODEL)
    ap.add_argument("--tts-model", default=DEFAULT_TTS_MODEL)
    ap.add_argument("--music-model", default=DEFAULT_MUSIC_MODEL)
    ap.add_argument("--voice", default=None, help="overrides 'voice' in the storyboard")
    args = ap.parse_args()

    try:
        sb = load_storyboard(args.storyboard)
        scenes = sb["scenes"]
        mode = args.mode or sb.get("mode") or "slideshow"
        if mode not in ("slideshow", "video"):
            raise RenderError("mode must be 'slideshow' or 'video'")
        music_prompt = str(sb.get("music", "")).strip() if args.music else ""
        if args.music and not music_prompt:
            raise RenderError("--music needs a 'music' prompt in the storyboard")
        voice = args.voice or sb.get("voice") or "nova"
        width, height = SIZES[sb.get("aspect", "16:9")]

        n = len(scenes)
        visual_cost = n * (IMAGE_PRICE if mode == "slideshow" else CLIP_SECONDS * VIDEO_PRICE_PER_SECOND)
        total = visual_cost + n * TTS_PRICE_PER_SCENE + (MUSIC_PRICE if music_prompt else 0.0)
        paid = mode == "video" or bool(music_prompt)
        print(f"Title: {sb.get('title', '(untitled)')}")
        print(f"{n} scenes, {width}x{height}, mode: {mode}, voice '{voice}', "
              f"music: {'yes' if music_prompt else 'no'}")
        for i, s in enumerate(scenes, 1):
            words = len(str(s["narration"]).split())
            note = "  (long narration)" if words > 25 else ""
            print(f"  {i}. {s['visual'][:70]}  |  {words} words{note}")
        print(f"Estimated cost: ~{total:.3f} pollen (new prompts only; cached media is free). "
              f"{'Needs paid balance.' if paid else 'Uses only free-tier models.'}")
        if args.dry_run:
            return 0

        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            raise RenderError("ffmpeg and ffprobe must be installed and on PATH")
        polli_cmd()
        if paid and not args.yes and not sys.stdin.isatty():
            raise RenderError("refusing to spend paid balance without confirmation: re-run with --yes")
        if not args.yes and sys.stdin.isatty():
            if input("Generate now? [y/N] ").strip().lower() != "y":
                print("Cancelled.")
                return 1
        elif not args.yes:
            raise RenderError("refusing to run without confirmation: re-run with --yes")

        wd = args.workdir
        os.makedirs(wd, exist_ok=True)

        def make_visual(scene):
            prompt = visual_prompt(sb, scene)
            if mode == "video":
                return cached(wd, "clips", args.video_model, prompt, "mp4", lambda out: gen(
                    "video", ["video", prompt, "--model", args.video_model,
                              "--duration", str(CLIP_SECONDS)], out))
            key = f"{args.image_model}|{width}x{height}"
            return cached(wd, "images", key, prompt, "jpg", lambda out: gen(
                "image", ["image", prompt, "--model", args.image_model,
                          "--width", str(width), "--height", str(height)], out, timeout=180))

        def make_speech(scene):
            text = str(scene["narration"]).strip().lstrip("- ")
            return cached(wd, "speech", f"{args.tts_model}|{voice}", text, "mp3", lambda out: gen(
                "speech", ["audio", text, "--model", args.tts_model, "--voice", voice], out, timeout=120))

        print("Generating media (in parallel)...")
        with ThreadPoolExecutor(max_workers=3) as pool:
            visual_jobs = [pool.submit(make_visual, s) for s in scenes]
            speech_jobs = [pool.submit(make_speech, s) for s in scenes]
            music_job = None
            if music_prompt:
                music_job = pool.submit(lambda: cached(
                    wd, "music", args.music_model, music_prompt, "mp3", lambda out: gen(
                        "music", ["audio", music_prompt, "--model", args.music_model], out, timeout=300)))
            visuals = [j.result() for j in visual_jobs]
            speeches = [j.result() for j in speech_jobs]
            music = music_job.result() if music_job else None

        # One finished scene = picture + narration, long enough that speech is never cut off.
        scene_files, cues, t = [], [], 0.0
        for i, (visual, speech, scene) in enumerate(zip(visuals, speeches, scenes), 1):
            narr = duration_of(speech)
            out = os.path.join(wd, f"scene_{i:02}.mp4")
            if mode == "video":
                length = max(CLIP_SECONDS, narr + 0.5)
                hold = max(0.0, length - CLIP_SECONDS)
                vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                      f"crop={width}:{height},fps={FPS},setsar=1,"
                      f"tpad=stop_mode=clone:stop_duration={hold:.3f},format=yuv420p")
                src = ["-i", visual]
            else:
                length = max(3.5, narr + 0.6)
                frames = max(1, math.ceil(length * FPS))
                zoom = (f"1+0.12*on/{frames}" if i % 2 else f"1.12-0.12*on/{frames}")
                vf = (f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
                      f"crop={width * 2}:{height * 2},"
                      f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                      f"d={frames}:s={width}x{height}:fps={FPS},setsar=1,format=yuv420p")
                src = ["-i", visual]
            run(["ffmpeg", "-y", "-v", "error", *src, "-i", speech,
                 "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100,apad=whole_dur={length:.3f}[a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 "-c:a", "aac", "-ac", "2", "-ar", "44100", out])
            scene_files.append(os.path.basename(out))
            cues.append((t, t + min(length, narr + 0.3), str(scene["narration"]).strip()))
            t += length

        listing = os.path.join(wd, "concat.txt")
        with open(listing, "w") as f:
            f.writelines(f"file '{name}'\n" for name in scene_files)
        joined = os.path.join(wd, "joined.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listing,
             "-c", "copy", joined])

        srt = os.path.splitext(args.output)[0] + ".srt"
        with open(srt, "w", encoding="utf-8") as f:
            for k, (a, b, text) in enumerate(cues, 1):
                f.write(f"{k}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n\n")

        final_cmd = ["ffmpeg", "-y", "-v", "error", "-i", "joined.mp4"]
        vfilter = []
        if args.burn_subs:
            shutil.copy(srt, os.path.join(wd, "subs.srt"))
            vfilter = ["-vf", "subtitles=subs.srt:force_style='FontSize=18,Outline=2'"]
        if music:
            shutil.copy(music, os.path.join(wd, "music.mp3"))
            final_cmd += ["-stream_loop", "-1", "-i", "music.mp3", *vfilter,
                          "-filter_complex",
                          f"[1:a]volume=0.14,afade=t=out:st={max(0, t - 2):.2f}:d=2[m];"
                          "[0:a][m]amix=inputs=2:duration=first:dropout_transition=0,volume=2,alimiter=limit=0.95[a]",
                          "-map", "0:v", "-map", "[a]", "-c:v", "libx264" if vfilter else "copy"]
        else:
            final_cmd += [*vfilter, "-map", "0:v", "-map", "0:a",
                          "-c:v", "libx264" if vfilter else "copy"]
        if vfilter:
            final_cmd += ["-preset", "veryfast", "-crf", "20"]
        final_cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest",
                      "-movflags", "+faststart", os.path.abspath(args.output)]
        run(final_cmd, cwd=wd)

        print(f"Done: {args.output} ({duration_of(args.output):.1f} s), subtitles: {srt}")
        return 0
    except RenderError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
