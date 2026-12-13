@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if exist .venv\Scripts\python.exe goto ready
py -3 -m venv .venv || goto failed
:ready
set "PY=.venv\Scripts\python.exe"
if exist .venv\base-ready goto voice
"%PY%" -m pip install -r requirements.txt || goto failed
echo ok > .venv\base-ready
:voice
if /I "%~1"=="text" goto fallback
if exist .venv\speech-ready goto model
"%PY%" -m pip install -r speech.txt || goto fallback
echo ok > .venv\speech-ready
:model
"%PY%" -m voice.speech || goto fallback
goto run
:fallback
set "ECHO_TEXT_ONLY=1"
echo Tryb tekstowy. Mikrofon jest wylaczony.
:run
echo Po komunikacie Uvicorn running otworz http://127.0.0.1:8011
"%PY%" -m uvicorn voice.app:app --host 127.0.0.1 --port 8011 --no-access-log || goto failed
exit /b 0
:failed
echo Sprawdz komunikat powyzej i START_PL.md
pause
exit /b 1
