@echo off
rem Controle des commandes administrateur en LECTURE SEULE (aucune modification du systeme).
rem Usage : double-clic (mode rapide, ~2 min)  ou  run_admin_checks.bat --complet  (~30 min, inclut sfc et DISM)
cd /d "%~dp0.."
net session >nul 2>&1
if errorlevel 1 (
    echo Demande des droits administrateur...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs"
    exit /b
)
chcp 65001 >nul
".venv\Scripts\python.exe" tests\admin_checks.py %*
echo.
pause
