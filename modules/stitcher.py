from __future__ import annotations

from pathlib import Path
import tempfile
from modules.media import video_info, ffmpeg, frame_filter, encode_options, emit
from modules.project_manager import output_file
from modules.audio_sub import scene_cues, write_srt, storyboard_narration, mix_audio, burn_subtitles

TRANSITIONS={"cut":None,"crossfade":"fade","whip":"slideleft"}

def stitch(clips, aspect="9:16", fps=30, transition="cut", overlap=.35, progress=None):
    if not clips:
        raise ValueError("Upload or select at least one rendered clip.")
    if transition not in TRANSITIONS:
        raise ValueError("Unknown transition.")
    fps=int(fps)
    w,h=(1080,1920) if aspect=="9:16" else (1280,720)
    infos=[video_info(p) for p in clips]
    lengths=[v["duration"] for v in infos]
    overlap=0 if transition=="cut" else float(overlap)
    if overlap<0 or (len(clips)>1 and overlap>=min(lengths)):
        raise ValueError("Transition overlap must be shorter than each video.")
    if transition!="cut" and overlap<=0:
        raise ValueError("Crossfade/whip needs a positive overlap.")
    total=sum(lengths)-overlap*(len(lengths)-1)
    output=output_file("final",".mp4")
    with tempfile.TemporaryDirectory() as tmp:
        normalized=[]
        for i,(clip,info) in enumerate(zip(clips,infos)):
            target=Path(tmp)/f"scene_{i:03}.mp4"
            args=["-i",clip]
            if not info["audio"]:
                args.extend(["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"])
            ffmpeg([*args,"-map","0:v:0","-map","0:a:0" if info["audio"] else "1:a:0",
                "-vf",frame_filter(w,h)+f",fps={fps}","-af","aformat=sample_rates=48000:channel_layouts=stereo,apad",
                "-t",info["duration"],*encode_options(),"-c:a","aac","-b:a","192k",target])
            normalized.append(target)
            emit(progress,.5*(i+1)/len(clips),f"Normalized {i+1}/{len(clips)} clips")
        if transition=="cut" or len(clips)==1:
            manifest=Path(tmp)/"concat.txt"
            manifest.write_text("\n".join(f"file '{p.name}'" for p in normalized),encoding="utf-8")
            ffmpeg(["-f","concat","-safe","1","-i",manifest,"-c","copy","-movflags","+faststart",output],total,progress)
        else:
            current=normalized[0]
            elapsed=lengths[0]
            for i,next_clip in enumerate(normalized[1:],1):
                target=output if i==len(clips)-1 else Path(tmp)/f"combined_{i}.mp4"
                # Ensure both filter inputs have the same time base and dimensions.
                filt=f"[0:v]setpts=PTS-STARTPTS,fps={fps},format=yuv444p[a];[1:v]setpts=PTS-STARTPTS,fps={fps},format=yuv444p[b];[a][b]xfade=transition={TRANSITIONS[transition]}:duration={overlap}:offset={elapsed-overlap}[v];[0:a][1:a]acrossfade=d={overlap}[s]"
                elapsed+=lengths[i]-overlap
                ffmpeg(["-i",current,"-i",next_clip,"-filter_complex",filt,"-map","[v]","-map","[s]",
                        "-t",elapsed,*encode_options(),"-c:a","aac",target],elapsed,progress)
                current=target
    return str(output)

def export_storyboard(board,clips,transition="cut",overlap=.35,tts=False,bgm=None,burn=True,progress=None):
    if len(clips)!=len(board.scenes):
        raise ValueError("Upload one clip per storyboard scene in matching order.")
    lengths=[video_info(v)["duration"] for v in clips]
    overlap=0 if transition=="cut" else float(overlap)
    video=stitch(clips,board.aspect_ratio,board.fps,transition,overlap,progress)
    cues=scene_cues(board,lengths,overlap)
    subs=write_srt(cues) if cues else None
    narration=storyboard_narration(board,lengths,overlap,progress) if tts and cues else None
    video=mix_audio(video,narration,bgm,keep_original=True,progress=progress)
    if burn and subs:
        video=burn_subtitles(video,subs,bottom=180 if board.aspect_ratio=="9:16" else 65,progress=progress)
    return video,subs
