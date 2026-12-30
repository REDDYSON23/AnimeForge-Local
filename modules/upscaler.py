from pathlib import Path
import os
import tempfile
import shutil
from modules.media import ffmpeg, video_info, executable, encode_options, frame_filter, run, emit
from modules.memory_manager import gpu_stage
from modules.project_manager import output_file

def upscale(video, aspect="9:16", method="realesrgan", scale=2, tile=128, progress=None):
    info=video_info(video)
    w,h=(1080,1920) if aspect=="9:16" else (1280,720)
    output=output_file("upscaled",".mp4")
    if method=="lanczos":
        vf=frame_filter(w,h).replace("force_original_aspect_ratio=increase","force_original_aspect_ratio=increase:flags=lanczos")
        ffmpeg(["-i",video,"-vf",vf,*encode_options(),"-c:a","aac",output],info["duration"],progress)
        return str(output)
    if method!="realesrgan" or int(scale) not in {2,3,4}:
        raise ValueError("Choose Real-ESRGAN x2/x3/x4 or Lanczos resize.")
    binary=executable(os.getenv("REALESRGAN_BIN","realesrgan-ncnn-vulkan"))
    with gpu_stage(),tempfile.TemporaryDirectory() as temp:
        inp=Path(temp)/"input"; out=Path(temp)/"output"
        inp.mkdir();out.mkdir()
        ffmpeg(["-i",video,"-an","-vsync","0",inp/"%08d.png"],info["duration"])
        args=[binary,"-i",inp,"-o",out,"-n","realesr-animevideov3","-s",int(scale),"-t",int(tile),"-f","png","-j","1:1:1"]
        if model:=os.getenv("REALESRGAN_MODELS"):
            args.extend(["-m",model])
        emit(progress,.25,"Real-ESRGAN anime model · processing frames")
        run(args)
        frames=sorted(out.glob("*.png"))
        if len(frames)!=len(list(inp.glob("*.png"))):
            raise RuntimeError("Real-ESRGAN returned an incomplete frame sequence.")
        ordered=Path(temp)/"ordered";ordered.mkdir()
        for i,p in enumerate(frames):
            shutil.move(p,ordered/f"{i:08}.png")
        ffmpeg(["-framerate",info["fps"],"-start_number",0,"-i",ordered/"%08d.png","-i",video,
                "-map","0:v:0","-map","1:a:0?","-vf",frame_filter(w,h),"-t",info["duration"],
                *encode_options(),"-c:a","aac",output],info["duration"],progress)
    return str(output)
