"""A narrow, local-only tool boundary for AnimeForge's private MCP connector."""
from __future__ import annotations

import logging
from contextlib import redirect_stdout
import sys
import os
import re
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from modules.settings import ROOT, OUTPUTS, OFFLINE
from modules.hardware import detect_hardware, select_preset
from modules.model_manager import status as model_status
from modules.director import manual_director, parse_storyboard
from modules.validators import Storyboard, Style, Negative
from modules.keyframe import keyframe
from modules.animator import animate
from modules.interpolator import interpolate
from modules.upscaler import upscale
from modules.audio_sub import voiceover, mix_audio, write_srt, scene_cues, burn_subtitles
from modules.stitcher import stitch, export_storyboard
from modules.project_manager import output_file

LOG = logging.getLogger("animeforge.mcp")
IMAGE = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO = {".mp4", ".webm", ".mov", ".mkv", ".avi"}
AUDIO = {".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg"}
APPROVED = IMAGE | VIDEO | AUDIO | {".srt", ".json"}
ASPECT = Literal["9:16", "16:9"]
BACKEND = Literal["cpu_storybook", "cpu_motion", "wan", "wan-official", "framepack", "ltx"]
OFFLOAD = Literal["sequential", "group", "model", "none"]
QUANT = Literal["none", "int4", "int8", "fp8"]
MAX_INPUT_BYTES = 1024**3
MAX_IMAGE_PIXELS = 24_000_000

class Artifact(BaseModel):
    asset_id: str
    kind: str
    filename: str
    location: str
    size_bytes: int

def _kind(path):
    return "image" if path.suffix.lower() in IMAGE else "video" if path.suffix.lower() in VIDEO else "audio" if path.suffix.lower() in AUDIO else "subtitle" if path.suffix.lower()==".srt" else "storyboard"

class AssetStore:
    """No arbitrary paths, recursive listing, symlinks or direct filesystem reads."""
    def __init__(self, inbox: Path, outbox: Path, output_root: Path):
        if inbox.is_symlink() or outbox.is_symlink():
            raise ValueError("MCP folders must not be symbolic links.")
        self.inbox = inbox.resolve()
        self.outbox = outbox.resolve()
        self.output_root = output_root.resolve()
        if not self.outbox.is_relative_to(self.output_root):
            raise ValueError("MCP outbox must be inside the designated output folder.")
        if self.inbox == self.outbox or self.inbox.is_relative_to(self.outbox) or self.outbox.is_relative_to(self.inbox):
            raise ValueError("MCP inbox and outbox must be separate folders.")
        for path in (self.inbox, self.outbox):
            path.mkdir(parents=True, exist_ok=True)

    def _safe_file(self, root: Path, name: str) -> Path:
        if not name or name in {".", ".."} or len(name)>160 or any(c in name for c in ("/","\\",":","\x00")):
            raise ValueError("Use an asset ID from list_assets, not a filesystem path.")
        file = root / name
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(root):
            raise ValueError("Asset is not present in the approved MCP folder.")
        if file.suffix.lower() not in APPROVED or file.stat().st_size>MAX_INPUT_BYTES:
            raise ValueError("Unsupported asset type or asset exceeds the 1 GB limit.")
        return file.resolve()

    def resolve(self, asset_id: str, allowed: set[str]) -> Path:
        if not isinstance(asset_id,str) or ":" not in asset_id:
            raise ValueError("Select an asset ID returned by list_assets.")
        scope, name = asset_id.split(":",1)
        if scope not in {"in","out"}:
            raise ValueError("Unknown asset scope.")
        path=self._safe_file(self.inbox if scope=="in" else self.outbox,name)
        if path.suffix.lower() not in allowed:
            raise ValueError("Wrong asset type for this operation.")
        if path.suffix.lower() in IMAGE:
            from PIL import Image
            with Image.open(path) as image:
                if image.width*image.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Reference image exceeds 24 megapixels.")
                image.verify()
        return path

    def _artifact(self, scope, path):
        return Artifact(asset_id=f"{scope}:{path.name}", kind=_kind(path), filename=path.name,
                        location=f"{'mcp_inputs' if scope=='in' else 'outputs/mcp'}/{path.name}",
                        size_bytes=path.stat().st_size)

    def list(self):
        entries=[]
        for scope, root in (("in",self.inbox),("out",self.outbox)):
            for file in sorted(root.iterdir(), key=lambda f:f.name)[:200]:
                try:
                    path=self._safe_file(root,file.name)
                except (ValueError,OSError):
                    continue
                entries.append(self._artifact(scope,path))
        return entries

    def publish(self, value):
        path=Path(value)
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(self.output_root):
            raise RuntimeError("Engine output is outside its designated output directory.")
        if path.suffix.lower() not in APPROVED or path.stat().st_size>MAX_INPUT_BYTES:
            raise RuntimeError("Invalid or oversized generated output.")
        name=f"{uuid4().hex[:12]}{path.suffix.lower()}"
        destination=self.outbox/name
        shutil.copyfile(path,destination)
        return self._artifact("out",destination)

class QueueLimit(Exception):
    pass

class ConnectorJobs:
    """Bounded in-memory queue: immediate job IDs, explicit status and pending cancellation."""
    def __init__(self, assets: AssetStore, max_pending=3):
        self.assets=assets
        self.max_pending=max_pending
        self.jobs={}
        self.lock=threading.RLock()
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="animeforge-mcp")

    def submit(self, title, fn):
        with self.lock:
            if sum(j["state"] in {"queued","running"} for j in self.jobs.values())>=self.max_pending:
                raise QueueLimit("The render queue is full. Check existing jobs before starting another.")
            # Bound old metadata; completed files themselves remain available.
            if len(self.jobs)>=100:
                oldest=next((k for k,v in self.jobs.items() if v["state"] not in {"queued","running"}),None)
                if oldest:
                    self.jobs.pop(oldest)
            jid=uuid4().hex
            self.jobs[jid]={"job_id":jid,"title":title,"state":"queued","progress":0.0,"message":"Queued","artifacts":[]}

            def progress(fraction, message):
                with self.lock:
                    job=self.jobs[jid]
                    value=max(job["progress"], max(0.0,min(.99,float(fraction))))
                    job["progress"]=value
                    # No raw logs or file paths are relayed over MCP.
                    job["message"]="Processing local media" if value>0 else "Preparing local engine"
                    if .01<value<1:
                        job["eta_seconds_estimate"]=max(0,round((monotonic()-job["start"])*(1-value)/value))
            def work():
                with self.lock:
                    self.jobs[jid].update(state="running", start=monotonic(), message="Running locally")
                try:
                    # SDK captures its protocol stdout at startup. Route Python
                    # engine prints to stderr so they cannot corrupt JSON-RPC.
                    with redirect_stdout(sys.stderr):
                        values=fn(progress)
                    values=values if isinstance(values,(tuple,list)) else [values]
                    artifacts=[self.assets.publish(value).model_dump() for value in values if value is not None]
                    with self.lock:
                        self.jobs[jid].update(state="completed",progress=1.0,message="Completed; files are in outputs/mcp.",
                                              eta_seconds_estimate=0,artifacts=artifacts)
                except Exception as exc:
                    LOG.exception("Local job %s failed",jid)
                    with self.lock:
                        self.jobs[jid].update(state="failed",message=f"{type(exc).__name__}: local operation failed. See the local connector terminal for details.",
                                              eta_seconds_estimate=None)
            self.jobs[jid]["future"]=self.pool.submit(work)
            return self.status(jid)

    def status(self, jid):
        with self.lock:
            if jid not in self.jobs:
                raise ValueError("Unknown job ID. A connector restart forgets old job status, but completed files remain in outputs/mcp.")
            return {k:v for k,v in self.jobs[jid].items() if k not in {"future","start"}}

    def list(self):
        with self.lock:
            return [self.status(jid) for jid in reversed(self.jobs)]

    def cancel(self,jid):
        with self.lock:
            if jid not in self.jobs:
                raise ValueError("Unknown job ID.")
            job=self.jobs[jid]
            if job["state"]=="queued" and job["future"].cancel():
                job.update(state="cancelled",message="Cancelled before rendering began.")
            return self.status(jid)

class Connector:
    def __init__(self, enable_render=False, inbox=None, outbox=None, output_root=None):
        self.render_enabled=enable_render
        self.assets=AssetStore(Path(inbox or os.getenv("ANIMEFORGE_MCP_INPUT_DIR") or ROOT/"mcp_inputs"),Path(outbox or OUTPUTS/"mcp"),Path(output_root or OUTPUTS))
        self.jobs=ConnectorJobs(self.assets)

    def require_render(self, confirmed: bool):
        if not self.render_enabled:
            raise ValueError("Write/render controls are disabled. Start the connector locally with --enable-render if you want to authorize them.")
        if confirmed is not True:
            raise ValueError("Get the user's explicit approval for this job before setting confirmed=true.")
        if not OFFLINE:
            raise ValueError("The private connector requires the studio's offline mode. Set DEPLOYMENT_MODE=local.")

    def board(self, storyboard: dict) -> Storyboard:
        value=Storyboard.model_validate(storyboard)
        if len(value.scenes)>12 or sum(s.duration for s in value.scenes)>120:
            raise ValueError("Connector projects are limited to 12 scenes and 120 seconds; use the studio UI for longer projects.")
        if any(s.duration>10 for s in value.scenes):
            raise ValueError("Split scenes longer than 10 seconds for the connector.")
        return value

    def hardware(self):
        snapshot=detect_hardware()
        from modules.cpu_neural import readiness
        return {"hardware":snapshot,"recommended_preset":select_preset(snapshot),
                "render_enabled":self.render_enabled,"offline_engine":OFFLINE,
                "cpu_neural":readiness(),
                "cinematic_art":{"available":snapshot["ffmpeg"] and snapshot["ffprobe"],"requires_images":True,"requires_models":False,"description":"High-detail imported artwork, smooth camera motion, original character likeness preserved."},
                "cpu_storybook":{"available":snapshot["ffmpeg"] and snapshot["ffprobe"],"requires_models":False,"requires_reference":False,"description":"Original template-based motion comics with captions; not neural animation."},
                "models":{name:{"weights_present":meta["weights_present"],"license":meta["license"]} for name,meta in model_status().items()},
                "privacy":"Only explicit inbox assets and connector-created outputs are accessible. No file bytes, credentials or unrelated project paths are returned."}

    def save_board(self, storyboard, confirmed):
        self.require_render(confirmed)
        board=self.board(storyboard)
        path=output_file("mcp_storyboards",".json")
        path.write_text(board.model_dump_json(indent=2),encoding="utf-8")
        return self.assets.publish(path)
