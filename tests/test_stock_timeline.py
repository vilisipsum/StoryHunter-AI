import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from integrations.stock_timeline import _frames, _provenance, render_stock_timeline


def scene(number, term, start, end):
    return {"scene": number, "search_term": term, "start": round(start / 30, 3),
            "end": round(end / 30, 3), "start_frame": start, "end_frame": end}


def asset(ident):
    return SimpleNamespace(provider="pexels", url="https://media.example/private.mp4?key=DO-NOT-EXPORT",
                           source_info={"asset_id": ident,
                                        "source_page": f"https://www.pexels.com/video/{ident}/?key=DO-NOT-EXPORT",
                                        "creator": {"name": "Alex", "profile_page": "https://www.pexels.com/@alex/"},
                                        "rendition": {"id": "small", "width": 720, "height": 1280}})


class StockTimelineTests(unittest.TestCase):
    def test_frame_plan_rejects_gaps_and_mismatched_timing(self):
        self.assertEqual(list(_frames([scene(1, "forest", 0, 11), scene(2, "river", 11, 24)])),
                         [(1, "forest", 0, 11), (2, "river", 11, 24)])
        for draft in ([scene(1, "forest", 0, 11), scene(2, "river", 12, 24)],
                      [{**scene(1, "forest", 0, 11), "end": 19}]):
            with self.assertRaises(ValueError):
                list(_frames(draft))

    def test_only_provider_pages_are_persisted(self):
        a = asset(123)
        record = _provenance(a, "pexels")
        self.assertEqual(record["asset_id"], "123")
        self.assertEqual(record["source_page"], "https://www.pexels.com/video/123/")
        self.assertNotIn("DO-NOT-EXPORT", json.dumps(record))
        a.source_info["source_page"] = "https://www.pexels.com@unrelated.example/video"
        self.assertIsNone(_provenance(a, "pexels"))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_exact_scene_boundary_and_selected_asset_manifest(self):
        with TemporaryDirectory() as directory:
            work = Path(directory)
            files = {}
            for ident, color, duration in [(100, "blue", 0.2), (101, "red", 1), (102, "green", 1)]:
                path = work / f"{ident}.mp4"
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                                "-i", f"color=c={color}:s=144x256:r=30:d={duration}",
                                "-c:v", "libx264", "-threads", "2", path], check=True)
                files[ident] = path
            queries = []

            def search(term, minimum):
                queries.append((term, minimum))
                return [asset(100), asset(101)] if term == "forest" else [asset(102)]

            def fetch(result, cache):
                return files[result.source_info["asset_id"]]

            output = work / "raw.mp4"
            render_stock_timeline([scene(1, "forest", 0, 22), scene(2, "river", 22, 37)],
                                  "pexels", output, search, fetch)
            self.assertEqual(queries, [("forest", 1), ("river", 1)])
            report = json.loads(output.with_suffix(".materials.json").read_text())
            self.assertEqual([row["asset_id"] for row in report["assets"]], ["101", "102"])
            self.assertEqual([(row["start_frame"], row["end_frame"]) for row in report["assets"]],
                             [(0, 22), (22, 37)])
            self.assertNotIn("DO-NOT-EXPORT", json.dumps(report))
            probe = json.loads(subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", output]))["streams"]
            self.assertEqual(len(probe), 1)
            self.assertEqual((probe[0]["width"], probe[0]["height"], probe[0]["nb_frames"]),
                             (720, 1280, "37"))
            frames = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", output,
                                              "-vf", r"select=eq(n\,21)+eq(n\,22),scale=1:1,format=rgb24",
                                              "-fps_mode", "passthrough", "-f", "rawvideo", "-"])
            self.assertEqual(len(frames), 6)
            self.assertGreater(frames[0], frames[1])  # last red frame of scene 1
            self.assertGreater(frames[4], frames[3])  # first green frame of scene 2

    def test_unavailable_scene_fails_without_inventing_provenance(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "raw.mp4"
            with self.assertRaisesRegex(ValueError, "Scene 1 has no attributable stock clip"):
                render_stock_timeline([scene(1, "forest", 0, 30)], "pexels", output,
                                      lambda *_: [], lambda *_: None)
            self.assertFalse(output.exists())
            self.assertFalse(output.with_suffix(".materials.json").exists())
