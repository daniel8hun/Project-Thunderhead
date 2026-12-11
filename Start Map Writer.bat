@echo off
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython
%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (echo This Python has no Tk window toolkit - tkinter. Install Python from python.org with its default options and run this again. & pause & goto :eof)
rem Python 3.14 and newer can read the game's archives by itself; older ones need the zstandard package.
set "NEED=PIL, zstandard"
set "ZS=zstandard"
%PY% -c "import compression.zstd" >nul 2>nul && (set "NEED=PIL" & set "ZS=")
%PY% -c "import %NEED%" 2>nul || (echo Installing what the program needs, one time only... & %PY% -m pip install --user pillow %ZS%)
%PY% -c "import %NEED%" 2>nul
if errorlevel 1 (echo. & echo Installing failed - see the messages above. Usual causes: no internet connection, or a Python version so new that Pillow has no package for it yet - then install the previous Python version from python.org. & pause & goto :eof)
%PY% map_writer.py
if errorlevel 1 pause
goto :eof
:nopython
echo Python 3 is not installed.
echo Get it from https://www.python.org/downloads/ - tick "Add python.exe to PATH" - then run this again.
pause
