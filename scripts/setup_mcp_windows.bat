@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo Creating AnimeForge Python environment...
  py -3.11 -m venv .venv
  if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" setup.py --install --engine mcp
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" scripts\test_mcp_connection.py
if errorlevel 1 exit /b 1
echo.
echo Local MCP setup complete.
echo See CHATGPT_CONNECT.md for the private tunnel and ChatGPT plugin setup.
pause
