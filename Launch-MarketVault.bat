@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Install-MarketVault.bat first.
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8765 in your browser. Keep this window open.
".venv\Scripts\python.exe" -m marketvault.cli serve
if errorlevel 1 echo Launch failed. Check whether port 8765 is already used, or rerun Install.
pause
