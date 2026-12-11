@echo off
cd /d "%~dp0"
title YouTube AI Editor - Solo voz
if not exist "input\video.mp4" (
  echo No se encuentra input\video.mp4.
  echo Copia un video a la carpeta input y llamalo video.mp4.
  echo.
  pause
  exit /b 1
)
set "PATH=%~dp0.venv\ffmpeg;%PATH%"
.venv\Scripts\python.exe run.py --modo voz
echo.
echo Proceso terminado. Revisa los mensajes anteriores.
pause
