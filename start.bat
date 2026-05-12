@echo off
REM JobPilot · Windows 一键启动脚本

setlocal enabledelayedexpansion
set REPO_DIR=%~dp0
set BACKEND_DIR=%REPO_DIR%backend
set FRONTEND_DIR=%REPO_DIR%frontend
set VENV_DIR=%BACKEND_DIR%\.venv
if "%JOBPILOT_PORT%"=="" set JOBPILOT_PORT=8000
if "%JOBPILOT_FRONTEND_PORT%"=="" set JOBPILOT_FRONTEND_PORT=5173

if not exist "%VENV_DIR%" (
  echo [JobPilot] First run: creating venv %VENV_DIR%
  python -m venv "%VENV_DIR%"
)
call "%VENV_DIR%\Scripts\activate.bat"

if not exist "%VENV_DIR%\.deps_installed" (
  echo [JobPilot] Installing dependencies...
  pip install --upgrade pip
  pip install -r "%BACKEND_DIR%\requirements.txt"
  type nul > "%VENV_DIR%\.deps_installed"
)

echo [JobPilot] Starting backend :%JOBPILOT_PORT% ...
start "JobPilot Backend" cmd /k "cd /d %BACKEND_DIR% && uvicorn main:app --host 0.0.0.0 --port %JOBPILOT_PORT% --reload"

timeout /t 2 /nobreak > nul

echo [JobPilot] Starting frontend :%JOBPILOT_FRONTEND_PORT% ...
start "JobPilot Frontend" cmd /k "cd /d %FRONTEND_DIR% && python -m http.server %JOBPILOT_FRONTEND_PORT% --bind 127.0.0.1"

timeout /t 2 /nobreak > nul

set URL=http://localhost:%JOBPILOT_FRONTEND_PORT%/index.html?mock=0^&api=http://localhost:%JOBPILOT_PORT%/api/v1
echo.
echo ================================================================
echo [JobPilot] Started:
echo   Backend  : http://localhost:%JOBPILOT_PORT%  (docs: /docs)
echo   Frontend : http://localhost:%JOBPILOT_FRONTEND_PORT%/index.html
echo   Demo URL : %URL%
echo ================================================================
echo.

start "" "%URL%"

echo Backend / Frontend started in two new windows. Close them to stop.
endlocal
