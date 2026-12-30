"""AnimeForge Local – Gradio studio. No model downloads on startup."""
from __future__ import annotations

import os
from pathlib import Path
from functools import wraps
from modules.settings import ROOT, MODE, OFFLINE, OUTPUTS, ensure_dirs
import gradio as gr
from modules.director import manual_director, ollama_director, parse_storyboard
from modules.validators import Style, Negative
from modules.hardware import hardware_report, select_preset
from modules.keyframe import keyframe
from modules.animator import animate
from modules.interpolator import interpolate
from modules.upscaler import upscale
from modules.audio_sub import voiceover, mix_audio, write_srt, scene_cues, burn_subtitles
from modules.stitcher import stitch, export_storyboard
from modules.project_manager import save_project, load_project, list_projects
from modules.project_pipeline import prepare_keyframes, render_approved
from modules.output_watcher import list_outputs
from modules.storybook import export_storybook
from modules.cinematic import art_prompts, export_cinematic
from modules.cpu_neural import readiness as neural_readiness, render_neural, NEGATIVE as NEURAL_NEGATIVE
from modules.remote import remote_render

def guarded(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            raise gr.Error(str(exc)) from exc
    return call

def prog(p):
    return lambda x,label: p(x,desc=label)

def director(mode,story,aspect,duration,tags,style,json_text):
    if mode=="Paste JSON":
        board=parse_storyboard(json_text)
    elif mode=="Ollama":
        board=ollama_director(story,aspect,int(duration),tags,style)
    else:
        board=manual_director(story,aspect,int(duration),tags,style)
    return board.model_dump_json(indent=2),save_project(board)

def refresh_projects():
    return [[p,t] for p,t,_ in list_projects()]

def gallery_paths(value):
    return [str(x) for x in value] if value else []

def create_app():
    ensure_dirs()
    css=(ROOT/"ui/styles.css").read_text()
    initial=select_preset()
    with gr.Blocks(title="AnimeForge Local",theme=gr.themes.Base(primary_hue="violet",neutral_hue="slate"),css=css,analytics_enabled=False) as demo:
        gr.HTML(f'<div id="hero"><div class="micro">Independent animation production</div><h1>AnimeForge <span class="accent">Local</span></h1><p>Direct your story. Approve every frame. Render and finish in one studio.</p><span class="chip"><span class="signal"></span>{"Offline mode" if OFFLINE else "Cloud mode"}</span><span class="chip">No paid generation APIs</span><span class="chip">Local project files</span></div>')
        with gr.Tab("⌂ Dashboard"):
            with gr.Row():
                with gr.Column():
                    gr.Markdown("### System readiness")
                    hw=gr.Code(value=hardware_report(), language="json",label="GPU / RAM / FFmpeg")
                    gr.Button("Refresh hardware").click(hardware_report,outputs=hw)
                with gr.Column():
                    gr.Markdown("### Saved projects")
                    projects=gr.Dataframe(headers=["Project ID","Title"],value=refresh_projects(),interactive=False)
                    gr.Button("Refresh projects").click(refresh_projects,outputs=projects)
                    gr.Markdown("**Workflow:** Director → approve Keyframes → Animation → Enhancement → Audio → Export. For experimental actual AI motion without CUDA, first configure Offline Neural Motion. Cinematic Art Film and CPU Storybook are non-neural alternatives.")
                    gr.Markdown("CPU Storybook creates original illustrated motion comics without model downloads. CPU camera motion animates an imported still. Neither is neural video.")
        with gr.Tab("Offline Neural Motion"):
            gr.Markdown("### Experimental local neural animation — Wan2.1 VACE 1.3B")
            gr.Markdown("Generate new video frames from text or a reference image without CUDA or an online GPU. "
                        "This is a low-resolution experiment, not production-quality anime. It can take hours or run out of RAM. "
                        "Install the CPU runtime and quantized weights once using docs/OFFLINE_NEURAL.md, then render offline.")
            with gr.Row():
                with gr.Column():
                    neural_status=gr.JSON(value=neural_readiness(),label="Offline engine readiness")
                    gr.Button("Check local runtime, weights and RAM").click(neural_readiness,outputs=neural_status)
                    neural_prompt=gr.Textbox(label="Scene and character movement",lines=5,
                        value="A softly lit college library, a dark-haired young man in a navy cardigan extends a paper crane toward a brown-haired young woman. She turns toward him and smiles gently.")
                    neural_ref=gr.Image(type="filepath",label="Optional approved character reference (not exact start-frame control)")
                    neural_aspect=gr.Radio(["16:9","9:16"],value="16:9",label="Orientation")
                    neural_preset=gr.Radio(["tiny","short"],value="tiny",label="tiny: 9 frames / 8 GiB free RAM; short: 17 frames / 10 GiB free RAM")
                    neural_seed=gr.Number(value=42,precision=0,label="Seed")
                    neural_negative=gr.Textbox(value=NEURAL_NEGATIVE,label="Negative prompt",lines=3)
                    neural_confirm=gr.Checkbox(label="I reviewed the model licenses and understand that CPU rendering may take hours or fail")
                    neural_button=gr.Button("Generate real neural preview",variant="primary")
                with gr.Column():
                    neural_video=gr.Video(label="Generated low-resolution MP4 (8 fps)")
                    neural_file=gr.File(label="Save neural preview")
                    gr.Markdown("Every frame is generated by the model. Start with tiny. If it succeeds, try short and use Export Manager to join approved clips. Interpolation or upscaling cannot restore missing detail.")
            def neural_ui(prompt,ref,aspect,preset,seed,negative,approved,progress=gr.Progress()):
                if not approved:
                    raise ValueError("Confirm the license review and CPU rendering limitations first.")
                result=render_neural(prompt,ref,aspect,preset,int(seed),negative,prog(progress))
                return result,result
            neural_button.click(guarded(neural_ui),[neural_prompt,neural_ref,neural_aspect,neural_preset,neural_seed,neural_negative,neural_confirm],[neural_video,neural_file],concurrency_limit=1)
        with gr.Tab("Cinematic Art Film"):
            gr.Markdown("### Detailed anime artwork, CPU film rendering")
            gr.Markdown("Generate or collect high-quality original artwork separately (for example using ChatGPT image creation), then import exactly one approved still per scene. Your original faces, outfits, and lighting are preserved. This is cinematic camera animation, not neural character animation.")
            with gr.Row():
                with gr.Column():
                    cin_board=gr.Textbox(label="Storyboard JSON (one scene per keyframe)",lines=12,placeholder="Paste a validated storyboard JSON from Scene Director or ChatGPT")
                    cin_prompt=gr.Button("Create consistent artwork prompts")
                    cin_prompts=gr.JSON(label="Scene-specific image prompts")
                    cin_images=gr.File(label="Approved artwork, in storyboard order",file_count="multiple",file_types=["image"],type="filepath")
                    cin_framing=gr.Radio(["contain","cover"],value="contain",label="Framing: preserve full artwork with blurred edges, or fill by cropping")
                    cin_desc=gr.Checkbox(value=False,label="Caption scene descriptions if no dialogue")
                    cin_burn=gr.Checkbox(value=True,label="Burn subtitles")
                    cin_button=gr.Button("Render cinematic artwork film",variant="primary")
                with gr.Column():
                    cin_video=gr.Video(label="Cinematic preview")
                    cin_files=gr.File(label="Download MP4, SRT (if any), storyboard JSON",file_count="multiple")
            cin_prompt.click(guarded(lambda b:art_prompts(parse_storyboard(b))),cin_board,cin_prompts)
            def cin_ui(b,images,framing,describe,burn,progress=gr.Progress()):
                result=export_cinematic(parse_storyboard(b),gallery_paths(images),framing,describe,burn,prog(progress))
                return result[0],list(result)
            cin_button.click(guarded(cin_ui),[cin_board,cin_images,cin_framing,cin_desc,cin_burn],[cin_video,cin_files])
        with gr.Tab("CPU Storybook"):
            gr.Markdown("### Make an illustrated video without a GPU")
            gr.Markdown("Local, model-free, template-based 2D art and movement. No assets required. For detailed anime artwork or custom character likenesses, import your own images and use CPU camera motion.")
            with gr.Row():
                with gr.Column():
                    cpu_title=gr.Textbox(label="Title",value="The Secret Between Us")
                    cpu_story=gr.Textbox(label="Story (one scene per line)",lines=6,value="Arjun leaves a paper crane on Meera's library desk.\nMeera smiles at the anonymous love note.\nA paper crane falls from Arjun's notebook, revealing his secret.\nMeera shares her umbrella in the rain.")
                    cpu_json=gr.Textbox(label="Or paste storyboard JSON (takes priority over story text)",lines=6)
                    cpu_aspect=gr.Radio(["16:9","9:16"],value="16:9",label="Aspect ratio")
                    cpu_sec=gr.Slider(3,10,6,step=1,label="Seconds per scene (story text mode)")
                    cpu_fps=gr.Radio([24,30],value=30,label="FPS (story text mode)")
                    cpu_captions=gr.Checkbox(value=True,label="Use scene descriptions when dialogue is absent")
                    cpu_burn=gr.Checkbox(value=True,label="Burn captions into video")
                    cpu_render=gr.Button("Render full CPU storybook",variant="primary")
                with gr.Column():
                    cpu_video=gr.Video(label="Rendered motion comic")
                    cpu_download=gr.File(label="MP4 + SRT + storyboard JSON",file_count="multiple")
                    cpu_summary=gr.Textbox(label="Export result",interactive=False)
            def cpu_ui(title,story,pasted,aspect,seconds,fps,describe,burn,progress=gr.Progress()):
                b=parse_storyboard(pasted) if pasted.strip() else manual_director(story,aspect,int(seconds)).model_copy(update={"title":title.strip()[:100] or "Untitled story","fps":int(fps)})
                files=export_storybook(b,describe,burn,prog(progress))
                return files[0],list(files),"Model-free illustrated MP4 saved locally. "+str(round(sum(s.duration for s in b.scenes),2))+" seconds planned."
            cpu_render.click(guarded(cpu_ui),[cpu_title,cpu_story,cpu_json,cpu_aspect,cpu_sec,cpu_fps,cpu_captions,cpu_burn],[cpu_video,cpu_download,cpu_summary])
        with gr.Tab("01 · Scene Director"):
            with gr.Row():
                with gr.Column():
                    dmode=gr.Radio(["Manual splitter","Ollama","Paste JSON"],value="Manual splitter",label="Director mode")
                    story=gr.Textbox(label="Story idea or scenes",lines=6,placeholder="A young explorer discovers a glowing forest…")
                    aspect=gr.Radio(["9:16","16:9"],value="9:16",label="Aspect ratio")
                    seconds=gr.Slider(5,10,5,step=1,label="Scene duration target (seconds)")
                    tags=gr.Textbox(label="Character consistency tags",placeholder="short black hair, green coat, silver pendant")
                    styling=gr.Textbox(value=Style,label="Art style")
                    pasted=gr.Textbox(label="Paste a ChatGPT storyboard JSON",lines=6)
                    generate=gr.Button("Create / validate storyboard",variant="primary")
                with gr.Column():
                    board=gr.Textbox(label="Validated storyboard JSON (editable)",lines=20)
                    pid=gr.Textbox(label="Project ID")
                    load=gr.Button("Load project by ID")
                    validate=gr.Button("Validate and save edits")
            generate.click(guarded(director),[dmode,story,aspect,seconds,tags,styling,pasted],[board,pid])
            load.click(guarded(lambda p:load_project(p).model_dump_json(indent=2)),pid,board)
            validate.click(guarded(lambda b,p:save_project(parse_storyboard(b),p or None)),[board,pid],pid)
        with gr.Tab("02 · Keyframe Studio"):
            with gr.Row():
                with gr.Column():
                    kp=gr.Textbox(label="Keyframe prompt",value=Style,lines=4)
                    kr=gr.Image(type="filepath",label="Reference image (optional for FLUX)")
                    km=gr.Radio(["import","storybook","flux"],value="storybook" if not initial["gpu"] else "import",label="Image backend")
                    ka=gr.Radio(["9:16","16:9"],value="9:16",label="Aspect")
                    ks=gr.Number(value=42,precision=0,label="Locked seed")
                    kq=gr.Dropdown(["none","int4","int8","fp8","gguf"],value="none",label="Weight quantization (optional)")
                    ko=gr.Dropdown(["sequential","group","model","none"],value=initial["offload"] if initial["gpu"] else "model",label="Memory offload")
                    kl=gr.File(label="Compatible LoRA (.safetensors)",type="filepath",file_types=[".safetensors"])
                    kg=gr.File(label="Compatible GGUF transformer (only GGUF mode)",type="filepath",file_types=[".gguf"])
                    kw=gr.Slider(0,1.5,.8,label="LoRA strength")
                    ki=gr.Slider(.2,1,.65,label="Image-to-image denoise strength")
                    kc=gr.Checkbox(label="I reviewed the optional weights' licenses and compatibility")
                    kb=gr.Button("Create / import keyframe",variant="primary")
                with gr.Column():
                    kresult=gr.Image(label="Approve this keyframe",type="filepath",height=520)
                    kfile=gr.File(label="Save keyframe")
                    gr.Markdown("Seeds and text tags help continuity; they do not guarantee an identical character. Upload a consistent reference and use compatible LoRAs.")
            def key_ui(prompt,aspect,seed,ref,mode,lora,weight,quant,off,strength,review,gguf,progress=gr.Progress()):
                result=keyframe(prompt,aspect,seed,ref,mode,lora,weight,quant,off,strength,review,gguf,prog(progress))
                return result,result
            kb.click(guarded(key_ui),[kp,ka,ks,kr,km,kl,kw,kq,ko,ki,kc,kg],[kresult,kfile])
            gr.Markdown("### Prepare keyframes for all storyboard scenes")
            batch_key=gr.Button("Prepare project keyframes from storyboard")
            batch_gallery=gr.Gallery(label="Review every scene",columns=3,height=450)
            batch_files=gr.File(label="Approved batch keyframes",file_count="multiple",type="filepath")
            def batch_key_ui(b,ref,mode,q,off,progress=gr.Progress()):
                project,files=prepare_keyframes(parse_storyboard(b),ref,mode,q,off,prog(progress))
                return project,files,files
            batch_key.click(guarded(batch_key_ui),[board,kr,km,kq,ko],[pid,batch_gallery,batch_files])
        with gr.Tab("03 · Animation Engine"):
            with gr.Row():
                with gr.Column():
                    ap=gr.Textbox(label="Animation prompt",value="Original 2D anime; fluid motion, clean outlines",lines=4)
                    astart=gr.Image(type="filepath",label="Start frame")
                    aend=gr.Image(type="filepath",label="End frame (LTX / compatible Wan / CPU)")
                    gr.Button("Use approved keyframe").click(lambda x:x,kresult,astart)
                    backend=gr.Dropdown(["cpu_storybook","cpu_motion","wan","wan-official","framepack","ltx"],value=initial["backend"],label="Rendering engine")
                    aa=gr.Radio(["9:16","16:9"],value="9:16",label="Aspect")
                    with gr.Row():
                        ad=gr.Slider(1,30,5,step=.5,label="Duration (sec)")
                        af=gr.Radio([16,24,30,60],value=24,label="FPS")
                        acount=gr.Number(0,label="Frame count override (0=duration)",precision=0)
                    aseed=gr.Number(42,precision=0,label="Locked seed")
                    astep=gr.Slider(1,60,25,step=1,label="Inference steps")
                    acfg=gr.Slider(1,15,5,step=.1,label="Guidance (FramePack: distilled CFG)")
                    amotion=gr.Slider(0,1,.5,label="Motion intensity")
                    acamera=gr.Radio(["static","pan","zoom","dolly"],value="zoom",label="Camera")
                    aneg=gr.Textbox(value=Negative,label="Negative prompt",lines=2)
                    aq=gr.Dropdown(["none","int4","int8","fp8","gguf"],value="none",label="Quantization (Wan Diffusers)")
                    ao=gr.Dropdown(["sequential","group","model","none"],value="model",label="Offload")
                    ag=gr.File(label="Local GGUF (if selected)",type="filepath",file_types=[".gguf"])
                    review=gr.Checkbox(label="I reviewed FramePack / LTX / GGUF weight terms")
                    remote=gr.Checkbox(label="Use configured remote GPU (cloud mode only)",value=False)
                    low=gr.Checkbox(label="Low-VRAM safe mode (sequential offload, smaller Diffusers dimensions)",value=initial["low_vram"])
                    render=gr.Button("Render animation",variant="primary")
                with gr.Column():
                    rendered=gr.Video(label="Rendered clip",height=500)
                    render_file=gr.File(label="Clip download")
                    gr.Markdown("Wan official uses its native size and default negative prompt. FramePack uses start-image conditioning and its own native dimensions and duration. Distilled LTX has a fixed sampling schedule. CPU camera motion animates an existing still; CPU Storybook draws its own original templates. Model installations and GPU capability determine availability.")
            def animate_ui(prompt,start,end,b,aspect,duration,fps,seed,steps,cfg,motion,camera,negative,quant,off,gguf,review,remote,low,count,progress=gr.Progress()):
                if low and off=="none":
                    off="sequential"
                if low and b=="wan":
                    if off=="model": off="sequential"
                    if quant=="none" and initial["gpu"]: quant="int4"
                if remote:
                    if int(count): duration=int(count)/int(fps)
                    if gguf: raise ValueError("Remote GGUF must be configured server-side.")
                    result=remote_render(prompt,start,end,b,aspect,duration,int(fps),int(seed),int(steps),cfg,motion,camera,negative,quant,off,review,prog(progress))
                else:
                    result=animate(prompt,start,end,b,aspect,duration,fps,seed,steps,cfg,motion,camera,negative,quant,off,gguf,review,int(count),prog(progress))
                return result,result
            render.click(guarded(animate_ui),[ap,astart,aend,backend,aa,ad,af,aseed,astep,acfg,amotion,acamera,aneg,aq,ao,ag,review,remote,low,acount],[rendered,render_file])
            gr.Markdown("### Batch render")
            approved=gr.File(label="One shared image or one per scene (ordered)",file_count="multiple",type="filepath",file_types=["image"])
            gr.Button("Use prepared project keyframes").click(lambda x:x,batch_files,approved)
            batch=gr.Button("Render approved scenes / resume project",variant="primary")
            clips=gr.File(label="Rendered storyboard clips",file_count="multiple",type="filepath")
            def batch_ui(b,f,p,eng,q,off,rev,progress=gr.Progress()):
                return render_approved(parse_storyboard(b),gallery_paths(f),eng,p,q,off,rev,prog(progress))
            batch.click(guarded(batch_ui),[board,approved,pid,backend,aq,ao,review],[pid,clips])
        with gr.Tab("04 · Enhancement Studio"):
            with gr.Row():
                with gr.Column():
                    efile=gr.File(type="filepath",label="Video input",file_types=["video"])
                    gr.Button("Use last animation clip").click(lambda x:x,render_file,efile)
                    em=gr.Radio(["rife","ffmpeg"],value="ffmpeg",label="Frame interpolation backend")
                    ef=gr.Radio([30,60],value=30,label="Target FPS")
                    um=gr.Radio(["realesrgan","lanczos"],value="lanczos",label="Upscaler")
                    ea=gr.Radio(["9:16","16:9"],value="9:16",label="Export aspect")
                    scale=gr.Radio([2,3,4],value=2,label="Real-ESRGAN scale")
                    tile=gr.Slider(32,512,128,step=32,label="Tile size")
                    ebutton=gr.Button("Interpolate, then upscale",variant="primary")
                with gr.Column():
                    enhanced=gr.Video(label="Enhanced video",height=450)
                    enhanced_file=gr.File(label="Download enhanced clip")
            def enh_ui(p,fps,mode,aspect,up,scale,tile,progress=gr.Progress()):
                first=interpolate(p,fps,mode,lambda x,s:progress(x*.5,desc=s))
                result=upscale(first,aspect,up,scale,tile,lambda x,s:progress(.5+x*.5,desc=s))
                return result,result
            ebutton.click(guarded(enh_ui),[efile,ef,em,ea,um,scale,tile],[enhanced,enhanced_file])
        with gr.Tab("05 · Audio & Subtitles"):
            with gr.Row():
                with gr.Column():
                    ttext=gr.Textbox(label="Dialogue or narration",lines=5)
                    voice=gr.Dropdown(["af_heart","af_bella","am_adam","am_michael","bf_emma","bm_george"],value="af_heart",label="Kokoro voice")
                    speed=gr.Slider(.5,2,1,step=.05,label="Voice speed")
                    lang=gr.Radio(["a","b"],value="a",label="English language variant (US / UK)")
                    tbutton=gr.Button("Generate offline voiceover",variant="primary")
                    tout=gr.Audio(type="filepath",label="Voice preview")
                    def tts_ui(text,voice,speed,lang,progress=gr.Progress()):
                        return voiceover(text,voice,speed,lang,prog(progress))
                    tbutton.click(guarded(tts_ui),[ttext,voice,speed,lang],tout)
                    gr.Markdown("BGM and SFX: use original or properly licensed local audio.")
                    av=gr.File(type="filepath",label="Video",file_types=["video"])
                    narr=gr.Audio(type="filepath",label="Narration (optional)")
                    gr.Button("Use generated voice").click(lambda x:x,tout,narr)
                    bgm=gr.Audio(type="filepath",label="Background music (optional)")
                    sfx=gr.Audio(type="filepath",label="Sound effect (starts at 0)")
                    vv=gr.Slider(0,2,1,label="Speech volume")
                    mv=gr.Slider(0,1,.2,label="Music volume")
                    sv=gr.Slider(0,1,.4,label="SFX volume")
                    keep=gr.Checkbox(value=True,label="Keep original clip audio")
                    mix=gr.Button("Mix with speech ducking",variant="primary")
                with gr.Column():
                    mixed=gr.Video(label="Mixed video")
                    mixedfile=gr.File(label="Mixed MP4")
                    subbutton=gr.Button("Create SRT from storyboard")
                    subfile=gr.File(label="Generated subtitles",type="filepath")
                    subs=gr.File(label="Upload SRT (optional)",type="filepath",file_types=[".srt"])
                    font=gr.Textbox(value="Arial",label="Subtitle font")
                    size=gr.Slider(24,100,52,step=1,label="Font size")
                    color=gr.ColorPicker(value="#FFFFFF",label="Text color")
                    stroke=gr.ColorPicker(value="#101020",label="Stroke color")
                    outline=gr.Slider(0,10,3,label="Stroke width")
                    bottom=gr.Slider(30,350,150,step=5,label="Bottom margin")
                    burn=gr.Button("Burn subtitles into mixed/video")
                    subtitled=gr.Video(label="Subtitled video")
                    subtitled_file=gr.File(label="Subtitled MP4")
            def mix_ui(video,n,b,s,vv,mv,sv,k,progress=gr.Progress()):
                out=mix_audio(video,n,b,s,vv,mv,sv,k,prog(progress));return out,out
            mix.click(guarded(mix_ui),[av,narr,bgm,sfx,vv,mv,sv,keep],[mixed,mixedfile])
            subbutton.click(guarded(lambda b:write_srt(scene_cues(parse_storyboard(b)))),board,subfile)
            def burn_ui(v,preferred,upload,generated,font,size,color,stroke,outline,bottom,progress=gr.Progress()):
                result=burn_subtitles(preferred or v,upload or generated,font,size,color,stroke,outline,bottom,prog(progress))
                return result,result
            burn.click(guarded(burn_ui),[av,mixedfile,subs,subfile,font,size,color,stroke,outline,bottom],[subtitled,subtitled_file])
        with gr.Tab("06 · Export Manager"):
            with gr.Row():
                with gr.Column():
                    finalclips=gr.File(label="Ordered scene videos",file_count="multiple",type="filepath",file_types=["video"])
                    gr.Button("Use batch-rendered clips").click(lambda x:x,clips,finalclips)
                    finalratio=gr.Radio(["9:16","16:9"],value="9:16",label="Final aspect")
                    finalfps=gr.Radio([24,30,60],value=30,label="Final FPS")
                    transition=gr.Radio(["cut","crossfade","whip"],value="cut",label="Transition (whip = animated slide)")
                    overlap=gr.Slider(.1,1.5,.35,label="Transition overlap seconds")
                    manual=gr.Button("Stitch & export",variant="primary")
                    gr.Markdown("### Storyboard export")
                    tts=gr.Checkbox(label="Generate synchronized Kokoro dialogue")
                    fb=gr.Audio(type="filepath",label="Background music (optional)")
                    sb=gr.Checkbox(value=True,label="Burn storyboard subtitles")
                    fbutton=gr.Button("Export storyboard with audio and subtitles",variant="primary")
                with gr.Column():
                    final=gr.Video(label="Final video",height=500)
                    finalfile=gr.File(label="Final MP4")
                    finalsrt=gr.File(label="Subtitle file")
            def stitch_ui(files,aspect,fps,trans,overlap,progress=gr.Progress()):
                out=stitch(files,aspect,fps,trans,overlap,prog(progress));return out,out,None
            manual.click(guarded(stitch_ui),[finalclips,finalratio,finalfps,transition,overlap],[final,finalfile,finalsrt])
            def finish_ui(b,files,transition,overlap,tts,bgm,burn,progress=gr.Progress()):
                out,subs=export_storyboard(parse_storyboard(b),files,transition,overlap,tts,bgm,burn,prog(progress));return out,out,subs
            fbutton.click(guarded(finish_ui),[board,finalclips,transition,overlap,tts,fb,sb],[final,finalfile,finalsrt])
            gr.Markdown("### Output folder")
            listing=gr.Dataframe(headers=["File","MB","Local path"],value=list_outputs(),interactive=False)
            gr.Button("Refresh outputs").click(list_outputs,outputs=listing)
            gr.Markdown("YouTube uploads are deliberately separate: use scripts/youtube_uploader.py after reviewing your finished video. Unlisted is the default.")
        with gr.Tab("07 · Settings & Setup"):
            gr.Markdown(f"### Runtime\nMode: **{MODE}** · Offline policy: **{OFFLINE}**\n\n**Recommended preset:** {initial['name']}\n\nModels are loaded from your disk. See README for setup, supported model versions, separate engine environments and license terms.")
            gr.Code(value=hardware_report(),language="json")
            gr.Markdown("**Local mode:** localhost only. **Cloud mode:** explicitly enabled authenticated remote backend. Do not expose a private project folder on a public service.\n\n**ChatGPT connector (optional):** run scripts/setup_mcp_windows.bat and follow CHATGPT_CONNECT.md. The connector reads only explicitly approved mcp_inputs files and returns new assets in outputs/mcp.")
    return demo

demo=create_app()

if __name__=="__main__":
    host="127.0.0.1" if MODE=="local" else os.getenv("HOST","0.0.0.0")
    username,password=os.getenv("STUDIO_USERNAME"),os.getenv("STUDIO_PASSWORD")
    if MODE=="cloud" and not (username and password):
        raise RuntimeError("Cloud mode requires STUDIO_USERNAME and STUDIO_PASSWORD.")
    demo.queue(default_concurrency_limit=1,max_size=10).launch(server_name=host,server_port=int(os.getenv("PORT","7860")),share=False,
                 auth=(username,password) if username and password else None,allowed_paths=[str(OUTPUTS)],show_error=True)
