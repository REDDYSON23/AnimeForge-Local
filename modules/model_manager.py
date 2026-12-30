from pathlib import Path
import yaml
from modules.settings import ROOT, MODELS

def catalog():
    return yaml.safe_load((ROOT/"configs/models.yaml").read_text(encoding="utf-8"))["models"]

def status():
    checks={}
    for name,meta in catalog().items():
        folder=MODELS/meta["directory"]
        present=folder.is_dir() and any(p.is_file() and p.suffix in {".safetensors",".pth",".pt",".bin",".gguf"} for p in folder.rglob("*"))
        checks[name]={"directory":str(folder),"source":"https://huggingface.co/"+meta["repo"],"license":meta["license"],"weights_present":present}
    return checks
