from pathlib import Path
import os
import tempfile
from modules.media import ffmpeg, video_info, executable, encode_options, run, emit
from modules.project_manager import output_file
from modules.memory_manager import gpu_stage

def interpolate(video, fps=60, method="rife", progress=None):
    info=video_info(video)
    fps=int(fps)
    if fps not in {24,30,60}:
        raise ValueError("Choose 24, 30 or 60 FPS.")
    output=output_file("interpolated",".mp4")
    if method=="ffmpeg" or fps<=info["fps"]:
        filt=f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" if fps>info["fps"] else f"fps={fps}"
        ffmpeg(["-i",video,"-vf",filt,*encode_options(),"-c:a","aac",output],info["duration"],progress)
        return str(output)
    if method!="rife":
        raise ValueError("Unknown interpolation method.")
    binary=executable(os.getenv("RIFE_BIN","rife-ncnn-vulkan"))
    with gpu_stage(), tempfile.TemporaryDirectory() as temp:
        inp=Path(temp)/"input"; out=Path(temp)/"output"
        inp.mkdir(); out.mkdir()
        ffmpeg(["-i",video,"-an","-vsync","0",inp/"%08d.png"],info["duration"])
        count=len(list(inp.glob("*.png")))
        target=max(2,round(info["duration"]*fps))
        if count<2:
            raise ValueError("At least two decoded frames are required.")
        args=[binary,"-i",inp,"-o",out,"-n",target,"-f","%08d.png"]
        if model:=os.getenv("RIFE_MODEL"):
            args.extend(["-m",model])
        if os.getenv("RIFE_CPU","false").lower()=="true":
            args.extend(["-g","-1"])
        emit(progress,.25,"RIFE interpolation (backend console handles frame progress)")
        run(args)
        frames=sorted(out.glob("*.png"))
        if not frames:
            raise RuntimeError("RIFE failed to produce interpolated frames.")
        # Glob order is guaranteed by copying to monotonically numbered files.
        renumber=Path(temp)/"ordered"; renumber.mkdir()
        import shutil
        for i,p in enumerate(frames):
            shutil.move(p,renumber/f"{i:08}.png")
        ffmpeg(["-framerate",fps,"-start_number",0,"-i",renumber/"%08d.png","-i",video,
                "-map","0:v:0","-map","1:a:0?","-t",info["duration"],*encode_options(),"-c:a","aac",output],info["duration"],progress)
    return str(output)
