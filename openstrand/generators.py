"""Designs the commands can make, built with the sample generators in scripts/.

Each function returns (project dict, warnings, source): source names the
published sample a design was copied from, or is None when it was built.
Building a woven design fits its curve with the generators' pure-Python
fitter, which can take a minute; sizes that exist as samples are copied.
"""
import math
from types import SimpleNamespace

from . import ROOT, project

SAMPLE_FOLDERS = (ROOT / 'knot_samples', ROOT / 'mxn_samples')

# Inner radius and cord width of the published Turk's head samples (outer
# radius 290), so the same sizes come out exactly as in knot_samples/.
_TURKS_SAMPLES = {(2, 3): (135, 30), (3, 2): (50, 28), (2, 5): (175, 26), (2, 7): (205, 22),
                  (3, 4): (125, 26), (3, 5): (135, 22), (4, 3): (110, 26), (4, 5): (150, 20)}
_TURKS_SAMPLE_NAMES = {(2, 3): 'trefoil_3_1', (3, 2): 'figure_eight_4_1', (2, 5): 'cinquefoil_5_1',
                       (2, 7): 'septafoil_7_1', (3, 4): 'carrick_mat_3x4', (3, 5): 'turks_head_3x5',
                       (4, 3): 'turks_head_4x3', (4, 5): 'turks_head_4x5'}
TURKS_OUTER = 290
TURKS_THINNEST = 10  # the thinnest cord chosen when no width is given


_APP = None


def application():
    """The QApplication the app's code needs; QT_QPA_PLATFORM decides where it draws.

    Kept in a module global: a QApplication nobody holds is destroyed at once.
    """
    global _APP
    from PyQt5 import sip
    from PyQt5.QtWidgets import QApplication
    # Leave Qt's objects alone when Python exits: destroying the hidden
    # render window after the QApplication crashed the process at exit.
    sip.setdestroyonexit(False)
    _APP = QApplication.instance() or _APP or QApplication([])
    return _APP


def _serialize(scene):
    from generate_creative_samples import serialize_project_state
    canvas = SimpleNamespace(selected_strand=None, shadow_enabled=True, show_control_points=False)
    return serialize_project_state(scene.strands, scene.groups, canvas)


def _ring_room(leads, bights, inner):
    """The widest cord (its outline included) for which no two crossings of the ring touch.

    The ring is r = mean + swing * cos(phase); the cord crosses itself wherever the phase is a
    multiple of pi / leads that is not one of pi. The two parts meet there at the same angle on
    either side of the rim's direction, so their overlap reaches (1 + |cos a|) / (2 sin a) cord
    widths along each of them, a being the angle between them.
    """
    mean, swing = (TURKS_OUTER + inner) / 2, (TURKS_OUTER - inner) / 2

    def radius(phase):
        return mean + swing * math.cos(phase)

    def slope(phase):
        return -swing * bights / leads * math.sin(phase)

    def reach(j):
        angle = 2 * abs(math.atan2(slope(j * math.pi / leads), radius(j * math.pi / leads)))
        return (1 + abs(math.cos(angle))) / (2 * math.sin(angle))

    def along(a, b, parts=24):
        step = (b - a) * math.pi / leads / parts
        middles = [a * math.pi / leads + (k + 0.5) * step for k in range(parts)]
        return sum(math.hypot(radius(p), slope(p)) for p in middles) * step * leads / bights
    passes = [j for j in range(1, 2 * leads + 2) if j % leads]
    return min(along(a, b) / (reach(a) + reach(b)) for a, b in zip(passes, passes[1:]))


def _no_room(width):
    """What to say of a hole that leaves no ring for a cord this wide."""
    most = TURKS_OUTER - width - 1
    return (f'--inner must be between 1 and {most:g}' if most >= 1 else
            f'a cord {width:g} px wide leaves no room for the hole: use a thinner --width')


def turks_head(leads, bights, color, width=None, inner=None):
    """A Turk's head ring knot woven over and under: leads turns, bights loops on the rim."""
    if not (2 <= leads <= 7 and 2 <= bights <= 13):
        raise ValueError("a Turk's head here needs 2 to 7 leads and 2 to 13 bights")
    common = math.gcd(leads, bights)
    if common != 1:
        nearest = next(b for b in range(bights + 1, bights + leads + 1) if math.gcd(leads, b) == 1)
        raise ValueError(f'{leads} leads and {bights} bights share a factor of {common}, which makes '
                         f'{common} separate cords; pick numbers with no common factor, '
                         f'like {leads} leads and {nearest} bights')
    sample_inner, sample_width = _TURKS_SAMPLES.get((leads, bights), (None, None))
    if inner is None and width is None and (leads, bights) in _TURKS_SAMPLE_NAMES:
        # The same design is published: copy it instead of fitting it again.
        from . import edit
        name = _TURKS_SAMPLE_NAMES[leads, bights]
        data, _, _ = sample(name)
        edit.recolor(data, {1: color})
        return data, [], name
    if inner is not None and not 0 < inner < TURKS_OUTER - (width or TURKS_THINNEST):
        raise ValueError(_no_room(width or TURKS_THINNEST))
    if inner is not None and width is not None:
        shapes = [(inner, width)]
    elif sample_inner:
        shapes = [(inner or sample_inner, width or sample_width)]
    else:
        # As thick as the ring has room for. When that still comes out crowded, thinner or
        # with a wider hole: the fitted curve strays a little from the ring it is fitted to.
        radii = [inner] if inner is not None else range(40, 241, 5)
        room, tightest = max((_ring_room(leads, bights, r), r) for r in radii if 0 < r < TURKS_OUTER)
        shapes = []
        for wider, share, most in ((0, 1.0, 30), (20, 0.9, 24), (40, 0.8, 20), (0, 0.6, 14), (30, 0.6, 12)):
            r = inner if inner is not None else tightest + wider
            w = width or max(TURKS_THINNEST, min(most, round(_ring_room(leads, bights, r) * share - 8)))
            if (r, w) not in shapes:
                shapes.append((r, w))
    # A wider hole tried in case leaves no ring for a thick cord: that one is left out, not the design.
    fitting = [(r, w) for r, w in shapes if 0 < r < TURKS_OUTER - w]
    if not fitting:
        raise ValueError(_no_room(shapes[0][1]) if inner is not None else
                         f'a cord {width:g} px wide leaves no room for the hole: use a thinner --width')
    shapes = fitting
    application()
    import generate_creative_samples as g
    from generate_knot_samples import turks_head as ring
    from . import masks
    best, fewest = None, None
    for k, (inner, width) in enumerate(shapes):
        scene = g.Scene(f'turks_head_{leads}x{bights}')
        scene.cord(ring(leads, bights, inner, TURKS_OUTER), color, "Turk's head", width, closed=True)
        try:
            scene.interlace(g.woven())
        except AssertionError:  # the fitter found no way through at this size: the next one
            if best is None and k == len(shapes) - 1:
                raise ValueError(f'the fitter cannot build {leads} leads and {bights} bights this way: '
                                 'try another width or inner radius') from None
            continue
        data = _serialize(scene)
        crowded = len(scene.warnings) + len(masks.check(data)['problems'])
        if best is None or crowded < fewest:
            best, fewest = (data, scene.warnings, None), crowded
        if not crowded:
            break
    return best


def heart(color, width=26):
    """A ribbon heart from one cord, its two ends crossing below the tip."""
    application()
    import generate_creative_samples as g
    from sample_geometry import resample
    cx, cy, depth, reach = 600, 300, 280, 300
    # The samples' heart outline starts and ends at its rounded tip. Leave
    # the tip out; each side then runs on straight past it, so the two ends
    # cross below it, the way a ribbon is tied.
    ring = g.heart_outline((cx, cy), lobe_gap=140, lobe=145, depth=depth, dip=24)
    inside = [k for k, p in enumerate(ring) if p[1] < cy + depth]
    body = ring[inside[0]:inside[-1] + 1]

    def tail(end, inward):
        dx, dy = end[0] - inward[0], end[1] - inward[1]
        length = math.hypot(dx, dy)
        return [(end[0] + dx / length * reach * k / 40, end[1] + dy / length * reach * k / 40) for k in range(1, 41)]
    start = list(reversed(tail(body[0], body[5])))
    finish = tail(body[-1], body[-6])
    scene = g.Scene('heart')
    scene.cord(resample(start + list(body) + finish, 2.0), color, 'Heart', width)
    scene.interlace(g.woven())
    return _serialize(scene), scene.warnings, None


def mxn(m, n, hand='lh', stretch=False):
    """An MxN stitch from mxn_samples/: m vertical ribbons, n horizontal ones."""
    if not (1 <= m <= 8 and 1 <= n <= 8):
        raise ValueError('an MxN stitch needs --m and --n from 1 to 8')
    if hand not in ('lh', 'rh'):
        raise ValueError('--hand is lh (left hand) or rh (right hand)')
    kind, suffix = ('stretched', '_stretch') if stretch else ('starting', '')
    path = ROOT / 'mxn_samples' / hand / kind / 'json' / f'mxn_{hand}{suffix}_{m}x{n}.json'
    return project.read(path), [], path.stem


def samples():
    """{name: path} for every ready-made design in knot_samples/ and mxn_samples/."""
    found = {}
    for folder in SAMPLE_FOLDERS:
        for path in sorted(folder.glob('**/json/*.json')):
            found.setdefault(path.stem, path)
    return found


def sample(name):
    """A ready-made design by name: a published file, else an entry of the craft library
    (by its name, title or any other name people use)."""
    found = samples()
    if name not in found:
        from . import library
        entry = library.find(name)
        if entry is not None:
            return library.build(entry)
        close = [n for n in found if name.lower() in n.lower()][:8]
        hint = f"; did you mean: {', '.join(close)}" if close else '; run "openstrand samples" to list them'
        raise ValueError(f'no sample named "{name}"{hint}')
    return project.read(found[name]), [], name
