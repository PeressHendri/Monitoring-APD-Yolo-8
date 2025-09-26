@echo off
echo ========================================
echo Network APD Monitoring Server
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)

REM Check if required files exist
if not exist "network_server.py" (
    echo ERROR: network_server.py not found
    echo Please ensure you're in the correct directory
    pause
    exit /b 1
)

if not exist "requirements_network.txt" (
    echo ERROR: requirements_network.txt not found
    echo Please ensure you're in the correct directory
    pause
    exit /b 1
)

echo Installing/updating dependencies...
pip install -r requirements_network.txt

if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    echo Please check your internet connection and try again
    pause
    exit /b 1
)

echo.
echo Starting Network APD Monitoring Server...
echo.
echo Press Ctrl+C to stop the server
echo.

REM Start the network server
python start_network_server.py

pause
