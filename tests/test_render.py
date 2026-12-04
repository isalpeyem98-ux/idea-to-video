"""Offline tests: no network, no API calls, no ffmpeg needed.  Run: python3 -m unittest discover tests"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "skills", "idea-to-video", "scripts", "render.py")
EXAMPLE = os.path.join(ROOT, "skills", "idea-to-video", "storyboard.example.json")

spec = importlib.util.spec_from_file_location("render", SCRIPT)
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


def write_storyboard(data):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(data, f)
    f.close()
    return f.name


class StoryboardTests(unittest.TestCase):
    def test_example_storyboard_is_valid(self):
        sb = render.load_storyboard(EXAMPLE)
        self.assertGreaterEqual(len(sb["scenes"]), 3)

    def test_rejects_empty_scenes(self):
        with self.assertRaises(render.RenderError):
            render.load_storyboard(write_storyboard({"scenes": []}))

    def test_rejects_missing_narration(self):
        with self.assertRaises(render.RenderError):
            render.load_storyboard(write_storyboard({"scenes": [{"visual": "a fox"}]}))

    def test_rejects_too_many_scenes(self):
        scenes = [{"visual": "a", "narration": "b"}] * (render.MAX_SCENES + 1)
        with self.assertRaises(render.RenderError):
            render.load_storyboard(write_storyboard({"scenes": scenes}))

    def test_rejects_unknown_aspect(self):
        sb = {"aspect": "4:3", "scenes": [{"visual": "a", "narration": "b"}]}
        with self.assertRaises(render.RenderError):
            render.load_storyboard(write_storyboard(sb))


class HelperTests(unittest.TestCase):
    def test_srt_time(self):
        self.assertEqual(render.srt_time(0), "00:00:00,000")
        self.assertEqual(render.srt_time(3661.5), "01:01:01,500")

    def test_style_is_appended_to_every_prompt(self):
        sb = {"style": "film grain"}
        self.assertEqual(render.visual_prompt(sb, {"visual": "A fox"}), "A fox. film grain")
        self.assertEqual(render.visual_prompt({}, {"visual": "A fox"}), "A fox")

    def test_prompt_cannot_look_like_a_cli_flag(self):
        self.assertFalse(render.visual_prompt({}, {"visual": "--model evil"}).startswith("-"))

    def test_cache_path_depends_on_prompt_and_model(self):
        a = render.cache_path("w", "clips", "m1", "fox", "mp4")
        self.assertEqual(a, render.cache_path("w", "clips", "m1", "fox", "mp4"))
        self.assertNotEqual(a, render.cache_path("w", "clips", "m2", "fox", "mp4"))
        self.assertNotEqual(a, render.cache_path("w", "clips", "m1", "owl", "mp4"))

    def test_defaults_are_free_tier_models(self):
        # Default models must work without paid balance; paid ones are opt-in.
        self.assertEqual(render.DEFAULT_IMAGE_MODEL, "black-forest-labs/flux.1-schnell")
        self.assertEqual(render.DEFAULT_TTS_MODEL, "openai/tts-1")


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)

    def test_dry_run_spends_nothing_and_shows_cost(self):
        proc = self.run_cli(EXAMPLE, "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Uses only free-tier models", proc.stdout)

    def test_video_mode_and_music_are_flagged_as_paid(self):
        with open(EXAMPLE, encoding="utf-8") as f:
            sb = json.load(f)
        path = write_storyboard(sb)
        proc = self.run_cli(path, "--mode", "video", "--music", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Needs paid balance", proc.stdout)

    def test_refuses_to_spend_without_confirmation(self):
        proc = subprocess.run([sys.executable, SCRIPT, EXAMPLE], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)
        self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
