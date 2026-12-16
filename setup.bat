@echo off
SETLOCAL EnableDelayedExpansion
TITLE First-Time Setup - Cloud-Based Federated Learning for Smart Healthcare

echo ============================================================================
echo   FIRST-TIME SETUP: Cloud-Based Federated Learning for Smart Healthcare
echo ============================================================================
echo.

cd /d "%~dp0"

REM 1. Check Python installation
echo [1/4] Checking Python 3 installation...
where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python 3 is not installed or not in PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/ and check "Add Python to PATH".
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo       Found %PY_VER%

REM 2. Create virtual environment and install dependencies
echo [2/4] Setting up Python virtual environment (.venv) and ML/Flower dependencies...
if not exist ".venv" (
    python -m venv .venv
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r fl_engine\requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Could not install all packages into .venv. Verify internet connection.
)

REM 3. Prepare Pima Indians Diabetes Dataset Partitions
echo [3/4] Partitioning authentic Pima Indians Diabetes Dataset (Hospitals A, B, C, D + Test Set)...
python fl_engine\prepare_data.py
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Dataset preparation failed!
    exit /b 1
)

REM 4. Copy .env.example to .env if not present
echo [4/4] Checking environment configuration...
if not exist ".env" (
    copy /Y ".env.example" ".env" >nul
    echo       Created .env from .env.example
)

echo.
echo ============================================================================
echo   SETUP COMPLETE! You can now start the entire system anytime by running:
echo       run.bat
echo ============================================================================
ENDLOCAL
exit /b 0
