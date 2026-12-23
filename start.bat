@echo off
cd /d "%~dp0"
if not exist .venv (
    echo First run: setting up, this takes a minute...
    python -m venv .venv || goto :nopython
)
call .venv\Scripts\activate.bat
python -m pip install -q -U -r requirements.txt || echo Could not update; trying with what is installed.
python video_downloader_app.py %*
pause
exit /b

:nopython
echo Python was not found. Install it from https://www.python.org/downloads/
echo and tick "Add Python to PATH", then run this again.
pause
