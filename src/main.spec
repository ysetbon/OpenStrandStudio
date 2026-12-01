# -*- mode: python ; coding: utf-8 -*-
import os

# Stretch Group's solver (stretch_group.py) uses the knot tools beside src/: openstrand/ at the
# repository root and scripts/sample_geometry.py, with numpy. It imports them inside a function,
# so they are named here for PyInstaller to bundle.
REPO = os.path.abspath(os.path.join(SPECPATH, '..'))
KNOT_TOOLS = ['stretch_group', 'stretch_group_dialog', 'numpy', 'sample_geometry', 'openstrand',
              'openstrand.bends', 'openstrand.colors', 'openstrand.draw', 'openstrand.identify',
              'openstrand.invariants', 'openstrand.progress', 'openstrand.recipes', 'openstrand.simulate',
              'openstrand.steps']



a = Analysis(
    ['main.py'],
    pathex=[REPO, os.path.join(REPO, 'scripts')],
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
    hiddenimports=KNOT_TOOLS,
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
