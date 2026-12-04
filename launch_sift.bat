@echo off
setlocal
cd /d "%~dp0"

set "PY=agent\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Creating Python virtual environment...
    python -m venv agent\.venv || goto :err
    "%PY%" -m pip install -r agent\requirements.txt -r agent\requirements-desktop.txt || goto :err
)

"%PY%" -c "import webview" 2>nul
if errorlevel 1 (
    echo Installing desktop GUI dependency pywebview...
    "%PY%" -m pip install -r agent\requirements-desktop.txt || goto :err
)

"%PY%" -c "from pathlib import Path; d=Path('web/dist/index.html'); src=[Path('web/App.jsx'),Path('web/App.css')]; raise SystemExit(0 if d.exists() and all(d.stat().st_mtime >= s.stat().st_mtime for s in src if s.exists()) else 1)"
if errorlevel 1 (
    echo Building React frontend...
    pushd web
    if not exist "node_modules" call npm ci || goto :err
    call npm run build || goto :err
    popd
)

echo Launching Sift desktop window...
"%PY%" agent\desktop.py
exit /b %errorlevel%

:err
echo Sift launcher failed. Check Python and Node.js installation.
pause
exit /b 1
