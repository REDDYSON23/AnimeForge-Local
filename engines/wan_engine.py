import os
import sys
from pathlib import Path
from modules.settings import MODELS
from modules.media import emit, run
from engines.worker import diffusion_job

def render(request, output, progress=None):
    variant=request.get("variant","diffusers")
    if variant=="official":
        if request.get("end"):
            raise ValueError("Official TI2V-5B CLI does not expose end-frame conditioning.")
        if request["quantization"]!="none":
            raise ValueError("Official CLI does not implement this quantizer. Use Wan Diffusers.")
        repo=Path((os.getenv("WAN_REPO") or str(MODELS/"Wan2.2-code"))).resolve()
        weights=Path((os.getenv("WAN_OFFICIAL_MODEL") or str(MODELS/"wan-official"))).resolve()
        if not (repo/"generate.py").is_file() or not weights.is_dir():
            raise RuntimeError("Install the official Wan2.2 repository and checkpoint; see README.")
        args=[os.getenv("WAN_PYTHON") or sys.executable, repo/"generate.py",
              "--task","ti2v-5B","--size","704*1280" if request["height"]>request["width"] else "1280*704",
              "--ckpt_dir",weights,"--offload_model","True","--convert_model_dtype","--t5_cpu",
              "--frame_num",request["frames"],"--sample_steps",request["steps"],"--sample_guide_scale",request["cfg"],
              "--base_seed",request["seed"],"--save_file",output,"--prompt",request["prompt"]]
        if request.get("start"):
            args.extend(["--image",request["start"]])
        emit(progress,.05,"Official Wan CLI (native 24fps; default negative prompt)")
        run(args,cwd=repo)
        return str(output)
    return diffusion_job({**request,"kind":"wan","model":(os.getenv("WAN_MODEL") or str(MODELS/"wan")),
                          "output":str(output)},progress)
