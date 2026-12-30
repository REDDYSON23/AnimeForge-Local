from pathlib import Path
from modules.media import ffmpeg, video_info, encode_options, emit
from modules.project_manager import output_file
from modules.memory_manager import gpu_stage
from modules.validators import Negative
from engines import storybook_engine, cpu_motion_engine, wan_engine, framepack_engine, ltx_engine

BACKENDS={"wan":wan_engine,"wan-official":wan_engine,"framepack":framepack_engine,"ltx":ltx_engine}

def animate(prompt, start=None, end=None, backend="cpu_motion", aspect="9:16", seconds=5,
            fps=24, seed=42, steps=25, cfg=5, motion=.5, camera="zoom",
            negative=Negative, quantization="none", offload="model", gguf=None,
            license_review=False, frame_count=0, progress=None):
    seconds=float(seconds)
    fps=int(fps)
    if not 1 <= seconds <= 30 or fps not in {16,24,30,60}:
        raise ValueError("Choose 1–30 seconds and a supported frame rate.")
    if frame_count:
        seconds=int(frame_count)/fps
        if not 1<=seconds<=30:
            raise ValueError("Requested frame count must correspond to 1–30 seconds.")
    w,h=(384,672) if aspect=="9:16" else (672,384)
    if offload in {"model","none"} and backend!="cpu_motion":
        w,h=(576,1024) if aspect=="9:16" else (1024,576)
    target=output_file("raw_clips",".mp4")
    if backend=="cpu_storybook":
        if start or end:
            raise ValueError("CPU Storybook draws its own cast. Use CPU camera motion for reference images.")
        return storybook_engine.animate(prompt,target,aspect,seconds,fps,seed,camera,motion,progress)
    if backend=="cpu_motion":
        return cpu_motion_engine.animate(start,target,w,h,seconds,fps,camera,motion,end,progress)
    if backend not in BACKENDS:
        raise ValueError("Unsupported animation backend.")
    if not prompt.strip():
        raise ValueError("Enter an animation prompt.")
    if gguf and not license_review:
        raise ValueError("Review the local GGUF weight license first.")
    native_fps=24 if backend=="wan-official" else 30 if backend=="framepack" else fps
    frames=max(5,4*round(seconds*native_fps/4)+1)
    if backend.startswith("wan") and seconds>10:
        raise ValueError("Wan long clips must be split into shorter scenes; use FramePack for extension.")
    request={"prompt":prompt+f", {camera} camera, "+("subtle movement" if motion<.34 else "dynamic movement" if motion>.66 else "controlled fluid movement"),
             "start":str(Path(start).resolve()) if start else None,"end":str(Path(end).resolve()) if end else None,
             "width":w,"height":h,"seconds":seconds,"fps":native_fps,"frames":frames,"seed":int(seed),
             "steps":int(steps),"cfg":float(cfg),"negative":negative,"variant":"official" if backend=="wan-official" else "diffusers",
             "quantization":quantization,"offload":offload,"gguf":gguf,"license_review":license_review}
    with gpu_stage():
        raw=BACKENDS[backend].render(request,target,progress)
        if not Path(raw).is_file():
            raise RuntimeError("Model did not create a video.")
        info=video_info(raw)
        if abs(info["fps"]-fps)>.05:
            normalized=output_file("raw_clips",".mp4")
            ffmpeg(["-i",raw,"-vf",f"fps={fps}",*encode_options(),"-c:a","aac",normalized],info["duration"],progress)
            raw=str(normalized)
        emit(progress,1,"Clip saved")
        return raw
