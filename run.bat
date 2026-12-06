@echo off
rem MP3 Converter launcher for Windows. Runs the app inside WSL (Ubuntu).
rem   Double-click        -> opens the converter window.
rem   Drop files/folders  -> opens the window with them already in the list.
rem Copy this file (or a shortcut to it) anywhere, e.g. the Desktop.
setlocal
set "APPDIR=/home/josh/projects/mp3converter"
cd /d "%USERPROFILE%"
wsl.exe -d Ubuntu --cd "%APPDIR%" -e ./run.sh --gui %*
if errorlevel 1 (
  echo.
  echo MP3 Converter exited with an error.
  pause
)
