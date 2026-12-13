# -*- mode: python ; coding: utf-8 -*-
import os
import sys

# Stretch Group's solver (stretch_group.py) uses the knot tools beside src/: openstrand/ at the
# repository root and scripts/sample_geometry.py, with numpy. It imports them inside a function,
# so they are named here for PyInstaller to bundle.
REPO = os.path.abspath(os.path.join(SPECPATH, '..'))
# Advanced Export (src/export): imported when the dialog opens, so listed here.
EXPORT_MODULES = ['export', 'export.export_manager', 'export.export_dialog', 'export.export_preview',
                  'export.export_settings', 'export.export_scene', 'export.recording_painter',
                  'export.export_renderer', 'export.export_bounds', 'export.png_exporter',
                  'export.svg_exporter', 'export.pdf_exporter', 'export.filenames',
                  'export.batch_exporter', 'export_translations', 'PyQt5.QtSvg']
KNOT_TOOLS = ['stretch_group', 'stretch_group_dialog', 'numpy', 'sample_geometry', 'openstrand',
              'openstrand.bends', 'openstrand.colors', 'openstrand.draw', 'openstrand.identify',
              'openstrand.invariants', 'openstrand.progress', 'openstrand.recipes', 'openstrand.simulate',
              'openstrand.steps']

# The OpenStrand agent runs in this same program (agent_bundle.py): its code is named here,
# and its data is added below.
sys.path.insert(0, SPECPATH)
import agent_bundle
AGENT_IMPORTS = agent_bundle.hidden_imports()

# Kept out of the bundle so the app stays small. The agent runs in the installed app, so
# its packages stay in: anthropic and its HTTP stack, keyring (the API keys in the system's
# password store) and Pillow (the picture of what a search found). cryptography only seals
# what is shared with the developer, which has no address yet (agent_sharing.SHARE_URL).
# If one of these is installed in the build's Python anyway, PyInstaller would pull it in.
EXCLUDES = ['cryptography', 'cffi',
            'tkinter', '_tkinter', 'matplotlib', 'scipy', 'pandas', 'IPython', 'jedi',
            'pytest']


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
    hiddenimports=['PyQt5', 'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtSvg', 'PyQt5.QtMultimedia', 'PyQt5.QtMultimediaWidgets', 'PIL'] + KNOT_TOOLS + AGENT_IMPORTS + EXPORT_MODULES,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
# The agent: the knot shapes inside the package, and its data (agent_data) in the bundle.
a.datas += agent_bundle.PACKAGE_DATA
a.datas += Tree(str(agent_bundle.stage(workpath)), prefix='agent_data')

# Qt's own translations (PyQt5/Qt5/translations, about 6 MB) are not shipped: the app shows its
# own texts (translations.py) and never loads a QTranslator.
a.datas = [d for d in a.datas if not d[0].replace('\\', '/').startswith('PyQt5/Qt5/translations/')]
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
