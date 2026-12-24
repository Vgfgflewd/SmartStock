@echo off
setlocal
cd /d "%~dp0"
title SmartStock

if not exist ".env" (
    echo ERROR: .env file not found.
    echo Create .env and set DATABASE_URL for PostgreSQL.
    pause
    exit /b 1
)

if not exist "venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    py -3 -m venv venv
    if errorlevel 1 (
        echo ERROR: Could not create virtual environment. Check Python installation.
        pause
        exit /b 1
    )
)

if not exist "venv\Scripts\flask.exe" (
    echo Installing Python dependencies...
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Dependency installation failed.
        pause
        exit /b 1
    )
)

echo Starting SmartStock...
"venv\Scripts\python.exe" app.py
if errorlevel 1 (
    echo.
    echo SmartStock stopped with an error.
    echo Check that PostgreSQL service is running and .env has the correct password.
)
pause
