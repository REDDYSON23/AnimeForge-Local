"""One-time explicit model download for the experimental CPU neural backend."""
import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modules.cpu_neural import ENGINE_DIR, WEIGHTS, RELEASES, readiness
from modules.gguf_metadata import verify_vace_patch_tensors, GGUFMetadataError


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Download the verified model files")
    parser.add_argument("--install-runtime", action="store_true", help="Install the pinned official Windows x64 CPU runtime")
    parser.add_argument("--accept-license", action="store_true")
    args = parser.parse_args()
    print("Runtime (official release, install the CPU build):", RELEASES)
    for repo, filename, sha, _ in WEIGHTS:
        print(f"https://huggingface.co/{repo}/blob/main/{filename}\n  SHA256 {sha}")
    if not (args.download or args.install_runtime):
        print(readiness())
        return
    if not args.accept_license:
        parser.error("Review all source model cards and licenses, then explicitly pass --accept-license.")
    if args.install_runtime:
        from install_sd_cli_windows import install_runtime
        install_runtime(ENGINE_DIR)
    if not args.download:
        print(readiness())
        return
    # Import after explicitly opting into online download.
    os.environ["HF_HUB_OFFLINE"] = "0"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    from huggingface_hub import hf_hub_download
    dest = ENGINE_DIR / "weights"
    dest.mkdir(parents=True, exist_ok=True)
    for repo, filename, sha, minimum in WEIGHTS:
        target = dest / Path(filename).name
        if target.exists() and digest(target) == sha:
            if filename == WEIGHTS[0][1]:
                verify_vace_patch_tensors(target)
                print("Required VACE patch tensors verified.")
            print("Verified existing:", target.name)
            continue
        if shutil.disk_usage(dest).free < 2 * minimum + 512 * 1024**2:
            raise SystemExit(f"Insufficient disk space for {filename}. Free disk space and rerun; verified models will be reused.")
        print("Downloading:", filename, flush=True)
        downloaded = Path(hf_hub_download(repo_id=repo, filename=filename,
                                          cache_dir=ENGINE_DIR / "download_cache", token=False))
        if digest(downloaded) != sha:
            raise SystemExit(f"SHA256 mismatch: {filename}. Refusing to install changed or corrupt weights.")
        if filename == WEIGHTS[0][1]:
            try:
                verify_vace_patch_tensors(downloaded)
            except GGUFMetadataError as exc:
                raise SystemExit(f"Downloaded model failed VACE tensor metadata check: {exc}") from exc
            print("Required VACE patch tensors verified.")
        temp = target.with_suffix(target.suffix + ".partial")
        shutil.copyfile(downloaded, temp)
        temp.replace(target)
        print("Installed verified:", target.name)
    print("Model download complete. Disconnect from the internet before rendering if desired.")
    status = readiness()
    print(status)
    if args.install_runtime and not status["installed"]:
        raise SystemExit("Runtime or model media dependencies are not ready. Check the status above.")


if __name__ == "__main__":
    main()
