# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('D:/chessAI/Stockfish-PhoneLink/engine/stockfish', 'engine/stockfish'), ('D:/chessAI/Stockfish-PhoneLink/windows_ocr.ps1', '.'), ('D:/chessAI/Stockfish-PhoneLink/reference_opening.png', '.'), ('D:/chessAI/Stockfish-PhoneLink/reference_checkmate.png', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='StockfishPhoneLink',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
