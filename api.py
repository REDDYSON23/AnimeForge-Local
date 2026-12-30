"""Authenticated job API. Run via uvicorn api:app, not on an unauthenticated public link."""
import hmac
import os
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from modules.animator import animate
from modules.director import parse_storyboard
from modules.hardware import detect_hardware,select_preset
from modules.job_manager import JobQueue
from modules.project_manager import output_file
from modules.settings import OUTPUTS, MODE

app=FastAPI(title="AnimeForge Local GPU Backend",version="1.0")
queue=JobQueue()

def check_auth(authorization):
    token=os.getenv("BACKEND_TOKEN","")
    if not token:
        raise HTTPException(503,"Configure BACKEND_TOKEN before using the API.")
    if not hmac.compare_digest(authorization or "", "Bearer "+token):
        raise HTTPException(403,"Unauthorized")

@app.get("/health")
def health():
    return {"status":"ok","mode":MODE}

@app.get("/hardware")
def hardware(authorization:str|None=Header(None)):
    check_auth(authorization)
    h=detect_hardware()
    return {"hardware":h,"preset":select_preset(h)}

@app.post("/storyboard/validate")
def validate(body:dict,authorization:str|None=Header(None)):
    check_auth(authorization)
    import json
    try:
        return parse_storyboard(json.dumps(body)).model_dump()
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc

async def store_image(file):
    if not file:
        return None
    from PIL import Image
    source=output_file("uploads",".png")
    data=await file.read(25*1024*1024+1)
    if len(data)>25*1024*1024:
        raise HTTPException(413,"Image exceeds 25 MB.")
    import io
    try:
        image=Image.open(io.BytesIO(data))
        if image.width*image.height>24_000_000:
            raise ValueError("Image dimensions too large.")
        image.convert("RGB").save(source)
    except Exception as exc:
        raise HTTPException(422,"Invalid or oversized image.") from exc
    return str(source)

@app.post("/render")
async def render(prompt:str=Form(""),start:UploadFile|None=File(None),end:UploadFile|None=File(None),
                 backend:Literal["cpu_storybook","cpu_motion","wan","wan-official","framepack","ltx"]=Form("cpu_motion"),
                 aspect:Literal["9:16","16:9"]=Form("9:16"),seconds:float=Form(5),fps:int=Form(24),
                 seed:int=Form(42),steps:int=Form(25),cfg:float=Form(5),motion:float=Form(.5),
                 camera:Literal["static","pan","zoom","dolly"]=Form("zoom"),
                 negative:str=Form("jitter, extra limbs, CGI"),quantization:Literal["none","int4","int8","fp8"]=Form("none"),
                 offload:Literal["none","model","group","sequential"]=Form("model"),
                 license_review:bool=Form(False),authorization:str|None=Header(None)):
    check_auth(authorization)
    if not 1<=seconds<=30 or fps not in {16,24,30,60} or not 1<=steps<=100 or not 0<=seed<=4294967295 or not 0<=motion<=1 or not 0<=cfg<=32 or len(prompt)>6000:
        raise HTTPException(422,"Render parameters outside supported limits.")
    first,last=await store_image(start),await store_image(end)
    jid=queue.submit(animate,prompt,first,last,backend,aspect,seconds,fps,seed,steps,cfg,motion,camera,
                     negative,quantization,offload,None,license_review)
    return {"job_id":jid}

@app.get("/jobs/{job_id}")
def status(job_id:str,authorization:str|None=Header(None)):
    check_auth(authorization)
    try:
        job=queue.status(job_id)
    except KeyError as exc:
        raise HTTPException(404,"Job not found.") from exc
    job.pop("result",None)
    return job

@app.delete("/jobs/{job_id}")
def cancel(job_id:str,authorization:str|None=Header(None)):
    check_auth(authorization)
    try:
        return {"cancelled":queue.cancel(job_id)}
    except KeyError as exc:
        raise HTTPException(404,"Job not found.") from exc

@app.get("/jobs/{job_id}/result")
def result(job_id:str,authorization:str|None=Header(None)):
    check_auth(authorization)
    try:
        data=queue.status(job_id)
    except KeyError as exc:
        raise HTTPException(404,"Job not found.") from exc
    if data["state"]!="completed":
        raise HTTPException(409,"Job is not completed.")
    path=Path(data["result"]).resolve()
    if not path.is_relative_to(OUTPUTS) or not path.is_file():
        raise HTTPException(404,"Output unavailable.")
    return FileResponse(path,media_type="video/mp4",filename=path.name)
