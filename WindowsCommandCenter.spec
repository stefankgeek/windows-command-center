# -*- mode: python ; coding: utf-8 -*-
# Spécification PyInstaller : EXE unique, sans console, catalogue et icône intégrés.
# Utilisation : build.bat (ou : pyinstaller --noconfirm --clean WindowsCommandCenter.spec)

# Modules Qt / Python inutiles exclus pour réduire la taille de l'EXE.
EXCLUDES = [
    "tkinter", "unittest", "pydoc", "pytest", "pytestqt", "_pytest", "coverage",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel",
    "PySide6.QtWebSockets", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtQml", "PySide6.QtQuick",
    "PySide6.QtQuickWidgets", "PySide6.QtQuick3D", "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSvgWidgets", "PySide6.QtTextToSpeech",
    "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtStateMachine", "PySide6.QtHttpServer",
    "PySide6.QtSpatialAudio", "PySide6.QtNetworkAuth", "PySide6.QtXml", "PySide6.QtConcurrent",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    datas=[("data", "data"), ("icons/app.ico", "icons"), ("icons/app.png", "icons")],
    hiddenimports=[],
    excludes=EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Windows Command Center",
    icon="icons/app.ico",
    version="build/file_version_info.txt",
    console=False,
    debug=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
)
