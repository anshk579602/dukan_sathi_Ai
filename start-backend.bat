@echo off
setlocal
cd /d "%~dp0backend"
set "PYTHONPATH=%~dp0backend;%~dp0backend\.venv\Lib\site-packages"
set "VIRTUAL_ENV=%~dp0backend\.venv"

set "PY_EXE=%~dp0backend\.venv\Scripts\python.exe"
"%PY_EXE%" -c "import uvicorn" >nul 2>&1
if errorlevel 1 (
  for /f "usebackq tokens=1,* delims==" %%A in ("%~dp0backend\.venv\pyvenv.cfg") do (
    if /i "%%~A"=="home " set "PY_HOME=%%~B"
    if /i "%%~A"=="home" set "PY_HOME=%%~B"
  )
)
if defined PY_HOME (
  for /f "tokens=* delims= " %%H in ("%PY_HOME%") do set "PY_EXE=%%H\python.exe"
)
if not exist "%PY_EXE%" set "PY_EXE=python"

"%PY_EXE%" -m alembic upgrade head
"%PY_EXE%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
