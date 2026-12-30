from modules.settings import OUTPUTS

def list_outputs():
    if not OUTPUTS.exists():
        return []
    files = [p for p in OUTPUTS.rglob("*.mp4") if p.is_file() and not p.is_symlink()]
    return [(str(p.relative_to(OUTPUTS)), round(p.stat().st_size / 2**20, 2), str(p)) for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)]
