@echo off
cd /d "%~dp0"
if exist .runtime\venv\Scripts\python.exe (
  .runtime\venv\Scripts\python.exe sandboxes\activities\rap\game.py
) else (
  python sandboxes\activities\rap\game.py
)
if errorlevel 1 pause
