# Build a standalone Windows .exe for the Stick Nodes Clone editor.
# Run in PowerShell (Windows) after installing Python 3.11+ with "Add to PATH".
python -m pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name StickNodesClone app/main_window.py
Write-Host "Build finished: dist/StickNodesClone.exe"
