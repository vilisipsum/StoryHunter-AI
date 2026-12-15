import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from media_qa import check_media


class MediaQAFailureTests(unittest.TestCase):
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            report = check_media(Path(folder) / "absent.mp4", 3)
        self.assertIsNone(report["duration"])
        self.assertIn("missing", report["mechanical_issues"][0])

    def test_timeout_does_not_leak_process_details(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "exists.mp4"
            path.touch()
            with patch("media_qa._run", side_effect=subprocess.TimeoutExpired(
                ["private-output"], 30, stderr=b"secret-provider-log",
            )):
                report = check_media(path, 3)
        self.assertEqual(report["mechanical_issues"], ["Media inspection timed out."])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg unavailable")
class MediaQAFixtureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def fixture(self, video_seconds=3, silent=False, size="180x320"):
        path = self.root / "sample.mp4"
        audio = "anullsrc=r=48000:cl=mono:d=3" if silent else "sine=f=420:r=48000:d=3"
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
            f"color=c=black:s={size}:r=12:d={video_seconds}",
            "-f", "lavfi", "-i", audio, "-c:v", "libx264", "-threads", "2",
            "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
        ], check=True, capture_output=True, timeout=30)
        return path

    def test_valid_portrait(self):
        report = check_media(self.fixture(), 3)
        self.assertEqual(report["mechanical_issues"], [])
        self.assertEqual(report["video_duration"], 3)
        self.assertEqual(report["audio_duration"], 3)

    def test_audit_reproduction_short_video_and_silent_audio(self):
        report = check_media(self.fixture(video_seconds=1, silent=True), 3)
        self.assertEqual(report["duration"], 3)
        self.assertEqual(report["video_duration"], 1)
        issues = " ".join(report["mechanical_issues"])
        self.assertIn("video stream does not cover", issues)
        self.assertIn("timestamps do not align", issues)
        self.assertIn("silent or nearly silent", issues)

    def test_silent_narration_at_correct_duration(self):
        report = check_media(self.fixture(silent=True), 3)
        self.assertEqual(report["mechanical_issues"], [
            "Rendered narration is silent or nearly silent.",
        ])

    def test_landscape_rejected(self):
        report = check_media(self.fixture(size="320x180"), 3)
        self.assertIn("Rendered video must use a 9:16 aspect ratio.", report["mechanical_issues"])

    def test_corrupt_input(self):
        path = self.root / "corrupt.mp4"
        path.write_bytes(b"not an mp4")
        report = check_media(path, 3)
        self.assertIsNone(report["duration"])
        self.assertEqual(report["mechanical_issues"], ["Rendered media is corrupt or unreadable."])


if __name__ == "__main__":
    unittest.main()
