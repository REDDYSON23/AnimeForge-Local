from pathlib import Path
import os
from modules.settings import MODELS

def synthesize(text, voice, output, speed=1.0, lang="a"):
    import numpy as np
    import soundfile as sf
    from kokoro import KModel,KPipeline
    base=Path((os.getenv("KOKORO_MODEL") or str(MODELS/"kokoro")))
    weight=base/"kokoro-v1_0.pth"
    voice_file=base/"voices"/(voice+".pt")
    if not weight.is_file() or not voice_file.is_file() or not (base/"config.json").is_file():
        raise RuntimeError("Missing Kokoro weights or requested voice. Download official Kokoro files first.")
    if voice_file.parent.resolve()!=(base/"voices").resolve():
        raise ValueError("Invalid voice name.")
    model=KModel(repo_id="hexgrad/Kokoro-82M", config=str(base/"config.json"), model=str(weight)).to("cpu").eval()
    pipeline=KPipeline(lang_code=lang,model=model,device="cpu",repo_id="hexgrad/Kokoro-82M")
    parts=[np.asarray(audio) for _,_,audio in pipeline(text,voice=str(voice_file),speed=float(speed)) if audio is not None]
    if not parts:
        raise RuntimeError("Kokoro did not generate speech.")
    sf.write(output,np.concatenate(parts),24000)
    return str(output)
