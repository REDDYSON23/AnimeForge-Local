"""High-detail imported-art motion films, entirely local after artwork is supplied.

This preserves the user's original artwork rather than replacing it with the
procedural Storybook cast. Camera animation only: no invented facial or limb motion.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from PIL import Image
from modules.media import ffmpeg, encode_options, emit
from modules.project_manager import save_project, output_file
from modules.audio_sub import write_srt, burn_subtitles
from modules.validators import Storyboard

ART_STYLE = (
    "Cinematic hand-drawn 2D anime film still, natural adult proportions, expressive eyes, "
    "believable hands and gestures, richly detailed hair and fabric, soft cel shading, "
    "painterly backgrounds, natural lighting and foreground depth, refined composition, "
    "no chibi, no flat template art, no 3D render, no text or watermark."
)

def art_prompts(board):
    board=Storyboard.model_validate(board)
    return [{"scene_id":s.id,"duration":s.duration,"prompt":(
        f"Original anime film still, {board.aspect_ratio}. {s.description}. "
        + ("Maintain these same character designs in every scene: "+", ".join(s.character_tags)+". " if s.character_tags else
           "Reuse the same character reference sheet, faces, outfits and hair throughout. ")
        + ART_STYLE
    )} for s in board.scenes]

def _verify_image(path):
    path=Path(path)
    if not path.is_file() or path.suffix.lower() not in {".png",".jpg",".jpeg",".webp"}:
        raise ValueError("Supply a local PNG, JPEG or WEBP image.")
    with Image.open(path) as im:
        if im.width*im.height>24_000_000:
            raise ValueError("Artwork exceeds the 24 megapixel limit.")
        im.verify()
    return path.resolve()

def cinematic_clip(source, output, scene, aspect, fps, framing="contain", progress=None):
    source=_verify_image(source)
    if framing not in {"contain","cover"}:
        raise ValueError("Choose contain or cover framing.")
    w,h=(1280,720) if aspect=="16:9" else (1080,1920)
    # Oversampling before zoompan makes slow subpixel movements smoother. It
    # doesn't increase the actual detail of art that started at a low resolution.
    sw,sh=w*2,h*2
    if framing=="cover":
        start=f"[0:v]scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},setsar=1[plate]"
    else:
        start=(f"[0:v]split=2[fg][bg];[bg]scale={sw}:{sh}:force_original_aspect_ratio=increase,"
               f"crop={sw}:{sh},boxblur=32:2[blur];"
               f"[fg]scale={sw}:{sh}:force_original_aspect_ratio=decrease[front];"
               "[blur][front]overlay=(W-w)/2:(H-h)/2,setsar=1[plate]")
    n=max(1,round(scene.duration*fps))
    motion=scene.motion_intensity
    u=f"(on/{max(n-1,1)})"
    ease=f"({u}*{u}*(3-2*{u}))"
    if scene.camera=="static" or motion==0:
        zoom="1"; x="(iw-iw/zoom)/2"
    elif scene.camera=="pan":
        zoom=f"{1+.09*motion:.5f}"; x=f"(iw-iw/zoom)*{ease}"
    elif scene.camera=="dolly":
        zoom=f"1+{.18*motion:.5f}*(1-{ease})"; x="(iw-iw/zoom)/2"
    else:
        zoom=f"1+{.18*motion:.5f}*{ease}"; x="(iw-iw/zoom)/2"
    filt=(f"{start};[plate]zoompan=z='{zoom}':x='{x}':y='(ih-ih/zoom)/2':"
          f"d={n}:s={w}x{h}:fps={fps},format=yuv420p,setsar=1[v]")
    ffmpeg(["-i",source,"-filter_complex",filt,"-map","[v]","-frames:v",n,"-an",*encode_options(),output],n/fps,progress)
    return str(output),n/fps

def export_cinematic(board, images, framing="contain", caption_descriptions=False, burn=True, progress=None):
    board=Storyboard.model_validate(board)
    if len(board.scenes)>12 or sum(s.duration for s in board.scenes)>120:
        raise ValueError("Use at most 12 scenes and 120 seconds per cinematic export.")
    if len(images)!=len(board.scenes):
        raise ValueError("Supply exactly one approved artwork image per storyboard scene, in scene order.")
    sources=[_verify_image(p) for p in images]
    if framing not in {"contain","cover"}: raise ValueError("Choose contain or cover framing.")
    pid=save_project(board)
    cues=[]; cursor=0.0
    stage_count=len(sources)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for index,(scene,src) in enumerate(zip(board.scenes,sources)):
            def cb(value,label):
                emit(progress,.78*(index+value)/stage_count,f"Shot {index+1}/{stage_count}: {label}")
            _,length=cinematic_clip(src,tmp/f"shot_{index:03}.mp4",scene,board.aspect_ratio,board.fps,framing,cb)
            caption=scene.dialogue.strip() or (scene.description.strip() if caption_descriptions else "")
            if caption:
                cues.append((cursor,cursor+length,caption))
            cursor+=length
        manifest=tmp/"list.txt"
        manifest.write_text("\n".join(f"file 'shot_{i:03}.mp4'" for i in range(stage_count)),encoding="utf-8")
        video=output_file("cinematic",".mp4",pid)
        ffmpeg(["-f","concat","-safe","1","-i",manifest,"-c","copy","-movflags","+faststart",video],
               cursor,lambda x,s:emit(progress,.78+.10*x,s))
    files=[]
    subs=write_srt(cues,output_file("cinematic",".srt",pid)) if cues else None
    if burn and subs:
        video=burn_subtitles(str(video),subs,size=46 if board.aspect_ratio=="16:9" else 54,
                             bottom=72 if board.aspect_ratio=="16:9" else 190,
                             progress=lambda x,s:emit(progress,.88+.12*x,s))
    files.append(str(video))
    if subs: files.append(subs)
    json_file=output_file("cinematic",".json",pid)
    json_file.write_text(board.model_dump_json(indent=2),encoding="utf-8")
    files.append(str(json_file))
    emit(progress,1,"Cinematic artwork film saved")
    return tuple(files)
