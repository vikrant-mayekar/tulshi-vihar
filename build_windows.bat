@echo off
cd /d "%~dp0"
py -3 -m pip install pyinstaller
py -3 -m PyInstaller --noconfirm --clean --windowed --name "Tulsi Vihar" main.py
echo.
echo The program is in  dist\Tulsi Vihar\Tulsi Vihar.exe
echo The ledger is saved in a data folder next to that program.
pause
