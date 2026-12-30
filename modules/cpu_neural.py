"""Experimental offline Wan VACE reference/text-to-video via stable-diffusion.cpp.

No downloads, network services, PyTorch, or shell commands at inference time.
The operator installs an official sd-cli binary and the selected GGUF weights.
"""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import psutil
from PIL import Image, ImageOps

from modules.media import emit, encode_options, ffmpeg, probe, executable
from modules.gguf_metadata import GGUFMetadataError, verify_vace_patch_tensors
from modules.settings import MODELS, OUTPUTS

ENGINE_DIR = MODELS / "cpu_neural"
# Source pages and exact SHA-256 hashes verified against the model file cards.
WEIGHTS = (
    ("moonbox-dev/Wan2.1-VACE-1.3B-GGUF", "wan2-1-vace-Q4_K_M.gguf",
     "bc94cbae81d55ae891843babcdd2fea4e57953e38758211d38e5b52b7c0e5792", 1_400_000_000),
    ("city96/umt5-xxl-encoder-gguf", "umt5-xxl-encoder-Q4_K_M.gguf",
     "17cf97a5bbbc60a646d6105b832b6f657ce904a8a1ad970e4b59df0c67584a40", 3_600_000_000),
    ("Comfy-Org/Wan-2.1", "split_files/vae/wan_2.1_vae.safetensors",
     "2fc39d31359a4b0a64f55876d8ff7fa8d780956ae2cb13463b0223e15148976b", 250_000_000),
)
STYLE = ("Detailed hand-drawn cinematic 2D anime, natural human proportions, expressive eyes, "
         "subtle cel shading, fine clean linework, consistent face and clothing, rich painted background, "
         "natural body movements, coherent temporal motion.")
NEGATIVE = ("low quality, chibi, stick figure, flat vector art, plastic 3D, extra limbs, "
            "deformed hands, duplicated person, face distortion, flicker, jitter, watermark, text")
PRESETS = {
    "tiny": {"width": 256, "height": 144, "frames": 9, "steps": 12, "min_ram_gib": 8},
    "short": {"width": 320, "height": 192, "frames": 17, "steps": 20, "min_ram_gib": 10},
}
FPS = 8
RELEASES = "https://github.com/leejet/stable-diffusion.cpp/releases"
GUIDE = "docs/OFFLINE_NEURAL.md"


def _binary() -> Path:
    return ENGINE_DIR / "runtime" / ("sd-cli.exe" if os.name == "nt" else "sd-cli")


def _weights() -> list[Path]:
    return [ENGINE_DIR / "weights" / Path(filename).name for _, filename, _, _ in WEIGHTS]


def _weight_present(path: Path, minimum: int) -> bool:
    try:
        if not path.is_file() or path.stat().st_size < minimum:
            return False
        # Reject HTML error pages or Git LFS pointer files without loading weights.
        with path.open("rb") as f:
            header = f.read(8)
        return header.startswith(b"GGUF") if path.suffix == ".gguf" else 0 < int.from_bytes(header, "little") < 100_000_000
    except OSError:
        return False


def readiness() -> dict:
    weights = {p.name: _weight_present(p, spec[3]) for p, spec in zip(_weights(), WEIGHTS)}
    checkpoint = _weights()[0]
    checkpoint_error = None
    if weights[checkpoint.name]:
        try:
            verify_vace_patch_tensors(checkpoint)
        except (OSError, GGUFMetadataError) as exc:
            weights[checkpoint.name] = False
            checkpoint_error = str(exc)
    elif (checkpoint.parent / "wan2.1-vace-1.3b-q4_0.gguf").is_file():
        checkpoint_error = ("The earlier VACE GGUF can be missing its 5-dimensional patch embedding. "
                            "Run the updated CPU neural installer to install the replacement checkpoint.")
    free = psutil.virtual_memory().available / 2**30
    binary = _binary().is_file() and os.access(_binary(), os.X_OK)
    media = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    present = binary and all(weights.values()) and media
    return {
        "experimental": True, "backend": "Wan2.1 VACE 1.3B / sd-cli CPU",
        "runtime_present": binary, "weights_present": weights, "ffmpeg_ready": media,
        "checkpoint_metadata_error": checkpoint_error,
        "installed": present, "available_ram_gib": round(free, 2),
        "eligible_presets": [k for k, v in PRESETS.items() if present and free >= v["min_ram_gib"]],
        "minimum_free_ram_gib": 8, "download_guide": GUIDE,
        "note": "File, VACE patch-tensor and RAM checks only; actual model compatibility, memory use, speed and visual quality are unverified. "
                "CPU inference can take hours or fail. Reference conditioning does not guarantee identical characters.",
    }


def _preflight(preset: str) -> None:
    if preset not in PRESETS:
        raise ValueError("Choose the tiny or short neural preview preset.")
    status = readiness()
    if not status["installed"]:
        raise RuntimeError("Install the CPU runtime, all three weights and FFmpeg first. See " + GUIDE
                           + (" — " + status["checkpoint_metadata_error"] if status["checkpoint_metadata_error"] else ""))
    if preset not in status["eligible_presets"]:
        raise RuntimeError(f"Free at least {PRESETS[preset]['min_ram_gib']} GiB of RAM before starting. Close other apps.")
    if shutil.disk_usage(OUTPUTS).free < 2 * 2**30:
        raise RuntimeError("Free at least 2 GiB of output disk space.")
    # Refuse incompatible legacy executables instead of silently skipping settings.
    try:
        help_result = subprocess.run([str(_binary()), "--help"], cwd=str(_binary().parent),
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, errors="replace", timeout=30)
        required = ("vid_gen", "--diffusion-model", "--t5xxl", "--video-frames", "--fps", "--vae-tiling", "--offload-to-cpu")
        if help_result.returncode == 0 and any(flag not in (help_result.stdout or "") for flag in required):
            help_result = subprocess.run([str(_binary()), "-h"], cwd=str(_binary().parent),
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, errors="replace", timeout=30)
        if help_result.returncode:
            code = help_result.returncode & 0xFFFFFFFF
            raise RuntimeError(f"sd-cli help failed with exit code {help_result.returncode} (0x{code:08X}). "
                               "Rerun the offline neural installer to diagnose its startup.")
        help_text = help_result.stdout or ""
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Could not start sd-cli. Install its official CPU release and required DLLs.") from exc
    for flag in required:
        if flag not in help_text:
            raise RuntimeError("Installed sd-cli lacks " + flag + ". Use a compatible current official build.")


@contextlib.contextmanager
def _exclusive_job():
    """One neural render across both studio and MCP processes, even after a crash."""
    ENGINE_DIR.mkdir(parents=True, exist_ok=True)
    with (ENGINE_DIR / "active.lock").open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another offline neural job is already running.") from exc
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def build_command(prompt: str, reference: Path | None, aspect: str, preset: str,
                  seed: int, negative: str, raw: Path) -> list[str]:
    if preset not in PRESETS or aspect not in ("16:9", "9:16"):
        raise ValueError("Invalid neural preview preset or aspect ratio.")
    if not isinstance(seed, int) or not 0 <= seed <= 4294967295:
        raise ValueError("Seed must be a nonnegative 32-bit integer.")
    if not prompt.strip() or len(prompt) > 5000 or len(negative) > 2000:
        raise ValueError("Enter a prompt of 1–5000 characters and negative prompt up to 2000 characters.")
    config = PRESETS[preset]
    width, height = config["width"], config["height"]
    if aspect == "9:16":
        width, height = height, width
    model, encoder, vae = _weights()
    args = [str(_binary()), "-M", "vid_gen", "--diffusion-model", str(model),
            "--t5xxl", str(encoder), "--vae", str(vae), "-p", prompt.strip() + ". " + STYLE,
            "-n", negative, "-W", str(width), "-H", str(height), "--video-frames", str(config["frames"]),
            "--fps", str(FPS), "--steps", str(config["steps"]), "--cfg-scale", "5.0",
            "--sampling-method", "euler", "--seed", str(seed), "--vae-tiling", "--offload-to-cpu",
            "-o", str(raw), "-v"]
    if reference is not None:
        args += ["-i", str(reference)]
    return args


def _run_cli(args: list[str], log: Path, steps: int, progress) -> None:
    """Read the local CLI log, not protocol stdout; enforce a 12-hour bound."""
    started = time.monotonic()
    max_fraction = 0.0
    with log.open("wb") as writer, log.open("rb") as reader:
        env = dict(os.environ)
        # Never pass optional service credentials to a child inference process.
        for k in list(env):
            if any(marker in k.upper() for marker in ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")):
                env.pop(k)
        env.update(OMP_NUM_THREADS=str(min(4, os.cpu_count() or 1)), HF_HUB_OFFLINE="1")
        # CPU release; paths are fixed, no shell and no user-supplied executable/flags.
        proc = subprocess.Popen(args, cwd=str(_binary().parent), env=env,
                                stdout=writer, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        try:
            while proc.poll() is None:
                tail = reader.read(65536).decode("utf-8", errors="replace")
                # sd-cli progress output can use CR. Only interpret matching step totals.
                for match in re.finditer(r"\b(\d+)\s*/\s*(\d+)\b", tail):
                    current, total = map(int, match.groups())
                    if total == steps and 0 < current <= total:
                        max_fraction = max(max_fraction, .1 + .78 * current / total)
                elapsed = time.monotonic() - started
                emit(progress, max_fraction, f"Local inference · {elapsed / 60:.1f} min elapsed (ETA unknown until steps appear)")
                if elapsed > 12 * 3600:
                    raise RuntimeError("Neural preview exceeded its 12-hour time limit.")
                time.sleep(1)
            if proc.returncode:
                reader.seek(max(0, log.stat().st_size - 2500))
                raise RuntimeError(f"sd-cli exited with code {proc.returncode}: " +
                                   reader.read().decode("utf-8", errors="replace"))
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def render_neural(prompt: str, reference: str | None = None, aspect: str = "16:9",
                  preset: str = "tiny", seed: int = 42, negative: str = NEGATIVE, progress=None) -> str:
    """Generate actual diffusion frames; never fall back to static art or mock frames."""
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    with _exclusive_job():
        _preflight(preset)
        executable("ffmpeg")
        executable("ffprobe")
        dest = OUTPUTS / "cpu_neural"
        dest.mkdir(parents=True, exist_ok=True)
        from uuid import uuid4
        result = dest / f"wan_vace_{uuid4().hex[:12]}.mp4"
        with tempfile.TemporaryDirectory(prefix="neural_", dir=dest) as temp:
            work = Path(temp)
            source = None
            if reference:
                source = work / "reference.png"
                with Image.open(reference) as original:
                    if original.width * original.height > 30_000_000:
                        raise ValueError("Reference image exceeds the 30 megapixel limit.")
                    image = ImageOps.exif_transpose(original).convert("RGB")
                    image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                    image.save(source)
            raw = work / "generated.avi"
            command = build_command(prompt, source, aspect, preset, seed, negative, raw)
            emit(progress, 0, "Loading local VACE weights")
            _run_cli(command, work / "engine.log", PRESETS[preset]["steps"], progress)
            if not raw.is_file():
                raise RuntimeError("sd-cli did not produce its expected AVI output; no preview was created.")
            stream = next((s for s in probe(raw)["streams"] if s["codec_type"] == "video"), None)
            if stream is None:
                raise RuntimeError("Neural engine produced no video stream.")
            # Verify actual decoded frame count instead of accepting a single still.
            count = subprocess.run([executable("ffprobe"), "-v", "error", "-select_streams", "v:0",
                                    "-count_frames", "-show_entries", "stream=nb_read_frames",
                                    "-of", "default=noprint_wrappers=1:nokey=1", str(raw)],
                                   capture_output=True, text=True, check=True).stdout.strip()
            if not count.isdigit() or int(count) < PRESETS[preset]["frames"]:
                raise RuntimeError("Incomplete neural clip: engine produced fewer frames than requested.")
            emit(progress, .9, "Encoding generated frames as H.264 MP4")
            ffmpeg(["-i", raw, "-map", "0:v:0", "-an", *encode_options(), work / "preview.mp4"],
                   progress=lambda x, m: emit(progress, .9 + x * .09, m))
            (work / "preview.mp4").replace(result)
        emit(progress, 1, "Neural preview saved")
        return str(result)
