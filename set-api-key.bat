@echo off
rem Save the data.gov.in API key into backend\.env and test the connection.
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run start-windows.bat once first, so the backend is installed.
  pause
  exit /b 1
)
"backend\.venv\Scripts\python.exe" backend\scripts\set_api_key.py %*
echo.
echo If the result above says CONNECTED, close the two AGRI INTELLIGENCE windows
echo and run start-windows.bat again, then press "Refresh now" on Data Sources.
pause
