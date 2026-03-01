@echo off
REM ============================================================================
REM  Military Transit Camp Management System - One-Click Setup
REM  This script installs all dependencies and prepares the application.
REM  Requires: Python 3.10+ and internet access (first time only).
REM ============================================================================
title Transit Camp Setup
color 0A
echo.
echo  ============================================================
echo   MILITARY TRANSIT CAMP MANAGEMENT SYSTEM - SETUP
echo  ============================================================
echo.

REM ── Check Python ────────────────────────────────────────────────────────────
echo [1/5] Checking Python installation...
set PYTHON_CMD=python
%PYTHON_CMD% --version >nul 2>&1
if errorlevel 1 (
    REM Try the Windows Python launcher as fallback
    set PYTHON_CMD=py -3
    py -3 --version >nul 2>&1
    if errorlevel 1 (
        echo.
        echo  ERROR: Python is not installed or not in PATH.
        echo.
        echo  HOW TO FIX:
        echo    1. Go to  https://www.python.org/downloads/
        echo    2. Download Python 3.10 or newer
        echo    3. Run the installer
        echo    4. IMPORTANT: Tick the checkbox "Add Python to PATH"
        echo    5. Restart your computer
        echo    6. Double-click setup.bat again
        echo.
        pause
        exit /b 1
    )
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo         Found Python %PYVER%
echo.

REM ── Create virtual environment ──────────────────────────────────────────────
echo [2/5] Creating virtual environment...
if not exist "venv" (
    %PYTHON_CMD% -m venv venv
    if errorlevel 1 (
        echo  ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo         Virtual environment created.
) else (
    echo         Virtual environment already exists.
)
echo.

REM ── Activate and install dependencies ───────────────────────────────────────
echo [3/5] Installing dependencies (this may take a few minutes)...
call venv\Scripts\activate.bat

pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo  ERROR: Failed to install some dependencies.
    echo  Please check your internet connection and try again.
    echo  You can also try: venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)
echo.

REM ── Verify critical packages ────────────────────────────────────────────────
echo [4/5] Verifying critical packages...

python -c "import customtkinter; print('  customtkinter:', customtkinter.__version__)" 2>nul
if errorlevel 1 echo  WARNING: customtkinter not found

python -c "import cv2; print('  opencv:', cv2.__version__)" 2>nul
if errorlevel 1 echo  WARNING: opencv-python not found

python -c "import qrcode; print('  qrcode: OK')" 2>nul
if errorlevel 1 echo  WARNING: qrcode not found

python -c "import cryptography; print('  cryptography: OK')" 2>nul
if errorlevel 1 echo  WARNING: cryptography not found

python -c "from pyzbar import pyzbar; print('  pyzbar: OK')" 2>nul
if errorlevel 1 (
    echo  NOTE: pyzbar not available - QR scanning will use OpenCV fallback.
    echo  To install: pip install pyzbar
    echo  You may also need Visual C++ Redistributable.
)
echo.

REM ── Create data directories ─────────────────────────────────────────────────
echo [5/5] Creating data directories...
if not exist "data" mkdir data
if not exist "data\backups" mkdir data\backups
if not exist "data\qr_codes" mkdir data\qr_codes
if not exist "data\exports" mkdir data\exports
echo         Data directories ready.
echo.

REM ── Done ────────────────────────────────────────────────────────────────────
echo  ============================================================
echo   SETUP COMPLETE!
echo  ============================================================
echo.
echo   To start the application, run:  run.bat
echo.
echo   Default login credentials:
echo     Username: admin
echo     Password: admin@123
echo.
echo   IMPORTANT: Change the default password after first login!
echo.
pause
