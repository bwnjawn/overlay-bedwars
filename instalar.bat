@echo off
rem Prepara todo la primera vez. Si mueves la carpeta, se ejecuta de nuevo.
cd /d "%~dp0"
title Instalar Overlay BedWars

echo [1/4] Buscando Python...
set "REVISAR=import sys; sys.exit(sys.version_info < (3, 12))"
set "PY=python"
%PY% -c "%REVISAR%" >nul 2>nul || set "PY=py -3"
%PY% -c "%REVISAR%" >nul 2>nul || goto sin_python

echo [2/4] Creando el entorno...
%PY% -m venv .venv || goto error

echo [3/4] Descargando las piezas. Puede tardar unos minutos...
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt || goto error

echo [4/4] Creando el acceso directo...
powershell -NoProfile -ExecutionPolicy Bypass -File crear-acceso.ps1 || goto error

echo.
echo Instalado. Abre "Overlay BedWars" desde el escritorio.
pause
exit /b 0

:sin_python
echo.
echo Falta Python 3.12 o mas nuevo. Descargalo de https://www.python.org/downloads/
echo Al instalarlo, marca "Add python.exe to PATH". Despues abre este archivo otra vez.
pause
exit /b 1

:error
echo.
echo Algo fallo. El motivo esta en el mensaje de arriba.
echo Si el overlay esta abierto, cierralo y prueba otra vez.
pause
exit /b 1
