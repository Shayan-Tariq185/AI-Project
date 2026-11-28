@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  py -3.14 -m venv .venv
  if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m ensurepip --upgrade
  if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements-models.txt
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m modelling.historical_experiments
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m modelling.historical_experiments --verify
exit /b %errorlevel%
