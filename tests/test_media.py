import shutil
import pytest
from PIL import Image
from modules import project_manager
from modules.animator import animate
from modules.audio_sub import write_srt, parse_srt, burn_subtitles, mix_audio, scene_cues
from modules.director import manual_director
from modules.media import ffmpeg, video_info
from modules.stitcher import stitch
from modules.upscaler import upscale

pytestmark=pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),reason="Requires FFmpeg")

@pytest.fixture
def test_media(tmp_path,monkeypatch):
    monkeypatch.setattr(project_manager,"OUTPUTS",tmp_path/"out")
    image=tmp_path/"image.png"
    Image.new("RGB",(320,180),(31,47,98)).save(image)
    return tmp_path,image

def test_animate_and_export(test_media):
    t,img=test_media
    clip=animate("",str(img),backend="cpu_motion",aspect="16:9",seconds=1,fps=24)
    info=video_info(clip)
    assert info["fps"]==24 and abs(info["duration"]-1)<.1
    final=stitch([clip,clip],"16:9",24,"cut")
    info=video_info(final)
    assert (info["width"],info["height"])==(1280,720)
    assert 1.85<=info["duration"]<=2.2
    final2=stitch([clip,clip],"16:9",24,"crossfade",.2)
    assert 1.6<video_info(final2)["duration"]<2.

def test_audio_subtitle_mix(test_media):
    t,img=test_media
    clip=animate("",str(img),backend="cpu_motion",aspect="16:9",seconds=1,fps=24)
    tone=t/"test.wav"
    ffmpeg(["-f","lavfi","-i","sine=frequency=440:duration=0.5","-c:a","pcm_s16le",tone])
    mixed=mix_audio(clip,str(tone),str(tone))
    assert video_info(mixed)["audio"]
    p=write_srt([(0,0.7,"Test dialogue")])
    assert parse_srt(p)[0][2]=="Test dialogue"
    subtitled=burn_subtitles(mixed,p,size=26,bottom=40)
    assert video_info(subtitled)["audio"]
    upscaled=upscale(subtitled,"16:9","lanczos")
    assert video_info(upscaled)["width"]==1280

def test_end_frame(test_media):
    t,start=test_media
    end=t/"end.png"
    Image.new("RGB",(320,180),(233,160,44)).save(end)
    clip=animate("",str(start),str(end),backend="cpu_motion",aspect="16:9",seconds=1,fps=24)
    assert .9<video_info(clip)["duration"]<1.1

def test_subtitles_overlap():
    b=manual_director("A. B.")
    b.scenes[0].dialogue="First."
    b.scenes[1].dialogue="Second."
    cues=scene_cues(b,[5,5],.5)
    assert cues[0][1]<=cues[1][0]
