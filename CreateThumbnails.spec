# -*- mode: python ; coding: utf-8 -*-
import os
import shutil

ffmpeg_path = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
ffprobe_path = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'

icon_icns = 'assets/icon.icns' if os.path.isfile('assets/icon.icns') else None
icon_datas = [('assets/icon.png', 'assets')] if os.path.isfile('assets/icon.png') else []

# 仅使用 QtCore / QtGui / QtWidgets，排除用不到的 Qt 模块以大幅减小 .app 体积
UNUSED_QT_MODULES = [
    'PySide6.QtNetwork',
    'PySide6.QtDBus',
    'PySide6.QtQml',
    'PySide6.QtQuick',
    'PySide6.QtQuickWidgets',
    'PySide6.QtPdf',
    'PySide6.QtSvg',
    'PySide6.QtOpenGL',
    'PySide6.QtVirtualKeyboard',
    'PySide6.QtMultimedia',
    'PySide6.QtWebEngineCore',
    'PySide6.QtWebEngineWidgets',
    'PySide6.QtSql',
    'PySide6.QtXml',
    'PySide6.QtTest',
    'PySide6.QtPrintSupport',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[(ffmpeg_path, '.'), (ffprobe_path, '.')],
    datas=icon_datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=UNUSED_QT_MODULES,
    noarchive=False,
    optimize=0,
)

# 过滤掉由 QtGui hook 隐式带入的无用框架与插件（仅保留所需的 cocoa 平台、macOS 样式与 JPEG 图像插件；PNG 内置于 QtGui）
DROP_PATH_PATTERNS = (
    'QtPdf.framework',
    'QtQuick.framework',
    'QtQml.framework',
    'QtQmlModels.framework',
    'QtQmlMeta.framework',
    'QtQmlWorkerScript.framework',
    'QtVirtualKeyboard.framework',
    'QtVirtualKeyboardQml.framework',
    'QtNetwork.framework',
    'QtOpenGL.framework',
    'QtSvg.framework',
    'QtNetwork.abi3',
    'QtDBus.abi3',
    'plugins/tls/',
    'plugins/networkinformation/',
    'plugins/platforminputcontexts/',
    'plugins/iconengines/',
    'plugins/generic/',
    'plugins/imageformats/libqpdf',
    'plugins/imageformats/libqsvg',
    'plugins/imageformats/libqtiff',
    'plugins/imageformats/libqwebp',
    'plugins/imageformats/libqgif',
    'plugins/imageformats/libqicns',
    'plugins/imageformats/libqico',
    'plugins/imageformats/libqmacheif',
    'plugins/imageformats/libqmacjp2',
    'plugins/imageformats/libqtga',
    'plugins/imageformats/libqwbmp',
)


def _keep_entry(entry):
    dest = entry[0].replace('\\', '/')
    src = entry[1].replace('\\', '/') if len(entry) > 1 and entry[1] else ''
    return not any(p in dest or p in src for p in DROP_PATH_PATTERNS)


a.binaries = [b for b in a.binaries if _keep_entry(b)]
a.datas = [d for d in a.datas if _keep_entry(d)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='CreateThumbnails',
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
    name='CreateThumbnails',
)
app = BUNDLE(
    coll,
    name='Create Thumbnails.app',
    icon=icon_icns,
    bundle_identifier='com.createthumbnails.app',
    info_plist={
        'CFBundleName': 'Create Thumbnails',
        'CFBundleDisplayName': 'Create Thumbnails',
        'CFBundleShortVersionString': '3.0.0',
        'CFBundleVersion': '3.0.0',
        'NSHighResolutionCapable': True,
        'LSHasLocalizedDisplayName': True,
    },
)
