from __future__ import annotations

import gc
import sys
import threading
from contextlib import contextmanager
from filelock import FileLock, Timeout
from modules.settings import PROJECTS

GPU_LOCK = threading.RLock()

def cleanup():
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()

@contextmanager
def gpu_stage():
    # A cross-process lock prevents the Gradio UI, API and MCP connector
    # from loading GPU models concurrently. FramePack's independent service
    # must still be unloaded manually when GPU memory is scarce.
    PROJECTS.mkdir(parents=True, exist_ok=True)
    try:
        with GPU_LOCK, FileLock(str(PROJECTS / ".gpu.lock"), timeout=60):
            cleanup()
            try:
                yield
            except RuntimeError as exc:
                if "out of memory" in str(exc).lower():
                    raise RuntimeError("GPU memory exhausted. Lower resolution/frames, enable low-VRAM mode, or select FramePack/CPU motion.") from exc
                raise
            finally:
                cleanup()
    except Timeout as exc:
        raise RuntimeError("Another AnimeForge process is using the GPU. Wait for it to finish and retry.") from exc
