"""Process isolation and progress relay for the GPU diffusion engines."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from modules.media import emit
from modules.settings import ROOT

def diffusion_job(request, progress=None):
    python = os.getenv("DIFFUSION_PYTHON") or sys.executable
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"request.json"
        path.write_text(json.dumps(request), encoding="utf-8")
        start = time.monotonic()
        command = [python, "-u", "-m", "engines.diffusion", str(path)]
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        tail = []
        try:
            for line in process.stdout:
                tail = (tail + [line])[-30:]
                if line.startswith("AF_PROGRESS "):
                    fraction, label = json.loads(line[len("AF_PROGRESS "):])
                    elapsed = time.monotonic()-start
                    eta = elapsed*(1-fraction)/fraction if 0 < fraction < 1 else 0
                    emit(progress, fraction, f"{label} · ETA ~{eta:.0f}s" if fraction > .12 else label)
            if process.wait():
                raise RuntimeError("Diffusion worker failed. " + "".join(tail)[-3500:])
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()
    result = Path(request["output"])
    if not result.is_file() or not result.stat().st_size:
        raise RuntimeError("Worker did not produce an output file.")
    return str(result)
