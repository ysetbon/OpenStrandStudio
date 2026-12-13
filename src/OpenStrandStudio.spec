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
    datas=[('box_stitch.ico', '.'), ('box_stitch.png', '.'), ('settings_icon.png', '.'), ('flags', 'flags'), ('layer_panel_icons', 'layer_panel_icons'), ('guide_images', 'guide_images'), ('mp4', 'mp4'), ('samples', 'samples'), ('images/*.svg', 'images'), ('images/*.png', 'images'), ('sounds/*.wav', 'sounds')],
    hiddenimports=KNOT_TOOLS + AGENT_IMPORTS + EXPORT_MODULES,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
# The agent: the knot shapes inside the program; its data (agent_data) beside it in dist/,
# where the installer takes it from, rather than unpacked from the one file at every start.
a.datas += agent_bundle.PACKAGE_DATA
agent_bundle.stage(DISTPATH)

# Qt's own translations (PyQt5/Qt5/translations, about 6 MB) are not shipped: the app shows its
# own texts (translations.py) and never loads a QTranslator.
a.datas = [d for d in a.datas if not d[0].replace('\\', '/').startswith('PyQt5/Qt5/translations/')]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='OpenStrandStudio',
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
