from __future__ import annotations

import re
import tempfile
from pathlib import Path
from modules.media import ffmpeg, duration, video_info, encode_options, emit
from modules.project_manager import output_file
from modules.validators import Storyboard
from engines.kokoro_engine import synthesize

def voiceover(text, voice="af_heart", speed=1.0, lang="a", progress=None):
    if not text.strip():
        raise ValueError("Enter dialogue or narration.")
    if not .5<=float(speed)<=2:
        raise ValueError("Speech speed must be between 0.5 and 2.")
    output=output_file("voices",".wav")
    emit(progress,.05,"Loading local Kokoro TTS")
    result=synthesize(text,voice,output,speed,lang)
    emit(progress,1,"Voiceover ready")
    return result

def stamp(seconds, ass=False):
    units=100 if ass else 1000
    ms=max(0,round(seconds*units))
    h,ms=divmod(ms,3600*units);m,ms=divmod(ms,60*units);s,ms=divmod(ms,units)
    return f"{h}:{m:02}:{s:02}.{ms:02}" if ass else f"{h:02}:{m:02}:{s:02},{ms:03}"

def scene_cues(board: Storyboard, lengths=None, overlap=0):
    lengths=lengths or [s.duration for s in board.scenes]
    if len(lengths)!=len(board.scenes):
        raise ValueError("One clip length per scene is required.")
    cursor=0.0
    cues=[]
    for i,(scene,length) in enumerate(zip(board.scenes,lengths)):
        if scene.dialogue.strip():
            begin=cursor+(.15 if length>.4 else 0)
            # Keep dialogue distinct across transitions.
            end=cursor+length-(overlap if i<len(lengths)-1 else 0)
            if end>begin:
                cues.append((begin,end,scene.dialogue.strip()))
        cursor+=length-(overlap if i<len(lengths)-1 else 0)
    return cues

def write_srt(cues, output=None):
    output=output or output_file("subtitles",".srt")
    text="\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t.strip()}" for i,(a,b,t) in enumerate(cues,1))
    Path(output).write_text(text+"\n",encoding="utf-8")
    return str(output)

def parse_srt(path):
    def sec(value):
        a,b,c=value.replace(",",".").split(":")
        return int(a)*3600+int(b)*60+float(c)
    entries=[]
    for block in re.split(r"\n\s*\n",Path(path).read_text(encoding="utf-8-sig").strip()):
        lines=block.splitlines()
        timeline=next((i for i,l in enumerate(lines) if "-->" in l),None)
        if timeline is None:
            continue
        a,b=lines[timeline].split("-->",1)
        entries.append((sec(a.strip()),sec(b.strip().split()[0]),"\n".join(lines[timeline+1:])))
    if not entries:
        raise ValueError("No subtitle cues found.")
    return entries

def _ass_color(hex_color):
    val=hex_color.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}",val):
        raise ValueError("Subtitle colors must be #RRGGBB.")
    return "&H00"+val[4:6]+val[2:4]+val[0:2]

def _ass_text(text):
    return text.replace("\\","／").replace("{","｛").replace("}","｝").replace("\n","\\N")

def write_ass(cues, output, width, height, font="Arial", size=52, color="#FFFFFF", stroke="#101020", outline=3, bottom=150):
    font=re.sub(r"[^\w -]", "", font)[:64] or "Arial"
    head=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{int(size)},{_ass_color(color)},{_ass_color(color)},{_ass_color(stroke)},&H90000000,-1,0,0,0,100,100,0,0,1,{float(outline)},1,2,55,55,{int(bottom)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    body="\n".join(f"Dialogue: 0,{stamp(a,True)},{stamp(b,True)},Default,,0,0,0,,{_ass_text(t)}" for a,b,t in cues)
    Path(output).write_text(head+body+"\n",encoding="utf-8")

def burn_subtitles(video,srt,font="Arial",size=52,color="#FFFFFF",stroke="#101020",outline=3,bottom=150,progress=None):
    info=video_info(video)
    output=output_file("final",".mp4")
    with tempfile.TemporaryDirectory() as tmp:
        ass=Path(tmp)/"subtitles.ass"
        write_ass(parse_srt(srt),ass,info["width"],info["height"],font,size,color,stroke,outline,bottom)
        ffmpeg(["-i",Path(video).resolve(),"-vf","ass=subtitles.ass",*encode_options(),"-c:a","aac",output],info["duration"],progress,cwd=tmp)
    return str(output)

def mix_audio(video, narration=None, bgm=None, sfx=None, voice_volume=1.0, music_volume=.20,
              sfx_volume=.4, keep_original=False, progress=None):
    info=video_info(video)
    if narration and duration(narration)>info["duration"]+.15:
        raise ValueError("Narration exceeds clip duration. Extend the video or shorten the speech.")
    output=output_file("final",".mp4")
    args=["-i",video]
    sources=[]
    # Normalize to stereo and pad/truncate to video timeline.
    d=info["duration"]
    filters=[]
    if info["audio"] and keep_original:
        filters.append(f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=duration={d}[original]")
        sources.append("[original]")
    index=1
    for name,path,volume,loop in [("voice",narration,voice_volume,False),("music",bgm,music_volume,True),("sfx",sfx,sfx_volume,False)]:
        if path:
            args.extend((["-stream_loop","-1"] if loop else [])+["-i",path])
            filters.append(f"[{index}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={float(volume)},apad,atrim=duration={d}[{name}]")
            sources.append(f"[{name}]")
            index+=1
    if narration and bgm:
        filters.extend(["[voice]asplit=2[voice_mix][side]","[music][side]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=400[ducked]"])
        sources=["[voice_mix]" if s=="[voice]" else "[ducked]" if s=="[music]" else s for s in sources]
    if not sources:
        return str(video)
    filters.append("".join(sources)+f"amix=inputs={len(sources)}:normalize=0:duration=longest,alimiter=limit=0.95[a]")
    ffmpeg([*args,"-filter_complex",";".join(filters),"-map","0:v:0","-map","[a]","-c:v","copy","-c:a","aac","-b:a","192k","-t",d,output],d,progress)
    return str(output)

def storyboard_narration(board, lengths, overlap=0, progress=None):
    """One timed TTS clip per dialogue; fail rather than truncate speech."""
    cues=scene_cues(board,lengths,overlap)
    total=sum(lengths)-overlap*(len(lengths)-1)
    output=output_file("voices",".wav")
    with tempfile.TemporaryDirectory() as tmp:
        args=["-f","lavfi","-i",f"anullsrc=r=48000:cl=stereo:d={total}"]
        filters=["[0:a]anull[base]"]
        labels=["[base]"]
        spoken=[scene for scene in board.scenes if scene.dialogue.strip()]
        if len(spoken)!=len(cues):
            raise ValueError("A scene is too short to schedule its narration.")
        for i,((begin,end,text),scene) in enumerate(zip(cues,spoken),1):
            audio=Path(tmp)/f"{i}.wav"
            emit(progress,(i-1)/max(1,len(cues)),f"Synthesizing narration {i}/{len(cues)}")
            synthesize(text,scene.voice,audio)
            if duration(audio)>end-begin+.05:
                raise ValueError(f"Dialogue in {scene.id} is too long for its scene. Shorten it or extend the clip.")
            args.extend(["-i",audio])
            filters.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={round(begin*1000)}:all=1[v{i}]")
            labels.append(f"[v{i}]")
        filters.append("".join(labels)+f"amix=inputs={len(labels)}:duration=first:normalize=0,alimiter=limit=.95[m]")
        ffmpeg([*args,"-filter_complex",";".join(filters),"-map","[m]","-t",total,"-c:a","pcm_s16le",output],total,progress)
    return str(output)
