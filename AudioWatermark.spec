# SPDX-License-Identifier: GPL-3.0-or-later
from PyInstaller.utils.hooks import collect_data_files
# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['wm_gui_new.py'],
    pathex=[],
    binaries=[],
    datas=collect_data_files("tkinterdnd2"),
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
    [],
    exclude_binaries=True,
    name='AudioWatermark',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='AudioWatermark',
)
