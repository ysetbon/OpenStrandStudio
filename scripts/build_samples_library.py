"""Build the app's sample library: src/samples/library/.

The Samples page of the settings dialog shows the whole craft library, but the
app does not import the openstrand package and the installers do not ship
craft_library/, knot_samples/ or mxn_samples/. This script makes every design
ahead of time and writes what the page needs:

    src/samples/library/index.json        shelves and designs, in order
    src/samples/library/designs/<id>.json.gz the finished design (gzipped)
    src/samples/library/steps/<id>/<n>.json.gz each tutorial step; the last is the design
    src/samples/library/thumbs/<id>.png   the picture on its card
    src/samples/library/mxn/<hand>_<kind>_<m>x<n>.json.gz and .png
                                          the MxN stitch builder, 1x1 to 8x8

Run it again after the craft library changes:

    python scripts/build_samples_library.py
"""
import argparse
import ast
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from openstrand import bends, colors, generators, library, project, tying  # noqa: E402

OUT = ROOT / 'src' / 'samples' / 'library'
THUMB = 180
MXN_THUMB = 140

# Shelf order on the page; the key is what the translations use (samples_shelf_<key>).
SHELVES = [
    ('starters', 'App samples'),
    ('chinese', 'Chinese knotting'),
    ('macrame', 'Macramé'),
    ('knots', 'Knots'),
    ('boondoggle', 'Boondoggle'),
    ('yarn', 'Knitting & crochet'),
    ('theory', 'Knot table'),
    ('celtic', 'Celtic & symbols'),
    ('links', 'Links'),
    ('turks', "Turk's heads"),
]
SHELF_OF_CRAFT = {'chinese knotting': 'chinese', 'macrame': 'macrame', 'knots': 'knots',
                  'boondoggle': 'boondoggle', 'knitting': 'yarn', 'crochet': 'yarn', 'knot theory': 'theory',
                  'celtic': 'celtic', 'symbols': 'celtic', 'links': 'links', "turk's heads": 'turks'}


def ident(text):
    return re.sub(r'[^a-z0-9]+', '_', str(text).lower()).strip('_')


def write_json(data, path):
    """A project, gzipped (a tenth of the size): the app unpacks it when it opens."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(',', ':')).encode('utf-8')
    with open(path, 'wb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as gz:
        gz.write(raw)


def thumbnail(source, target, size=THUMB):
    """The picture cropped to the design, centred on a square, transparent around it."""
    image = Image.open(source).convert('RGBA')
    box = image.getbbox()
    if box:
        image = image.crop(box)
    width, height = image.size
    side = int(max(width, height) * 1.08) or 1
    square = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    square.paste(image, ((side - width) // 2, (side - height) // 2))
    target.parent.mkdir(parents=True, exist_ok=True)
    square.resize((size, size), Image.LANCZOS).save(target, optimize=True)


def render(project_path, png_path):
    """Draw a project with the app's own canvas (openstrand render)."""
    subprocess.run([sys.executable, '-m', 'openstrand', 'render', str(project_path), '--out', str(png_path)],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def starters():
    """SettingsDialog.SAMPLES, read from the source: (translation key, English name, file)."""
    tree = ast.parse((ROOT / 'src' / 'settings_dialog.py').read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', '') == 'SAMPLES' for t in node.targets):
            return [(key, name, file) for _, key, name, file in ast.literal_eval(node.value)]
    raise SystemExit('SettingsDialog.SAMPLES not found')


def tied_steps(value):
    """[(caption, project)] for a knot `tie` makes, its finished knot last."""
    if tying.find(value) is not None:
        made = tying.tie(knot=value, width=tying.DEFAULT_WIDTH, color=colors.NAMES['teal'])
    else:
        made = bends.tie(value)
    return [(step['caption'], step['data']) for step in made['steps']]


def first_sentence(text):
    text = ' '.join(str(text or '').split())
    return text.split('. ')[0].rstrip('.') + '.' if text else ''


def build(args):
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    work = Path(tempfile.mkdtemp())
    items = []

    for key, name, file in starters():
        item_id = 's_' + ident(Path(file).stem)
        png = work / f'{item_id}.png'
        render(ROOT / 'src' / 'samples' / file, png)
        thumbnail(png, OUT / 'thumbs' / f'{item_id}.png')
        items.append(dict(id=item_id, shelf='starters', title=name, title_key=key, also=[], about='',
                          file=file, steps=[], thumb=f'thumbs/{item_id}.png'))
        print('starter', name)

    for entry in library.entries():
        kind, value = next(iter(entry['build'].items()))
        if kind == 'make':
            continue  # a family (the MxN builder is below), not one design
        item_id = 'l_' + ident(entry['name'])
        if kind == 'steps':
            steps = library.steps_of(entry)
        elif kind == 'tie':
            steps = tied_steps(value)
        else:
            steps = [('', library.build(entry)[0])]
        final = steps[-1][1]
        step_files = []
        if len(steps) > 1:
            for number, (caption, data) in enumerate(steps, start=1):
                write_json(data, OUT / 'steps' / item_id / f'{number}.json.gz')
                step_files.append(dict(file=f'steps/{item_id}/{number}.json.gz', caption=caption))
            design_file = step_files[-1]['file']  # the finished design is the last step
        else:
            design_file = f'designs/{item_id}.json.gz'
            write_json(final, OUT / design_file)
        picture = library.picture_of(entry)
        if picture is None:
            picture = work / f'{item_id}.png'
            design = work / f'{item_id}.json'
            project.write(final, design)
            render(design, picture)
        thumbnail(picture, OUT / 'thumbs' / f'{item_id}.png')
        items.append(dict(id=item_id, shelf=SHELF_OF_CRAFT[entry['craft']], title=entry['title'],
                          also=list(entry.get('also', []))[:8], about=first_sentence(entry.get('about')),
                          file=design_file, steps=step_files, thumb=f'thumbs/{item_id}.png'))
        print(entry['craft'], '·', entry['title'], f'({len(step_files)} steps)' if step_files else '')

    listed = {e['build'].get('sample') for e in library.entries()}  # published files the library has already
    for folder, shelf in (('links', 'links'), ('turks_heads', 'turks')):
        for path in sorted((ROOT / 'knot_samples' / folder / 'json').glob('*.json')):
            if path.stem in listed:
                continue
            item_id = 'k_' + ident(path.stem)
            write_json(project.read(path), OUT / 'designs' / f'{item_id}.json.gz')
            thumbnail(ROOT / 'knot_samples' / folder / 'images' / f'{path.stem}.png', OUT / 'thumbs' / f'{item_id}.png')
            title = path.stem.replace('_', ' ').replace('turks head', "Turk's head").replace('solomons', "Solomon's")
            title = re.sub(r'(\d)x(\d)', '\\1×\\2', title)
            title = title[0].upper() + title[1:]
            about = ('Closed rings linked together, drawn over and under.' if shelf == 'links'
                     else "A Turk's head: one cord woven round and round into a closed band or mat.")
            items.append(dict(id=item_id, shelf=shelf, title=title, also=[], about=about,
                              file=f'designs/{item_id}.json.gz', steps=[], thumb=f'thumbs/{item_id}.png'))

    if not args.no_mxn:
        for hand in ('lh', 'rh'):
            for kind in ('starting', 'stretched'):
                for m in range(1, 9):
                    for n in range(1, 9):
                        data, _, source = generators.mxn(m, n, hand, kind == 'stretched')
                        stem = f'{hand}_{kind}_{m}x{n}'
                        write_json(data, OUT / 'mxn' / f'{stem}.json.gz')
                        image = ROOT / 'mxn_samples' / hand / kind / 'images' / f'{source}.png'
                        thumbnail(image, OUT / 'mxn' / f'{stem}.png', MXN_THUMB)
        print('MxN builder: 256 stitches')

    index = dict(version=1, shelves=[dict(key=k, title=t) for k, t in SHELVES], items=items,
                 mxn=dict(file='mxn/{hand}_{kind}_{m}x{n}.json.gz', thumb='mxn/{hand}_{kind}_{m}x{n}.png',
                          sizes=[1, 8]))
    (OUT / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    shutil.rmtree(work, ignore_errors=True)
    print(f'wrote {OUT.relative_to(ROOT)}: {len(items)} designs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--no-mxn', action='store_true', help='leave out the MxN builder (faster)')
    build(parser.parse_args())
