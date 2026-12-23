@echo off
rem ============================================================
rem  Office Hours - one-click local demo
rem  Starts the portal at http://127.0.0.1:8000/
rem  First run bootstraps a virtual environment automatically.
rem ============================================================
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo First run: creating virtual environment...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if not exist "%PY%" (
    echo Could not create a virtual environment. Install Python 3.11+ and retry.
    pause
    exit /b 1
  )
  "%PY%" -m pip install --quiet --disable-pip-version-check -r requirements.txt
)

if not exist .env (
  echo Created .env from the template. Fill in the values and double-click again.
  copy /y .env.example .env >nul
  notepad .env
  pause
  exit /b 1
)

echo Applying database migrations...
"%PY%" manage.py migrate --noinput

echo Starting background mail capture (checks the mailbox every 2 minutes)...
start "Office Hours mail capture" /min cmd /c ""%PY%" -u manage.py poll_gmail --watch --interval 120"

echo Starting Office Hours on http://127.0.0.1:8000/  (Ctrl+C to stop)
start "" http://127.0.0.1:8000/
"%PY%" manage.py runserver 127.0.0.1:8000

pause
