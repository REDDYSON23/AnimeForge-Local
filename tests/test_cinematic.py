import shutil
import pytest
from PIL import Image
from modules.cinematic import export_cinematic, art_prompts
from modules.validators import Storyboard, Scene
from modules.media import video_info

def test_art_prompts():
    board=Storyboard(title="Original",scenes=[Scene(id="shot",description="Meeting at dusk",character_tags=["same black-haired protagonist"])])
    result=art_prompts(board)
    assert result[0]["scene_id"]=="shot"
    assert "same black-haired protagonist" in result[0]["prompt"]

@pytest.mark.skipif(not shutil.which("ffmpeg"),reason="FFmpeg unavailable")
@pytest.mark.parametrize("aspect,framing,size",[("16:9","contain",(1280,720)),("9:16","cover",(1080,1920))])
def test_cinematic_render(tmp_path,aspect,framing,size):
    picture=tmp_path/"shot.png"
    Image.new("RGB",(450,700), "#967f9e").save(picture)
    board=Storyboard(title="Original",aspect_ratio=aspect,fps=24,scenes=[
        Scene(id="a",description="Meeting",duration=1,camera="zoom"),
        Scene(id="b",description="Farewell",duration=1,camera="pan",dialogue="See you.")])
    result=export_cinematic(board,[picture,picture],framing,burn=False)
    info=video_info(result[0])
    assert (info["width"],info["height"])==size
    assert info["fps"]==24 and abs(info["duration"]-2)<.12
    assert len(result)==3
    with pytest.raises(ValueError,match="exactly one"): export_cinematic(board,[picture],framing)
