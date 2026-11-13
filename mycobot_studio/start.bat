@echo off
rem Start LUG Cobot Studio (server.py + static/): Blocks / Python / JSON views, robot models, AiKit camera.
rem Uses Python 3.13 and installs requirements.txt first if a package is missing.
setlocal
cd /d "%~dp0"
set "STUDIO_PY=py -3.13"
%STUDIO_PY% -c "import flask, cv2, numpy, serial, pymycobot; assert hasattr(cv2, 'aruco')" >nul 2>&1
if not errorlevel 1 goto run
echo Installing the Studio requirements for Python 3.13...
%STUDIO_PY% -m pip install --timeout 60 -r requirements.txt
if errorlevel 1 goto failed

:run
%STUDIO_PY% server.py %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo Studio did not start. Install Python 3.13 (winget install --id Python.Python.3.13) and run start.bat again.
pause
exit /b 1
