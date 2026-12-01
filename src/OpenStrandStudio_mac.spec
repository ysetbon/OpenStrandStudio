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
        ('box_stitch.icns', '.'), 
        ('settings_icon.png', '.'),
        ('mov', 'mov'),  # Include .mov tutorial videos for Mac compatibility
        ('flags/*.png', 'flags/'),  # Include flag images
        ('layer_panel_icons/*.png', 'layer_panel_icons/'),  # Include layer-panel button icons
        ('guide_images/levels_masks/*.png', 'guide_images/levels_masks/'),  # Settings > Levels & Masks pictures
        ('samples/*.json', 'samples/'),  # Include sample JSON files
        ('samples/library', 'samples/library'),  # the Samples page library
        ('images/*.svg', 'images/'),  # Include SVG images
        ('images/*.png', 'images/'),  # the assistant's Image button picture
        ('sounds/*.wav', 'sounds/')  # UI sound effects
    ],
    hiddenimports=['PyQt5', 'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtSvg', 'PyQt5.QtMultimedia', 'PyQt5.QtMultimediaWidgets', 'PIL'] + KNOT_TOOLS,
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
    name='OpenStrandStudio',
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
    icon='box_stitch.icns',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='OpenStrandStudio',
)

app = BUNDLE(
    coll,
    name='OpenStrandStudio.app',
    icon='box_stitch.icns',
    bundle_identifier='com.yonatan.openstrandstudio',
    info_plist={
        'CFBundleDisplayName': 'OpenStrandStudio',
        'CFBundleName': 'OpenStrandStudio',
        'CFBundlePackageType': 'APPL',
        'CFBundleShortVersionString': '2.1',
        'CFBundleVersion': '2.1',
        'CFBundleExecutable': 'OpenStrandStudio',
        'CFBundleIconFile': 'box_stitch.icns',
        'NSHighResolutionCapable': True,
        'NSRequiresAquaSystemAppearance': False,
        'LSMinimumSystemVersion': '10.13.0',
        'NSPrincipalClass': 'NSApplication',
        'NSAppleScriptEnabled': False,
    },
)
