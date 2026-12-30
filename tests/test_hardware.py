import pytest
from modules.hardware import select_preset
from modules.settings import local_url
def test_auto_profiles():
    for vram,name in [(0,"cpu_only"),(6,"ultra_safe_6gb"),(8,"balanced_8gb"),(12,"advanced_12gb"),(24,"production_24gb")]:
        assert select_preset({"gpus":[{"vram_gb":vram}]})["name"]==name
def test_offline_url():
    assert local_url("http://127.0.0.1:11434")=="http://127.0.0.1:11434"
    with pytest.raises(ValueError):
        local_url("https://example.com")
