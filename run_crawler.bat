@echo off
chcp 65001 >nul
title GenesCloud WebCrawler

cd /d "%~dp0"

echo ========================================
echo   GenesCloud WebCrawler
echo   Current directory: %cd%
echo ========================================
echo.

if not exist "config.json" (
    echo [ERROR] config.json not found.
    echo Copy config.example.json to config.json and update your token.
    pause
    exit /b
)

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found. Install Python and add it to PATH.
    pause
    exit /b
)

echo [INFO] Starting crawler. Completed files will be skipped automatically.
echo [INFO] If you see HTTP 401 or 403, update config.json or GENESCLOUD_AUTHORIZATION.
echo.
python crawler.py

echo.
echo ========================================
echo   Finished.
echo ========================================
pause
