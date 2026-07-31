@echo off
REM ---------------------------------------------------------------
REM Build a standalone Windows .exe for the Stick Nodes Clone editor.
REM 1) Install Python 3.11+ from https://www.python.org/downloads/
REM 2) Make sure "Add Python to PATH" is checked during install.
REM 3) Double-click this file (or run it from a terminal).
REM Result: dist\StickNodesClone.exe  (portable, no install needed)
REM ---------------------------------------------------------------
python -m pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name StickNodesClone app\main_window.py
echo.
echo Build finished. The executable is in: dist\StickNodesClone.exe
pause
