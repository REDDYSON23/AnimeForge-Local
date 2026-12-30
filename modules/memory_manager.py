from __future__ import annotations

import gc
import sys
import threading
from contextlib import contextmanager

GPU_LOCK = threading.RLock()

def cleanup():
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()

@contextmanager
def gpu_stage():
    with GPU_LOCK:
        cleanup()
        try:
            yield
        except RuntimeError as exc:
            if "out of memory" in str(exc).lower():
                raise RuntimeError("GPU memory exhausted. Lower resolution/frames, enable low-VRAM mode, or select FramePack/CPU motion.") from exc
            raise
        finally:
            cleanup()
