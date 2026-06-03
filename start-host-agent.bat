@echo off
REM StealthO Host Agent — Windows Host Command Executor
REM Run this to allow the MCP container to execute real commands on this machine
REM
REM Usage:
REM   start-host-agent.bat              # Port 8912
REM   start-host-agent.bat 9999         # Custom port
REM   start-host-agent.bat 8912 debug   # Debug logging

setlocal enabledelayedexpansion

set PORT=%1
if "%PORT%"=="" set PORT=8912

set LOG_LEVEL=%2
if "%LOG_LEVEL%"=="" set LOG_LEVEL=INFO

echo ===============================================================================
echo   StealthO Host Agent v0.1.0
echo   Port: %PORT%  |  Log Level: %LOG_LEVEL%
echo ===============================================================================
echo.

REM Check if Python is available
where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Python not found. Make sure Python is installed and in PATH.
    pause
    exit /b 1
)

REM Get the directory of this script
set SCRIPT_DIR=%~dp0

REM Install requirements if needed
echo [*] Checking dependencies...
python -c "import fastapi, uvicorn, httpx" 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [*] Installing dependencies...
    pip install -r "%SCRIPT_DIR%host-agent\requirements.txt"
    if %ERRORLEVEL% NEQ 0 (
        echo ERROR: Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo [*] Starting Host Agent on port %PORT%...
echo [*] Press Ctrl+C to stop.
echo.
python "%SCRIPT_DIR%host-agent\host_agent.py" --port %PORT% --log-level %LOG_LEVEL%

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: Host Agent exited with code %ERRORLEVEL%.
    pause
)