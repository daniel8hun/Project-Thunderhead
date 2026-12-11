@echo off
rem Builds "NDX Map Writer.exe" from map_writer.py on this PC (needs Python 3 once).
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (echo Python 3 is needed to build the EXE: https://www.python.org/downloads/ & pause & goto :eof)
echo Installing build tools, one time only...
%PY% -m pip install --user --upgrade pyinstaller pillow zstandard
echo Building...
%PY% -m PyInstaller --noconfirm --onefile --windowed --name "NDX Map Writer" --icon "%~dp0data\app.ico" --collect-all zstandard --paths "%~dp0data" --hidden-import loadout_fixer --hidden-import air_battle --hidden-import damage --hidden-import ground_battle --hidden-import skins --distpath . --workpath build_tmp --specpath build_tmp "%~dp0map_writer.py"
if exist "NDX Map Writer.exe" (rmdir /s /q build_tmp & echo. & echo Done: "NDX Map Writer.exe" is in this folder. Keep it next to the mapdata*.pack and .json files, or next to a "data" folder holding them.) else (echo Build failed - see the messages above.)
if exist "NDX Map Writer.exe" if exist "Ask3lad Map Writer.exe" del "Ask3lad Map Writer.exe"
pause
