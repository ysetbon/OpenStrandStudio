"""Draw the craft library's fabrics and Celtic designs: knitting seen as cloth, plaited panels.

Run from any directory: python scripts/build_pattern_samples.py [--only NAME ...]

Each design comes from a formula, so its over and under is a rule and not a guess:

- A knitted fabric is rows of loops, each row pulled through the row below. Every stitch
  crosses the loop it is pulled through four times. In a knit stitch the new loop comes
  through to the front: its legs lie over the top of the old loop, and the yarn between the
  stitches stays behind the old loop's legs. A purl stitch is the same seen from the back,
  so all four are the other way round. Stockinette, garter, rib and seed stitch differ only
  in which stitches are knit and which are purl.
- The trinity knot is a trefoil and a ring, nine crossings, over and under in turn.
- A Celtic panel of p by q is the path of a ball in a box of that shape with its corners
  rounded, over and under in turn. With no common factor it is one closed cord with
  2pq - p - q crossings.

For each NAME it writes craft_library/<craft>/spec/NAME.json (for `openstrand draw`),
json/NAME.json (the project), images/NAME.png, and prints the entry's "patterns" for
catalog.json, which tests/test_craft_library.py checks the project against.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src'), str(ROOT / 'scripts')]

STITCHES, ROWS = 4, 4       # of a fabric
WALE, COURSE = 170, 112     # px from stitch to stitch, and from row to row
TALL, BULGE = 88, 34        # half a loop's height; how much wider its head is than its neck
YARN = ('teal', 'gold')     # row by row, so that each row can be followed

FABRICS = {  # is stitch s of row r knit? Seen from the right side.
    'stockinette_stitch': lambda r, s: True,
    'reverse_stockinette_stitch': lambda r, s: False,
    'garter_stitch': lambda r, s: r % 2 == 0,
    'rib_1x1': lambda r, s: s % 2 == 0,
    'seed_stitch': lambda r, s: (r + s) % 2 == 0,
}
PANELS = {'celtic_plait_2x3': (2, 3), 'celtic_plait_3x4': (3, 4), 'celtic_plait_3x5': (3, 5)}


def row_points(r):
    """Row r of the fabric (0 at the bottom) as points, from left to right."""
    left, bottom = 190, 640 - r * COURSE
    points = [(left - 105, bottom - 16), (left - 55, bottom - 4)]
    per = 16
    for k in range(STITCHES * per + 1):
        u = math.tau * k / per
        points.append((left + WALE * u / math.tau + BULGE * math.sin(2 * u), bottom - TALL * (1 - math.cos(u))))
    right = left + STITCHES * WALE
    return points + [(right + 55, bottom - 4), (right + 105, bottom - 16)]


def fabric(name):
    """The fabric as a drawing, each row's over and under written as its pattern."""
    from openstrand import draw
    from sample_geometry import polyline_crossings
    knit = FABRICS[name]
    cords = [{'label': f'Row {r + 1}', 'color': YARN[r % 2], 'width': 20,
              'points': [[round(x, 1), round(y, 1)] for x, y in row_points(r)]} for r in range(ROWS)]
    lines = [draw.centerline(cord, r)[0] for r, cord in enumerate(cords)]
    passes = [[] for _ in cords]
    for r in range(1, ROWS):
        hits = []
        for u, v, _ in polyline_crossings(lines[r - 1], lines[r]):
            x, y = lines[r - 1][int(u)][:2]
            hits.append((x, y, u, v))
        assert len(hits) == 4 * STITCHES, (name, r, len(hits))
        hits.sort()
        # Side by side, two and two: where the new loop passes the top of the old one, and
        # below it where the yarn between two stitches passes the old one's leg.
        for k in range(0, len(hits), 2):
            pair = sorted(hits[k:k + 2], key=lambda h: h[1])
            for upper, (_, _, u, v) in zip((True, False), pair):
                new_over = knit(r, k // 4) == upper
                passes[r - 1].append((u, 'U' if new_over else 'O'))
                passes[r].append((v, 'O' if new_over else 'U'))
    for cord, row in zip(cords, passes):
        cord['pattern'] = ''.join(letter for _, letter in sorted(row))
    return {'name': name.replace('_', ' '), 'cords': cords}


def panel(name):
    """A p by q panel: one closed cord, over and under in turn."""
    p, q = PANELS[name]
    side, bend = 150, 0.94

    def zigzag(t):
        return math.asin(bend * math.sin(t)) / math.asin(bend)
    # At the other phases the path runs into a corner and back over itself.
    phase = 0 if (p - q) % 2 else math.pi / 2 / p
    count = 40 * (p + q)
    points = [[round(600 + q * side / 2 * zigzag(p * t), 1),
               round(400 + p * side / 2 * zigzag(q * t + phase), 1)]
              for t in (math.tau * k / count for k in range(count))]
    return {'name': name.replace('_', ' '), 'cords': [
        {'label': 'Plait', 'color': 'green', 'width': 30, 'closed': True, 'points': points}]}


def infinity(name):
    return {'name': 'infinity symbol', 'cords': [
        {'label': 'Infinity', 'color': 'blue', 'width': 40, 'closed': True,
         'x': '600 + 330*sin(t)', 'y': '400 + 190*sin(2*t)', 't0': 0, 't1': '2*pi'}]}


def trinity(name):
    """The three-cornered loop (a trefoil) with a ring through its three corners."""
    return {'name': 'trinity knot', 'cords': [
        {'label': 'Triquetra', 'color': 'jade', 'width': 30, 'closed': True,
         'x': '600 + 110*(sin(t) + 2*sin(2*t))', 'y': '420 + 110*(cos(t) - 2*cos(2*t))', 't0': 0, 't1': '2*pi'},
        {'label': 'Ring', 'color': 'gold', 'width': 26, 'closed': True, 'shape': 'circle', 'radius': 255,
         'center': [600, 420]}]}


DESIGNS = {'trinity_knot': ('celtic', trinity), **{n: ('knitting', fabric) for n in FABRICS}, **{n: ('celtic', panel) for n in PANELS},
           'infinity_symbol': ('symbols', infinity)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--only', nargs='*', choices=sorted(DESIGNS), metavar='NAME', help='the designs to draw (default: all)')
    args = parser.parse_args(argv)
    from openstrand import check, draw, identify, invariants, masks, project, render
    from openstrand.cli import quiet
    for name, (craft, make) in DESIGNS.items():
        if args.only and name not in args.only:
            continue
        with quiet():
            spec = make(name)
            data, report = draw.build(spec)
            code = identify.code(data)
            patterns = [invariants.pattern(code, k) for k in range(len(code['passes']))]
            wrong = check.problems(data) + [p['text'] for p in masks.check(data)['problems']]
            folder = ROOT / 'craft_library' / craft
            for sub in ('spec', 'json', 'images'):
                (folder / sub).mkdir(parents=True, exist_ok=True)
            (folder / 'spec' / f'{name}.json').write_text(json.dumps(spec, indent=1) + '\n', encoding='utf-8')
            project.write(data, folder / 'json' / f'{name}.json')
            render.render(data, folder / 'images' / f'{name}.png')
        wrong += [line for line in report.splitlines() if line.startswith('warning')]
        for cord, pattern in zip(spec['cords'], patterns):
            if cord.get('pattern', pattern) != pattern:
                wrong.append(f'{cord["label"]} reads {pattern}, not {cord["pattern"]}')
        print(f'{name}: {project.summary(data)} · {"; ".join(wrong) or "no problems"}')
        print('  "patterns":', json.dumps(patterns), flush=True)


if __name__ == '__main__':
    main()
