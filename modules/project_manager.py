from __future__ import annotations

import sqlite3
import time
import uuid
from pathlib import Path
from modules.settings import PROJECTS, OUTPUTS, ensure_dirs
from modules.validators import Storyboard

def _db():
    ensure_dirs()
    db = sqlite3.connect(PROJECTS / "animeforge.db", timeout=20)
    db.execute("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, title TEXT NOT NULL, storyboard TEXT NOT NULL, updated REAL NOT NULL)")
    return db

def save_project(board: Storyboard, project_id: str | None = None) -> str:
    pid = project_id or uuid.uuid4().hex[:12]
    if not pid.isalnum():
        raise ValueError("Invalid project ID.")
    with _db() as db:
        db.execute("INSERT INTO projects VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET title=excluded.title, storyboard=excluded.storyboard, updated=excluded.updated",
                   (pid, board.title, board.model_dump_json(), time.time()))
    folder = project_folder(pid)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "storyboard.json").write_text(board.model_dump_json(indent=2), encoding="utf-8")
    return pid

def project_folder(pid):
    if not isinstance(pid, str) or not pid.isalnum():
        raise ValueError("Invalid project ID.")
    return OUTPUTS / pid

def list_projects():
    with _db() as db:
        return db.execute("SELECT id,title,updated FROM projects ORDER BY updated DESC").fetchall()

def load_project(pid):
    with _db() as db:
        row = db.execute("SELECT storyboard FROM projects WHERE id=?", (pid,)).fetchone()
    if not row:
        raise ValueError("Project not found.")
    return Storyboard.model_validate_json(row[0])

def output_file(stage: str, suffix: str, project_id: str | None = None) -> Path:
    if not stage.isalnum() and not stage.replace("_","").isalnum():
        raise ValueError("Invalid stage.")
    folder = (project_folder(project_id) if project_id else OUTPUTS / "scratch") / stage
    folder.mkdir(parents=True, exist_ok=True)
    return folder / (uuid.uuid4().hex[:12] + suffix)
