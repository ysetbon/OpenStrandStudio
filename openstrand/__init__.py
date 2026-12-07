"""OpenStrand Studio from the command line: make, check, recolor and render projects.

The commands reuse the application's own code (src/) and the sample
generators (scripts/), so a project made here opens in the app exactly as it
was built. Run them with: python -m openstrand --help
"""
import sys
from pathlib import Path

__version__ = '0.1.0'

# The folder that holds the agent's data (craft_library/, knot_samples/, mxn_samples/,
# the guides in .claude/skills/openstrand-designer/ and src/samples/ for the library):
# the repository, from the source.
ROOT = Path(__file__).resolve().parents[1]

# The folder an installed app keeps that data in, with the same layout inside.
DATA_FOLDER = 'agent_data'


def _installed_root():
    """The agent's data in an installed (frozen) app: next to the program (Windows, where
    the installer puts it beside OpenStrandStudio.exe), in the bundle's Resources (macOS)
    or among the files the app unpacks. The first that holds the craft library."""
    program = Path(sys.executable).resolve().parent
    places = [program / DATA_FOLDER, program.parent / 'Resources' / DATA_FOLDER]
    if getattr(sys, '_MEIPASS', None):
        places.append(Path(sys._MEIPASS) / DATA_FOLDER)
    for place in places:
        if (place / 'craft_library' / 'catalog.json').is_file():
            return place
    return places[-1]


if getattr(sys, 'frozen', False):
    # The code is inside the app: nothing goes on the path. A folder outside it there
    # would let a file in it pass for one of the app's modules.
    ROOT = _installed_root()
else:
    for _folder in (ROOT / 'scripts', ROOT / 'src'):
        if str(_folder) not in sys.path:
            sys.path.insert(0, str(_folder))
