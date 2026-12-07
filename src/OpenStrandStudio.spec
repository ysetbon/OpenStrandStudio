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
    datas=[('box_stitch.ico', '.'), ('box_stitch.png', '.'), ('settings_icon.png', '.'), ('flags', 'flags'), ('layer_panel_icons', 'layer_panel_icons'), ('guide_images', 'guide_images'), ('mp4', 'mp4'), ('samples', 'samples'), ('images/*.svg', 'images'), ('images/*.png', 'images'), ('sounds/*.wav', 'sounds')],
    hiddenimports=KNOT_TOOLS,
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
