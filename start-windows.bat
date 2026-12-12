@echo off
REM ============================================================
REM  AGRI INTELLIGENCE - one-click local launcher for Windows
REM  Double-click this file. It checks prerequisites, installs
REM  dependencies (first run only) and opens two server windows.
REM ============================================================
setlocal
cd /d "%~dp0"

echo.
echo === Checking prerequisites ===
where node >nul 2>nul
if errorlevel 1 goto :no_node
REM Find Python: prefer "python", fall back to the Windows "py" launcher.
set "PY="
python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY ( py -3 -c "import sys" >nul 2>nul && set "PY=py -3" )
if not defined PY goto :no_python

for /f "delims=" %%v in ('node -v') do echo Node   %%v
%PY% --version

REM Vite 8 needs Node 20.19+ or 22.12+
node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=12)||(a===20&&b>=19)?0:1)"
if errorlevel 1 goto :old_node

%PY% -c "import sys;sys.exit(0 if sys.version_info>=(3,12) else 1)"
if errorlevel 1 goto :old_python

echo.
echo === Backend setup ===
if not exist "backend\.venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  %PY% -m venv backend\.venv
  if errorlevel 1 goto :fail
)
"backend\.venv\Scripts\python.exe" -m pip install --upgrade pip >nul
echo Installing Python packages - the first time this downloads about 150 MB and takes a few minutes...
"backend\.venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 goto :fail
REM Windows Smart App Control can block SQLAlchemy's optional compiled speed-ups (*.pyd).
REM SQLAlchemy ships pure-Python versions of the same modules, so remove the compiled ones.
del /s /q "backend\.venv\Lib\site-packages\sqlalchemy\*.pyd" >nul 2>nul
echo Checking that the backend can start...
pushd backend
".venv\Scripts\python.exe" check_install.py
if errorlevel 1 ( popd & goto :fail )
popd
if not exist "backend\.env" copy "backend\.env.example" "backend\.env" >nul

echo.
echo === Frontend setup ===
if not exist "frontend\.env.local" copy "frontend\.env.example" "frontend\.env.local" >nul
pushd frontend
echo Installing / updating npm packages - this takes a minute the first time...
call npm install --no-save --no-audit --no-fund
if errorlevel 1 ( popd & goto :fail )
popd

echo.
echo === Stopping any old copy still running on ports 5173 / 8000 ===
powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -LocalPort 5173,8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { $p = Get-Process -Id $_ -ErrorAction SilentlyContinue; if ($p) { Write-Host ('Stopping old ' + $p.ProcessName + ' (PID ' + $p.Id + ')'); Stop-Process -Id $p.Id -Force } }"
timeout /t 2 /nobreak >nul

echo === Starting servers (two new windows will open - keep them open) ===
start "AGRI INTELLIGENCE - API :8000" /d "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "AGRI INTELLIGENCE - WEB :5173" /d "%~dp0frontend" cmd /k "npm run dev"

echo Waiting for the backend to answer (up to 2 minutes)...
set /a TRIES=0
:wait_api
set /a TRIES+=1
curl -s -o nul http://127.0.0.1:8000/api/v1/health && goto :api_ok
if %TRIES% GEQ 60 goto :api_down
timeout /t 2 /nobreak >nul
goto :wait_api
:api_down
echo.
echo WARNING: the backend did not answer on port 8000.
echo          Look at the window "AGRI INTELLIGENCE - API :8000" for the error and send it to Claude.
echo          If it says the port is in use, close other programs using port 8000 and run this file again.
goto :open
:api_ok
echo Backend is running.
:open
timeout /t 3 /nobreak >nul
start "" http://localhost:5173
echo.
echo AGRI INTELLIGENCE version 2.1.0 - the sidebar shows v2.0.2 at the bottom.
echo Running from: %~dp0
echo App:     http://localhost:5173
echo API:     http://localhost:8000/api/v1/health
echo API docs http://localhost:8000/docs
echo.
echo To stop: close the two server windows.
pause
exit /b 0

:no_node
echo ERROR: Node.js is not installed or not on PATH. Install the LTS version from https://nodejs.org and re-run.
goto :end
:no_python
echo ERROR: Python was not found (tried "python" and "py").
echo        Install Python 3.12 from https://www.python.org/downloads/windows/
echo        IMPORTANT: on the first installer screen tick "Add python.exe to PATH".
echo        Then CLOSE this window and double-click start-windows.bat again.
goto :end
:old_node
echo ERROR: Your Node.js is too old. Vite needs Node 20.19+ or 22.12+. Install the current LTS from https://nodejs.org
goto :end
:old_python
echo ERROR: Python 3.12 or newer is required (the analysis libraries have no Windows packages for older versions).
echo        Install Python 3.13 from https://www.python.org/downloads/windows/ and tick "Add python.exe to PATH".
echo        Then delete the folder backend\.venv and run this file again.
goto :end
:fail
echo.
echo ERROR: a setup step failed - see the messages above. Copy them into the chat with Claude.
:end
echo.
pause
exit /b 1
