@echo off
rem Lance Windows Command Center en mode developpement (environnement .venv)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Environnement .venv introuvable. Creez-le avec :
    echo   py -3.12 -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)
".venv\Scripts\python.exe" main.py %*
