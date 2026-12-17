@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "STUDY_MODE=demo"
set "DATABASE_URL="
set "STUDY_DB="
set "SMTP_HOST="
set "ADMIN_PASSWORD="
set "STUDY_SECRET="
set "EXPERT_A="
set "EXPERT_B="
set "PYTHONPATH="
if exist ".venv\Scripts\python.exe" goto env
if not exist "..\..\work\web\brython" goto install
if not exist "..\..\work\lib\statsmodels" goto install
for /f "delims=" %%i in ('powershell -NoProfile -Command "$n=(Get-Command node -ErrorAction SilentlyContinue).Source; if($n){$p=Join-Path (Split-Path (Split-Path (Split-Path $n))) 'python\python.exe'; if(Test-Path $p){$p}}"') do set "STUDY_PY=%%i"
if not defined STUDY_PY goto install
set "PYTHONPATH=%cd%\..\..\work\web;%cd%\..\..\work\lib"
goto run
:install
py -3.12 -m venv .venv || goto error
:env
set "STUDY_PY=%cd%\.venv\Scripts\python.exe"
"%STUDY_PY%" -m pip install -r requirements.txt || goto error
:run
"%STUDY_PY%" -c "import socket; s=socket.socket(); s.bind(('127.0.0.1',8138)); s.close()" 2>nul || goto used
start "" "http://127.0.0.1:8138"
"%STUDY_PY%" app.py
goto error
:used
echo Port 8138 is already in use. Check http://127.0.0.1:8138
:error
pause
