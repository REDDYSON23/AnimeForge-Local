import pytest
from modules.director import manual_director, parse_storyboard
from modules.validators import Storyboard

def test_storyboard_roundtrip():
    b=manual_director("A girl finds a lantern. She walks home.","9:16",5,"blue coat")
    assert len(b.scenes)==2 and b.scenes[1].character_tags==["blue coat"]
    assert parse_storyboard(b.model_dump_json())==b
    assert b.dimensions==(1080,1920)

def test_rejects_duplicate_scene_ids():
    b=manual_director("A. B.").model_dump()
    b["scenes"][1]["id"]=b["scenes"][0]["id"]
    with pytest.raises(ValueError):
        Storyboard.model_validate(b)

def test_bad_json():
    with pytest.raises(ValueError):
        parse_storyboard("not json")
