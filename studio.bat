@echo off
rem Double-click this file to open EZ Studio.
cd /d "%~dp0"
python studio.py %*
if errorlevel 1 pause
