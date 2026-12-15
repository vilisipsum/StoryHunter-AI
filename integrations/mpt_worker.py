"""Trusted local stock worker; run in the isolated MoneyPrinterTurbo environment."""
import json
import os
from pathlib import Path
import sys

from stock_timeline import FPS, StockCoverageError, render_stock_timeline


def main():
    engine, manifest, output = (Path(value).resolve() for value in sys.argv[1:4])
    job = json.loads(manifest.read_text(encoding="utf-8"))
    if type(job.get("fps")) is not int or job["fps"] != FPS:
        raise ValueError("Unsupported stock timeline frame rate.")
    source = job["source"]
    if source not in ("pexels", "pixabay"):
        raise ValueError("Unsupported media provider.")
    key = os.environ.get("STORYHUNTER_" + source.upper() + "_KEY", "").strip()
    if not key:
        raise ValueError("Configure stock provider API key.")

    sys.path.insert(0, str(engine))
    os.chdir(engine)
    from app.config import config
    config.app[source + "_api_keys"] = [key]
    from app.models.schema import VideoAspect
    from app.providers.material.pexels import search_videos_pexels
    from app.providers.material.pixabay import search_videos_pixabay
    from app.services.material import save_video

    provider_search = {"pexels": search_videos_pexels, "pixabay": search_videos_pixabay}[source]
    search_cache = {}

    def search(term, seconds):
        query = (term, seconds)
        if query not in search_cache:
            search_cache[query] = provider_search(term, seconds, VideoAspect.portrait)
        return search_cache[query]

    def fetch(asset, cache):
        return save_video(asset.url, save_dir=str(cache))

    try:
        render_stock_timeline(job["scenes"], source, output, search, fetch)
    except StockCoverageError as exc:
        # This string and these fields contain only trusted constant text and numbers.
        output.with_suffix(".error.json").write_text(json.dumps({
            "code": "stock_coverage", "scene": exc.scene,
            "duration_seconds": exc.duration_seconds, "message": str(exc),
        }), encoding="utf-8")
        raise


if __name__ == "__main__":
    try:
        main()
    except StockCoverageError:
        raise SystemExit(2) from None
