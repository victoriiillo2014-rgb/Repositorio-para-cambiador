@echo off
setlocal
cd /d "%~dp0"
title Catalogador de fotografias

where py >nul 2>nul
if errorlevel 1 (
    echo No se encuentra Python.
    echo Instala Python 3.10 o posterior desde https://www.python.org/downloads/
    echo Durante la instalacion marca "Add Python to PATH".
    pause
    exit /b 1
)

echo Comprobando dependencias...
py -3 -m pip install --user -r requirements.txt
if errorlevel 1 (
    echo No se pudieron instalar las dependencias.
    pause
    exit /b 1
)

echo Abriendo Catalogador...
py -3 main.py
if errorlevel 1 (
    echo La aplicacion se ha cerrado con un error.
    pause
)
endlocal
