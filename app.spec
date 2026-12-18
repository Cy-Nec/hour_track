# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
<<<<<<< HEAD
    datas=[('db\\base_script.sql', 'db'), ('resources', 'resources'), ('themes', 'themes'), ('settings', 'settings')],
    hiddenimports=['PyQt6', 'PyQt6.QtWidgets', 'PyQt6.QtCore', 'PyQt6.QtGui'],
=======
    datas=[
        ('resources', 'resources'),
        ('services', 'services'),
        ('settings', 'settings'),
        ('themes', 'themes'),
        ('ui', 'ui'),
        ('calendar_helper.py', '.'),
        # Скрипт инициализации БД — часть программы, а не пользовательские данные
        ('db/base_script.sql', 'db'),
    ],
    hiddenimports=[],
>>>>>>> 6710422 (feat: разнести окна по модулям, выбор БД — в config.ini)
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
    name='app',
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
