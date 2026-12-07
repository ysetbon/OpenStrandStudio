"""What the PyInstaller specs add so that an installed app can run the OpenStrand agent.

The agent runs in the app's own program, started again with main.AGENT_WORKER_FLAG
(agent_panel.agent_command). It needs:

- its code: the openstrand package at the repository root, the sample generators in
  scripts/ it draws with, and the anthropic SDK (HIDDEN_IMPORTS, hidden_imports());
- its data, read from files (data_files()): the craft library, the published samples,
  the guides and skills it is given, and the app samples the library builds from.
  stage() copies exactly those (JSON without its indentation) into an agent_data folder,
  with the repository's layout inside, where openstrand.ROOT finds it in an installed app:
    * Windows: next to OpenStrandStudio.exe (the spec stages it in dist/, and the Inno
      Setup script installs it beside the program). It stays out of the one-file
      program, which would otherwise unpack all of it every time the app starts;
    * macOS: inside the .app bundle, among its resources (the spec's datas).

Only regular files from these folders are copied: no link is followed out of them, and
nothing else of the repository (settings, keys, the developer's own files) goes in.
"""
import json
import shutil
from pathlib import Path

SRC = Path(__file__).resolve().parent
REPO = SRC.parent
DATA_FOLDER = 'agent_data'  # the same name as openstrand.DATA_FOLDER

# Imported inside functions, by name: listed so that PyInstaller packs them.
HIDDEN_IMPORTS = ['openstrand', 'openstrand.cli', 'openstrand.agent', 'openstrand.app', 'anthropic',
                  'generate_creative_samples', 'generate_knot_samples', 'sample_geometry',
                  'agent_settings', 'certifi']


def hidden_imports():
    """HIDDEN_IMPORTS with every module of the openstrand package and of the anthropic SDK
    (the SDK loads parts of itself only when they are first used)."""
    from PyInstaller.utils.hooks import collect_submodules
    found = set(HIDDEN_IMPORTS)
    found.update(collect_submodules('openstrand'))
    # Not the cloud platforms' clients (Bedrock, Vertex) nor the aiohttp transport: the
    # agent never uses them, and they would pull in other packages where those are installed.
    found.update(collect_submodules('anthropic', filter=lambda name: not any(
        part in ('bedrock', 'vertex', 'aws', 'httpx_aiohttp') for part in name.split('.'))))
    return sorted(found)


def _files(folder, keep=lambda path: True):
    root = REPO / folder
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file() or not keep(path):
            continue
        if any(part.startswith('.') for part in path.relative_to(root).parts):
            continue  # .DS_Store and the like
        yield path


def _published_sample(path):
    """The published samples: their json/ folders (openstrand.generators.samples), and the
    picture in images/ of each of them, which a search shows (openstrand.agent.sample_picture)."""
    if path.suffix == '.json' and path.parent.name == 'json':
        return True
    return (path.suffix == '.png' and path.parent.name == 'images'
            and (path.parent.parent / 'json' / (path.stem + '.json')).is_file())


def _library_sources():
    """The files in src/ the craft library builds entries from (catalog.json, "file")."""
    catalog = json.loads((REPO / 'craft_library' / 'catalog.json').read_text(encoding='utf-8'))
    named = set()

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == 'file' and isinstance(item, str):
                    named.add(item)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(catalog)
    for name in sorted(named):
        path = (REPO / name).resolve()
        if REPO not in path.parents:
            raise ValueError(f'craft_library/catalog.json names a file outside the repository: {name}')
        if not name.startswith('craft_library/'):
            if not path.is_file():
                raise FileNotFoundError(f'craft_library/catalog.json names {name}, which is missing')
            yield path


def data_files():
    """[(file, its path inside agent_data)]: what the agent reads, and nothing else."""
    files = [*_files('craft_library'),
             *_files('.claude/skills/openstrand-designer', lambda p: p.suffix == '.md'),
             *_files('knot_samples', _published_sample),
             *_files('mxn_samples', _published_sample),
             *_library_sources()]
    return [(path, path.relative_to(REPO)) for path in files]


def stage(target):
    """Copy the agent's data into target/agent_data afresh; that folder."""
    folder = Path(target) / DATA_FOLDER
    if folder.exists():
        shutil.rmtree(folder)
    for path, inside in data_files():
        out = folder / inside
        out.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == '.json':  # the same data without its indentation: half the size
            data = json.loads(path.read_text(encoding='utf-8'))
            out.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        else:
            shutil.copyfile(path, out)
    return folder


# The tying tool's knot shapes ship inside the package, next to openstrand/tying.py:
# entries for an Analysis' datas (where it goes, the file, 'DATA').
PACKAGE_DATA = [('openstrand/knot_shapes.json', str(REPO / 'openstrand' / 'knot_shapes.json'), 'DATA')]
