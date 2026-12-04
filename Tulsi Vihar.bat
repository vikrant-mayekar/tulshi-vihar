@echo off
cd /d "%~dp0"
where py >nul 2>&1 && (
    py -3 main.py
    if not errorlevel 1 goto :eof
)
python main.py
if errorlevel 1 (
    echo.
    echo Python could not start Tulsi Vihar.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" in the installer.
    echo.
    pause
)
