import os
import sys
from pathlib import Path
from modules.media import run, emit

def render(request, output, progress=None):
    if not request.get("license_review"):
        raise ValueError("LTX-2.5 uses the LTX Community License. Review it and confirm before use.")
    paths={k:os.getenv(k,"") for k in ["LTX_CHECKPOINT","LTX_GEMMA","LTX_UPSAMPLER"]}
    if not all(v and Path(v).exists() for v in paths.values()):
        raise RuntimeError("Configure LTX_CHECKPOINT, LTX_GEMMA and LTX_UPSAMPLER in .env after downloading official files.")
    args=[os.getenv("LTX_PYTHON") or sys.executable,"-m","ltx_pipelines.distilled",
          "--distilled-checkpoint-path", paths["LTX_CHECKPOINT"], "--gemma-root",paths["LTX_GEMMA"],
          "--spatial-upsampler-path",paths["LTX_UPSAMPLER"],"--prompt",request["prompt"],"--seed",request["seed"],
          "--height",request["height"]//64*64,"--width",request["width"]//64*64,
          "--frame-rate",request["fps"],"--num-frames",8*round((request["frames"]-1)/8)+1,
          "--output-path",output,"--offload","cpu" if request["offload"]!="none" else "none"]
    if request["quantization"]=="fp8":
        args.extend(["--quantization","fp8-cast"])
    elif request["quantization"]!="none":
        raise ValueError("LTX distilled adapter supports none or FP8 only.")
    if request.get("start"):
        args.extend(["--image",request["start"],0,1.0])
    if request.get("end"):
        args.extend(["--image",request["end"],8*round((request["frames"]-1)/8),1.0])
    emit(progress,.05,"Running LTX distilled audiovisual pipeline")
    run(args)
    return str(output)
