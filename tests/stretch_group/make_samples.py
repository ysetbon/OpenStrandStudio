"""Builds the designs tests/test_stretch_group.py stretches (run once; the JSON files are kept).

    python tests/stretch_group/make_samples.py

overhand_loose, figure_eight_loose   a knot laid out loose (openstrand.tying: the step before it is drawn up)
square_knot_loose                    two cords tied in a square knot, loose (openstrand.bends)
loop                                 an open cord with one plain loop in it: no knot
lying_over                           an open cord laid in two loops, one part over the other at both
                                     crossings (O O U U): nothing is tucked, so nothing holds
"""
import copy
import json
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
HERE = Path(__file__).resolve().parent


def save(name, data):
    (HERE / f'{name}.json').write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8')


def main():
    from openstrand import bends, tying
    import stretch_group
    overhand = tying.tie('overhand')['steps']
    save('overhand_loose', overhand[2]['data'])
    save('loop', overhand[0]['data'])
    save('figure_eight_loose', tying.tie('figure-eight')['steps'][3]['data'])
    save('square_knot_loose', bends.tie('square knot')['steps'][3]['data'])
    # The overhand before its end is tucked crosses itself twice, over then under
    # then under then over. With the second crossing turned over (a mask puts the
    # other strand on top) the first half of the cord lies over the second half.
    data = copy.deepcopy(overhand[1]['data'])
    scene = stretch_group._Scene(data, [])
    turned = scene.found[1]
    top = turned['strands'][turned['over']]
    under = turned['strands'][1 - turned['over']]
    mask = dict(type='MaskedStrand', layer_name=f'{under}_{top}', deletion_rectangles=[],
                start=data['strands'][0]['start'], end=data['strands'][0]['end'],
                control_points=[None, None], control_point_center=None, set_number=99)
    data['strands'].append(mask)
    save('lying_over', data)


if __name__ == '__main__':
    main()
