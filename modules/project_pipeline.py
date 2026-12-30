import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from modules.project_manager import save_project, project_folder
from modules.keyframe import keyframe
from modules.animator import animate
from modules.media import emit, video_info

def _hash(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(2**20),b""):
            h.update(block)
    return h.hexdigest()

def prepare_keyframes(board,reference=None,mode="flux",quantization="none",offload="model",progress=None):
    pid=save_project(board)
    folder=project_folder(pid)/"keyframes";folder.mkdir(exist_ok=True)
    frames=[]
    for i,scene in enumerate(board.scenes):
        def update(fraction,label):
            emit(progress,(i+fraction)/len(board.scenes),f"{scene.id}: {label}")
        result=keyframe(scene.visual_prompt(),board.aspect_ratio,scene.seed,reference,mode,
                        quantization=quantization,offload=offload,progress=update)
        target=folder/(scene.id+".png")
        shutil.copyfile(result,target)
        frames.append(str(target))
    return pid,frames

def render_approved(board,frames,backend="cpu_motion",project_id=None,quantization="none",offload="model",review=False,progress=None):
    if backend=="cpu_storybook":
        raise ValueError("Use the CPU Storybook tab to render a complete illustrated storyboard; approved image batches require CPU camera motion or a compatible neural backend.")
    if not frames or len(frames) not in {1,len(board.scenes)}:
        raise ValueError("Provide one shared approved image or exactly one approved image per scene.")
    pid=save_project(board,project_id or None)
    folder=project_folder(pid)/"clips";folder.mkdir(exist_ok=True)
    cache=folder/"render_manifest.json"
    saved=json.loads(cache.read_text()) if cache.exists() else {}
    results=[]
    for i,scene in enumerate(board.scenes):
        frame=frames[i] if len(frames)>1 else frames[0]
        signature=hashlib.sha256(json.dumps([scene.model_dump(),board.aspect_ratio,backend,quantization,offload,_hash(frame)],sort_keys=True).encode()).hexdigest()
        target=folder/(scene.id+".mp4")
        if saved.get(scene.id)==signature and target.exists():
            try:
                video_info(target)
                emit(progress,(i+1)/len(board.scenes),f"{scene.id} already rendered")
                results.append(str(target))
                continue
            except (ValueError,RuntimeError, OSError, subprocess.SubprocessError):
                pass
        def update(fraction,label):
            emit(progress,(i+fraction)/len(board.scenes),f"{scene.id}: {label}")
        result=animate(scene.visual_prompt(),frame,backend=backend,aspect=board.aspect_ratio,
                       seconds=scene.duration,fps=24,seed=scene.seed,camera=scene.camera,
                       negative=scene.negative_prompt,motion=scene.motion_intensity,quantization=quantization,
                       offload=offload,license_review=review,progress=update)
        shutil.copyfile(result,target)
        saved[scene.id]=signature
        temp=cache.with_suffix(".tmp")
        temp.write_text(json.dumps(saved,indent=2));temp.replace(cache)
        results.append(str(target))
    return pid,results
