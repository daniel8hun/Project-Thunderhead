@echo off
rem Builds "Project Thunderhead.exe" from map_writer.py on this PC. Needs Python 3 from python.org and an internet connection.
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (echo Python 3 is needed to build the EXE: https://www.python.org/downloads/ - tick "Add python.exe to PATH" in its installer. & pause & goto :eof)
%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (echo This Python has no Tk window toolkit - tkinter. Install Python from python.org with its default options and run this again. & pause & goto :eof)
rem Python 3.14 and newer can read the game's archives by itself; older ones need the zstandard package.
set "ZS=zstandard"
%PY% -c "import compression.zstd" >nul 2>nul && set "ZS="
set "COLL="
if defined ZS set "COLL=--collect-all zstandard"
echo Installing the build tools, one time only...
%PY% -m pip install --user --upgrade pyinstaller pillow %ZS%
if errorlevel 1 goto pipfailed
echo Building...
%PY% -m PyInstaller --noconfirm --onefile --windowed --name "Project Thunderhead" --icon "%~dp0data\app.ico" %COLL% --paths "%~dp0data" --hidden-import loadout_fixer --hidden-import air_battle --hidden-import damage --hidden-import ground_battle --hidden-import skins --distpath . --workpath build_tmp --specpath build_tmp "%~dp0map_writer.py"
if not exist "Project Thunderhead.exe" goto buildfailed
rmdir /s /q build_tmp
echo.
echo Done: "Project Thunderhead.exe" is in this folder. Keep it next to the "data" folder.
echo If nothing happens when you start it, your antivirus has stopped it: add an exception for this folder.
pause
goto :eof
:pipfailed
echo.
echo Installing the build tools failed - see the messages above. The usual causes:
echo  - no internet connection;
echo  - a Python version so new that Pillow or PyInstaller has no package for it yet. In that case install the
echo    previous Python version from python.org and run this again.
pause
goto :eof
:buildfailed
echo.
echo The build failed - see the messages above. If an antivirus removed the new EXE, add an exception for this folder.
pause
