@echo off
rem ============================================================================
rem  Compilation de Windows Command Center -> dist\Windows Command Center.exe
rem  Usage : build.bat            (tests + compilation + autotest de l'EXE)
rem          build.bat --notests  (compilation sans lancer les tests)
rem ============================================================================
setlocal
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
if not exist "%PY%" (
    echo [ERREUR] Environnement .venv introuvable. Creez-le avec :
    echo    py -3.12 -m venv .venv
    echo    .venv\Scripts\pip install -r requirements.txt
    exit /b 1
)

if /i not "%~1"=="--notests" (
    echo === 1/5 Tests ===
    "%PY%" -m pytest -q
    if errorlevel 1 (
        echo [ERREUR] Des tests echouent : compilation annulee.
        exit /b 1
    )
)

echo === 2/5 Validation du catalogue ===
"%PY%" -m src.catalog >nul
if errorlevel 1 (
    echo [ERREUR] Catalogue invalide : lancez  %PY% -m src.catalog  pour le detail.
    exit /b 1
)

echo === 3/5 Icone et informations de version ===
"%PY%" tools\make_icon.py || exit /b 1
"%PY%" tools\make_version_info.py || exit /b 1

echo === 4/5 Compilation PyInstaller ===
if exist "dist\Windows Command Center.exe" del /q "dist\Windows Command Center.exe"
"%PY%" -m PyInstaller --noconfirm --clean --log-level WARN WindowsCommandCenter.spec
if errorlevel 1 (
    echo [ERREUR] La compilation a echoue.
    exit /b 1
)

echo === 5/5 Autotest de l'EXE ===
start "" /wait "dist\Windows Command Center.exe" --self-test
if errorlevel 1 (
    echo [ERREUR] L'autotest de l'EXE a echoue : voir dist\logs\selftest.txt
    exit /b 1
)
type "dist\logs\selftest.txt"
echo.
echo Termine : dist\Windows Command Center.exe
endlocal
