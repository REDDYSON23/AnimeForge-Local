from __future__ import annotations

import json
import shutil
import subprocess
import sys
import psutil
from pathlib import Path
import yaml
from modules.settings import ROOT

def detect_hardware():
    ram = psutil.virtual_memory()
    gpus = []
    exe = shutil.which("nvidia-smi")
    if exe:
        try:
            result = subprocess.run([exe, "--query-gpu=name,memory.total,memory.free,driver_version",
                                     "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=8, check=True)
            for row in result.stdout.strip().splitlines():
                name, total, free, driver = [x.strip() for x in row.rsplit(",", 3)]
                gpus.append({"name": name, "vram_gb": round(float(total)/1024, 2),
                             "free_gb": round(float(free)/1024, 2), "driver": driver})
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
    disk = shutil.disk_usage(Path.home()).free
    return {"python": sys.version.split()[0], "ram_gb": round(ram.total/2**30, 1),
            "ram_free_gb": round(ram.available/2**30, 1), "disk_free_gb": round(disk/2**30, 1),
            "gpus": gpus, "ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe"))}

def select_preset(hardware=None, requested="auto"):
    hardware = hardware or detect_hardware()
    presets = yaml.safe_load((ROOT / "configs/vram_presets.yaml").read_text())["presets"]
    if requested != "auto":
        if requested not in presets:
            raise ValueError("Unknown VRAM preset.")
        return {"name": requested, **presets[requested]}
    vram = max([g["vram_gb"] for g in hardware["gpus"]], default=0)
    chosen = "production_24gb" if vram >= 23.5 else "advanced_12gb" if vram >= 11.5 else "balanced_8gb" if vram >= 7.5 else "ultra_safe_6gb" if vram >= 5.5 else "cpu_only"
    return {"name": chosen, **presets[chosen]}

def hardware_report():
    h = detect_hardware()
    return json.dumps({"hardware": h, "recommended_preset": select_preset(h)}, indent=2)
