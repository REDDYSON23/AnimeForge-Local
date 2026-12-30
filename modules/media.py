from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable

Progress = Callable[[float, str], None]

def emit(progress, value, desc):
    if progress:
        progress(max(0, min(1, value)), desc)

def executable(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    raise RuntimeError(f"Missing executable: {name}. Install it using the README or configure its path.")

def run(args, cwd=None, env=None, progress=None):
    emit(progress, 0, "Running " + Path(str(args[0])).name)
    proc = subprocess.run([str(a) for a in args], cwd=cwd, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if proc.returncode:
        raise RuntimeError(f"Process failed ({proc.returncode}): {proc.stdout[-3500:]}")
    emit(progress, 1, "Completed")
    return proc.stdout

def ffmpeg(args, duration=None, progress=None, cwd=None):
    command = [executable("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
               "-filter_threads", "1", "-filter_complex_threads", "1", "-progress", "pipe:1", "-nostats", *map(str, args)]
    start = time.monotonic()
    from tempfile import TemporaryFile
    with TemporaryFile(mode="w+t") as errors:
        proc = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=errors, text=True)
        try:
            for line in proc.stdout:
                if line.startswith("out_time_us=") and duration:
                    try:
                        ratio = min(.99, int(line.split("=")[1])/1e6/duration)
                        eta = (time.monotonic()-start) * (1-ratio)/ratio if ratio > .01 else None
                        emit(progress, ratio, "Processing" + (f" · ETA {eta:.0f}s" if eta is not None else ""))
                    except ValueError:
                        continue
            if proc.wait():
                errors.seek(0)
                raise RuntimeError("FFmpeg failed: " + errors.read()[-2500:])
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
    emit(progress, 1, "Completed")

def probe(path):
    result = subprocess.run([executable("ffprobe"), "-v", "error", "-show_format", "-show_streams",
                             "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)

def duration(path):
    return float(probe(path)["format"]["duration"])

def video_info(path):
    data = probe(path)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise ValueError("Input has no video stream.")
    from fractions import Fraction
    fps = float(Fraction(v.get("avg_frame_rate", "0/1"))) or 24
    return {"duration": float(data["format"]["duration"]), "fps": fps, "width": v["width"],
            "height": v["height"], "audio": any(s["codec_type"] == "audio" for s in data["streams"])}

def frame_filter(width, height):
    return f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1"

def encode_options():
    return ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "18", "-movflags", "+faststart", "-threads", "2"]
