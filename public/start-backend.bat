@echo off
setlocal

REM Ensure UTF-8 mode for YAML/env file reading on Windows
set "PYTHONUTF8=1"

REM Resolve project root: this script lives in <project>\public\
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "PROJECT_ROOT=%%~fI"

set "HOST=127.0.0.1"
set "PORT=8080"
set "PY_EXE=%PROJECT_ROOT%\.venv\Scripts\python.exe"

cd /d "%PROJECT_ROOT%"

if /I "%~1"=="--check" goto :check

if not exist "%PY_EXE%" (
  echo [ERROR] Python venv not found: "%PY_EXE%"
  echo [HINT] Please create venv first:
  echo        py -3.11 -m venv .venv
  echo        .\.venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)

echo [INFO] Project root: %PROJECT_ROOT%
echo [INFO] Starting backend on http://%HOST%:%PORT%
echo [INFO] Press Ctrl+C to stop.
echo.

"%PY_EXE%" -m uvicorn main:app --host %HOST% --port %PORT%
set "EXIT_CODE=%ERRORLEVEL%"

echo.
echo [INFO] Backend exited with code %EXIT_CODE%.
pause
exit /b %EXIT_CODE%

:check
if exist "%PY_EXE%" (
  echo [OK] venv python found: "%PY_EXE%"
  exit /b 0
) else (
  echo [ERROR] venv python missing: "%PY_EXE%"
  exit /b 1
)

