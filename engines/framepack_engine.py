"""Adapter for the official FramePack local Gradio application."""
import os
import shutil
import time
from pathlib import Path
from modules.settings import local_url
from modules.media import emit

def render(request, output, progress=None):
    if not request.get("start"):
        raise ValueError("FramePack is image-to-video: upload an approved start frame.")
    if request.get("end"):
        raise ValueError("FramePack does not expose end-frame conditioning. Use LTX or CPU motion.")
    if not request.get("license_review"):
        raise ValueError("Review the FramePack/Hunyuan-based weight terms and confirm before use.")
    from gradio_client import Client, handle_file
    client=Client(local_url(os.getenv("FRAMEPACK_URL","http://127.0.0.1:7861")), verbose=False)
    # Matches official demo_gradio.py process endpoint and argument order.
    job=client.submit(handle_file(request["start"]), request["prompt"], "", request["seed"],
                      request["seconds"], 9, request["steps"], 1.0, request["cfg"], 0.0,
                      6.0, False, 16, api_name="/process")
    def locate(value):
        if isinstance(value, str) and Path(value).suffix.lower()==".mp4" and Path(value).is_file():
            return value
        if isinstance(value, (list,tuple)):
            for item in value:
                if result:=locate(item):
                    return result
        if isinstance(value,dict):
            for item in value.values():
                if result:=locate(item):
                    return result
        return None
    start=time.monotonic()
    while not job.done():
        status=job.status()
        emit(progress,.1, f"FramePack: {status.code} · elapsed {time.monotonic()-start:.0f}s (native progress in FramePack)")
        time.sleep(2)
    result=locate(job.result())
    if not result:
        for item in reversed(job.outputs()):
            if result:=locate(item):
                break
    if not result:
        raise RuntimeError("FramePack completed without a video. Inspect its console for error details.")
    shutil.copyfile(result,output)
    emit(progress,1,"FramePack completed")
    return str(output)
