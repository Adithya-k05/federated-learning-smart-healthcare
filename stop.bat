@echo off
SETLOCAL EnableDelayedExpansion
TITLE Stop - Cloud-Based Federated Learning for Smart Healthcare

echo ============================================================================
echo   STOPPING CLOUD-BASED FEDERATED LEARNING FOR SMART HEALTHCARE
echo ============================================================================
echo.

cd /d "%~dp0"

set PYTHON_CMD=python
if exist ".venv\Scripts\python.exe" (
    set PYTHON_CMD="%~dp0.venv\Scripts\python.exe"
)

echo [1/3] Stopping simulated Hospital Flower client processes (Ports 9091-9094)...
%PYTHON_CMD% fl_engine\client_manager.py stop-all >nul 2>&1

for %%p in (9091 9092 9093 9094) do (
    for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%%p " ^| findstr "LISTENING"') do (
        if not "%%a"=="0" (
            taskkill /F /PID %%a >nul 2>&1
        )
    )
)
echo       Hospital client processes stopped.

echo [2/3] Stopping Backend Server on port 8081...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8081 " ^| findstr "LISTENING"') do (
    if not "%%a"=="0" (
        taskkill /F /PID %%a >nul 2>&1
    )
)
echo       Backend server stopped.

echo [3/3] Checking Docker Compose services...
docker info >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    docker compose down >nul 2>&1
)

echo.
echo ============================================================================
echo   ALL APPLICATION PROCESSES STOPPED CLEANLY.
echo ============================================================================
ENDLOCAL
exit /b 0

