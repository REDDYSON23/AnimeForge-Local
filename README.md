---
title: AnimeForge Local
emoji: 🎬
colorFrom: purple
colorTo: indigo
sdk: gradio
sdk_version: 5.50.0
app_file: app.py
pinned: false
license: apache-2.0
---

# AnimeForge Local

An offline-first modular production studio for original 2D anime videos. Generate or import a storyboard, approve keyframes, make clips, enhance them, mix speech and audio, and export H.264 MP4. No paid generation API is required and the app adds no watermark. Heavy AI components are optional and separately installed.

**Important:** This project includes working CPU editing/export code and model integration adapters. Model weights are not included. CUDA inference, quality, compatibility, and exact VRAM consumption depend on your actual NVIDIA GPU, OS, CUDA/PyTorch build and chosen weights. FramePack and LTX have independent runtime dependencies. No full-model GPU inference is claimed to have been tested in the CPU-only development environment. Generative motion does not guarantee identical faces or perfect line art. The camera-motion fallback is image pan/zoom, not neural animation.

## Quick start on Windows (no GPU needed for editing)

Install Python 3.11 from https://www.python.org/downloads/ and Git from https://git-scm.com/downloads. Install FFmpeg and FFprobe using https://ffmpeg.org/download.html, or if you use Windows Package Manager:

```powershell
winget install --id Gyan.FFmpeg -e
```

Open PowerShell or Command Prompt in your chosen project folder:

```powershell
git clone https://github.com/REDDYSON23/AnimeForge-Local.git
cd AnimeForge-Local
py -3.11 -m venv .venv
.venv\Scripts\python.exe setup.py --install
.venv\Scripts\python.exe app.py
```

Or run `scripts\launch_windows.bat`. Open **http://127.0.0.1:7860**. Initial package/model setup requires internet; after downloads, the normal offline editing workflow uses local files and loopback services only. Gradio sharing is off. No login is required on localhost.

Linux/Mac for CPU editing:

```bash
# Debian/Ubuntu: sudo apt install ffmpeg python3-venv
git clone https://github.com/REDDYSON23/AnimeForge-Local.git
cd AnimeForge-Local
python3 -m venv .venv
source .venv/bin/activate
python setup.py --install
python app.py
```

### First video without downloading AI checkpoints

1. Open Scene Director. Use Manual splitter to enter sentences, or paste JSON from ChatGPT. Save the project.
2. In Keyframe Studio choose **import** and upload an original reference image. Import prepares an aspect-correct still. For each scene, use the batch keyframe action (one shared reference) or prepare/choose individual stills.
3. In Animation Engine choose **cpu_motion**, upload a start frame, select pan/zoom/dolly/static and render. For batch scenes, approve one image per scene (or one shared image) and render/resume.
4. Optionally choose FFmpeg interpolation and Lanczos resize in Enhancement Studio; these require no neural weights.
5. Import a narration/BGM/SFX file or install the optional TTS engine. Use Audio & Subtitles to mix, duck and burn captions.
6. Export Manager stitches ordered clips at 1080×1920 or 1280×720, 24/30/60 FPS, with cut, crossfade, or an animated slide (whip-style approximation). In storyboard export, dialogue timings follow actual clip lengths and transition overlaps.
7. Preview and download from the Output Folder list. The stored clips and project manifest allow batch animation to resume when the storyboard, input still and preset remain unchanged.

## Cinematic Art Film — premium anime images, CPU rendering

This is the recommended path for detailed anime visuals on integrated-graphics laptops. Artwork is created or supplied separately; AnimeForge does not claim to generate photorealistic or cinematic anime artwork with the model-free CPU engine. Create an original, consistent character reference and one 16:9/9:16 still per storyboard scene using an image generator or your own art. The **Cinematic Art Film** tab produces scene-specific prompts with the storyboard's character tags, accepts the approved art in scene order, and renders full-resolution MP4 camera animation with optional captions. Choose **contain** to avoid cropping the source art, or **cover** to fill the export frame. The original images are not overwritten.

This workflow preserves the supplied character design, hair, outfit, background and line quality. It uses eased pan/zoom/dolly motion, not neural animation or lip sync. No GPU model, API token, or network connection is needed for the actual local film render. Image creation in ChatGPT or other online tools is separate and requires their service; use user-supplied art if entirely offline. The CPU Storybook remains an optional lightweight illustration fallback, not the premium mode.

For ChatGPT: `cinematic_art_prompts` produces the shot-specific art prompts. Download approved images to your laptop's `mcp_inputs/` folder in scene order, then call `render_cinematic` with their returned asset IDs and a matching storyboard. Explicit approval and `--enable-render` remain required. No direct upload from ChatGPT to your laptop is exposed.

## CPU Storybook — no model downloads, no CUDA

For an Intel Iris Xe / AMD integrated GPU or CPU-only laptop with 16 GB RAM, use the **CPU Storybook** tab. Enter a story (one scene per line) or paste a complete storyboard JSON. Click **Render full CPU storybook**. The pipeline uses original, reusable hand-coded 2D character art, setting templates, blinking, bobbing, moving paper-crane props, rain, camera motion, and captions. It creates a real 1280×720 or 1080×1920 H.264 MP4 plus SRT and storyboard JSON. It does not require Torch, diffusion weights, or a reference image.

This is an illustrated **motion comic**, not arbitrary text-to-video generation. The fixed stylized cast and template choices are limited; it does not reproduce a supplied character likeness or faithfully animate every event in an arbitrary prompt. For custom artwork, use imported still images and CPU camera motion. For full neural motion use a separately installed supported GPU engine. Exporting at a higher resolution upscales the native 960×540 or 540×960 artwork; 60 fps exports resample 30 fps frames. Rendering is sequential, streaming frames rather than buffering entire videos. Output includes captions without speech/music by default; you can mix approved local audio afterward using the existing audio studio.

From ChatGPT, the **render_storybook** tool can render a validated complete storyboard in one queued operation (12 scenes / 120 seconds maximum), with user confirmation and local render opt-in. See [CHATGPT_CONNECT.md](CHATGPT_CONNECT.md) for the upgrade and secure connection.

## Connect the studio to ChatGPT (optional)

AnimeForge now includes a private MCP stdio connector. Follow [CHATGPT_CONNECT.md](CHATGPT_CONNECT.md) for Windows installation, a read-only protocol smoke test, and OpenAI Secure MCP Tunnel registration. The connector is off by default and does not expose an HTTP port. It provides local storyboard, approved-asset, rendering, audio, subtitle and export tools. Models and output media remain on your computer; a connected ChatGPT session necessarily uses the internet for tool requests and responses.

## Hardware and memory presets

Run `python scripts/check_hardware.py` or open Dashboard. NVIDIA VRAM is detected via nvidia-smi; system RAM and disk are measured using psutil. A CPU-only system can still direct, import keyframes, create pan/zoom, subtitle, mix and export.

| VRAM | Profile | Recommended rendering strategy |
|---|---|---|
| No CUDA GPU | CPU only | Imported image, camera-motion fallback and editing |
| 6 GB | Ultra safe | Official FramePack's supported RTX configuration; 32 GB RAM recommended |
| 8 GB | Balanced | FramePack, experimental quantized Wan/FLUX with aggressive offloading |
| 12–16 GB | Advanced | Experimental optimized Wan, quantized weights and CPU/group offload |
| 24 GB+ | Production | Official Wan 2.2 documented 720P configuration, offloading as appropriate |

Sizes, presets and RAM are starting recommendations, not tested hardware guarantees. The default workflow renders one GPU task at a time. The UI's low-VRAM switch selects smaller Diffusers dimensions, sequential offloading and INT4 for detected CUDA configurations when Wan's quantization is otherwise none. Optional INT4/INT8 are bitsandbytes, FP8 is Diffusers layerwise weight casting, and GGUF loads a compatible local transformer with its config. These do not work universally or guarantee that a model fits. Native Wan CLI uses its own offload and dtype conversion; FramePack manages its own memory.

The isolated Diffusers worker exits after each job, reclaiming its allocation. It enables VAE tiling/slicing where supported and uses library-supported model, group or sequential offload. GPU tasks are serialized and unused CUDA cache is cleared. Real-ESRGAN works in tiles. RIFE and Real-ESRGAN use temporary decoded frame folders (allow enough disk space). A long video may take hours on a laptop; do not render at 1080p natively by default. For longer videos use separate 5–10 second clips or FramePack. ETA is available when a backend reports measurable progress; some external backends report stage status/elapsed time rather than a reliable frame ETA.

## Optional models: one-time internet setup

Run these commands from the activated environment or use its Python executable explicitly. Install a CUDA PyTorch build matching your NVIDIA driver: https://pytorch.org/get-started/locally/. For example, only if your GPU and driver support the selected wheel index:

```bash
python setup.py --torch cu128
python setup.py --engine diffusion
# Additional optional quantization dependencies:
python setup.py --engine quantization
```

For CPU-only TTS, `python setup.py --torch cpu`. Do not install CUDA packages blindly. `python setup.py` reports PyTorch/CUDA availability. Use separate environments via absolute `DIFFUSION_PYTHON`, `WAN_PYTHON`, and `LTX_PYTHON` settings in .env if versions conflict.

All downloads below use the original publisher's Hugging Face repository. Read model-card terms first. Running without `--download` prints the exact official command but does not fetch data. Use `--revision <commit>` after verifying a revision to pin it. Disk requirements depend on the model; full FLUX/Wan downloads can be tens of GB each.

### Local Ollama director

Install Ollama from https://ollama.com/download, then:

```bash
ollama pull qwen2.5:1.5b
ollama serve
```

If Ollama is already running, no need to launch it again. The studio calls only the configured loopback `OLLAMA_URL` in offline mode. Qwen produces schema-constrained JSON; validate output and edit if needed. Manual splitter does not require the LLM.

### FLUX image studio

```bash
python scripts/download_models.py flux --download --accept-license
```

Source: https://huggingface.co/black-forest-labs/FLUX.1-schnell. Load local safetensors, or compatible approved weights. For reference images the app uses FluxImg2ImgPipeline; prompt-only uses FluxPipeline (Schnell guidance is fixed at zero). Compatible LoRA style weights are optional; user must verify license and architecture. Image consistency is aided by a reference and seed, not guaranteed. If no CUDA GPU or sufficient RAM, choose import mode or a remote GPU. Some quantized weights cannot use LoRA or particular offload modes; errors are surfaced.

### Wan 2.2 5B video

Recommended adapter for configurable negative prompt and optional quantization:

```bash
python scripts/download_models.py wan --download --accept-license
```

Source: https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers. Choose `wan` in Animation Engine. Diffusers model path defaults to models/wan. Start image selects WanImageToVideoPipeline with the TI2V configuration; end-image is only sent when the installed pipeline exposes last_image. Use LTX or CPU fallback if unsupported. Native frame count is aligned to 4n+1. FPS retiming is not the same as interpolation.

Official fallback (native 24 FPS, native output sizes):

```bash
git clone https://github.com/Wan-Video/Wan2.2.git models/Wan2.2-code
python scripts/download_models.py wan-official --download --accept-license
# Create a separate venv, install the official upstream requirements and compatible torch,
# then set WAN_PYTHON to that environment's Python executable.
```

Read https://github.com/Wan-Video/Wan2.2 for tested CUDA versions and installation. Configure WAN_REPO and WAN_OFFICIAL_MODEL if paths differ. Choose `wan-official`. The official CLI does not expose custom negative prompts, end frames or this adapter's quantizers; those controls are unavailable with this backend. For 6–8 GB, do not assume Wan is feasible: use FramePack or imported motion. The original publisher documents a 24 GB+ configuration.

### FramePack for longer image-to-video clips

Follow https://github.com/lllyasviel/FramePack and install its official environment separately. First populate the official checkpoints while online. Review the actual underlying Hunyuan/FramePack weight licenses, then launch the official app on localhost port 7861 with sharing disabled (see `python demo_gradio.py --help` in FramePack directory):

```bash
python demo_gradio.py --server 127.0.0.1 --port 7861
```

Set FRAMEPACK_URL to http://127.0.0.1:7861. Enable license review and choose `framepack`. The studio calls the official /process Gradio endpoint and copies its completed MP4; upstream API changes may require adapting engines/framepack_engine.py. This adapter uses FramePack's distilled CFG, native frame bucket and 30fps; negative prompt and end-frame conditioning are not exposed. Do not keep a second GPU inference service loaded while running another model: stop FramePack first when memory is scarce. FramePack is not guaranteed on every 6GB GPU; current official RTX GPU requirements are in the upstream README.

### Optional LTX-2.5 distilled video and audio

**Not Apache/MIT weight licensing.** Review https://huggingface.co/Lightricks/LTX-2.5 and its LTX-2.x Community License before downloading/using. Install the official packages using the instructions in https://github.com/Lightricks/LTX-2, ideally in a separate uv/venv environment. Obtain the compatible distilled checkpoint, spatial upsampler, and Gemma text encoder from the upstream model-card links. Set absolute local paths in .env:

```dotenv
LTX_PYTHON=/path/to/ltx/.venv/bin/python
LTX_CHECKPOINT=/path/to/distilled-checkpoint.safetensors
LTX_UPSAMPLER=/path/to/spatial-upscaler.safetensors
LTX_GEMMA=/path/to/local-gemma
```

Run `python -m ltx_pipelines.distilled --help` in the upstream environment to verify flags. Choose `ltx`, acknowledge license terms, and supply any start/end images. This adapter uses native distilled frame grid and schedule; changes to CFG/steps/negative prompt do not apply to the fixed-schedule engine. FP8 casting and CPU offload are optional. The official model is large, not a guaranteed low-VRAM draft engine.

### RIFE + Real-ESRGAN

Install official release executables and bundled weights from:

- https://github.com/nihui/rife-ncnn-vulkan/releases
- https://github.com/xinntao/Real-ESRGAN/releases (official ncnn release with realesr-animevideov3)

Unzip into a local tools folder (do not commit executables/weights). Set absolute RIFE_BIN and RIFE_MODEL, REALESRGAN_BIN and REALESRGAN_MODELS in .env or place executables on PATH. Select interpolation (RIFE target-frame count) and anime upscaler; the app decodes frames, calls the executable, verifies output, re-encodes and preserves input audio when present. Use RIFE_CPU=true for supported CPU inference. Direct CPU Lanczos and FFmpeg motion interpolation remain available. Visual quality and temporal artifacts depend on inputs; evaluate clips before final export.

### Kokoro TTS

```bash
python setup.py --torch cpu
python setup.py --engine audio
python scripts/download_models.py kokoro --download --accept-license
```

If you already have a working CUDA Torch build, skip the CPU Torch install. Download https://huggingface.co/hexgrad/Kokoro-82M. Install eSpeak NG from https://github.com/espeak-ng/espeak-ng if required by your language environment. English (a/b) voices are exposed in the UI. Kokoro runs on CPU with explicit local config, model and voice tensor paths. Use only official trusted checkpoints. Storyboard dialogue is scheduled per actual clip; overlong lines fail rather than being silently cut.

## JSON storyboard

Paste a valid storyboard into Scene Director, or generate it in Ollama. The actual validator is in modules/validators.py; a machine-readable schema is schemas/storyboard.schema.json.

```json
{
  "title": "The Lantern Keeper",
  "description": "An original character follows a mysterious lantern.",
  "hashtags": ["anime", "shortfilm"],
  "aspect_ratio": "9:16",
  "fps": 30,
  "scenes": [
    {
      "id": "scene_01",
      "description": "A young adventurer with a green coat holds a lantern in a dusky forest.",
      "duration": 5,
      "camera": "pan",
      "character_tags": ["short black hair", "green coat", "silver pendant"],
      "style": "original cel-shaded 2D anime, painted forest background",
      "dialogue": "I have to follow the light.",
      "voice": "af_heart",
      "motion_intensity": 0.35,
      "seed": 42,
      "negative_prompt": "jitter, deformed hands, 3D rendering"
    }
  ]
}
```

Use this ChatGPT prompt: "Write an original story split into 5–10 second scenes. Return only JSON following the provided AnimeForge storyboard schema, reuse the character tags and seed across related scenes, specify camera pan/zoom/static/dolly, concise dialogue, style, and motion_intensity 0–1."

## GitHub hygiene

The repository excludes models, project files, uploads, temporary media, token files and credentials. Before every commit, inspect `git status --short` and `git diff --cached --stat`. Never commit .env or YouTube OAuth secrets. For a new repository:

```bash
git init -b main
git add .
git diff --cached --stat
git commit -m "Initial AnimeForge Local studio"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

For this existing repository simply clone it; use `git add . && git commit -m "Update" && git push`. GitHub Actions runs lightweight CPU tests, imports, Ruff, syntax and pip checks; it intentionally does not download heavy checkpoints. Real GPU tests must run on your own hardware.

## Docker

Install Docker and, for NVIDIA GPU containers, the NVIDIA Container Toolkit from https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html. Create .env from .env.example. Set unique STUDIO_USERNAME, STUDIO_PASSWORD and BACKEND_TOKEN secrets. Do not expose ports directly to the internet.

```bash
docker compose up --build studio
# Optional isolated GPU API:
docker compose --profile gpu up --build gpu
```

CPU container listens at http://127.0.0.1:7860. The GPU API listens at http://127.0.0.1:7861 with bearer authentication; GPU worker models are mounted from models/. NVIDIA container access must be validated using nvidia-smi in the container. Optional executables, upstream LTX/FramePack environments and audio packages are not bundled. For a GPU UI on the host point REMOTE_BACKEND_URL at the API and explicitly enable cloud mode; this leaves the local installation intact.

## Hugging Face Spaces / remote backend

README frontmatter enables the Gradio SDK. Create a **private** Space and sync this repo (no model weights, outputs or credentials). Add system package requirements using packages.txt. Set Space secrets for STUDIO_USERNAME and STUDIO_PASSWORD; set DEPLOYMENT_MODE=cloud, OFFLINE_MODE=false, REMOTE_BACKEND_URL to your HTTPS GPU API, and REMOTE_BACKEND_TOKEN to the backend's matching token. Space CPU can do editing, while rendering goes to the optional GPU backend. For remote jobs enable "Use configured remote GPU" in Animation Engine. Remote mode uploads the chosen prompt/reference images to your configured server; disable it for private local work. An online deployment is not mandatory and public deployment must not expose private output files.

Run the GPU API on a GPU machine, with suitable local model files installed:

```bash
# Set a strong BACKEND_TOKEN in the backend's private .env.
uvicorn api:app --host 127.0.0.1 --port 7861
```

Expose via your provider's supported authenticated HTTPS tunnel/reverse proxy; use private access where possible. For example, if permitted by the host's terms, install cloudflared from https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/ and run `cloudflared tunnel --url http://127.0.0.1:7861` to obtain a temporary HTTPS address. Keep the backend bearer token enabled. Stop the tunnel when finished. Never run by bypassing service limitations or sharing secrets. The provided notebook uses a self-managed runtime; Colab/Kaggle GPU quotas, networking and allowed usage vary, and neither permanent free hosting nor uptime is guaranteed. No automatic external tunnel is started by this repository.

## YouTube upload (explicit optional online action)

Create a YouTube Data API v3 desktop OAuth client in Google Cloud Console, download private client_secrets.json, add the OAuth test-user/account if needed, and install:

```bash
python setup.py --engine uploader
```

Set YOUTUBE_UPLOAD_ENABLED=true in your private .env. Choose correct made-for-kids classification and privacy. Review the title, description, hashtags and the finished MP4 before running. OAuth consent is interactive; credentials stay local.

```bash
python scripts/youtube_uploader.py outputs/PROJECT/final.mp4 outputs/PROJECT/storyboard.json --privacy unlisted --made-for-kids no --confirm-upload
```

Unlisted by default is not private. The API has quota and account restrictions; upload is not automatic or guaranteed. The output watcher is a refreshable local inventory, not an automatic upload service.

## License and limitations

Apache-2.0 for original studio code. See THIRD_PARTY_NOTICES.md for model weights and other dependencies. LTX/FramePack and imported optional weights require license acknowledgment. User assets/music/fonts/references must be owned or licensed for their intended commercial use. The studio does not claim unrestricted commercial rights to arbitrary models or assets, does not remove provider watermarks, and never downloads copyrighted BGM. You retain control over your originals.

**Verified development path:** basic CPU storyboard validation, camera motion, real FFmpeg H.264 encoding, crossfade, audio mix/ducking, subtitle burn, upscaling via Lanczos, and authenticated API checks, private MCP tool discovery, approval gating, path isolation and an MCP-triggered CPU MP4 render. Real FLUX/Wan/FramePack/LTX/Kokoro/RIFE/Real-ESRGAN inference requires separately installed weights/dependencies and is not hardware-verified here.

### Experimental offline neural video for CPU-only laptops

The **Offline Neural Motion** tab and MCP `render_neural_preview` tool use Wan2.1 VACE 1.3B via a local CPU build of stable-diffusion.cpp. They attempt real diffusion-generated character motion from text or a reference image; they never fall back to a slideshow. This is experimental, starts with 9 generated frames at 256×144 (8 fps), and may take hours or fail on 16 GB integrated-graphics laptops. The first-time model download is ~5.3 GB. See [the offline neural setup instructions](docs/OFFLINE_NEURAL.md). No cloud inference or paid API is used; the optional ChatGPT tunnel requires internet access only for control.


For an existing Windows installation, use the one-click CPU neural setup:
```powershell
cd "$env:USERPROFILE\AnimeForge-Local"; git pull --ff-only; if ($LASTEXITCODE -eq 0) { .\scripts\setup_cpu_neural_windows.bat }
```
Review the displayed source licenses and confirm the download. The script verifies the pinned official runtime release and model checksums, installs them locally, and offers to launch the studio. The MCP server deliberately cannot install executables remotely.
