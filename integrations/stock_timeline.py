"""Compose a frame-accurate stock timeline from downloaded, attributable clips."""
import json
import math
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, urlunsplit

FPS = 30
WIDTH, HEIGHT = 720, 1280
PROVIDERS = {
    "pexels": ("pexels.com", "https://www.pexels.com/license/"),
    "pixabay": ("pixabay.com", "https://pixabay.com/service/license-summary/"),
}
MAX_CANDIDATES = 8


class StockCoverageError(ValueError):
    def __init__(self, scene, frames):
        self.scene = scene
        self.duration_seconds = round(frames / FPS, 2)
        super().__init__(f"Scene {scene} has no attributable stock clip long enough "
                         f"for {self.duration_seconds:g} seconds. "
                         "Try a broader visual search term or shorten that scene.")


def _page(value, host):
    """Only accept provider public pages; never persist query/credentials."""
    if not isinstance(value, str):
        return None
    try:
        url = urlsplit(value.strip())
        if (url.scheme != "https" or url.username or url.password or url.port is not None
                or url.hostname not in (host, "www." + host)):
            return None
        return urlunsplit(("https", url.hostname, url.path, "", ""))
    except ValueError:
        return None


def _text(value):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    value = str(value).strip()
    return value[:200] if value else None


def _provenance(asset, source):
    host, policy = PROVIDERS[source]
    info = getattr(asset, "source_info", None)
    if not isinstance(info, dict) or getattr(asset, "provider", None) != source:
        return None
    asset_id = _text(info.get("asset_id"))
    page = _page(info.get("source_page"), host)
    if not asset_id or not page:
        return None
    record = {"provider": source, "asset_id": asset_id, "source_page": page,
              "license_policy_url": policy}
    creator = info.get("creator")
    if isinstance(creator, dict):
        who = {key: value for key in ("id", "name") if (value := _text(creator.get(key)))}
        profile = _page(creator.get("profile_page"), host)
        if profile:
            who["profile_page"] = profile
        if who:
            record["creator"] = who
    raw_rendition = info.get("rendition")
    if isinstance(raw_rendition, dict):
        rendition = {}
        if rendition_id := _text(raw_rendition.get("id")):
            rendition["id"] = rendition_id
        for key in ("width", "height"):
            value = raw_rendition.get(key)
            if type(value) is int and value > 0:
                rendition[key] = value
        if rendition:
            record["rendition"] = rendition
    return record


def _frames(scenes):
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 24:
        raise ValueError("Stock timeline requires 1–24 scenes.")
    previous = 0
    for index, s in enumerate(scenes, 1):
        if not isinstance(s, dict) or type(s.get("scene")) is not int or s["scene"] != index:
            raise ValueError("Stock timeline scene numbers must be ordered.")
        term, start, end = s.get("search_term"), s.get("start"), s.get("end")
        if not isinstance(term, str) or not term.strip() or len(term) > 140:
            raise ValueError(f"Scene {index} needs a valid stock search term.")
        if any(type(t) not in (int, float) or not math.isfinite(t) or t < 0 for t in (start, end)):
            raise ValueError(f"Scene {index} has invalid narration timing.")
        first, last = s.get("start_frame"), s.get("end_frame")
        if type(first) is not int or type(last) is not int:
            raise ValueError(f"Scene {index} needs exact start and end frames.")
        if abs(start - first / FPS) > 0.001 or abs(end - last / FPS) > 0.001:
            raise ValueError(f"Scene {index} timestamps disagree with its frame boundaries.")
        if first != previous or last <= first:
            raise ValueError(f"Scene {index} has a gap, overlap or no visible frames.")
        yield index, term.strip(), first, last
        previous = last


def _run(*args, timeout=180):
    return subprocess.run(list(map(str, args)), check=True, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _cut(path, output, frames):
    _run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y",
         "-protocol_whitelist", "file,pipe", "-i", path, "-map", "0:v:0", "-an",
         "-vf", f"fps={FPS},scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={WIDTH}:{HEIGHT},setsar=1",
         "-frames:v", frames, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
         "-threads", 2, output)
    count = _run("ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_frames", "-of", "csv=p=0", output).stdout.strip()
    if count != str(frames).encode():
        raise ValueError("Stock clip is too short for its scene.")


def render_stock_timeline(scenes, source, output, search, fetch):
    """Use one full-coverage asset per scene, without borrowing footage from another scene.

    search(term, minimum_duration_seconds) returns provider MaterialInfo objects;
    fetch(asset, cache_directory) returns a verified local media path.
    """
    if source not in PROVIDERS:
        raise ValueError("Unsupported stock provider.")
    timeline = list(_frames(scenes))
    output = Path(output).resolve()
    used = []
    with TemporaryDirectory(dir=output.parent, prefix="stock-timeline-") as directory:
        work = Path(directory)
        cache = work / "downloads"
        cache.mkdir()
        names = []
        for scene, term, first, last in timeline:
            frames = last - first
            minimum = math.ceil(frames / FPS)
            segment = work / f"scene-{scene:02d}.mp4"
            for asset in list(search(term, minimum) or ())[:MAX_CANDIDATES]:
                record = _provenance(asset, source)
                if record is None:
                    continue
                try:
                    path = fetch(asset, cache)
                    if not path or not Path(path).is_file():
                        continue
                    _cut(path, segment, frames)
                except (OSError, ValueError, subprocess.SubprocessError):
                    segment.unlink(missing_ok=True)
                    continue
                record.update({"scene": scene, "search_term": term,
                               "start": round(first / FPS, 6), "end": round(last / FPS, 6),
                               "start_frame": first, "end_frame": last, "source_start": 0.0,
                               "source_end": round(frames / FPS, 6)})
                used.append(record)
                names.append((segment.name, frames))
                break
            else:
                raise StockCoverageError(scene, frames)
        manifest = work / "segments.txt"
        manifest.write_text(
            "".join(f"file '{name}'\nduration {frames / FPS:.9f}\n" for name, frames in names),
            encoding="utf-8",
        )
        _run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-f", "concat",
             "-safe", "1", "-i", manifest, "-map", "0:v:0", "-c:v", "copy",
             "-movflags", "+faststart", output, timeout=600)
    provenance = {
        "provider": source,
        "fps": FPS,
        "assets": used,
        "note": "Stock footage is illustrative. License-policy links are references, not proof of asset clearance.",
    }
    output.with_suffix(".materials.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8"
    )
