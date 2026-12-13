# -*- mode: python ; coding: utf-8 -*-
# KaraokeMax Pro - Remove.exe  (built from uninstall.py)
# Build:  py -3.12 -m PyInstaller --clean --noconfirm uninstall.spec
# Put uninstall.py, this spec and img\icon.ico in the same folder.
# Output: dist\Remove.exe (single file, no console).
# icon.ico / logo.png are NOT bundled: the program reads them from the img\
# folder next to it at runtime, so keep img\ in the zip.

EXCLUDES = [
    'tkinter', 'unittest', 'pydoc', 'numpy', 'scipy', 'PIL', 'matplotlib',
    'PyQt6.QtNetwork', 'PyQt6.QtMultimedia', 'PyQt6.QtWebEngineCore',
    'PyQt6.QtWebEngineWidgets', 'PyQt6.QtQml', 'PyQt6.QtQuick',
    'PyQt6.QtSql', 'PyQt6.QtSvg', 'PyQt6.QtPdf', 'PyQt6.QtOpenGL',
    'PyQt6.QtBluetooth', 'PyQt6.QtPositioning', 'PyQt6.QtSerialPort',
]

a = Analysis(
    ['uninstall.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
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
    name='Remove',
    icon='img\\icon.ico',
    console=False,
    debug=False,
    strip=False,
    upx=False,            # UPX causes antivirus false positives
    uac_admin=False,      # the program elevates itself (relaunch_as_admin)
    runtime_tmpdir=None,
    bootloader_ignore_signals=False,
)
