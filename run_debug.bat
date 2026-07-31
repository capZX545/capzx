@echo off
REM Run the editor directly with Python so any error is visible in the console.
setlocal
set PY=python
where python >nul 2>nul || set PY=py

%PY% -m pip install -r requirements.txt
%PY% -m app.main_window
if errorlevel 1 (echo. & echo The editor exited with an error (see above). & pause)
pause
