@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ZapSnap - Qt

rem Find Python launcher, then python executable. Do not install anything silently.
rem Qt imports do not require TkinterDnD.
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; print(sys.version)" >nul 2>nul
  if not errorlevel 1 (
    set "PY=py -3"
    goto :python_found
  )
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys; print(sys.version)" >nul 2>nul
  if not errorlevel 1 (
    set "PY=python"
    goto :python_found
  )
)
echo Python 3 was not found. Install Python 3 and try again.
goto :failed

:python_found
%PY% -c "import PySide6; import nacl" >nul 2>nul
if errorlevel 1 (
  echo One or more Qt runtime dependencies are missing.
  echo.
  choice /C YN /N /M "Install requirements.txt now? [Y/N]: "
  if errorlevel 2 goto :failed
  %PY% -m pip install -r "%~dp0requirements.txt"
  if errorlevel 1 goto :failed
)
%PY% "%~dp0zapsnap_qt.py"
if errorlevel 1 goto :failed
exit /b 0

:failed
echo.
echo ZapSnap Qt could not start. Review the error above.
pause
exit /b 1
