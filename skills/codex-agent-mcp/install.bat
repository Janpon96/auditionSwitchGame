@echo off
rem Cai codex-agent MCP.  Cach dung:
rem   install.bat                              user scope (moi project)
rem   install.bat project "D:\duong\dan"       chi mot project
rem Them tham so cuoi "unelevated" neu sandbox elevated cua Codex bi loi (xem README).
if /i "%~1"=="project" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Scope project -ProjectDir "%~2" -WindowsSandbox "%~3"
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -WindowsSandbox "%~1"
)
echo.
pause
