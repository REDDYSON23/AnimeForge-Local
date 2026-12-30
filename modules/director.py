from __future__ import annotations

import json
import re
import os
import httpx
from modules.settings import local_url
from modules.validators import Scene, Storyboard, Style

def parse_storyboard(text: str) -> Storyboard:
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw)
    return Storyboard.model_validate_json(raw)

def manual_director(story: str, aspect: str = "9:16", duration: int = 5,
                    character_tags: str = "", style: str = Style) -> Storyboard:
    """Deterministic scene splitter, independent of an LLM."""
    if not story.strip():
        raise ValueError("Enter a story or a scene description.")
    parts = [p.strip() for p in re.split(r"\n+|(?<=[.!?])\s+", story.strip()) if p.strip()]
    tags = [s.strip() for s in character_tags.split(",") if s.strip()]
    scenes = [Scene(id=f"scene_{i:02}", description=p, duration=duration,
                    camera=["static", "pan", "zoom", "dolly"][(i-1) % 4],
                    character_tags=tags, style=style, seed=42) for i, p in enumerate(parts[:48], 1)]
    title = parts[0][:90].rstrip(".!?")
    return Storyboard(title=title or "Untitled story", description=story, aspect_ratio=aspect, scenes=scenes)

def ollama_director(story: str, aspect: str, duration: int, tags: str, style: str,
                    base_url: str | None = None, model: str | None = None) -> Storyboard:
    if not story.strip():
        raise ValueError("Enter a story idea.")
    url = local_url(base_url or os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"))
    schema = Storyboard.model_json_schema()
    request = {
        "model": model or os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
        "stream": False,
        "format": schema,
        "options": {"temperature": .3},
        "messages": [
            {"role": "system", "content": "You are an anime storyboard director. Output only valid JSON conforming to the supplied schema. Use original characters and concise visual descriptions. Reuse character tags and keep each scene 5-10 seconds. Give each scene a unique safe ID."},
            {"role": "user", "content": json.dumps({"story": story, "aspect_ratio": aspect, "target_scene_seconds": duration, "character_tags": tags, "style": style})}
        ]
    }
    try:
        response = httpx.post(url + "/api/chat", json=request, timeout=180, follow_redirects=False)
        response.raise_for_status()
        board = parse_storyboard(response.json()["message"]["content"])
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise RuntimeError(f"Ollama storyboard failed: {exc}. Start Ollama and install the model, or use manual mode.") from exc
    return board.model_copy(update={"aspect_ratio": aspect})
