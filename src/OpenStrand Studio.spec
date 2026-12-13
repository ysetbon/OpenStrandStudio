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



a = Analysis(
    ['main.py'],
    pathex=[REPO, os.path.join(REPO, 'scripts')],
    binaries=[],
    datas=[
        ('box_stitch.icns', '.'), 
        ('settings_icon.png', '.'),
        ('images/*.png', 'images/'),  # the Assistant's pictures (pressed button, Image, modes)
        ('flags/*.png', 'flags/'),
        ('layer_panel_icons/*.png', 'layer_panel_icons/'),
        ('guide_images/levels_masks/*.png', 'guide_images/levels_masks/'),
        ('mp4', 'mp4'),
        ('samples/*.json', 'samples/'),
        ('samples/library', 'samples/library'),  # the Samples page library
        ('sounds/*.wav', 'sounds/')
    ],
    hiddenimports=KNOT_TOOLS + AGENT_IMPORTS + EXPORT_MODULES,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# The agent: the knot shapes inside the package, and its data (agent_data) in the bundle.
a.datas += agent_bundle.PACKAGE_DATA
a.datas += Tree(str(agent_bundle.stage(workpath)), prefix='agent_data')

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OpenStrand Studio',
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
    icon=['box_stitch.icns'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='OpenStrand Studio',
)
app = BUNDLE(
    coll,
    name='OpenStrand Studio.app',
    icon='box_stitch.icns',
    bundle_identifier='com.openstrand.studio',
)
