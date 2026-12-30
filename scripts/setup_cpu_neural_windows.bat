@echo off
setlocal
cd /d "%~dp0.."
title AnimeForge Local - One-click Offline Neural Setup
echo.
echo ===================================================
echo       AnimeForge Local - Offline Neural Setup
echo ===================================================
echo This installs the official Windows CPU runtime and three
echo verified model files (about 5.4 GB on first install).
echo Previously verified files are reused; only the replacement 1.47 GB model may be needed.
echo Internet is needed only for this installation and updates.
echo The program will not use a paid API or cloud GPU.
echo.
echo Model and runtime licenses (review before continuing):
echo https://github.com/leejet/stable-diffusion.cpp
echo https://huggingface.co/moonbox-dev/Wan2.1-VACE-1.3B-GGUF
echo https://huggingface.co/city96/umt5-xxl-encoder-gguf
echo https://huggingface.co/Comfy-Org/Wan-2.1
echo.
choice /C YN /N /M "I accept the software/model licenses and authorize the downloads. Continue [Y/N]? "
if errorlevel 255 goto failed
if errorlevel 2 goto cancelled
if not errorlevel 1 goto cancelled
if not exist ".venv\Scripts\python.exe" (
  echo Existing AnimeForge Python environment not found.
  echo Run the main AnimeForge setup first.
  goto failed
)
".venv\Scripts\python.exe" -u scripts\setup_cpu_neural.py --install-runtime --download --accept-license
if errorlevel 1 goto failed
echo.
echo Setup checks complete. Opening the AnimeForge studio.
echo If another copy is open, close it before starting.
echo Select Offline Neural Motion and use the tiny preset first.
echo.
choice /C YN /N /M "Start AnimeForge now [Y/N]? "
if errorlevel 2 goto done
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
:done
echo Setup finished.
pause
exit /b 0
:cancelled
echo No installation performed.
pause
exit /b 0
:failed
echo.
echo Setup did not finish. No model rendering has been started.
echo Copy the error shown above and send it to ChatGPT.
echo Rerun this setup after resolving the error; verified models are reused.
pause
exit /b 1
