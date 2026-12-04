#!/usr/bin/env python3
"""Render a storyboard into a short narrated video with Pollinations models.

Pipeline: one silent video clip per scene (text-to-video), one narration clip per
scene (text-to-speech), optional background music, then ffmpeg stitches
everything into a single MP4 (plus an .srt subtitle file).

Only the Python standard library and ffmpeg/ffprobe are required.
The API key is read from the POLLINATIONS_API_KEY environment variable.

    python3 render.py storyboard.json -o video.mp4 --dry-run   # show plan + cost
    python3 render.py storyboard.json -o video.mp4 --yes       # spend and render
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://gen.pollinations.ai"
DEFAULT_VIDEO_MODEL = "alibaba/wan-2.2-fast"  # 5 s silent clips, ~0.01 pollen per second
DEFAULT_TTS_MODEL = "openai/tts-1"
DEFAULT_MUSIC_MODEL = "google/lyria-3-clip-preview"  # flat-rate 30 s clip
CLIP_SECONDS = 5
VIDEO_PRICE_PER_SECOND = 0.01
MUSIC_PRICE = 0.04
TTS_PRICE_PER_SCENE = 0.001  # rough upper bound for a one-sentence narration
SIZES = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (720, 720)}
MAX_SCENES = 12


class RenderError(Exception):
    pass


def api_key():
    key = os.environ.get("POLLINATIONS_API_KEY") or os.environ.get("POLLINATIONS_KEY")
    if not key:
        raise RenderError(
            "No API key. Create a secret key (sk_...) at https://enter.pollinations.ai/keys "
            "and export it as POLLINATIONS_API_KEY."
        )
    return key


def fetch(path, params, kind, timeout=420, retries=2):
    """GET a generation endpoint and return the raw bytes, validating the type."""
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key()}"})
    last = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if data[:1] == b"{" or len(data) < 1000:
                raise RenderError(f"{kind}: unexpected response: {data[:200]!r}")
            if kind == "video" and b"ftyp" not in data[:64]:
                raise RenderError("video: response is not an MP4 file")
            return data
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            try:
                message = json.loads(body)["error"]["message"]
            except Exception:
                message = body[:200]
            if e.code in (401, 402, 403, 400):  # not worth retrying
                raise RenderError(f"{kind}: HTTP {e.code}: {message}")
            last = RenderError(f"{kind}: HTTP {e.code}: {message}")
        except (urllib.error.URLError, TimeoutError, RenderError) as e:
            last = e if isinstance(e, RenderError) else RenderError(f"{kind}: {e}")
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


def cache_path(workdir, kind, model, text, ext):
    digest = hashlib.sha1(f"{model}|{text}".encode()).hexdigest()[:16]
    return os.path.join(workdir, kind, f"{digest}.{ext}")


def cached(workdir, kind, model, text, ext, producer):
    """Return the cached file for this exact prompt, generating (and paying) only once."""
    path = cache_path(workdir, kind, model, text, ext)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = producer()
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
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
    text = str(scene["visual"]).strip()
    return f"{text}. {style}" if style else text


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def estimate(sb, use_music):
    n = len(sb["scenes"])
    video = n * CLIP_SECONDS * VIDEO_PRICE_PER_SECOND
    tts = n * TTS_PRICE_PER_SCENE
    music = MUSIC_PRICE if use_music else 0.0
    return video, tts, music


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard")
    ap.add_argument("-o", "--output", default="video.mp4")
    ap.add_argument("--workdir", default=".idea-to-video", help="cache for generated clips (re-runs are free)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and cost, spend nothing")
    ap.add_argument("--yes", action="store_true", help="confirm spending without asking")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--burn-subs", action="store_true", help="burn subtitles into the picture")
    ap.add_argument("--video-model", default=DEFAULT_VIDEO_MODEL)
    ap.add_argument("--tts-model", default=DEFAULT_TTS_MODEL)
    ap.add_argument("--music-model", default=DEFAULT_MUSIC_MODEL)
    ap.add_argument("--voice", default=None, help="overrides 'voice' in the storyboard")
    args = ap.parse_args()

    try:
        sb = load_storyboard(args.storyboard)
        scenes = sb["scenes"]
        music_prompt = "" if args.no_music else str(sb.get("music", "")).strip()
        voice = args.voice or sb.get("voice") or "nova"
        width, height = SIZES[sb.get("aspect", "16:9")]

        video_c, tts_c, music_c = estimate(sb, bool(music_prompt))
        print(f"Title: {sb.get('title', '(untitled)')}")
        print(f"{len(scenes)} scenes, {width}x{height}, voice '{voice}', "
              f"music: {'yes' if music_prompt else 'no'}")
        for i, s in enumerate(scenes, 1):
            words = len(str(s["narration"]).split())
            note = "  (long: the last frame will be held)" if words > 14 else ""
            print(f"  {i}. {s['visual'][:70]}  |  {words} words{note}")
        print(f"Estimated cost: video {video_c:.3f} + speech ~{tts_c:.3f} + music {music_c:.3f} "
              f"= ~{video_c + tts_c + music_c:.3f} pollen (new prompts only; cached clips are free)")
        if args.dry_run:
            return 0

        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            raise RenderError("ffmpeg and ffprobe must be installed and on PATH")
        api_key()
        if not args.yes:
            if not sys.stdin.isatty():
                raise RenderError("refusing to spend without confirmation: re-run with --yes")
            if input("Generate now? [y/N] ").strip().lower() != "y":
                print("Cancelled.")
                return 1

        wd = args.workdir
        os.makedirs(wd, exist_ok=True)

        def make_video(scene):
            prompt = visual_prompt(sb, scene)
            return cached(wd, "clips", args.video_model, prompt, "mp4", lambda: fetch(
                f"/video/{urllib.parse.quote(prompt, safe='')}",
                {"model": args.video_model, "duration": CLIP_SECONDS}, "video"))

        def make_speech(scene):
            text = str(scene["narration"]).strip()
            return cached(wd, "speech", f"{args.tts_model}|{voice}", text, "mp3", lambda: fetch(
                f"/audio/{urllib.parse.quote(text, safe='')}",
                {"model": args.tts_model, "voice": voice}, "speech", timeout=120))

        print("Generating clips and narration (about 30 s per clip, in parallel)...")
        with ThreadPoolExecutor(max_workers=3) as pool:
            video_jobs = [pool.submit(make_video, s) for s in scenes]
            speech_jobs = [pool.submit(make_speech, s) for s in scenes]
            music_job = None
            if music_prompt:
                music_job = pool.submit(lambda: cached(
                    wd, "music", args.music_model, music_prompt, "mp3", lambda: fetch(
                        f"/audio/{urllib.parse.quote(music_prompt, safe='')}",
                        {"model": args.music_model}, "music", timeout=300)))
            clips = [j.result() for j in video_jobs]
            speeches = [j.result() for j in speech_jobs]
            music = music_job.result() if music_job else None

        # One finished scene = picture + narration, padded so speech never gets cut off.
        scene_files, cues, t = [], [], 0.0
        for i, (clip, speech, scene) in enumerate(zip(clips, speeches, scenes), 1):
            narr = duration_of(speech)
            length = max(CLIP_SECONDS, narr + 0.5)
            hold = max(0.0, length - CLIP_SECONDS)
            out = os.path.join(wd, f"scene_{i:02}.mp4")
            vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                  f"crop={width}:{height},fps=24,setsar=1,"
                  f"tpad=stop_mode=clone:stop_duration={hold:.3f},format=yuv420p")
            run(["ffmpeg", "-y", "-v", "error", "-i", clip, "-i", speech,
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
            for n, (a, b, text) in enumerate(cues, 1):
                f.write(f"{n}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n\n")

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
