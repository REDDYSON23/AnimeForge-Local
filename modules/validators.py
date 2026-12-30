from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Style = "original 2D cel-shaded anime, clean ink outlines, expressive eyes, hand-painted backgrounds, cinematic lighting"
Negative = "jitter, flicker, extra limbs, malformed hands, inconsistent face, photorealism, CGI, 3D render, text, watermark"

class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    description: str = Field(min_length=1, max_length=4000)
    duration: float = Field(default=5, ge=1, le=30)
    camera: Literal["pan", "zoom", "static", "dolly"] = "static"
    character_tags: list[str] = Field(default_factory=list, max_length=20)
    style: str = Style
    dialogue: str = ""
    voice: str = "af_heart"
    motion_intensity: float = Field(default=.5, ge=0, le=1)
    seed: int = Field(default=42, ge=0, le=4294967295)
    negative_prompt: str = Negative

    def visual_prompt(self) -> str:
        intensity = "subtle controlled motion" if self.motion_intensity < .34 else (
            "fluid moderate movement" if self.motion_intensity < .67 else "dynamic action, stable silhouettes"
        )
        return ", ".join(filter(None, [self.description, self.style, ", ".join(self.character_tags),
                                        f"camera {self.camera}", intensity]))

class Storyboard(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=100)
    description: str = ""
    hashtags: list[str] = Field(default_factory=lambda: ["anime", "animation"])
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    fps: Literal[24, 30, 60] = 30
    scenes: list[Scene] = Field(min_length=1, max_length=48)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({s.id for s in self.scenes}) != len(self.scenes):
            raise ValueError("Scene IDs must be unique.")
        return self

    @property
    def dimensions(self):
        return (1080, 1920) if self.aspect_ratio == "9:16" else (1280, 720)
