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

# Kept out of the bundle so the app stays small. The installed app never runs the agent
# (agent_panel.py), so its packages (anthropic and its HTTP stack, keyring, cryptography)
# are not needed; Pillow is only used by developer scripts. If one of them is installed in
# the build's Python anyway, PyInstaller would otherwise pull it in.
EXCLUDES = ['PIL', 'anthropic', 'httpx', 'httpcore', 'h11', 'anyio', 'sniffio', 'pydantic',
            'pydantic_core', 'jiter', 'distro', 'keyring', 'jaraco', 'cryptography', 'cffi',
            'tkinter', '_tkinter', 'matplotlib', 'scipy', 'pandas', 'IPython', 'jedi',
            'pytest', 'openstrand.agent', 'openstrand.providers', 'openstrand.cli']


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
    hiddenimports=['PyQt5', 'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtSvg', 'PyQt5.QtMultimedia', 'PyQt5.QtMultimediaWidgets'] + KNOT_TOOLS,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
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
