# Offline Neural Motion — experimental CPU video generation

This backend is for systems like Rahul's Intel Core i5-11320H, Iris Xe integrated graphics and 16 GB system RAM. It does **not** need CUDA, a cloud GPU, an inference API, or PyTorch. Unlike CPU Storybook or Cinematic Art Film, Wan2.1 VACE generates new frames using a video diffusion model. It can attempt character actions, expressions, and changing poses from text and an optional reference. It cannot promise coherent motion, perfect hands, exact identity, lip sync, or the visual fidelity of a full-size anime diffusion system.

**Not benchmarked on the laptop:** the CLI integration and MP4 pipeline have automated tests, but this particular model and CPU runtime have not been run with real weights in the development environment. Very small resolutions are experimental. CPU generation can take hours, freeze or fail from RAM pressure. The RAM threshold is a conservative admission check, not a memory guarantee. No remote fallback or substitute video is generated after failure.

## Easy Windows setup (recommended)

With AnimeForge already installed, open PowerShell and paste this one line:
```powershell
cd "$env:USERPROFILE\AnimeForge-Local"; git pull --ff-only; if ($LASTEXITCODE -eq 0) { .\scripts\setup_cpu_neural_windows.bat }
```

The installer asks for license/download approval, retrieves a pinned official Windows x64 CPU release (all CPU variants, including AVX2) via GitHub's release API, requires and verifies its published SHA-256 and size, safely extracts it, checks for the necessary CLI flags, and then downloads and hash-checks the three model files. It preserves verified downloads on rerun. It offers to launch the studio once setup finishes. No administrator privileges, paid keys, or cloud rendering are needed. The archive metadata and Windows executable cannot be tested in the CI environment; if the upstream asset is unavailable or fails a check, setup stops without choosing an unverified executable. Existing manually installed runtimes are not overwritten.

The earlier manual installation instructions below are optional.

## One-time preparation (internet needed for software/weights only)

1. Update the project in PowerShell:
   ```powershell
   cd C:\Users\rajug\AnimeForge-Local
   git pull --ff-only
   ```
2. Open the official [stable-diffusion.cpp releases](https://github.com/leejet/stable-diffusion.cpp/releases). Download a Windows x64 CPU ZIP with **sd-cli.exe** (not CUDA). Extract the full archive, including all its DLLs, into `models/cpu_neural/runtime/` so `models/cpu_neural/runtime/sd-cli.exe` exists. If the archive contains a nested folder, move the executable and its companion DLLs together. On Linux, use the compatible CPU binary named `sd-cli` in the same runtime folder. Keep the upstream license. This is a local operator action; AnimeForge never fetches binaries during normal inference or through MCP; the one-click installer is separately authorized.
3. Review the three linked model cards. The original [Wan 2.1 VACE model](https://huggingface.co/Wan-AI/Wan2.1-VACE-1.3B) and [upstream runtime instructions](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/wan.md) describe the model. The quantizations and repackaging below are community distributions linked by the runtime documentation, **not** official Wan publisher files. Their cards list Apache 2.0; review third-party terms for your intended use.
   ```powershell
   .\.venv\Scripts\python.exe scripts\setup_cpu_neural.py
   ```
   After review, download only the three needed files, verify their SHA-256 against the source file cards, and install them:
   ```powershell
   .\.venv\Scripts\python.exe scripts\setup_cpu_neural.py --download --accept-license
   ```
   Total download is about 5.4 GB; allow at least 12 GiB free disk for the download/cache. No paid API key is required. The script refuses changed hashes. Alternatively download the exact files listed by the script and verify the displayed hashes before placing them in `models/cpu_neural/weights/`.
4. Close browsers, games, model servers and other high-memory applications. To start the studio:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```
   Open `http://127.0.0.1:7860` and select **Offline Neural Motion**. Check local readiness. Runtime/weight presence is not a guarantee of successful inference.

## First test

Choose tiny, 16:9, and an original prompt: “A young adult with short black hair wearing a navy cardigan turns his head and gently smiles in a warm sunlit library. The background stays steady.” Optionally upload a detailed approved character reference. Try a single-person head turn before complex two-person hand gestures or walking. Check the license and experimental-runtime acknowledgement; then generate. Wait for the real clip; do not queue multiple renders.

| Preset | Native landscape resolution (swap for portrait) | Generated frames | Playback | Approx duration | Free RAM admission threshold |
| --- | --- | ---: | ---: | ---: | ---: |
| tiny | 256 × 144 | 9 | 8 fps | 1.125 s | 8 GiB |
| short | 320 × 192 | 17 | 8 fps | 2.125 s | 10 GiB |

The short preset approximates the selected orientation rather than exact 16:9/9:16. Output is an H.264 MP4 without audio; reference mode conditions on the provided image rather than guaranteeing an identical first frame. Seed reuse aids repeatability, not character identity. Eight fps is the playback rate of generated frames, not smooth 30 fps. Export Manager can stitch approved clips; interpolation/upscaling are optional finishing tools and cannot invent high-resolution details. No model weights, reference images, or outputs belong in Git.

## ChatGPT connector

The core studio stays fully local/offline after installation. The ChatGPT tunnel **itself requires an internet connection** to let ChatGPT submit jobs and read status. To render fully offline, use the local browser interface without the tunnel. If you want ChatGPT control while connected, stop the existing tunnel, update the repo, and restart your private MCP tunnel with `--enable-render` (see [CHATGPT_CONNECT.md](../CHATGPT_CONNECT.md)); refresh the plugin. The new tool is `render_neural_preview` and readiness is in `studio_status.cpu_neural`. Only approved reference asset IDs are accepted, and each render requires explicit approval plus license review. No model downloading or executable installation tool is exposed through MCP.

## Troubleshooting

- No eligible preset: close nonessential software and check available RAM again. If it is still below 8 GiB, do not attempt neural generation.
- Runtime not ready: the executable must be at the specified path and include the unpacked DLLs. Use the official releases and current CPU build with VACE, `vid_gen`, `--fps`, and `--vae-tiling`.
- A low-resolution test fails: review the local console error and verify the weights/runtime. This is experimental hardware compatibility, not a guarantee. Avoid repeated large jobs.
- Long inference: keep the laptop ventilated and on power. The adapter stops a render after 12 hours. The MCP queue can cancel pending jobs, not active ones. Stop the local host process to stop interactive work; an abruptly stopped parent may leave its CLI child running, which can be ended from Task Manager. Check for a running `sd-cli.exe` before retrying.


### Windows CLI fails to start

A verified download does not guarantee that Windows can load the native executable.
The installer first checks `--version`, then checks the required CLI options.
If startup fails, it prints the process exit code (including the hexadecimal
Windows status), any output, and available dependency information. It also saves
`models/cpu_neural/runtime_startup_diagnostic.txt`. The verified CPU archive is
cached under `models/cpu_neural/downloads/`, so a retry does not require another download.

If the report says `0xC0000135` (missing DLL), or lists missing Visual C++ runtime
DLLs, install or repair the [official Microsoft Visual C++ x64 Redistributable](https://aka.ms/vc14/vc_redist.x64.exe)
and then rerun the setup. Installation may require administrator approval.
Other Windows statuses, including an illegal instruction or access violation,
do not establish a missing Visual C++ dependency. Share the diagnostic text
rather than downloading individual DLLs from unknown sources.


### VACE patch-embedding compatibility (upgrading an early installation)

If the earlier calcuis Q4_0 model failed with
`vace_patch_embedding.weight not in model metadata`, use the updated installer.
It downloads the 1.47 GB [Moonbox Wan2.1 VACE Q4_K_M checkpoint](https://huggingface.co/moonbox-dev/Wan2.1-VACE-1.3B-GGUF),
whose publisher documents restoring the two 5-dimensional patch-embedding kernels
and checking all tensor shapes against the original Wan weights. The publisher has
not reported a video evaluation. AnimeForge verifies the published SHA-256 and
checks both required patch tensor names/shapes locally before considering the model
ready. This is a structural compatibility check, not proof of successful inference.

The runtime, UMT5 encoder and VAE are reused; the old diffusion checkpoint is left
untouched and is no longer selected. Stop an already running AnimeForge instance
before updating and then rerun the normal setup script to install the replacement.
