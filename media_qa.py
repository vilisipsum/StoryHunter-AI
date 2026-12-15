"""Mechanical checks for StoryHunter's local portrait previews."""
import json
import math
import re
import subprocess
from fractions import Fraction
from pathlib import Path


_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"


def _finite(value):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _stream_duration(stream):
    seconds = _finite(stream.get("duration"))
    if seconds is None:
        try:
            seconds = _finite(Fraction(stream["time_base"]) * int(stream["duration_ts"]))
        except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
            return None
    return seconds if seconds is not None and seconds > 0 else None


def _run(args, timeout):
    return subprocess.run(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        errors="replace", check=True, timeout=timeout, stdin=subprocess.DEVNULL,
    )


def _silence_fraction(log, audio_seconds):
    if audio_seconds is None:
        return None
    quiet = 0.0
    open_gap = None
    events = re.findall(
        rf"(?m)^\[Parsed_silencedetect_[^]]+\] [^\n]*?silence_(start|duration):\s*({_NUMBER})", log,
    )
    for event, value in events:
        seconds = _finite(value)
        if seconds is None:
            continue
        if event == "start":
            open_gap = seconds
        else:
            quiet += max(0.0, seconds)
            open_gap = None
    if open_gap is not None:
        quiet += max(0.0, audio_seconds - max(0.0, open_gap))
    return min(1.0, quiet / audio_seconds)


def check_media(path, expected_seconds):
    """Return a safe QA report. Problems prevent delivery but never expose FFmpeg logs."""
    expected = _finite(expected_seconds)
    issues = []
    out = {
        "mechanical_issues": issues, "duration": None,
        "expected_duration": round(expected, 2) if expected is not None else 0.0,
        "video_duration": None, "audio_duration": None, "silent_fraction": None,
    }
    if expected is None or expected <= 0:
        issues.append("Expected narration duration is invalid.")
        return out
    path = Path(path).resolve()
    if not path.is_file():
        issues.append("Rendered media file is missing.")
        return out

    try:
        probe = json.loads(_run([
            "ffprobe", "-v", "error", "-show_streams", "-show_format",
            "-of", "json", str(path),
        ], timeout=30).stdout)
    except FileNotFoundError:
        issues.append("FFprobe is required to inspect the rendered media.")
        return out
    except subprocess.TimeoutExpired:
        issues.append("Media inspection timed out.")
        return out
    except (OSError, subprocess.CalledProcessError, ValueError):
        issues.append("Rendered media is corrupt or unreadable.")
        return out

    duration = _finite(probe.get("format", {}).get("duration"))
    if duration is None or duration <= 0:
        issues.append("Rendered media duration is unavailable.")
    else:
        out["duration"] = round(duration, 2)
        if abs(duration - expected) > max(1.0, expected * 0.03):
            issues.append("Rendered media duration differs from the narration timeline.")

    streams = probe.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        issues.append("Rendered media is missing a video stream.")
    else:
        width, height = _finite(video.get("width")), _finite(video.get("height"))
        if not width or not height or abs(width * 16 - height * 9) > 32:
            issues.append("Rendered video must use a 9:16 aspect ratio.")
    if audio is None:
        issues.append("Rendered media is missing the narration audio stream.")

    # The container reports the longest stream, not both. Allow normal encoder
    # padding and frame rounding without letting a shorter stream pass unnoticed.
    tolerance = min(1.0, max(0.35, expected * 0.01))
    durations = {}
    for name, stream in (("video", video), ("audio", audio)):
        if stream is None:
            continue
        seconds = _stream_duration(stream)
        durations[name] = seconds
        if seconds is None:
            issues.append(f"Rendered {name} stream duration is unavailable.")
            continue
        out[f"{name}_duration"] = round(seconds, 2)
        if abs(seconds - expected) > tolerance:
            issues.append(f"Rendered {name} stream does not cover the narration timeline.")

    if video is None or audio is None:
        return out
    if all(durations.get(name) is not None for name in ("video", "audio")):
        video_start = _finite(video.get("start_time")) or 0.0
        audio_start = _finite(audio.get("start_time")) or 0.0
        if (abs(video_start - audio_start) > tolerance or
                abs(video_start + durations["video"] - audio_start - durations["audio"]) > tolerance):
            issues.append("Rendered video and audio timestamps do not align.")

    try:
        result = _run([
            "ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-v", "info",
            "-xerror", "-abort_on", "empty_output_stream", "-i", str(path),
            "-map", "0:v:0", "-map", "0:a:0",
            "-af", "silencedetect=n=-50dB:d=0.35,volumedetect", "-f", "null", "-",
        ], timeout=min(180, max(30, expected * 2)))
    except FileNotFoundError:
        issues.append("FFmpeg is required to verify the rendered media decodes.")
        return out
    except subprocess.TimeoutExpired:
        issues.append("Media decode check timed out.")
        return out
    except (OSError, subprocess.CalledProcessError):
        issues.append("Rendered video or audio could not be decoded.")
        return out

    fraction = _silence_fraction(result.stderr, durations.get("audio"))
    if fraction is not None:
        out["silent_fraction"] = round(fraction, 3)
    samples = re.findall(r"(?m)^\[Parsed_volumedetect_[^]]+\] n_samples:\s*(\d+)", result.stderr)
    peak = re.search(rf"(?m)^\[Parsed_volumedetect_[^]]+\] max_volume:\s*({_NUMBER}|-inf)\s*dB", result.stderr)
    if not any(int(count) > 0 for count in samples) or not peak:
        issues.append("Could not verify decoded narration audio.")
    elif (fraction is not None and fraction >= 0.95) or (
        peak.group(1) == "-inf" or float(peak.group(1)) <= -50
    ):
        issues.append("Rendered narration is silent or nearly silent.")

    return out
