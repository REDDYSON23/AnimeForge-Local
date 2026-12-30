from pathlib import Path
import os
from PIL import Image, ImageOps
from engines.worker import diffusion_job
from modules.settings import MODELS
from modules.project_manager import output_file
from modules.memory_manager import gpu_stage

def keyframe(prompt, aspect, seed=42, reference=None, mode="flux", lora=None,
             lora_weight=.8, quantization="none", offload="model", strength=.65,
             commercial_review=False, gguf=None, progress=None):
    w,h = (576,1024) if aspect=="9:16" else (1024,576)
    target = output_file("keyframes", ".png")
    if mode=="storybook":
        if reference:
            raise ValueError("Storybook draws its own cast; choose import for a reference image.")
        from engines.storybook_engine import keyframe as draw_keyframe
        return draw_keyframe(prompt,aspect,seed,target)
    if mode=="import":
        if not reference:
            raise ValueError("Upload a reference image.")
        ImageOps.fit(Image.open(reference).convert("RGB"), (w,h)).save(target)
        return str(target)
    if not prompt.strip():
        raise ValueError("Provide a keyframe prompt.")
    if (lora or gguf) and not commercial_review:
        raise ValueError("Confirm that the optional weights are compatible and that their license allows your use.")
    args={"kind":"flux","model":(os.getenv("FLUX_MODEL") or str(MODELS/"flux")), "width":w,"height":h,
          "prompt":prompt,"seed":int(seed),"start":reference,"lora":lora,"lora_weight":lora_weight,
          "quantization":quantization,"offload":offload,"strength":strength,"gguf":gguf,
          "steps":max(4,round(4/max(.1,float(strength)))) if reference else 4,"output":str(target)}
    with gpu_stage():
        return diffusion_job(args, progress)
