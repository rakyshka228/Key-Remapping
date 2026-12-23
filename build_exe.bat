@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install --upgrade pip
py -3 -m pip install -r requirements.txt
py -3 -m PyInstaller --noconfirm --clean --windowed --onefile --name KeyRemapping --icon icon.ico --add-data "profiles;profiles" main.py
echo.
echo EXE готов: dist\KeyRemapping.exe
pause
