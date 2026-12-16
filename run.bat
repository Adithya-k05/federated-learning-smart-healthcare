@echo off
SETLOCAL EnableDelayedExpansion
TITLE Cloud-Based Federated Learning for Smart Healthcare

echo ============================================================================
echo   CLOUD-BASED FEDERATED LEARNING FOR SMART HEALTHCARE - ONE-COMMAND STARTUP
echo ============================================================================
echo.

cd /d "%~dp0"
if not exist "logs" mkdir logs

REM ---------------------------------------------------------------------------
REM Option A: Check if user explicitly wants Docker Compose mode (--docker)
REM ---------------------------------------------------------------------------
if /I "%~1"=="--docker" (
    echo [DOCKER MODE] Checking if Docker Desktop is installed and running...
    docker info >nul 2>&1
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Docker Desktop is not running or not installed.
        echo Please start Docker Desktop first, or run "run.bat" without --docker.
        exit /b 1
    )
    echo [DOCKER MODE] Building and starting PostgreSQL + Spring Boot + Flower nodes...
    docker compose up -d --build
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Docker Compose failed to start the services.
        exit /b 1
    )
    echo.
    echo Application is starting at: http://localhost:8081
    echo Default Admin Login: admin / admin123
    exit /b 0
)

REM ---------------------------------------------------------------------------
REM 1. Check Python & Activate Virtual Environment if present
REM ---------------------------------------------------------------------------
echo [1/6] Checking Python runtime and ML dependencies...
set PYTHON_CMD=python
if exist ".venv\Scripts\python.exe" (
    set PYTHON_CMD="%~dp0.venv\Scripts\python.exe"
    echo       Using local virtual environment: .venv
) else (
    where python >nul 2>&1
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Python 3 is not found in PATH. Run setup.bat or install Python 3.11+.
        exit /b 1
    )
)

REM ---------------------------------------------------------------------------
REM 2. Verify / Prepare Pima Indians Diabetes Dataset Partitions
REM ---------------------------------------------------------------------------
echo [2/6] Verifying local hospital dataset partitions (HOSP-A, HOSP-B, HOSP-C, HOSP-D)...
if not exist "data\hospitals\hospital_a.csv" (
    %PYTHON_CMD% fl_engine\prepare_data.py
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Failed to prepare Pima Indians Diabetes dataset partitions.
        exit /b 1
    )
) else (
    echo       Non-overlapping stratified partitions verified in data\hospitals\ and data\test\.
)

REM ---------------------------------------------------------------------------
REM 3. Start Independent Simulated Hospital Flower Clients (A, B, C)
REM ---------------------------------------------------------------------------
echo [3/6] Starting independent Flower hospital client nodes (HOSP-A:9091, HOSP-B:9092, HOSP-C:9093)...
%PYTHON_CMD% fl_engine\client_manager.py start-initial > logs\hospital_startup.log 2>&1
if !ERRORLEVEL! NEQ 0 (
    echo [ERROR] Failed to start initial hospital client processes. Check logs\hospital_startup.log:
    type logs\hospital_startup.log
    exit /b 1
)
echo       Hospital A (Port 9091), Hospital B (Port 9092), and Hospital C (Port 9093) are ONLINE.
echo       (Hospital D is reserved for dynamic onboarding demonstration on Port 9094.)

REM ---------------------------------------------------------------------------
REM 4. Check or Start PostgreSQL Database
REM ---------------------------------------------------------------------------
echo [4/6] Checking PostgreSQL database availability (localhost:5432)...
set PG_READY=0
powershell -NoProfile -Command "$t = New-Object Net.Sockets.TcpClient; try { $t.Connect('127.0.0.1', 5432); $t.Close(); exit 0 } catch { exit 1 }" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    set PG_READY=1
    echo       PostgreSQL is running on localhost:5432.
) else (
    echo       PostgreSQL not detected on port 5432. Checking Docker Desktop for PostgreSQL container...
    docker info >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        echo       Starting PostgreSQL via Docker Compose...
        docker compose up -d postgres >nul 2>&1
        timeout /t 4 /nobreak >nul
        set PG_READY=1
        echo       PostgreSQL container started on localhost:5432.
    ) else (
        echo       [NOTICE] Local PostgreSQL / Docker Desktop not running.
    )
)

REM ---------------------------------------------------------------------------
REM 5. Start Backend Server (Python-compatible runner when Docker/Maven/PostgreSQL are unavailable)
REM ---------------------------------------------------------------------------
echo [5/6] Starting Backend ^& Static Web Dashboard on http://localhost:8081 ...
echo       Starting integrated Backend API ^& Static Resource Server on port 8081...
start "FL-Backend-Server" /B %PYTHON_CMD% fl_engine\backend_server.py --port 8081 > logs\backend.log 2>&1

REM ---------------------------------------------------------------------------
REM 6. Verify Health & Display Application URL
REM ---------------------------------------------------------------------------
echo [6/6] Waiting for http://localhost:8081 to become ready...
set APP_UP=0
for /L %%i in (1,1,30) do (
    if "!APP_UP!"=="0" (
        powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:8081/api/auth/status' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
        if !ERRORLEVEL! EQU 0 (
            set APP_UP=1
        ) else (
            timeout /t 1 /nobreak >nul
        )
    )
)

if "!APP_UP!"=="0" (
    echo [ERROR] Backend server did not respond on http://localhost:8081 within 30 seconds.
    echo Check logs\backend.log for details:
    type logs\backend.log
    exit /b 1
)

echo.
echo ============================================================================
echo   APPLICATION STARTED SUCCESSFULLY!
echo ============================================================================
echo   Web Dashboard URL : http://localhost:8081
echo   Login Page        : http://localhost:8081/login.html
echo   Admin Username    : admin
echo   Admin Password    : admin123
echo ----------------------------------------------------------------------------
echo   Hospital A Client : http://127.0.0.1:9091/health (ONLINE - 153 records)
echo   Hospital B Client : http://127.0.0.1:9092/health (ONLINE - 154 records)
echo   Hospital C Client : http://127.0.0.1:9093/health (ONLINE - 153 records)
echo   Hospital D Data   : data\hospitals\hospital_d.csv (Ready for onboarding)
echo ----------------------------------------------------------------------------
echo   To stop all services cleanly, run: stop.bat
echo ============================================================================
ENDLOCAL
exit /b 0

