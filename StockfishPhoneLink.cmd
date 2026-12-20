@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
  echo Dang cai dat lan dau ^(can Python da cai va Internet^)...
  python bootstrap.py
  if errorlevel 1 (
    echo.
    echo Cai dat that bai. Hay cai Python 3.11+ va thu lai.
    pause
    exit /b 1
  )
)

start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app.py"
