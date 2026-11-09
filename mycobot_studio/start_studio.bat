@echo off
rem Run myCobot Studio from this source folder (the installed app has its own Start menu entry).
cd /d "%~dp0"
py -3.13 -m mycobot_studio %*
pause
