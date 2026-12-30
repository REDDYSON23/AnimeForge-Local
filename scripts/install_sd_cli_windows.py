"""Install only the official stable-diffusion.cpp Windows x64 CPU release.

This is an explicitly invoked local setup operation, never an MCP capability.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

REPOSITORY = "leejet/stable-diffusion.cpp"
RELEASE_TAG = "master-1352-400a530"
RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{RELEASE_TAG}"
DOWNLOAD_PREFIX = f"https://github.com/{REPOSITORY}/releases/download/{RELEASE_TAG}/"
# Exact published asset from upstream release 499792384. The CPU build bundles
# multiple CPU architecture variants rather than separate AVX2 archives.
ASSET_NAME = "sd-master-400a530-bin-win-cpu-x64.zip"
ASSET_SIZE = 21088491
ASSET_DIGEST = "sha256:3e33a8c40f7527dcf2a9e0942f44df200529badc1ba7e747c3bc023dcd7e4be0"
MAX_ARCHIVE = 512 * 1024**2
MAX_EXTRACTED = 2 * 1024**3
NEEDED_FLAGS = ("vid_gen", "--diffusion-model", "--t5xxl", "--video-frames", "--fps", "--vae-tiling", "--offload-to-cpu")


class TrustedRedirect(urllib.request.HTTPRedirectHandler):
    """Only HTTPS GitHub release-object hosts may receive the download request."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(newurl)
        allowed = {"github.com", "api.github.com", "release-assets.githubusercontent.com",
                   "objects.githubusercontent.com", "github-releases.githubusercontent.com"}
        if parsed.scheme != "https" or parsed.hostname not in allowed or parsed.username or parsed.password:
            raise RuntimeError("Rejected unexpected runtime download redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url):
    opener = urllib.request.build_opener(TrustedRedirect())
    request = urllib.request.Request(url, headers={
        "User-Agent": "AnimeForge-Local-Setup/1.0",
        "Accept": "application/vnd.github+json" if url == RELEASE_API else "application/octet-stream",
    })
    return opener.open(request, timeout=60)


def file_digest(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def choose_asset(release: dict) -> dict:
    if release.get("tag_name") != RELEASE_TAG or release.get("draft"):
        raise RuntimeError("Release metadata does not match the pinned official release.")
    # Select only the exact published CPU asset, never a GPU or third-party archive.
    matches = [a for a in release.get("assets", []) if a.get("name") == ASSET_NAME]
    if len(matches) != 1:
        raise RuntimeError("Cannot uniquely locate " + ASSET_NAME + " in the pinned release.")
    asset = matches[0]
    if (asset.get("state") != "uploaded" or asset.get("browser_download_url") != DOWNLOAD_PREFIX + asset["name"]
            or asset.get("size") != ASSET_SIZE or not 0 < ASSET_SIZE <= MAX_ARCHIVE
            or asset.get("digest") != ASSET_DIGEST):
        raise RuntimeError("Runtime asset does not match the pinned GitHub SHA-256 digest, URL or size.")
    return asset


def download_archive(asset: dict, target: Path):
    expected = asset["size"]
    total = 0
    digest = hashlib.sha256()
    with _open(asset["browser_download_url"]) as response, target.open("wb") as out:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > expected:
                raise RuntimeError("Runtime download exceeded its published size.")
            digest.update(block)
            out.write(block)
            print(f"Runtime download: {total * 100 // expected}% ", end="\r", flush=True)
    print()
    if total != expected or digest.hexdigest() != asset["digest"].split(":", 1)[1].lower():
        raise RuntimeError("Runtime download did not match GitHub's published size and SHA-256.")
    print("Runtime archive SHA-256 verified.")


def extract_archive(archive: Path, destination: Path) -> Path:
    """Reject traversal, symlinks, unsafe Windows names, collisions and large ZIPs."""
    destination.mkdir(parents=True, exist_ok=True)
    seen = set()
    with zipfile.ZipFile(archive) as zf:
        members = zf.infolist()
        if len(members) > 5000 or sum(i.file_size for i in members) > MAX_EXTRACTED:
            raise RuntimeError("Runtime ZIP exceeds the safe extraction limit.")
        for member in members:
            raw = member.filename
            rel = PurePosixPath(raw)
            if (not raw or "\\" in raw or rel.is_absolute()
                    or any(part in (".", "..") or ":" in part or part.endswith((" ", "."))
                           or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", part, re.I)
                           for part in rel.parts)
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise RuntimeError("Unsafe path in runtime archive.")
            name = "/".join(rel.parts).casefold()
            if not name or name in seen:
                raise RuntimeError("Duplicate or empty path in runtime archive.")
            seen.add(name)
            path = destination.joinpath(*rel.parts)
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as source, path.open("xb") as sink:
                    shutil.copyfileobj(source, sink)
    binaries = [p for p in destination.rglob("*") if p.is_file() and p.name.lower() == "sd-cli.exe"]
    if len(binaries) != 1:
        raise RuntimeError("Official ZIP did not contain exactly one sd-cli.exe.")
    return binaries[0]


def check_runtime(binary: Path):
    try:
        result = subprocess.run([str(binary), "--help"], cwd=binary.parent,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("sd-cli could not start. Windows may need the Microsoft Visual C++ x64 runtime.") from exc
    missing = [flag for flag in NEEDED_FLAGS if flag not in result.stdout]
    if missing:
        raise RuntimeError("sd-cli did not advertise required options: " + ", ".join(missing))


def install_runtime(root: Path):
    if os.name != "nt" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("Automatic CPU runtime installation is for Windows x64 only.")
    runtime = root / "runtime"
    binary = runtime / "sd-cli.exe"
    # Preserve an existing installation, never overwrite or execute an unverified file here.
    if runtime.exists():
        if not binary.is_file():
            raise RuntimeError("Existing runtime folder is incomplete. Rename it before retrying.")
        marker = runtime / ".animeforge-release.json"
        if not marker.is_file():
            raise RuntimeError("Existing runtime was installed manually. Use the existing runtime or rename the folder to install the verified release.")
        try:
            installed = json.loads(marker.read_text(encoding="utf-8"))
            files = installed["files"]
            if installed["tag"] != RELEASE_TAG or "sd-cli.exe" not in files:
                raise ValueError("Unexpected release manifest")
            current = {p.relative_to(runtime).as_posix(): file_digest(p)
                       for p in runtime.rglob("*") if p.is_file() and p != marker}
            if current != files:
                raise ValueError("Runtime files changed")
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise RuntimeError("Existing runtime integrity check failed. Rename the folder and retry.") from exc
        check_runtime(binary)
        print("Verified existing CPU runtime; no download needed.")
        return
    root.mkdir(parents=True, exist_ok=True)
    print("Fetching pinned official stable-diffusion.cpp release metadata...")
    with _open(RELEASE_API) as response:
        release = json.loads(response.read(4 * 1024**2))
    asset = choose_asset(release)
    print("Selected:", asset["name"])
    with tempfile.TemporaryDirectory(prefix="sd-setup-", dir=root) as temporary:
        work = Path(temporary)
        archive = work / "runtime.zip"
        download_archive(asset, archive)
        staged = work / "extracted"
        staged_binary = extract_archive(archive, staged)
        # Preserve the binary's companion DLLs and all files in its directory.
        payload = staged_binary.parent
        if payload != staged:
            for license_file in staged.iterdir():
                if license_file.is_file() and license_file.name.lower().startswith(("license", "notice", "copying")):
                    if not (payload / license_file.name).exists():
                        shutil.copy2(license_file, payload / license_file.name)
        check_runtime(staged_binary)
        files = {p.relative_to(payload).as_posix(): file_digest(p) for p in payload.rglob("*") if p.is_file()}
        (payload / ".animeforge-release.json").write_text(json.dumps({
            "tag": RELEASE_TAG, "asset": asset["name"], "archive_sha256": asset["digest"], "files": files,
        }, indent=2), encoding="utf-8")
        # Only publish the fully extracted, integrity-checked, compatible runtime.
        payload.rename(runtime)
    print("Official CPU runtime installed:", runtime)
