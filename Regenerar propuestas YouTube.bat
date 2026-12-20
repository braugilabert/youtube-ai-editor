@echo off
cd /d "%~dp0"
title YouTube AI Editor - Regenerar propuestas
set "PATH=%~dp0.venv\ffmpeg;%PATH%"
.venv\Scripts\python.exe run.py --solo-youtube
echo.
echo Proceso terminado. Revisa los mensajes anteriores.
pause
