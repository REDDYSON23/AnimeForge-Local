"""AnimeForge private stdio MCP server. Use OpenAI Secure MCP Tunnel, not a public port."""
from __future__ import annotations

import argparse
import logging
import sys
from typing import Annotated, Any, Literal

from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from modules.mcp_connector import (
    Connector, Artifact, IMAGE, VIDEO, AUDIO, ASPECT, BACKEND, OFFLOAD, QUANT,
    Style, Negative, manual_director, keyframe, animate, interpolate, upscale,
    voiceover, mix_audio, write_srt, scene_cues, burn_subtitles, stitch, export_storyboard,
)

READ=ToolAnnotations(readOnlyHint=True,destructiveHint=False,idempotentHint=True,openWorldHint=False)
WRITE=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=False,openWorldHint=False)
Text=Annotated[str,Field(min_length=1,max_length=5000)]
Seed=Annotated[int,Field(ge=0,le=4294967295)]
Seconds=Annotated[float,Field(ge=1,le=10)]
Motion=Annotated[float,Field(ge=0,le=1)]

def create_server(connector: Connector) -> FastMCP:
    mcp=FastMCP("AnimeForge Local",instructions=(
        "Private offline-first animation engine. First call studio_status and list_assets. "
        "Use exact asset IDs returned by the tools; never accept arbitrary local paths. "
        "Ask the user to approve each new media render/export before using confirmed=true. "
        "Return job IDs, then poll job_status in a later tool call; do not wait for a large render within the first call. "
        "For experimental true offline neural video without CUDA use render_neural_preview only if studio_status reports an eligible CPU neural preset; this renders short, low-resolution diffusion clips and requires local setup and license review. Do not substitute static art when neural motion is requested. For high-detail supplied art use cinematic_art_prompts and render_cinematic; the latter requires exactly one approved image per scene and preserves that artwork. CPU Storybook draws and animates basic original template-based illustrations without models or assets; use render_storybook only for simple CPU-only motion comics. CPU camera motion animates an existing still. Neither is neural animation. GPU model inference needs installed weights. "
        "File locations are relative to the user's AnimeForge folder. No upload or other external actions are exposed."
    ))

    @mcp.tool(annotations=READ)
    def studio_status() -> dict[str, Any]:
        """Check local hardware, model presence, suggested VRAM preset, and whether render writes are enabled."""
        return connector.hardware()

    @mcp.tool(annotations=READ)
    def list_assets() -> list[Artifact]:
        """List only files the user placed in mcp_inputs plus finished connector artifacts in outputs/mcp. Use returned asset_id in later tools."""
        return connector.assets.list()

    @mcp.tool(annotations=READ)
    def create_storyboard(story:Text, aspect:ASPECT="9:16",
                          seconds:Annotated[int,Field(ge=5,le=10)]=5, character_tags:str="",style:str=Style) -> dict[str, Any]:
        """Create a deterministic valid scene storyboard from an original story; this tool is not an LLM. ChatGPT can enrich the returned JSON."""
        return connector.board(manual_director(story,aspect,seconds,character_tags,style).model_dump()).model_dump()

    @mcp.tool(annotations=READ)
    def validate_storyboard(storyboard:dict[str, Any]) -> dict[str, Any]:
        """Validate a ChatGPT-authored storyboard against AnimeForge's schema. Returns normalized storyboard JSON without writing files."""
        return connector.board(storyboard).model_dump()

    @mcp.tool(annotations=READ)
    def load_storyboard(asset_id:str) -> dict[str, Any]:
        """Read and validate a previously saved or explicitly approved storyboard JSON asset."""
        path=connector.assets.resolve(asset_id,{".json"})
        if path.stat().st_size>1024*1024:
            raise ValueError("Storyboard JSON exceeds 1 MB.")
        import json
        return connector.board(json.loads(path.read_text(encoding="utf-8"))).model_dump()

    @mcp.tool(annotations=WRITE)
    def save_storyboard(storyboard:dict[str, Any], confirmed:bool=False) -> Artifact:
        """After user approval save a validated storyboard as a new JSON artifact. Never overwrite existing files."""
        return connector.save_board(storyboard,confirmed)

    @mcp.tool(annotations=WRITE)
    def prepare_keyframe(prompt:Text, aspect:ASPECT="9:16", mode:Literal["import","storybook","flux"]="import",
                         reference_id:str|None=None, seed:Seed=42, quantization:QUANT="none",
                         offload:OFFLOAD="model", confirmed:bool=False) -> dict[str, Any]:
        """Prepare an approved reference, draw a model-free Storybook keyframe, or use installed FLUX. Returns an immediate job ID. Requires approval."""
        connector.require_render(confirmed)
        reference=connector.assets.resolve(reference_id,IMAGE) if reference_id else None
        if mode=="import" and reference is None:
            raise ValueError("Import mode requires an approved reference image asset ID.")
        return connector.jobs.submit("Keyframe",lambda progress:keyframe(prompt,aspect,seed,str(reference) if reference else None,
                                        mode,quantization=quantization,offload=offload,progress=progress))

    @mcp.tool(annotations=WRITE)
    def render_clip(prompt:Text, start_id:str|None=None, end_id:str|None=None,
                    backend:BACKEND="cpu_motion", aspect:ASPECT="9:16", seconds:Seconds=5,
                    fps:Literal[16,24,30,60]=24,seed:Seed=42,
                    steps:Annotated[int,Field(ge=1,le=60)]=25,
                    cfg:Annotated[float,Field(ge=1,le=15)]=5,
                    camera:Literal["static","pan","zoom","dolly"]="zoom", motion:Motion=.5,negative:str=Negative,
                    quantization:QUANT="none",offload:OFFLOAD="model",license_review:bool=False,
                    confirmed:bool=False) -> dict[str, Any]:
        """Queue one original animation clip, 1–10 seconds. CPU Storybook draws an original animated illustrated scene without weights; CPU motion requires a still and creates camera motion only. Wan/FramePack/LTX require installed weights. End conditioning is backend-dependent. Requires user approval."""
        connector.require_render(confirmed)
        start=connector.assets.resolve(start_id,IMAGE) if start_id else None
        end=connector.assets.resolve(end_id,IMAGE) if end_id else None
        if backend in {"cpu_motion","framepack"} and start is None:
            raise ValueError("The selected backend requires a start image asset.")
        if backend in {"framepack","ltx"} and not license_review:
            raise ValueError("User must review the selected model's license before rendering.")
        return connector.jobs.submit("Animation: "+backend,lambda progress:animate(prompt,
                    str(start) if start else None,str(end) if end else None,backend,aspect,seconds,fps,seed,steps,cfg,
                    motion,camera,negative,quantization,offload,None,license_review,progress=progress))

    @mcp.tool(annotations=WRITE)
    def render_neural_preview(prompt:Text, reference_id:str|None=None, aspect:ASPECT="16:9",
                              preset:Literal["tiny","short"]="tiny",seed:Seed=42,
                              negative:Annotated[str,Field(max_length=2000)]="low quality, warped anatomy, extra limbs, flicker, watermark, 3D plastic",
                              license_review:bool=False,confirmed:bool=False) -> dict[str,Any]:
        """Queue experimental actual offline neural text/reference-to-video using Wan2.1 VACE 1.3B and local sd-cli. Tiny is 9 frames at 8 fps, short is 17; the user must install verified weights, free sufficient RAM, review model terms, and explicitly approve. Can take hours or fail; no fake/static fallback."""
        connector.require_render(confirmed)
        if not license_review:
            raise ValueError("Get the user's explicit model-license review before starting this experimental engine.")
        from modules.cpu_neural import readiness, render_neural
        status=readiness()
        if preset not in status["eligible_presets"]:
            raise ValueError("CPU neural preview is not ready. Check studio_status and the local docs/OFFLINE_NEURAL.md setup guide.")
        ref=connector.assets.resolve(reference_id,IMAGE) if reference_id else None
        return connector.jobs.submit("Offline neural video preview",lambda progress:render_neural(
            prompt,str(ref) if ref else None,aspect,preset,seed,negative,progress))

    @mcp.tool(annotations=READ)
    def cinematic_art_prompts(storyboard:dict[str,Any]) -> list[dict[str,Any]]:
        """Produce detailed shot-specific image prompts for external art creation, with consistency tags. No images are generated by this tool."""
        from modules.cinematic import art_prompts
        return art_prompts(connector.board(storyboard))

    @mcp.tool(annotations=WRITE)
    def render_cinematic(storyboard:dict[str,Any],
                         image_ids:Annotated[list[str],Field(min_length=1,max_length=12)],
                         framing:Literal["contain","cover"]="contain",
                         caption_descriptions:bool=False,burn:bool=True,confirmed:bool=False) -> dict[str,Any]:
        """Render a high-detail illustrated film using exactly one approved local still per scene. Preserves original supplied character artwork with eased camera motion at 720p or 1080x1920. No neural motion; no image-generation model or GPU needed. Requires approval."""
        connector.require_render(confirmed)
        board=connector.board(storyboard)
        if len(image_ids)!=len(board.scenes):
            raise ValueError("Provide one approved image asset ID per scene in storyboard order.")
        images=[str(connector.assets.resolve(i,IMAGE)) for i in image_ids]
        from modules.cinematic import export_cinematic
        return connector.jobs.submit("Cinematic artwork film",lambda progress:export_cinematic(board,images,framing,caption_descriptions,burn,progress))

    @mcp.tool(annotations=WRITE)
    def render_storybook(storyboard:dict[str,Any], caption_descriptions:bool=True,
                         burn:bool=True, confirmed:bool=False) -> dict[str,Any]:
        """Render an entire original illustrated motion comic directly from storyboard JSON, without a GPU, models, or images. Includes a real MP4 and timed SRT captions. Template-based cast and motion, not neural video. Requires explicit user approval."""
        connector.require_render(confirmed)
        board=connector.board(storyboard)
        from modules.storybook import export_storybook
        return connector.jobs.submit("CPU Storybook export",lambda progress:export_storybook(board,caption_descriptions,burn,progress))

    @mcp.tool(annotations=WRITE)
    def enhance_clip(video_id:str, aspect:ASPECT="9:16", fps:Literal[30,60]=30,
                     interpolation:Literal["ffmpeg","rife"]="ffmpeg",
                     upscaler:Literal["lanczos","realesrgan"]="lanczos",
                     confirmed:bool=False) -> dict[str, Any]:
        """Queue frame interpolation and upscaling. FFmpeg/Lanczos work without model downloads; RIFE/Real-ESRGAN need local installations."""
        connector.require_render(confirmed)
        video=connector.assets.resolve(video_id,VIDEO)
        def do(progress):
            first=interpolate(str(video),fps,interpolation,lambda x,s:progress(x*.5,s))
            return upscale(first,aspect,upscaler,2,128,lambda x,s:progress(.5+x*.5,s))
        return connector.jobs.submit("Enhancement",do)

    @mcp.tool(annotations=WRITE)
    def create_voiceover(text:Text,voice:Literal["af_heart","af_bella","am_adam","am_michael","bf_emma","bm_george"]="af_heart",
                         speed:Annotated[float,Field(ge=.5,le=2)]=1,lang:Literal["a","b"]="a",confirmed:bool=False) -> dict[str, Any]:
        """Queue original narration or dialogue using installed offline Kokoro speech weights, not an online voice-cloning API."""
        connector.require_render(confirmed)
        return connector.jobs.submit("Voiceover",lambda progress:voiceover(text,voice,speed,lang,progress))

    @mcp.tool(annotations=WRITE)
    def mix_clip_audio(video_id:str,narration_id:str|None=None,bgm_id:str|None=None,sfx_id:str|None=None,
                       music_volume:Annotated[float,Field(ge=0,le=1)]=.2,
                       keep_original:bool=True,confirmed:bool=False) -> dict[str, Any]:
        """Mix approved local audio assets into a clip with speech ducking. Only user-provided or connector-generated audio IDs are accepted."""
        connector.require_render(confirmed)
        video=connector.assets.resolve(video_id,VIDEO)
        if not any((narration_id,bgm_id,sfx_id)):
            raise ValueError("Provide at least one approved audio asset.")
        paths=[str(connector.assets.resolve(i,AUDIO)) if i else None for i in (narration_id,bgm_id,sfx_id)]
        return connector.jobs.submit("Audio mix",lambda progress:mix_audio(str(video),*paths,music_volume=music_volume,
                                      keep_original=keep_original,progress=progress))

    @mcp.tool(annotations=WRITE)
    def create_subtitles(storyboard:dict[str, Any],confirmed:bool=False) -> Artifact:
        """Create a local SRT from planned storyboard timings, before exact clip-duration synchronization. Requires approval."""
        connector.require_render(confirmed)
        board=connector.board(storyboard)
        cues=scene_cues(board)
        if not cues:
            raise ValueError("Storyboard contains no dialogue.")
        return connector.assets.publish(write_srt(cues))

    @mcp.tool(annotations=WRITE)
    def burn_captions(video_id:str,subtitle_id:str,confirmed:bool=False) -> dict[str, Any]:
        """Queue burning an approved SRT subtitle asset into an approved clip."""
        connector.require_render(confirmed)
        video=connector.assets.resolve(video_id,VIDEO)
        subtitle=connector.assets.resolve(subtitle_id,{".srt"})
        return connector.jobs.submit("Subtitles",lambda progress:burn_subtitles(str(video),str(subtitle),progress=progress))

    @mcp.tool(annotations=WRITE)
    def stitch_clips(clip_ids:Annotated[list[str],Field(min_length=1,max_length=12)],
                     aspect:ASPECT="9:16",fps:Literal[24,30,60]=30,
                     transition:Literal["cut","crossfade","whip"]="cut",
                     overlap:Annotated[float,Field(ge=.1,le=1.5)]=.35,confirmed:bool=False) -> dict[str, Any]:
        """Join ordered rendered clip IDs into an H.264 MP4, using the requested transition. Queue only after user approval."""
        connector.require_render(confirmed)
        clips=[str(connector.assets.resolve(i,VIDEO)) for i in clip_ids]
        return connector.jobs.submit("Final export",lambda progress:stitch(clips,aspect,fps,transition,overlap,progress))

    @mcp.tool(annotations=WRITE)
    def export_project(storyboard:dict[str, Any], clip_ids:Annotated[list[str],Field(min_length=1,max_length=12)],
                       transition:Literal["cut","crossfade","whip"]="cut",
                       overlap:Annotated[float,Field(ge=.1,le=1.5)]=.35,
                       tts:bool=False, bgm_id:str|None=None,burn:bool=True,confirmed:bool=False) -> dict[str, Any]:
        """Export one rendered clip per validated storyboard scene, synchronized captions and optional locally generated speech and approved local BGM. Returns a queued job."""
        connector.require_render(confirmed)
        board=connector.board(storyboard)
        if len(clip_ids)!=len(board.scenes):
            raise ValueError("Provide exactly one ordered clip per storyboard scene.")
        clips=[str(connector.assets.resolve(i,VIDEO)) for i in clip_ids]
        bgm=str(connector.assets.resolve(bgm_id,AUDIO)) if bgm_id else None
        return connector.jobs.submit("Storyboard export",lambda progress:export_storyboard(board,clips,transition,overlap,tts,bgm,burn,progress))

    @mcp.tool(annotations=READ)
    def job_status(job_id:str) -> dict[str, Any]:
        """Return a queued/running/completed/failed job's status, progress, approximate ETA, and output asset IDs. Poll rather than blocking."""
        return connector.jobs.status(job_id)

    @mcp.tool(annotations=READ)
    def list_jobs() -> list[dict[str, Any]]:
        """List recent jobs started during this connector session, with state and completed artifact IDs."""
        return connector.jobs.list()

    @mcp.tool(annotations=WRITE)
    def cancel_queued_job(job_id:str,confirmed:bool=False) -> dict[str, Any]:
        """Cancel a pending job only, with the user's approval. Does not interrupt running engines or delete files."""
        connector.require_render(confirmed)
        return connector.jobs.cancel(job_id)

    return mcp

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enable-render",action="store_true",help="Explicitly allow approved writes and local rendering; default read-only.")
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,stream=sys.stderr)
    # Only stdio: the tunnel client owns transport/authentication. No listening socket.
    server=create_server(Connector(enable_render=args.enable_render))
    server.run(transport="stdio")

if __name__=="__main__":
    main()
