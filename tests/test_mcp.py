import asyncio
import json
import os
from pathlib import Path
import shutil
import sys
import time

import pytest
from PIL import Image
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from modules.mcp_connector import AssetStore, IMAGE, Connector

ROOT=Path(__file__).resolve().parents[1]

def test_asset_boundary(tmp_path):
    inbox=tmp_path/"inbox"
    out=tmp_path/"output"
    assets=AssetStore(inbox,out/"mcp",out)
    Image.new("RGB",(24,24)).save(inbox/"sample.png")
    Image.new("RGB",(24,24)).save(tmp_path/"outside.png")
    assert [a.asset_id for a in assets.list()]==["in:sample.png"]
    assert assets.resolve("in:sample.png",IMAGE)==inbox/"sample.png"
    for bad in ("in:../outside.png","in:/outside.png","in:..\\outside.png","C:\\outside.png","out:sample.png"):
        with pytest.raises(ValueError):
            assets.resolve(bad,IMAGE)
    if hasattr(os,"symlink"):
        try:
            (inbox/"link.png").symlink_to(tmp_path/"outside.png")
        except OSError:
            pass
        else:
            with pytest.raises(ValueError):
                assets.resolve("in:link.png",IMAGE)
    with pytest.raises(RuntimeError):
        assets.publish(tmp_path/"outside.png")

def test_default_permission(tmp_path):
    conn=Connector(False,tmp_path/"approved",tmp_path/"output"/"mcp",tmp_path/"output")
    with pytest.raises(ValueError,match="disabled"):
        conn.require_render(True)
    conn.render_enabled=True
    with pytest.raises(ValueError,match="approval"):
        conn.require_render(False)

def test_stdio_actual_protocol(tmp_path):
    async def run():
        inbox=tmp_path/"approved";inbox.mkdir()
        Image.new("RGB",(320,180),(50,40,80)).save(inbox/"scene.png")
        env={**os.environ,"DEPLOYMENT_MODE":"local","OFFLINE_MODE":"true",
             "OUTPUT_DIR":str(tmp_path/"output"),"PROJECT_DIR":str(tmp_path/"projects"),
             "MODEL_DIR":str(tmp_path/"models"),"ANIMEFORGE_MCP_INPUT_DIR":str(inbox)}
        params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"mcp_server.py"),"--enable-render"],
                                     env=env,cwd=str(ROOT))
        async with stdio_client(params) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                tools=(await session.list_tools()).tools
                assert len(tools)>=22
                assert any(t.name=="render_neural_preview" for t in tools)
                assert any(t.name=="render_storybook" for t in tools)
                assert next(t for t in tools if t.name=="studio_status").annotations.readOnlyHint is True
                assert next(t for t in tools if t.name=="render_clip").annotations.readOnlyHint is False
                info=await session.call_tool("studio_status",{})
                assert not info.isError and info.structuredContent["render_enabled"]
                assert info.structuredContent["cpu_neural"]["installed"] is False
                denied=await session.call_tool("render_neural_preview",{"prompt":"Original anime walking"})
                assert denied.isError
                missing=await session.call_tool("render_neural_preview",{"prompt":"Original anime walking","confirmed":True,"license_review":True})
                assert missing.isError
                listing=await session.call_tool("list_assets",{})
                assert "in:scene.png" in json.dumps(listing.structuredContent)
                denied=await session.call_tool("render_clip",{"prompt":"Original landscape","start_id":"in:scene.png","seconds":1})
                assert denied.isError
                bad=await session.call_tool("render_clip",{"prompt":"Original landscape","start_id":"in:../outside.png","seconds":1,"confirmed":True})
                assert bad.isError
                storyboard=await session.call_tool("create_storyboard",{"story":"An explorer finds a star.","aspect":"16:9"})
                assert not storyboard.isError and len(storyboard.structuredContent["scenes"])==1
                saved=await session.call_tool("save_storyboard",{"storyboard":storyboard.structuredContent,"confirmed":True})
                assert not saved.isError
                assert (tmp_path/"output"/"mcp"/saved.structuredContent["filename"]).is_file()
                restored=await session.call_tool("load_storyboard",{"asset_id":saved.structuredContent["asset_id"]})
                assert not restored.isError and restored.structuredContent==storyboard.structuredContent
                if not shutil.which("ffmpeg"):
                    return
                response=await session.call_tool("render_clip",{"prompt":"Original landscape","start_id":"in:scene.png",
                                            "seconds":1,"aspect":"16:9","backend":"cpu_motion","confirmed":True})
                assert not response.isError,response.content
                job=response.structuredContent["job_id"]
                deadline=time.monotonic()+45
                while time.monotonic()<deadline:
                    status=(await session.call_tool("job_status",{"job_id":job})).structuredContent
                    if status["state"] in {"failed","completed"}:
                        break
                    await asyncio.sleep(.2)
                assert status["state"]=="completed",status
                mp4=status["artifacts"][0]
                assert mp4["asset_id"].startswith("out:")
                from modules.media import video_info
                path=tmp_path/"output"/"mcp"/mp4["filename"]
                assert video_info(path)["duration"]>=.9
                storyboard.structuredContent["scenes"][0]["duration"]=1
                denied=await session.call_tool("render_storybook",{"storyboard":storyboard.structuredContent})
                assert denied.isError
                rendered=await session.call_tool("render_storybook",{"storyboard":storyboard.structuredContent,"confirmed":True})
                assert not rendered.isError,rendered.content
                deadline=time.monotonic()+45
                while time.monotonic()<deadline:
                    status=(await session.call_tool("job_status",{"job_id":rendered.structuredContent["job_id"]})).structuredContent
                    if status["state"] in {"failed","completed"}:
                        break
                    await asyncio.sleep(.2)
                assert status["state"]=="completed",status
                assert {a["kind"] for a in status["artifacts"]}=={"video","subtitle","storyboard"}
                prompts=await session.call_tool("cinematic_art_prompts",{"storyboard":storyboard.structuredContent})
                assert not prompts.isError
                denied=await session.call_tool("render_cinematic",{"storyboard":storyboard.structuredContent,"image_ids":["in:scene.png"]})
                assert denied.isError
                render=await session.call_tool("render_cinematic",{"storyboard":storyboard.structuredContent,"image_ids":["in:scene.png"],"confirmed":True,"burn":False})
                assert not render.isError,render.content
                deadline=time.monotonic()+45
                while time.monotonic()<deadline:
                    status=(await session.call_tool("job_status",{"job_id":render.structuredContent["job_id"]})).structuredContent
                    if status["state"] in {"failed","completed"}:
                        break
                    await asyncio.sleep(.2)
                assert status["state"]=="completed",status
                assert {a["kind"] for a in status["artifacts"]}=={"video","storyboard"}
    asyncio.run(run())
