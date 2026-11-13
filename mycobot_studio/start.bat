@echo off
<<<<<<< HEAD
rem Start the maintained profile-aware Studio UI (not the legacy server.py interface).
cd /d "%~dp0"
py -3.13 -m mycobot_studio %*
=======
setlocal
cd /d "%~dp0"
set "STUDIO_PY=.venv-lug\Scripts\python.exe"
if not exist "%STUDIO_PY%" goto existing_python
if not exist ".venv-lug\requirements-installed.txt" goto existing_python
fc /b requirements.txt ".venv-lug\requirements-installed.txt" >nul
if not errorlevel 1 goto run

:existing_python
set "SYSTEM_PY=%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe"
if not exist "%SYSTEM_PY%" goto install
"%SYSTEM_PY%" -c "import flask, cv2, numpy, serial, pymycobot; assert hasattr(cv2, 'aruco')" >nul 2>&1
if errorlevel 1 goto install
set "STUDIO_PY=%SYSTEM_PY%"
goto run

:install
if not exist "%STUDIO_PY%" (
    py -3.11 -m venv .venv-lug
    if errorlevel 1 goto missing_python
)
"%STUDIO_PY%" -m pip install --timeout 60 -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt ".venv-lug\requirements-installed.txt" >nul

:run
"%STUDIO_PY%" server.py %*
if errorlevel 1 goto failed
exit /b 0

:missing_python
echo Install Python 3.11, then run start.bat again.
echo Windows command: winget install --id Python.Python.3.11 --exact

:failed
>>>>>>> c3ddac684bf275871499d14d0512cd62dd38c48f
pause
exit /b 1
