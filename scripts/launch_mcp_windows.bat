@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo Run scripts\setup_mcp_windows.bat first. 1>&2
  exit /b 1
)
rem Protocol stdin/stdout must be left untouched; run via MCP client.
".venv\Scripts\python.exe" -u mcp_server.py %*
