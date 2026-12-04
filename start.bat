@echo off
rem Wichtel-Maschine starten (Windows). Einfach doppelklicken.
rem Optionen werden an run.py weitergereicht, z. B.:  start.bat --no-tunnel
setlocal
cd /d "%~dp0"
title Wichtel-Maschine

if not exist ".venv\Scripts\python.exe" (
    echo Erster Start: richte Python-Umgebung ein ...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 goto :error
)

echo Pruefe Abhaengigkeiten ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto :error

".venv\Scripts\python.exe" manage.py init
if errorlevel 1 goto :error

".venv\Scripts\python.exe" run.py %*
echo.
pause
goto :eof

:error
echo.
echo [!] Beim Start ist etwas schiefgelaufen. Siehe Meldungen oben.
echo     Ist Python 3.10 oder neuer installiert? https://www.python.org/downloads/
pause
exit /b 1
