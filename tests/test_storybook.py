import shutil
import pytest
from engines.storybook_engine import Shot, scene_template
from modules.validators import Scene, Storyboard
from modules.storybook import export_storybook
from modules.media import video_info
from modules.audio_sub import parse_srt

@pytest.mark.parametrize("text,template",[
    ("Arjun leaves a paper crane on her desk","note"),
    ("Meera reads his anonymous note","reading"),
    ("A paper crane falls from his notebook","reveal"),
    ("They share an umbrella in rain","rain"),
    ("A garden with flowers","garden"),
])
def test_template(text,template):
    assert scene_template(text)==template

def test_motion_and_determinism():
    scene=Scene(id="a",description="A paper crane falls from a notebook",duration=3)
    shot=Shot(scene,"16:9")
    assert shot.frame(0).tobytes()==Shot(scene,"16:9").frame(0).tobytes()
    assert shot.frame(0).tobytes()!=shot.frame(2).tobytes()
    assert Shot(scene,"9:16").frame(0).size==(540,960)

@pytest.mark.skipif(not shutil.which("ffmpeg"),reason="FFmpeg unavailable")
@pytest.mark.parametrize("aspect,dimensions",[("16:9",(1280,720)),("9:16",(1080,1920))])
def test_real_storybook_export(aspect,dimensions):
    board=Storyboard(title="Original story",aspect_ratio=aspect,fps=30,scenes=[
        Scene(id="a",description="A paper crane falls",duration=1),
        Scene(id="b",description="Rain",duration=1,dialogue="I knew.")])
    video,srt,data=export_storybook(board)
    info=video_info(video)
    assert (info["width"],info["height"])==dimensions
    assert info["fps"]==30 and abs(info["duration"]-2)<.1
    assert len(parse_srt(srt))==2
    assert Storyboard.model_validate_json(open(data,encoding="utf-8").read())==board
