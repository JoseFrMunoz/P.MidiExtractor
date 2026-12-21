# -*- mode: python ; coding: utf-8 -*-
# Empaquetado con PyInstaller:  pyinstaller P.MidiExtractor.spec
# Resultado: dist/P.MidiExtractor.exe (un solo archivo, sin consola).

datos = [
    ("interfaz/estilos.qss", "interfaz"),
    ("interfaz/check.svg", "interfaz"),
    ("interfaz/icono.ico", "interfaz"),
    ("interfaz/fuentes/*.ttf", "interfaz/fuentes"),
    ("interfaz/fuentes/LICENCIAS.txt", "interfaz/fuentes"),
]

# Partes de Qt que no usamos: el .exe pesa bastante menos sin ellas.
excluir = [
    "tkinter",
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
    "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtOpenGL", "PySide6.QtSql", "PySide6.QtTest",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datos,
    hiddenimports=[],
    excludes=excluir,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="P.MidiExtractor",
    console=False,
    icon="interfaz/icono.ico",
    upx=False,
    debug=False,
)
