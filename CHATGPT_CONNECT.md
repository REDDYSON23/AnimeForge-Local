# Connect AnimeForge to ChatGPT (Windows)

The connector is now included in the existing studio. You do **not** need to write any code or start a public API. The normal Gradio interface remains fully independent and offline.

## What connecting does

ChatGPT sends structured instructions through a private Model Context Protocol connection. AnimeForge processes media on your computer with installed models and FFmpeg, then returns a status and safe file identifier. Your original images and final MP4 stay in local folders unless you deliberately share them. ChatGPT cannot access the rest of your computer through this connector.

**Internet is required while using ChatGPT and a Secure MCP Tunnel.** The rendering backend still uses offline local resources. The tunnel needs an OpenAI Platform organization, a restricted runtime key, and an association with your ChatGPT workspace; account permissions and service availability apply. Check the Platform and ChatGPT account settings before relying on this method. No paid third-party video-generation API is used by the connector. OpenAI account/API/tunnel availability, terms, and pricing are separate.

## 1 — Update and install the connector

If you've already cloned AnimeForge, open Command Prompt in that folder. Ensure you have committed or backed up any local modifications, then:

```bat
git pull --ff-only
scripts\setup_mcp_windows.bat
```

If you haven't cloned it yet:

```bat
git clone https://github.com/REDDYSON23/AnimeForge-Local.git
cd AnimeForge-Local
scripts\setup_mcp_windows.bat
```

This installs the base Python web application plus the official MCP SDK into the existing `.venv`. The script runs a **real local-only protocol test** without downloading AI model weights. Install Python 3.11 first. FFmpeg is required for media operations. If your existing `.env` uses cloud settings, switch to `DEPLOYMENT_MODE=local` before continuing.

Expected message:

```text
MCP connection OK — 21 tools discovered; read-only mode.
Ready for an authorized Secure MCP Tunnel.
```

The exact tool count may increase across releases. This verifies the server locally, not the connection to your ChatGPT account.

## 2 — Approve assets and access

Place only files you want ChatGPT to be able to use in the new folder:

```text
AnimeForge-Local/mcp_inputs/
```

For example, copy your own `hero.png` there. Do not put private documents, credentials, personal photos you don't want processed, or copyrighted material you do not have authorization to use. No directory traversal, symlinks, arbitrary filenames outside the inbox, arbitrary commands, automatic uploads, or unrestricted shell access are supported. The connector lists this one inbox and its own output artifacts, not every project on your computer.

The server defaults to **read-only** (hardware, asset inventory, validating and drafting storyboards). To authorize rendering and writing new media, use `--enable-render` in the local server command. Even then each new render/export requires a `confirmed=true` argument, and the assistant should ask you for approval. The argument is a logical workflow confirmation, not a second cryptographic authentication step; keep the workspace association private. Jobs are bounded to three pending/running operations and one worker. Clip render jobs are limited to ten seconds, and storyboard projects to twelve scenes/120 seconds. The connector never deletes source files or submits videos to YouTube.

## 3 — Create a private Secure MCP Tunnel

Official documentation:

- [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
- [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels)
- [Official tunnel-client releases](https://github.com/openai/tunnel-client/releases/latest)

Sign in to the OpenAI Platform account associated with your intended ChatGPT workspace. Create a private tunnel in Platform tunnel settings (requires Tunnels Read + Manage), associate it with **your own ChatGPT workspace**, and copy its tunnel ID. Create a restricted runtime API key with Tunnels Read + Use. Do not paste that key into ChatGPT, GitHub, screenshots, or public config files.

Download the official Windows release matching your laptop architecture (typically Windows amd64 for an Intel/AMD laptop) and verify its checksum from the official release. Extract the executable. Do not bypass Windows security restrictions if the executable is blocked. Use the supported vendor installation path or request help.

## 4 — Start the tunnel (PowerShell)

Open PowerShell **inside AnimeForge-Local**. The examples assume you extracted the official `tunnel-client.exe` directly into your Downloads directory. Edit only that path if you extracted it elsewhere:

```powershell
$tunnelExe = "$env:USERPROFILE\Downloads\tunnel-client.exe"
& $tunnelExe --version
& $tunnelExe help quickstart
```

Follow the current official CLI help if its flags have changed. Use a local secure input for your restricted runtime API key, and configure this stdio server with absolute paths:

```powershell
$repo = (Get-Location).Path
$python = (Join-Path $repo ".venv\Scripts\python.exe").Replace('\','/')
$server = (Join-Path $repo "mcp_server.py").Replace('\','/')
$command = '"{0}" -u "{1}" --enable-render' -f $python,$server
$tunnelId = Read-Host "Paste your Platform tunnel ID"

$secureKey = Read-Host "Enter your restricted tunnel runtime key" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try {
    $env:CONTROL_PLANE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
& $tunnelExe init --sample sample_mcp_stdio_local --profile animeforge --tunnel-id $tunnelId --mcp-command $command
& $tunnelExe doctor --profile animeforge --explain
& $tunnelExe run --profile animeforge
```

Remove `--enable-render` from `$command` for a read-only connection. Keep this PowerShell window open while connecting and using the plugin. The tunnel client will spawn AnimeForge's stdio server itself; don't run `mcp_server.py` manually in a second window. After stopping it with Ctrl+C, remove the runtime key from that shell:

```powershell
Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue
```

This approach only uses outbound HTTPS from your machine; no inbound ports or public unauthenticated web server are necessary. The MCP module has no HTTP listener.

## 5 — Connect in ChatGPT

1. Open [ChatGPT Plugins](https://chatgpt.com/plugins).
2. Click **+ → Add custom MCP server**.
3. Name it `AnimeForge Local`.
4. Select **Tunnel** for Connection. Select the private tunnel or enter its ID.
5. Configure authentication according to the tunnel and workspace. Restrict access to your own workspace; the local stdio server has no independent public OAuth endpoint.
6. Review the risk warning and create the plugin.
7. Inspect the discovered tools, then select AnimeForge Local using `@` in a new conversation.

See [Connect and test your plugin](https://developers.openai.com/plugins/deploy/connect-chatgpt) for the official account-dependent flow. If the '+' option or tunnel is unavailable, check your account permissions and workspace association; the fully offline UI remains usable as a fallback. We intentionally do not expose an insecure public endpoint as a workaround.

## 6 — Test ChatGPT with a low-cost CPU job

Start with:

> @AnimeForge Local, check my hardware and list only the approved assets. Do not render anything yet.

If hardware and assets are returned, place your own `hero.png` in `mcp_inputs`, then:

> @AnimeForge Local, prepare a five-second vertical original anime camera-motion clip from my approved hero image. Ask me to confirm the render before starting. Use CPU motion and give me the job ID and local output file when complete.

Approve the render when asked. ChatGPT should call `render_clip`, receive a job ID immediately, and use `job_status` for progress. For GPU animation, first make sure the required model weights and optional dependencies are installed per [README.md](README.md). Do not assume low-VRAM inference will fit your laptop.

### Available tools

| Tool | Function |
|---|---|
| studio_status | Hardware, recommended preset, installed-weight presence and write mode |
| list_assets | Approved inbox and connector outputs only |
| create_storyboard | Deterministic scene splitter |
| validate_storyboard | Normalize ChatGPT-authored storyboard |
| load_storyboard | Load approved JSON storyboard |
| save_storyboard | Save a new JSON storyboard |
| prepare_keyframe | Import still or use installed FLUX |
| render_clip | Queue a CPU camera-motion or GPU animation clip |
| enhance_clip | Interpolate and upscale an existing clip |
| create_voiceover | Local Kokoro speech |
| mix_clip_audio | Approved audio, background ducking and SFX |
| create_subtitles | Generate SRT |
| burn_captions | Burn SRT into video |
| stitch_clips | Combine clips and encode MP4 |
| export_project | Synchronize storyboard clips, captions and optional voiceover/BGM |
| job_status | Read progress, ETA estimate, errors and artifact identifiers |
| list_jobs | Jobs in current connection session |
| cancel_queued_job | Cancel only queued, not running, jobs |

Generated assets are copied into `outputs/mcp/` with unique names. Open the folder on your laptop to play or edit videos. ChatGPT receives filenames and status, not the raw MP4 bytes; the connector doesn't publish videos online or automatically transmit private files. The number of tools can vary by version.

## Troubleshooting

- **MCP connection failed:** Run `python scripts/test_mcp_connection.py` in the activated environment; update the repo and run setup again if dependencies are missing.
- **Cannot connect to ChatGPT:** Check tunnel-client doctor, workspace association, key permissions and current account feature availability.
- **Write/render controls disabled:** Restart the private tunnel profile with a local command containing `--enable-render` if you authorize writes, then approve the individual job in ChatGPT.
- **Asset not found:** Copy it into `mcp_inputs`, refresh `list_assets`, and use the exact returned ID.
- **GPU unavailable or memory exhausted:** Start with CPU camera motion; use the local UI hardware check. Install GPU weights and software separately. Close other GPU model services before retrying.
- **Connector restarted:** Job state is in memory and resets when the stdio process ends. Completed output files remain. A running job is not guaranteed to survive a stopped tunnel process. Keep it running until the output is complete.
- **GPU jobs concurrent:** Studio processes use a shared project-folder GPU lock; a separate upstream FramePack service can retain memory independently.
- **Local tests vs live connection:** The CI verifies MCP protocol discovery, permission enforcement, safe paths and a real CPU-generated video. The secure tunnel itself must be configured and tested on your machine; no test validates your specific GPU/remote account.

## CPU Storybook upgrade for an already connected Windows laptop

No new tunnel or model download is required. Stop the running tunnel with **Ctrl+C**, keep the same PowerShell window (so its restricted key remains in memory), and update your checkout:

```powershell
cd C:\Users\rajug\AnimeForge-Local
git pull --ff-only
.venv\Scripts\python.exe scripts\test_mcp_connection.py
```

Use your own checkout path if different. The smoke test is read-only; it should discover 21 tools. Restart the existing tunnel with a per-run stdio command override. The downloaded executable path is an example; use the actual extracted full client:

```powershell
$tunnelExe = "C:\Users\rajug\Downloads\tunnel-client-v0.0.23-windows-amd64\tunnel-client.exe"
$command = "C:/Users/rajug/AnimeForge-Local/.venv/Scripts/python.exe -u C:/Users/rajug/AnimeForge-Local/mcp_server.py --enable-render"
& $tunnelExe run --profile animeforge --mcp-command $command
```

If the runtime key is no longer in the current shell, enter it through the secure PowerShell prompt from section 4. Do not paste the key as a literal command argument or into a screenshot. Explicitly adding `--enable-render` allows the connector to write new local media only within its existing asset boundaries; the assistant must still ask for approval before each render/export. Omit that flag to return to read-only.

Refresh the plugin connection/tool list in ChatGPT after this update, then select AnimeForge Local in a new chat and ask it to call `studio_status`. It must report `render_enabled: true` and `cpu_storybook.available: true`. Ask it to render a validated storyboard with `render_storybook`, approve the media job, then poll its status. Finished MP4, SRT (when captions exist), and storyboard JSON are in `outputs/mcp/`. This backend uses original template-based motion comic art and does not install or imitate a neural video model.

## High-detail Cinematic Art Film

There are now 21 tools. `cinematic_art_prompts` returns scene-specific image prompts (not generated images). Use ChatGPT image generation or your own drawings to create consistent high-detail film stills. Save them locally to `mcp_inputs/` and ask the assistant to list assets, validate the storyboard, and render with `render_cinematic`. It takes exactly one approved asset ID per scene in order. Choose **contain** or **cover** framing. The finished MP4 and optional SRT and storyboard JSON are written to `outputs/mcp/`. This avoids the basic template cast and preserves the original artwork. It animates the camera, not lips or limbs; detailed artwork has to be supplied separately. No external generation API is called by this offline render tool.

### Experimental offline neural preview

After updating, install the local sd-cli CPU runtime and verified Wan VACE weights using [the offline neural guide](docs/OFFLINE_NEURAL.md). Restart the private tunnel with render permission and refresh plugin tools. `studio_status.cpu_neural` reports file/RAM readiness, not measured capability. `render_neural_preview` generates actual model frames (tiny or short), accepts only an optional approved reference asset ID, and requires both user approval and model-license review. Do not substitute CPU Storybook or Cinematic Art Film for requested neural motion. The Windows laptop may take hours or fail; no online GPU fallback is used. For completely offline use, open the local studio directly instead of ChatGPT.
