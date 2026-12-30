from pathlib import Path
import shutil

import pytest
from PIL import Image

from modules import cpu_neural as neural
from modules.media import ffmpeg, video_info


def test_command_is_neural_and_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(neural, "ENGINE_DIR", tmp_path / "models")
    reference = tmp_path / "approved.png"
    prompt = "A boy smiles; no shell commands"
    raw = tmp_path / "clip.avi"
    args = neural.build_command(prompt, reference, "9:16", "tiny", 42, "flicker", raw)
    assert args[args.index("-M") + 1] == "vid_gen"
    assert args[args.index("-W") + 1] == "144"
    assert args[args.index("-H") + 1] == "256"
    assert args[args.index("--video-frames") + 1] == "9"
    assert args[args.index("--fps") + 1] == "8"
    assert args[args.index("-i") + 1] == str(reference)
    assert args[args.index("-p") + 1].startswith(prompt)
    assert args[args.index("-o") + 1] == str(raw)
    assert "--offload-to-cpu" in args
    assert "--vae-tiling" in args
    with pytest.raises(ValueError):
        neural.build_command(prompt, None, "16:9", "arbitrary", 42, "", raw)


def test_missing_weights_are_not_available(tmp_path, monkeypatch):
    monkeypatch.setattr(neural, "ENGINE_DIR", tmp_path)
    monkeypatch.setattr(neural, "OUTPUTS", tmp_path / "outputs")
    assert not neural.readiness()["installed"]
    assert not neural.readiness()["eligible_presets"]
    with pytest.raises(RuntimeError, match="Install the CPU runtime"):
        neural.render_neural("A person turns their head")


def test_exclusive_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(neural, "ENGINE_DIR", tmp_path)
    with neural._exclusive_job():
        with pytest.raises(RuntimeError, match="Another offline neural job"):
            with neural._exclusive_job():
                pass
    with neural._exclusive_job():
        pass


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg required")
def test_real_mp4_adapter_with_mocked_neural_process(tmp_path, monkeypatch):
    # Test only the adapter, frame validation and FFmpeg pipeline, not model inference.
    monkeypatch.setattr(neural, "ENGINE_DIR", tmp_path / "models")
    monkeypatch.setattr(neural, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(neural, "_preflight", lambda preset: None)
    original = tmp_path / "ref.png"
    Image.new("RGB", (160, 100), "navy").save(original)
    def mock_process(args, log, steps, progress):
        ref = Path(args[args.index("-i") + 1])
        assert ref.is_file()
        raw = args[args.index("-o") + 1]
        ffmpeg(["-f", "lavfi", "-i", "testsrc2=size=256x144:rate=8", "-frames:v", "9", "-c:v", "mpeg4", raw])
    monkeypatch.setattr(neural, "_run_cli", mock_process)
    result = neural.render_neural("A character smiles", str(original))
    info = video_info(result)
    assert info["width"] == 256 and info["height"] == 144
    assert info["fps"] == 8 and info["duration"] >= 1.12
    assert not list(Path(result).parent.glob("neural_*"))


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg required")
def test_rejects_incomplete_inference(tmp_path, monkeypatch):
    monkeypatch.setattr(neural, "ENGINE_DIR", tmp_path / "models")
    monkeypatch.setattr(neural, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(neural, "_preflight", lambda preset: None)
    def mock_process(args, log, steps, progress):
        raw = args[args.index("-o") + 1]
        ffmpeg(["-f", "lavfi", "-i", "testsrc2=size=256x144:rate=8", "-frames:v", "1", "-c:v", "mpeg4", raw])
    monkeypatch.setattr(neural, "_run_cli", mock_process)
    with pytest.raises(RuntimeError, match="Incomplete neural clip"):
        neural.render_neural("A person turns")
    assert not list((tmp_path / "outputs").rglob("*.mp4"))
