"""Run with python3 -m unittest -v. Optional FFmpeg integration."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from robot_inspect import compare, read_csv, read_videos

ROOT = Path(__file__).resolve().parent
EX = ROOT / "examples"


class CheckEpisodes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "robot_inspect.py"), str(EX / "actions.csv"), *args],
            capture_output=True, text=True, check=False,
        )

    def test_same_total_different_episodes(self):
        run = self.cli("--counts", EX / "mismatch.csv")
        self.assertEqual(run.returncode, 1)
        r = json.loads(run.stdout)
        self.assertFalse(r["ok"])
        self.assertEqual(r["action_rows"], r["video_frames"])
        self.assertEqual([(i["episode_index"], i["rows"], i["frames"]) for i in r["issues"]],
                         [(0, 2, 1), (1, 2, 3)])

    def test_reversed_manifest_order(self):
        run = self.cli("--counts", EX / "aligned.csv")
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout)["issues"], [])

    def test_ids_matter_even_if_counts_match(self):
        r = compare({4: 8, 0: 10}, {9: 8, 0: 10})
        self.assertEqual([i["issue"] for i in r["issues"]], ["missing_video", "extra_video"])
        self.assertIsNone(r["issues"][0]["frames"])

    def test_zero_is_different_from_missing(self):
        self.assertEqual(compare({3: 2}, {3: 0})["issues"][0]["issue"], "frame_count")

    def test_bom_and_non_contiguous_action_rows(self):
        path = self.folder / "rows.csv"
        path.write_text("episode_index\n01\n7\n1\n", encoding="utf-8-sig")
        self.assertEqual(read_csv(path), {1: 2, 7: 1})

    def test_invalid_counts_rejected(self):
        path = self.folder / "bad.csv"
        for data in ["", "7,-1", "7,2.0", "7,1\n07,2", ",1", "7", "7,2,3"]:
            with self.subTest(data=data):
                path.write_text("episode_index,frames\n" + data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_csv(path, manifest=True)

    def test_invalid_directory_reports_error(self):
        run = self.cli("--videos", self.folder)
        self.assertEqual(run.returncode, 2)
        self.assertIn("no MP4", run.stderr)
        self.assertFalse(run.stdout)

    def test_refuse_ambiguous_camera_folder(self):
        for name in ["episode_001.mp4", "shard_0.mp4"]:
            with tempfile.TemporaryDirectory(dir=self.folder) as tmp:
                root = Path(tmp)
                (root / "episode_1.mp4").touch()
                (root / name).touch()
                with patch("robot_inspect.probe") as probe, self.assertRaises(ValueError):
                    read_videos(root)
                probe.assert_not_called()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_decoded_mp4s(self):
        for i, color, frames in [(0, "red", 1), (1, "blue", 3)]:
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                f"color=c={color}:s=32x32:r=1", "-frames:v", str(frames), "-c:v", "mpeg4",
                str(self.folder / f"episode_{i:03}.mp4"),
            ], check=True)
        run = self.cli("--videos", self.folder)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(run.stdout, self.cli("--counts", EX / "mismatch.csv").stdout)


if __name__ == "__main__":
    unittest.main()
