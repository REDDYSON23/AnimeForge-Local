"""One-time explicit model download for the experimental CPU neural backend."""
import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modules.cpu_neural import ENGINE_DIR, WEIGHTS, RELEASES, readiness


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--accept-license", action="store_true")
    args = parser.parse_args()
    print("Runtime (official release, install the CPU build):", RELEASES)
    for repo, filename, sha, _ in WEIGHTS:
        print(f"https://huggingface.co/{repo}/blob/main/{filename}\n  SHA256 {sha}")
    if not args.download:
        print(readiness())
        return
    if not args.accept_license:
        parser.error("Review all source model cards and licenses, then explicitly pass --accept-license.")
    # Import after explicitly opting into online download.
    os.environ["HF_HUB_OFFLINE"] = "0"
    from huggingface_hub import hf_hub_download
    dest = ENGINE_DIR / "weights"
    dest.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest).free < 12 * 2**30:
        raise SystemExit("At least 12 GiB free disk space recommended for download/cache.")
    for repo, filename, sha, _ in WEIGHTS:
        target = dest / Path(filename).name
        if target.exists() and digest(target) == sha:
            print("Verified existing:", target.name)
            continue
        downloaded = Path(hf_hub_download(repo_id=repo, filename=filename))
        if digest(downloaded) != sha:
            raise SystemExit(f"SHA256 mismatch: {filename}. Refusing to install changed or corrupt weights.")
        temp = target.with_suffix(target.suffix + ".partial")
        shutil.copyfile(downloaded, temp)
        temp.replace(target)
        print("Installed verified:", target.name)
    print("Model download complete. Disconnect from the internet before rendering if desired.")
    print(readiness())


if __name__ == "__main__":
    main()
