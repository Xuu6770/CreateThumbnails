# -*- mode: python ; coding: utf-8 -*-
import shutil

ffmpeg_path = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
ffprobe_path = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[(ffmpeg_path, '.'), (ffprobe_path, '.')],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PIL'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Veetgem',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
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
    upx=True,
    upx_exclude=[],
    name='Veetgem',
)
app = BUNDLE(
    coll,
    name='Veetgem.app',
    icon=None,
    bundle_identifier='com.veetgem.app',
    info_plist={
        'CFBundleShortVersionString': '3.0',
        'CFBundleVersion': '3.0',
        'NSHighResolutionCapable': True,
    },
)
