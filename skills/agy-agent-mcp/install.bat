@echo off
rem Double-click de cai dat agy-agent MCP (user scope - dung cho moi project).
rem Cai cho 1 project cu the:  install.bat project "D:\duong\dan\project"
if /i "%~1"=="project" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Scope project -ProjectDir "%~2"
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
)
echo.
pause
