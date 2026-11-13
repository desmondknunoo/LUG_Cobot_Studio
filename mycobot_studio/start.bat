@echo off
rem Start the maintained profile-aware Studio UI (not the legacy server.py interface).
cd /d "%~dp0"
py -3.13 -m mycobot_studio %*
pause
