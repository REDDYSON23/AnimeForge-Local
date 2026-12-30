"""Explicit online setup only; runtime never auto-downloads checkpoints."""
import argparse
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules.model_manager import catalog
from modules.settings import MODELS

def main():
    p=argparse.ArgumentParser()
    p.add_argument("model",choices=sorted(catalog()),nargs="?")
    p.add_argument("--revision",default="main",help="Pin to a verified upstream commit for reproducibility")
    p.add_argument("--download",action="store_true",help="Allow one explicit online model download")
    p.add_argument("--accept-license",action="store_true")
    args=p.parse_args()
    if not args.model:
        for name,meta in catalog().items():
            print(f"{name}: https://huggingface.co/{meta['repo']} ({meta['license']})")
        return
    meta=catalog()[args.model]
    dest=MODELS/meta["directory"]
    print(f"Official source: https://huggingface.co/{meta['repo']}\nLicense: {meta['license']}\nTarget: {dest}")
    print(f'hf download {meta["repo"]} --revision {args.revision} --local-dir "{dest}"')
    if not args.download:
        return
    if not args.accept_license:
        raise SystemExit("Review model-card terms first and pass --accept-license.")
    os.environ["HF_HUB_OFFLINE"]="0"
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id=meta["repo"],revision=args.revision,local_dir=dest,
                      token=os.getenv("HF_TOKEN") or None)
    print("Download completed. Restart with offline mode active.")

if __name__=="__main__":
    main()
