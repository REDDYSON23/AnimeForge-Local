from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
MODE = os.getenv("DEPLOYMENT_MODE", "local").lower()
if MODE not in {"local", "cloud"}:
    raise RuntimeError("DEPLOYMENT_MODE must be local or cloud.")
OFFLINE = MODE == "local" or os.getenv("OFFLINE_MODE", "true").lower() == "true"
MODELS = Path(os.getenv("MODEL_DIR", str(ROOT / "models"))).resolve()
OUTPUTS = Path(os.getenv("OUTPUT_DIR", str(ROOT / "outputs"))).resolve()
PROJECTS = Path(os.getenv("PROJECT_DIR", str(ROOT / "projects"))).resolve()

if OFFLINE:
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[key] = "1"
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

def ensure_dirs():
    for path in (MODELS, OUTPUTS, PROJECTS):
        path.mkdir(parents=True, exist_ok=True)

def local_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Expected an HTTP(S) service URL.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Use a plain service URL without credentials or query parameters.")
    if OFFLINE and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Offline mode permits loopback services only.")
    return value.rstrip("/")
