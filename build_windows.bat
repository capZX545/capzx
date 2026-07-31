@echo off
REM ---------------------------------------------------------------
REM Build a standalone Windows .exe for the Stick Nodes Clone editor.
REM Run this after installing Python 3.11+ (check "Add Python to PATH").
REM Uses `python -m PyInstaller` so it works even if the pyinstaller
REM console script is not on PATH.
REM ---------------------------------------------------------------
setlocal

set PY=python
where python >nul 2>nul || set PY=py
where %PY% >nul 2>nul || (
  echo ERROR: Python not found. Install Python 3.11+ and check "Add Python to PATH".
  pause
  exit /b 1
)

echo Using: %PY%
%PY% -m pip install --upgrade pip
if errorlevel 1 (echo pip upgrade failed & pause & exit /b 1)

%PY% -m pip install -r requirements.txt
if errorlevel 1 (echo Dependency install failed & pause & exit /b 1)

%PY% -m PyInstaller --noconfirm --onefile --windowed --name StickNodesClone --collect-submodules PyQt6 --collect-submodules sticknodes_compat app\main_window.py
if errorlevel 1 (echo PyInstaller build failed & pause & exit /b 1)

echo.
echo Build finished. The executable is in: dist\StickNodesClone.exe
pause
