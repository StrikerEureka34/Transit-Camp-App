@echo off
REM ============================================================================
REM  Military Transit Camp Management System - Launch Script
REM  Double-click this file to start the application.
REM ============================================================================
title Transit Camp Management System
color 0A
echo.
echo  ============================================================
echo   MILITARY TRANSIT CAMP MANAGEMENT SYSTEM
echo  ============================================================
echo.

REM ── Check that setup has been run ──────────────────────────────────────────
if not exist "venv\Scripts\python.exe" (
    echo  ERROR: Setup has not been run yet.
    echo.
    echo  Please double-click  setup.bat  first, then try again.
    echo.
    pause
    exit /b 1
)

echo  Starting application...
echo  (Close this window or press Ctrl+C to stop the app)
echo.

REM Call the venv Python directly: activate.bat breaks if this folder is moved.
venv\Scripts\python.exe -m app.main

if errorlevel 1 (
    echo.
    echo  ============================================================
    echo   The application exited with an error.
    echo  ============================================================
    echo.
    echo  Common fixes:
    echo    - Run setup.bat again to re-install dependencies
    echo    - See TROUBLESHOOTING.md for more help
    echo.
    pause
)
