# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('box_stitch.ico', '.'), 
        ('box_stitch.png', '.'), 
        ('settings_icon.png', '.'),
        ('flags/*.png', 'flags/'),
        ('layer_panel_icons/*.png', 'layer_panel_icons/'),
        ('guide_images/levels_masks/*.png', 'guide_images/levels_masks/'),
        ('mp4', 'mp4'),
        ('samples/*.json', 'samples/'),
        ('samples/library', 'samples/library'),  # the Samples page library
        ('sounds/*.wav', 'sounds/')
    ],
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
    name='main',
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
    icon=['box_stitch.ico'],
)
