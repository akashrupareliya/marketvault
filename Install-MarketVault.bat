@echo off
setlocal
cd /d "%~dp0"
if defined MARKETVAULT_PYTHON (
  "%MARKETVAULT_PYTHON%" scripts\install.py
  goto result
)
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" scripts\install.py
  goto result
)
for %%V in (3.13 3.12 3.11) do (
  py -%%V -c "import struct; assert struct.calcsize('P')==8" >nul 2>&1
  if not errorlevel 1 (
    py -%%V scripts\install.py
    goto result
  )
)
python scripts\install.py
:result
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" echo Installation failed. Check Python and internet access. Your data is preserved.
if not defined MARKETVAULT_NO_PAUSE pause
exit /b %RESULT%
