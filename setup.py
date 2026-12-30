"""Environment/bootstrap helper; not an automatic GPU model installer."""
import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--install",action="store_true",help="Install lightweight dependencies")
    p.add_argument("--engine",choices=["diffusion","quantization","audio","uploader","dev","mcp"])
    p.add_argument("--torch",choices=["cpu","cu124","cu126","cu128"],help="Install torch from the selected official wheel index. Check driver compatibility.")
    args=p.parse_args()
    if not (3,10)<=sys.version_info[:2]<=(3,12):
        raise SystemExit("Use Python 3.10–3.12; 3.11 recommended.")
    print("Python",sys.version)
    if args.install:
        subprocess.check_call([sys.executable,"-m","pip","install","-r",str(ROOT/"requirements.txt")])
    if args.torch:
        subprocess.check_call([sys.executable,"-m","pip","install","torch","torchvision","--index-url","https://download.pytorch.org/whl/"+args.torch])
    if args.engine:
        subprocess.check_call([sys.executable,"-m","pip","install","-r",str(ROOT/"requirements"/(args.engine+".txt"))])
    for exe in ("ffmpeg","ffprobe","nvidia-smi"):
        print(exe,shutil.which(exe) or "not found")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("Install FFmpeg from https://ffmpeg.org/download.html and ensure both executables are on PATH.")
        print("Windows (if available): winget install --id Gyan.FFmpeg -e")
        print("Ubuntu/Debian: sudo apt install ffmpeg")
    if shutil.which("nvidia-smi"):
        subprocess.run(["nvidia-smi"],check=False)
    try:
        import torch
        print("PyTorch",torch.__version__,"CUDA build",torch.version.cuda,"CUDA available",torch.cuda.is_available())
        if torch.cuda.is_available():
            print("GPU",torch.cuda.get_device_name(0))
    except ImportError:
        print("PyTorch not installed. CPU editing still works.")
    for folder in ("models","outputs","projects"):
        (ROOT/folder).mkdir(exist_ok=True)
    if not (ROOT/".env").exists():
        shutil.copyfile(ROOT/".env.example",ROOT/".env")
    print("Platform:",platform.system())
    print("Official model commands (run only the engines you need):")
    for name in ("flux","wan","wan-official","kokoro","ltx"):
        print(f"  python scripts/download_models.py {name} --download --accept-license")
    print("  ollama pull qwen2.5:1.5b")
    print("Launch: python app.py")
if __name__=="__main__":
    main()
