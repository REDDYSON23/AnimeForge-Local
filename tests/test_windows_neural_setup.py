import hashlib
import io
import zipfile
from pathlib import Path

import pytest

from scripts import install_sd_cli_windows as installer


def asset():
    name = "sd-master-400a530-bin-win-cpu-x64.zip"
    return {"name": name, "state": "uploaded", "browser_download_url": installer.DOWNLOAD_PREFIX + name,
            "size": 6, "digest": "sha256:" + hashlib.sha256(b"sample").hexdigest()}


def release(*assets):
    return {"tag_name": installer.RELEASE_TAG, "draft": False, "assets": list(assets)}


def test_selects_only_pinned_cpu_asset():
    # Real published metadata from the pinned upstream release, not a guessed name.
    cpu = {"name": "sd-master-400a530-bin-win-cpu-x64.zip", "state": "uploaded",
           "size": 21088491,
           "digest": "sha256:3e33a8c40f7527dcf2a9e0942f44df200529badc1ba7e747c3bc023dcd7e4be0",
           "browser_download_url": installer.DOWNLOAD_PREFIX + "sd-master-400a530-bin-win-cpu-x64.zip"}
    cuda = {**cpu, "name": "sd-master-400a530-bin-win-cuda12-x64.zip"}
    assert installer.choose_asset(release(cuda, cpu)) == cpu
    with pytest.raises(RuntimeError, match="uniquely"):
        installer.choose_asset(release(cuda))
    with pytest.raises(RuntimeError, match="uniquely"):
        installer.choose_asset(release(cpu, cpu))
    for change in ({"digest": None}, {"digest": "sha256:" + "0" * 64},
                   {"browser_download_url": "https://example.com/bad.zip"}, {"size": 0}, {"size": 21088492}):
        with pytest.raises(RuntimeError, match="digest"):
            installer.choose_asset(release({**cpu, **change}))
    with pytest.raises(RuntimeError, match="metadata"):
        installer.choose_asset({**release(cpu), "tag_name": "other"})


def test_download_verifies_digest_and_size(tmp_path, monkeypatch):
    monkeypatch.setattr(installer, "_open", lambda url: io.BytesIO(b"sample"))
    target = tmp_path / "archive.zip"
    installer.download_archive(asset(), target)
    assert target.read_bytes() == b"sample"
    monkeypatch.setattr(installer, "_open", lambda url: io.BytesIO(b"tamper"))
    with pytest.raises(RuntimeError, match="SHA-256"):
        installer.download_archive(asset(), target)
    monkeypatch.setattr(installer, "_open", lambda url: io.BytesIO(b"sampleplus"))
    with pytest.raises(RuntimeError, match="size"):
        installer.download_archive(asset(), target)


def create_zip(path: Path, contents):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in contents:
            archive.writestr(name, data)


def test_extract_keeps_companion_dlls(tmp_path):
    archive = tmp_path / "runtime.zip"
    create_zip(archive, [("nested/sd-cli.exe", b"stub"), ("nested/ggml.dll", b"stub")])
    cli = installer.extract_archive(archive, tmp_path / "destination")
    assert cli.name == "sd-cli.exe"
    assert (cli.parent / "ggml.dll").exists()


@pytest.mark.parametrize("bad", ["../escaped.txt", "/absolute.txt", "C:/test.txt", "evil\\..\\payload", "COM1.txt"])
def test_extract_rejects_unsafe_names(tmp_path, bad):
    archive = tmp_path / "runtime.zip"
    create_zip(archive, [(bad, b"unsafe"), ("sd-cli.exe", b"stub")])
    with pytest.raises(RuntimeError, match="Unsafe"):
        installer.extract_archive(archive, tmp_path / "destination")
    assert not (tmp_path / "escaped.txt").exists()


def test_extract_rejects_duplicate_cli(tmp_path):
    archive = tmp_path / "runtime.zip"
    create_zip(archive, [("sd-cli.exe", b"one"), ("nested/sd-cli.exe", b"two")])
    with pytest.raises(RuntimeError, match="exactly one"):
        installer.extract_archive(archive, tmp_path / "destination")


def test_cli_loader_failure_has_exact_exit_code_and_official_repair_link(tmp_path, monkeypatch):
    from subprocess import CompletedProcess
    calls = []
    def run_probe(binary, flag):
        calls.append(flag)
        return CompletedProcess([binary, flag], 0xC0000135, "")
    monkeypatch.setattr(installer, "_run_probe", run_probe)
    with pytest.raises(RuntimeError, match="0xC0000135") as caught:
        installer.check_runtime(tmp_path / "sd-cli.exe")
    assert "STATUS_DLL_NOT_FOUND" in str(caught.value)
    assert installer.VC_REDIST_URL in str(caught.value)
    assert calls == ["--version"]


def test_cli_checks_version_and_short_help_alias(tmp_path, monkeypatch):
    from subprocess import CompletedProcess
    calls = []
    def run_probe(binary, flag):
        calls.append(flag)
        output = {"--version": "stable-diffusion.cpp 400a530", "--help": "", "-h": " ".join(installer.NEEDED_FLAGS)}
        return CompletedProcess([binary, flag], 0, output[flag])
    monkeypatch.setattr(installer, "_run_probe", run_probe)
    installer.check_runtime(tmp_path / "sd-cli.exe")
    assert calls == ["--version", "--help", "-h"]


def test_verified_cache_reused_without_network(tmp_path, monkeypatch):
    data = b"verified archive"
    monkeypatch.setattr(installer, "ASSET_SIZE", len(data))
    monkeypatch.setattr(installer, "ASSET_DIGEST", "sha256:" + hashlib.sha256(data).hexdigest())
    cache = tmp_path / "downloads" / installer.ASSET_NAME
    cache.parent.mkdir()
    cache.write_bytes(data)
    def no_network(url):
        raise AssertionError("Verified archive must not be downloaded again")
    monkeypatch.setattr(installer, "_open", no_network)
    assert installer._cached_archive(tmp_path) == cache
