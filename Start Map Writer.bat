@echo off
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython
%PY% -c "import PIL, zstandard" 2>nul || (echo Installing Pillow and zstandard, one time only... & %PY% -m pip install --user pillow zstandard)
%PY% map_writer.py
if errorlevel 1 pause
goto :eof
:nopython
echo Python 3 is not installed.
echo Get it from https://www.python.org/downloads/ - tick "Add python.exe to PATH" - then run this again.
pause
