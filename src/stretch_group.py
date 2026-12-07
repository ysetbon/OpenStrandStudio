"""Stretch Group: pull the free ends of the picked strands until they jam.

The picked strands are read as cords (each chain of attached strands, sampled
the way the app draws its curves) and handed to the rope model in
openstrand/simulate.py: a cord of fixed thickness on a table, drawn along the
shortest path its thickness allows. Loops shrink and the knot closes until the
cord lies against itself with no air between the parts that touch. Then every
strand is fitted back to the part of the cord it draws.

What never changes on the way:

- attachments stay joined, and a strand joined to one that is not picked keeps
  that end where it is;
- every crossing keeps its over and under (the crossing code is checked after
  every step, and a step that breaks it is taken back and tried more gently);
- no new crossing appears, and nothing passes through anything else. The only
  crossings that may go are the ones a real cord gives up without passing
  through itself: a plain loop pulled out, and two parts where one simply lies
  on the other;
- strands that are not picked do not move: they are walls the cords stop at.

Two kinds of strand, told apart by how the design is drawn:

- a cord tied in a knot (smooth joints, no folds) is a round cord, as in
  openstrand.simulate: crossing parts keep a width between them in height,
  so a bight round a strand stops a width from that strand's centre line;
- a joint that turns sharply between two straight strands (the folds of an
  MxN stitch) is a fold of a flat strand: it stays a joint, its two legs may
  lie on each other, and it hooks the strand its legs pass over and under,
  half a width past that strand's centre line. A piece between two folds that
  is straight stays straight: it is moved and turned as a whole. Flat strands
  that cross need only half a width between them, so a weave closes up to a
  width between its ribbons. A sharp joint of a strand drawn curved is no
  fold: it is a bend of a round cord, and rounds off as the cord is pulled.

Curved strands that run from one sharp turn (or end of their cord) to the next
are drawn straight before the pull, when the design then reads the same,
crossing for crossing (the box stitch drawn with bowed strands is the stitch
of straight strands, loose). And the pull ends when the cord between the
crossings is no longer taken up: cords have no friction here, and a tight
stitch pulled at a slant would otherwise go on sliding through itself.

    analyse(project, picked)      what pulling would do, quickly
    stretch(project, picked)      the frames from the shape now to pulled tight
    blend(before, after, t)       a shape between two frames
    apply(canvas_strands, shape)  write a shape onto the live strands
    applied(project, shape)       a copy of the project with a shape written in
    prepare()                     read the ready-made knots, so bends get their names

project is the dict the app saves (serialize_project_state); give it the
canvas's curve settings as project['project_settings'] (project_settings.
capture_project_settings), else the app's defaults are taken. The cord is as
wide as a strand is drawn (width + 2 * stroke_width) plus the gap.

Method: the tightening is a constrained shortening of a thick cord, as in
Pieranski's SONO (shrink on no overlaps) and ridgerunner (shorten, stopped by
the tube's contacts), run on the drawing rather than in space: crossings are
held by height, the rest by a width apart in the picture, the way
openstrand/simulate.py does it, with the crossing code as the check that the
knot is still the knot. Closed cords are shrunk toward their middle as SONO
shrinks a knot. Ends are drawn outward by the cord the knot gives up, so a
cord keeps its length (ends='keep_length'), or are held (ends='hold').
"""
import copy
import math
import os
import sys
import time

import numpy as np

SAMPLES = 24            # points read along each strand
CORNER = 60.0           # degrees: a joint of straight strands that turns more than this is a fold
STRAIGHT = 0.06         # widths a strand may bow and still be drawn straight
JOINT_ROOM = 0.6        # widths a joint keeps from the crossings either side of it
FIT_POINTS = 33         # points of the cord each strand is fitted to
CENTRE_FROM = 0.08      # widths a strand fitted with its two handles may stray before its middle point is tried
CENTRE_GAIN = 0.75      # the middle point is used only if the strand then strays less than this share of that
CENTRE_KINK = 0.04      # how much a strand's ends are held to the cord's direction there (per length of strand)
STRAIGHT_SPACING = 0.5  # points along the cords of a design of straight strands only, in widths
MOMENTUM = 0.8          # share of a step's motion that straight strands carry into the next
COLLIDES = 3            # contact passes a step before the smoothing, one after
SHORTENS = 2            # slow shortening passes a step (the base model takes one)
MAX_STEPS = 600
TIME_LIMIT = 2.4        # seconds of pulling, so a stretch stays quick
FINISH = 30             # steps of the weak pull that ends a stretch
FINISH_PULL = 0.1       # its strength (1: the full pull)
FINISH_PIECES = 12      # pieces of cord those steps are enough for (twice the pieces, twice the steps)
PROBE = 12              # steps of the weak pull that ask "is it tight already?" before a stretch
PROBE_PULL = 0.5        # their strength
PROBE_STILL = 0.2       # widths the cords may move in them and count as tight already
PROBE_GIVE = 4          # times as much, from their first step to their last
STRAIGHT_PROBE_STILL = 0.06     # the same for a design of straight strands
PATIENCE = 36           # steps without the cords moving: jammed
QUICK_STILL = 1.0       # widths: the quick pull hands over to the calm one below this
QUICK_STEPS = 260       # and after this many steps at the latest
STILL = 0.1             # widths the cords may move in that time and count as still
FLAT = 0.5              # how thick a folded or straight strand is, in widths: what parts that cross keep between them
SHORTER = 0.003         # share of its length a cord with no free end must lose in that time to count as moving
STRAIGHT_STILL = 0.25   # the same for a design of straight strands (the weak pull at the end evens it out)
PAIR_REACH = 1.3        # widths (plus a point spacing) within which parts are watched for contact
FLOOR = 0.001           # widths the lowest parts float above the table (see Rope.collide)
WALL_REACH = 1.02       # widths between centre lines for a wall to count as touched

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TOOLS = None


class StretchError(ValueError):
    pass


def _tools():
    """The knot tools this builds on: the rope model, the crossing code and
    knot names, the reading of cords, and the app's curve for fitting."""
    global _TOOLS
    if _TOOLS is None:
        # From the source they are beside src/. An installed app has them inside: no
        # folder outside it goes on the path, where a file could pass for a module.
        if not getattr(sys, 'frozen', False):
            for folder in (_REPO, os.path.join(_REPO, 'scripts')):
                if folder not in sys.path:
                    sys.path.append(folder)
        from openstrand import identify, invariants, simulate
        from sample_geometry import NativeCurve
        _TOOLS = (simulate, invariants, identify, NativeCurve)
    return _TOOLS


def prepare():
    """Work out the ready-made knots' crossing codes (a couple of seconds, once),
    so analyse() can name bends. Meant for a worker thread; stretch() does it too."""
    try:
        _tools()
        from openstrand import bends
        bends.references()
        return True
    except Exception:  # noqa: BLE001
        return False


def _names_ready():
    bends = sys.modules.get('openstrand.bends')
    return bool(bends is not None and getattr(bends, '_REFERENCES', None))


# ------------------------------------------------------------------ small helpers
def _xy(p):
    return np.array([float(p['x']), float(p['y'])])


def _pt(p):
    return (float(p[0]), float(p[1]))


def _unit(v):
    n = float(np.hypot(v[0], v[1]))
    return v / n if n > 1e-9 else np.zeros(2)


def _arc(points):
    p = np.asarray(points, dtype=float)
    return np.concatenate([[0.0], np.cumsum(np.hypot(*(p[1:, :2] - p[:-1, :2]).T))])


def curve_settings(project):
    """How the app draws this project's strands: its three curve settings, and
    whether the third (middle) control point is in use."""
    out = dict(base=1.0, mult=2.0, exp=2.0, third=True)
    block = project.get('project_settings') if isinstance(project, dict) else None
    if isinstance(block, dict):
        for key, name in (('base', 'control_point_base_fraction'), ('mult', 'distance_multiplier'),
                          ('exp', 'curve_response_exponent')):
            if isinstance(block.get(name), (int, float)) and not isinstance(block.get(name), bool):
                out[key] = float(block[name])
        if isinstance(block.get('enable_third_control_point'), bool):
            out['third'] = block['enable_third_control_point']
    return out


def _fractions(settings, locked):
    """The app's two handle fractions (Strand._build_curve_profile)."""
    base, mult, exp = settings['base'], settings['mult'], settings['exp']
    if locked:
        f1, f2 = min(0.1 + base * 0.3, 8.33), min(0.05 + base * 0.15, 3.77)
    else:
        f1, f2 = min(0.1 + base * 0.2, 2.34), min(0.05 + base * 0.1, 1.17)
    f1, f2 = min(f1 * mult, 8.33), min(f2 * mult, 8.33)
    if exp != 1.0:
        f1, f2 = f1 ** (1.0 / exp), f2 ** (1.0 / exp)
    return f1, f2


def curve_points(settings, start, cp1, cp2, end, centre=None, count=SAMPLES):
    """Points along a strand as the app draws it: start, its two control
    points, end, and the third control point when it is locked."""
    p0, p1, p3, p4 = (np.asarray(p, dtype=float) for p in (start, cp1, cp2, end))
    ts = np.linspace(0.0, 1.0, count + 1)[:, None]
    if np.abs(p1 - p0).max() < 1.0 and np.abs(p3 - p0).max() < 1.0:
        return p0 + ts * (p4 - p0)
    f1, f2 = _fractions(settings, centre is not None)
    p2 = np.asarray(centre, dtype=float) if centre is not None else (p1 + p3) / 2

    def norm(v):
        n = float(np.hypot(*v))
        return v / n if n >= 1e-3 else np.zeros(2)
    tangent = (norm(p2 - p1) + norm(p3 - p2)) * 0.5
    d2, d3 = float(np.hypot(*(p2 - p1))), float(np.hypot(*(p3 - p2)))
    r1 = min(f2, 0.95) if np.abs(p1 - p0).max() < 1.0 else f2
    r2 = min(f2, 0.95) if np.abs(p3 - p4).max() < 1.0 else f2
    a1, a2 = p0 + (p1 - p0) * f1, p2 - tangent * d2 * r1
    b1, b2 = p2 + tangent * d3 * r2, p4 + (p3 - p4) * f2
    lo = ts <= 0.5
    v = np.where(lo, 2 * ts, 2 * ts - 1)
    u = 1 - v
    first = u ** 3 * p0 + 3 * u * u * v * a1 + 3 * u * v * v * a2 + v ** 3 * p2
    second = u ** 3 * p2 + 3 * u * u * v * b1 + 3 * u * v * v * b2 + v ** 3 * p4
    return np.where(lo, first, second)


def _cross_points(a, b):
    """Where polyline a crosses polyline b: [(point, direction of a, direction of b, arc along a)]."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    p, r = a[:-1, None, :], (a[1:] - a[:-1])[:, None, :]
    q, d = b[None, :-1, :], (b[1:] - b[:-1])[None, :, :]
    denom = r[..., 0] * d[..., 1] - r[..., 1] * d[..., 0]
    qp = q - p
    with np.errstate(divide='ignore', invalid='ignore'):
        t = (qp[..., 0] * d[..., 1] - qp[..., 1] * d[..., 0]) / denom
        u = (qp[..., 0] * r[..., 1] - qp[..., 1] * r[..., 0]) / denom
    hit = (np.abs(denom) > 1e-12) & (t >= 0) & (t < 1) & (u >= 0) & (u < 1)
    s = _arc(a)
    out = []
    for i, j in zip(*np.nonzero(hit)):
        ra, rb = a[i + 1] - a[i], b[j + 1] - b[j]
        out.append((a[i] + t[i, j] * ra, _unit(ra), _unit(rb), float(s[i] + t[i, j] * np.hypot(*ra))))
    out.sort(key=lambda c: c[3])
    return out


def _along(points, count):
    """count points evenly spaced along a polyline."""
    points = np.asarray(points, dtype=float)
    s = _arc(points)
    at = np.linspace(0.0, s[-1], count)
    return np.column_stack([np.interp(at, s, points[:, 0]), np.interp(at, s, points[:, 1])])


def _strays(settings, shape, target, count=48):
    """How far a strand drawn with this shape lies from the cord it should follow, at its worst (px)."""
    centre = shape['control_point_center'] if shape.get('control_point_center_locked') and settings['third'] else None
    got = curve_points(settings, shape['start'], shape['control_point1'], shape['control_point2'], shape['end'],
                       centre, count=2 * count)
    return float(np.hypot(*(_along(got, count) - _along(target, count)).T).max())


def _fit_centre(settings, target, ways=(None, None), start=None, count=32, rounds=10):
    """A strand through the points of target with its middle (third) control
    point placed too: the app then draws it as two curves joined there, as if
    it were split in two, so it can follow a cord with twice the turns.
    Least squares over (first handle, middle point, second handle), the
    curve's points taken evenly along it against the target's; ways: the
    cord's direction at both ends, which the strand's ends are drawn toward
    (no kink at a joint). Returns (handle 1, middle, handle 2) or None."""
    target = np.asarray(target, dtype=float)
    p0, p4 = target[0], target[-1]
    want = _along(target, count)
    long = float(_arc(target)[-1])
    if long < 1e-6:
        return None
    held = [(way, 0, p0) if k == 0 else (-np.asarray(way), 4, p4)
            for k, way in enumerate(ways) if way is not None and np.any(way)]

    def residual(x):
        got = curve_points(settings, p0, x[0:2], x[4:6], p4, x[2:4], count=2 * count)
        out = [(_along(got, count) - want).ravel()]
        for way, at, end in held:
            arm = x[at:at + 2] - end
            size = float(np.hypot(*arm))
            if size > 1e-6:                 # the handle off the cord's line there, as a length
                out.append(np.array([CENTRE_KINK * long * (arm[0] * way[1] - arm[1] * way[0]) / size]))
            else:
                out.append(np.zeros(1))
        return np.concatenate(out)

    if start is None:
        n = len(target)
        near = max(1, n // 12)
        start = np.concatenate([p0 + _unit(target[near] - p0) * long * 0.2, target[n // 2],
                                p4 + _unit(target[-1 - near] - p4) * long * 0.2])
    x = np.asarray(start, dtype=float).copy()
    r = residual(x)
    cost, damp = float(r @ r), 1e-2
    for _ in range(rounds):
        J = np.empty((len(r), 6))
        for k in range(6):
            step = np.zeros(6)
            step[k] = 0.5
            J[:, k] = (residual(x + step) - r) * 2.0
        A, g = J.T @ J, J.T @ r
        better = False
        for _ in range(5):
            try:
                move = np.linalg.solve(A + damp * np.diag(np.diag(A) + 1e-9), -g)
            except np.linalg.LinAlgError:
                damp *= 10
                continue
            tried = residual(x + move)
            if float(tried @ tried) < cost:
                x, r, cost, damp, better = x + move, tried, float(tried @ tried), max(damp * 0.3, 1e-6), True
                break
            damp *= 10
        if not better or float(np.abs(move).max()) < 0.05:
            break
    if not np.all(np.isfinite(x)):
        return None
    return x[0:2], x[2:4], x[4:6]


# -------------------------------------------------- crossings a cord gives up freely
def _free_moves(rows, closed, links=()):
    """Crossings that can go without anything passing through anything: a
    plain loop (its two passes next to each other along the cord), and two
    crossings side by side where the same part is on top at both (one part
    lies on the other). rows: per cord, in order, (crossing, on top there).
    links: ends of rows that follow on from each other, as ((row, end),
    (row, end)) with end 0 the row's start (pieces of one cord joined at a
    fold). Returns tuples of crossing numbers, each tuple one move."""
    beside = []
    for r, row in enumerate(rows):
        n = len(row)
        if n >= 2:
            beside += [((r, p), (r, (p + 1) % n)) for p in range(n if closed[r] else n - 1) if p != (p + 1) % n]
    for (r1, e1), (r2, e2) in links:
        if rows[r1] and rows[r2] and r1 != r2:
            beside.append(((r1, 0 if e1 == 0 else len(rows[r1]) - 1), (r2, 0 if e2 == 0 else len(rows[r2]) - 1)))
    moves, pairs = [], {}
    for x, y in beside:
        (a, top_a), (b, top_b) = rows[x[0]][x[1]], rows[y[0]][y[1]]
        if a == b:
            moves.append((a,))
        elif top_a == top_b:
            pairs.setdefault((min(a, b), max(a, b)), []).append((x, y) if a < b else (y, x))
    for pair, places in pairs.items():
        if any(x[0] != y[0] and x[1] != y[1] for n, x in enumerate(places) for y in places[n + 1:]):
            moves.append(pair)
    return moves


def _without(rows, gone):
    gone = set(gone)
    return [[entry for entry in row if entry[0] not in gone] for row in rows]


def _reduced(rows, closed):
    """rows with every crossing taken away that pulling would undo, and the
    crossings that went."""
    gone = []
    while True:
        moves = _free_moves(rows, closed)
        if not moves:
            return rows, gone
        taken = set()
        for move in moves:
            if not taken.intersection(move):
                taken.update(move)
        gone += sorted(taken)
        rows = _without(rows, taken)


# ---------------------------------------------------------------- reading the design
class _Chain:
    """One cord: its strands in order, each drawn forwards or backwards."""

    def __init__(self, strands, forward, parts):
        self.names = [s['layer_name'] for s in strands]
        self.strands = strands
        self.forward = list(forward)
        self.parts = parts                  # per strand: its points in the cord's direction
        pts, self.joint = [parts[0][0]], [0]
        for part in parts:
            pts.extend(part[1:])
            self.joint.append(len(pts) - 1)
        self.line = np.array(pts, dtype=float)
        self.ring = len(strands) > 1 and float(np.hypot(*(self.line[0] - self.line[-1]))) < 1.0
        if self.ring:
            self.line[-1] = self.line[0]
        self.s = _arc(self.line)
        self.at = self.s[self.joint]        # arc length at each joint
        self.picked = [False] * len(strands)
        self.straight = [_is_straight(part) for part in parts]

    def turned(self, k):
        """The chain started at strand k instead (a ring cut somewhere else)."""
        order = list(range(k, len(self.names))) + list(range(k))
        out = _Chain([self.strands[i] for i in order], [self.forward[i] for i in order],
                     [self.parts[i] for i in order])
        out.picked = [self.picked[i] for i in order]
        return out

    def owner(self, position):
        k = int(np.searchsorted(self.at, position, side='left')) - 1
        return max(0, min(k, len(self.names) - 1))

    def direction(self, j, ahead):
        """Unit direction of the cord leaving joint j, ahead along it or back."""
        i, n = self.joint[j], len(self.line)
        step = 1 if ahead else -1
        k = i + step
        while 0 <= k < n and float(np.hypot(*(self.line[k] - self.line[i]))) < 1e-6:
            k += step
        if not 0 <= k < n:
            return np.zeros(2)
        return _unit(self.line[k] - self.line[i])

    def turn(self, j):
        """How sharply the cord turns at joint j, in degrees (0: straight on)."""
        n = len(self.names)
        if j in (0, n):
            if not self.ring:
                return 0.0
            ahead, back = self.direction(0, True), self.direction(n, False)
        else:
            ahead, back = self.direction(j, True), self.direction(j, False)
        if not ahead.any() or not back.any():
            return 0.0
        return math.degrees(math.acos(max(-1.0, min(1.0, float(-(ahead @ back))))))

    def fold(self, j):
        """Whether joint j is a fold: a sharp turn between two straight
        strands. A flat ribbon lies straight between its folds; a strand that
        curves is a round cord, and a sharp turn in it is only a tight bend
        that pulling rounds off."""
        if self.turn(j) <= CORNER:
            return False
        n = len(self.names)
        return self.straight[(j - 1) % n] and self.straight[j % n]


def _is_straight(points):
    """Whether a strand's points lie on the line from its first to its last."""
    points = np.asarray(points, dtype=float)
    chord = points[-1] - points[0]
    long = float(np.hypot(*chord))
    if long < 1e-6:
        return True
    off = np.abs((points[:, 0] - points[0, 0]) * chord[1] - (points[:, 1] - points[0, 1]) * chord[0]) / long
    return bool(off.max() < 0.5 and _arc(points)[-1] - long < 0.5)


class _Scene:
    """The design as cords, with what is picked, what holds what, and the
    pieces the rope model will pull."""

    def __init__(self, project, picked, gap=0.0):
        simulate, invariants, identify, _ = _tools()
        self.project = project if isinstance(project, dict) else {}
        self._crossings_of = {}
        self.gap = max(0.0, float(gap or 0.0))
        every = [s for s in (self.project.get('strands') or []) if isinstance(s, dict) and s.get('layer_name')]
        self.layer = {s['layer_name']: k for k, s in enumerate(every)}
        self.by_name = {s['layer_name']: s for s in every}
        self.masks = [s for s in every if s.get('type') == 'MaskedStrand']
        plain = [s for s in every if s.get('type') != 'MaskedStrand'
                 and isinstance(s.get('start'), dict) and isinstance(s.get('end'), dict)]
        self.settings = self._curve_settings()
        locked = set()
        if self.project.get('lock_mode'):
            locked = {every[i]['layer_name'] for i in (self.project.get('locked_layers') or [])
                      if isinstance(i, int) and 0 <= i < len(every)}
        wanted = set(picked or ()) - locked
        self.locked = sorted(set(picked or ()) & locked)
        self.width = {s['layer_name']: float(s.get('width') or 0) + 2 * float(s.get('stroke_width') or 0)
                      for s in plain}

        # The cords, rings cut where they have to be.
        self.chains = []
        for chain in identify._chains(plain):
            if all(s.get('is_hidden') for s, _ in chain):
                continue                    # not drawn: no part of the design
            parts = []
            for strand, forward in chain:
                pts = self._sample(strand)
                parts.append(pts if forward else pts[::-1])
            made = _Chain([s for s, _ in chain], [f for _, f in chain], parts)
            made.picked = [name in wanted for name in made.names]
            self.chains.append(made)
        self.place = {}
        self._index()
        welds = self._welds()
        for c, chain in enumerate(self.chains):
            if not chain.ring or not any(chain.picked):
                continue
            n = len(chain.names)
            cut = None
            if not all(chain.picked):
                cut = next(k for k in range(n) if not chain.picked[k])
            else:
                welded = {j % n for (c1, j) in welds if c1 == c}
                cut = next((k for k in range(n) if k in welded or chain.fold(k)), None)
            if cut is not None:
                self.chains[c] = chain.turned(cut)
                self.chains[c].ring = False
                self.chains[c].was_ring = True
        self._index()
        self.welds = self._welds(pairs=True)
        for c, chain in enumerate(self.chains):
            if getattr(chain, 'was_ring', False):
                self.welds.append(((c, 0), (c, len(chain.names))))
        self.movable = sorted(name for chain in self.chains for name, on in zip(chain.names, chain.picked) if on)
        widths = [self.width[name] for name in self.movable]
        self.thick = (max(widths) if widths else 0.0)
        self.reach = self.thick + self.gap          # centre lines of parts that touch are this far apart

        # Where the cords cross, and which part is on top.
        self.pair_masks = {}
        names = [s['layer_name'] for s in plain]
        from openstrand.steps import mask_parts
        self.mask_parts = {}
        for m in self.masks:
            parts = mask_parts(m['layer_name'], names)
            if len(parts) != 2:
                continue
            self.mask_parts[m['layer_name']] = parts
            boxes = [b for b in (identify._corners(r) for r in m.get('deletion_rectangles') or []) if b]
            self.pair_masks.setdefault(frozenset(parts), []).append(
                dict(top=parts[0], layer=self.layer[m['layer_name']], boxes=boxes, name=m['layer_name']))
        lines = [chain.line[:-1] if chain.ring else chain.line for chain in self.chains]
        rings = [chain.ring for chain in self.chains]
        self.found = invariants.crossings(lines, rings) if lines else []
        for x in self.found:
            a, b = x['cords']
            ka, kb = self.chains[a].owner(x['positions'][0]), self.chains[b].owner(x['positions'][1])
            sa, sb = self.chains[a].names[ka], self.chains[b].names[kb]
            top, doubt = self.on_top(sa, sb, x['point'])
            x['strands'] = (sa, sb)
            x['picked'] = (self.chains[a].picked[ka], self.chains[b].picked[kb])
            x['over'] = 0 if top == sa else 1
            x['doubt'] = doubt
        self._pieces()

    # ------------------------------------------------------------ reading
    def _curve_settings(self):
        return curve_settings(self.project)

    def _handles(self, strand):
        start, end = _xy(strand['start']), _xy(strand['end'])
        cps = strand.get('control_points') or []
        cp1 = _xy(cps[0]) if len(cps) > 0 and isinstance(cps[0], dict) else start
        cp2 = _xy(cps[1]) if len(cps) > 1 and isinstance(cps[1], dict) else end
        centre = None
        if (self.settings['third'] and strand.get('control_point_center_locked')
                and isinstance(strand.get('control_point_center'), dict)):
            centre = _xy(strand['control_point_center'])
        return start, cp1, cp2, end, centre

    def _sample(self, strand, count=SAMPLES):
        start, cp1, cp2, end, centre = self._handles(strand)
        return curve_points(self.settings, start, cp1, cp2, end, centre, count)

    def _index(self):
        self.place = {name: (c, k) for c, chain in enumerate(self.chains) for k, name in enumerate(chain.names)}

    def _end_joint(self, name, side):
        """The joint of its chain at a strand's start (side 0) or end (1)."""
        c, k = self.place[name]
        forward = self.chains[c].forward[k]
        return c, (k if (side == 0) == forward else k + 1)

    def _welds(self, pairs=False):
        """Joints glued to a joint that is not their neighbour along the cord:
        a strand attached to the side of another cord, and ends the app keeps
        together. As the joints themselves, or as pairs of them."""
        found = []
        for name, (c, k) in self.place.items():
            strand = self.by_name[name]
            parent = strand.get('attached_to')
            if parent in self.place:
                found.append((self._end_joint(name, 0),
                              self._end_joint(parent, 0 if strand.get('attachment_side') == 0 else 1)))
            for end, link in (strand.get('knot_connections') or {}).items():
                other = (link or {}).get('connected_strand_name')
                if other in self.place and end in ('start', 'end') and link.get('connected_end') in ('start', 'end'):
                    found.append((self._end_joint(name, 0 if end == 'start' else 1),
                                  self._end_joint(other, 0 if link['connected_end'] == 'start' else 1)))
        real = []
        for a, b in found:
            if self._same_joint(a, b):
                continue
            pa, pb = self._joint_point(a), self._joint_point(b)
            if float(np.hypot(*(pa - pb))) < 1.5:       # glued in the drawing too
                real.append((a, b))
        if pairs:
            return real
        return [joint for pair in real for joint in pair]

    def _same_joint(self, a, b):
        if a == b:
            return True
        if a[0] != b[0] or not self.chains[a[0]].ring:
            return False
        n = len(self.chains[a[0]].names)
        return a[1] % n == b[1] % n

    def _joint_point(self, joint):
        chain = self.chains[joint[0]]
        return chain.line[chain.joint[joint[1]]]

    def on_top(self, sa, sb, point):
        """(the strand on top where sa and sb cross at point, why that is unsure or None)."""
        identify = _tools()[2]
        if sa == sb:
            return sa, 'self'
        entries = self.pair_masks.get(frozenset((sa, sb)), [])
        live = [m for m in entries if not any(identify._inside(point, box) for box in m['boxes'])]
        doubt = None
        if live:
            top = max(live, key=lambda m: m['layer'])['top']
            if len({m['top'] for m in live}) > 1:
                doubt = 'masks'
        else:
            top = sa if self.layer.get(sa, 0) > self.layer.get(sb, 0) else sb
        room = 0.35 * max(self.width.get(sa, 0), self.width.get(sb, 0))
        for m in entries:
            for box in m['boxes']:
                if _edge_distance(point, box) < room:
                    doubt = doubt or 'erased'
        return top, doubt

    # ------------------------------------------------------- the pieces to pull
    def _pieces(self):
        """Cut the picked parts of every cord into the pieces the rope model
        pulls: at folds, at joints glued to other cords, and where a picked
        strand meets one that is not picked."""
        parent = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b in self.welds:
            parent[find(a)] = find(b)
        welded = {j for pair in self.welds for j in pair}
        self.pieces, self.walls = [], []
        for c, chain in enumerate(self.chains):
            n = len(chain.names)
            if chain.ring:
                if all(chain.picked):
                    self.pieces.append(self._piece(c, 0, n, ring=True))
                else:
                    self.walls.append(self._piece(c, 0, n, ring=True))
                continue
            k = 0
            while k < n:
                e = k
                while e < n and chain.picked[e] == chain.picked[k]:
                    e += 1
                if not chain.picked[k]:
                    self.walls.append(self._piece(c, k, e))
                else:
                    a = k
                    for j in range(k + 1, e + 1):
                        if j == e or (c, j) in welded or chain.fold(j):
                            self.pieces.append(self._piece(c, a, j))
                            a = j
                k = e
        # Empty pieces (a strand of no length) only join their two ends.
        for piece in [p for p in self.pieces if p['length'] < 1e-6]:
            parent[find((piece['chain'], piece['a']))] = find((piece['chain'], piece['b']))
        self.pieces = [p for p in self.pieces if p['length'] >= 1e-6]
        self.walls = [p for p in self.walls if p['length'] >= 1e-6]

        # What each end of each piece is: free, held, or tied to other ends.
        groups, fixed = {}, set()
        for c, chain in enumerate(self.chains):
            n = len(chain.names)
            for j in range(n + 1):
                beside = [k for k in (j - 1, j) if 0 <= k < n]
                if any(not chain.picked[k] for k in beside):
                    fixed.add(find((c, j)))
        for m, piece in enumerate(self.pieces):
            if piece['ring']:
                continue
            for end, j in ((0, piece['a']), (1, piece['b'])):
                groups.setdefault(find((piece['chain'], j)), []).append((m, end))
        self.pins, self.ties, self.free = {}, [], []
        for key, ends in groups.items():
            if key in fixed:
                for m, end in ends:
                    self.pins[(m, end)] = self.pieces[m]['line'][0 if end == 0 else -1].copy()
            elif len(ends) == 1:
                self.free.append(ends[0])
            else:
                self.ties.append(sorted(ends))
        self.ties.sort()
        self.free.sort()
        # Runs: the pieces of one cord between two ends that are free or held.
        tied = {end: n for n, group in enumerate(self.ties) for end in group}
        self.runs, seen = [], set()
        for m in range(len(self.pieces)):
            if m in seen:
                continue
            stack, members = [m], []
            while stack:
                x = stack.pop()
                if x in seen:
                    continue
                seen.add(x)
                members.append(x)
                for end in (0, 1):
                    group = tied.get((x, end))
                    if group is not None:
                        stack += [other for other, _ in self.ties[group] if other not in seen]
            self.runs.append(sorted(members))

    def _piece(self, c, a, b, ring=False):
        chain = self.chains[c]
        i0, i1 = chain.joint[a], chain.joint[b]
        line = chain.line[i0:i1 + 1]
        if ring:
            line = chain.line[:-1]
        total = float(chain.at[b] - chain.at[a])
        strands = [dict(name=chain.names[k], forward=chain.forward[k], chain=c, index=k,
                        lo=float(chain.at[k] - chain.at[a]), hi=float(chain.at[k + 1] - chain.at[a]))
                   for k in range(a, b)]
        line = np.array(line, dtype=float)
        chord = line[-1] - line[0]
        long = float(np.hypot(*chord))
        straight = False
        if not ring and long > 1e-6:
            off = np.abs((line[:, 0] - line[0, 0]) * chord[1] - (line[:, 1] - line[0, 1]) * chord[0]) / long
            straight = bool(off.max() < 0.5 and total - long < 0.5)
        widths = [self.width.get(strand['name'], 0.0) for strand in strands]
        return dict(chain=c, a=a, b=b, ring=ring, line=line, length=total, strands=strands, straight=straight,
                    width=max(widths or [0.0]), widths=sorted(set(widths)))

    # --------------------------------------------------------------- analysis
    def code_rows(self):
        """The crossings that matter to the picked strands, as rows for
        _free_moves: per cord, in order, (crossing number, on top there)."""
        rows = [[] for _ in self.chains]
        for k, x in enumerate(self.found):
            if not any(x['picked']):
                continue
            for side in (0, 1):
                rows[x['cords'][side]].append((x['positions'][side], k, x['over'] == side))
        return [[(k, top) for _, k, top in sorted(row)] for row in rows]

    def report(self, names=None):
        simulate, invariants, identify, _ = _tools()
        out = dict(status='nothing', free_ends=0, closed_cords=0, cords=0, knots=[], problems=[], walls=[])
        if self.locked:
            out['problems'].append(dict(kind='locked', point=None, strands=self.locked,
                                        detail='locked layers stay where they are: they are treated as not picked'))
        if not self.movable:
            return out
        mine = [c for c, chain in enumerate(self.chains) if any(chain.picked)]
        out['cords'] = len(mine)
        out['free_ends'] = len(self.free)
        out['closed_cords'] = sum(1 for c in mine if (self.chains[c].ring or getattr(self.chains[c], 'was_ring', False))
                                  and all(self.chains[c].picked))
        # Strands of different widths each keep their own, piece by piece (a strand of a
        # weave, a whole cord of a knot). Only a piece that mixes widths is pulled as its widest.
        for piece in self.pieces:
            if len(piece['widths']) > 1:
                low, high = piece['widths'][0], piece['widths'][-1]
                out['problems'].append(dict(kind='widths', point=None, strands=[t['name'] for t in piece['strands']],
                                            detail=f'the strands of one cord differ in width ({low:g} to {high:g} px): '
                                                   f'that cord is pulled as {high:g} px wide'))

        # Crossings the app shows no clear over and under for.
        unsure = False
        for x in self.found:
            if not any(x['picked']) or not x['doubt']:
                continue
            unsure = True
            sa, sb = x['strands']
            top = sa if x['over'] == 0 else sb
            if x['doubt'] == 'self':
                kind, detail = 'self_crossing', (f'strand {sa} crosses itself: the app draws no over or under '
                                                 'there. Stretch takes the part nearer its start as on top.')
            elif x['doubt'] == 'masks':
                kind, detail = 'conflicting_masks', (f'masks put {sa} over {sb} and {sb} over {sa} at the same '
                                                     f'crossing. Stretch takes the upper mask: {top} on top.')
            else:
                kind, detail = 'partly_erased', (f'a mask of {sa} and {sb} is erased across this crossing, so it '
                                                 f'shows both ways. Stretch takes {top} as on top.')
            out['problems'].append(dict(kind=kind, point=_pt(x['point']), strands=sorted({sa, sb}), detail=detail))

        # What holds what.
        rows = self.code_rows()
        rings = [chain.ring for chain in self.chains]
        left, gone = _reduced(rows, rings)
        kept = {k for row in left for k, _ in row}
        hand = {}
        for k, x in enumerate(self.found):
            o, u = x['directions'][x['over']], x['directions'][1 - x['over']]
            hand[k] = 1 if o[0] * u[1] - o[1] * u[0] > 0 else -1
        held, why = set(), {}
        for c in mine:
            chain = self.chains[c]
            own = [x for x in self.found if x['cords'] == (c, c)]
            if len(own) >= 3:
                visits = sorted([(x['positions'][0], x['over'] == 0) for x in own]
                                + [(x['positions'][1], x['over'] == 1) for x in own])
                line = chain.line[:-1] if chain.ring else chain.line
                z = identify._heights(chain.s[:len(line)], visits)
                knot = invariants.describe(np.c_[line, z], chain.ring)
                if knot['knot'] != 'unknot':
                    held.add(c)
                    label = knot['meaning'] or f"a knot with Alexander polynomial {knot['alexander']}"
                    why[c] = label
                    out['knots'].append(label)
            turns = {}
            for k, x in enumerate(self.found):
                if c in x['cords'] and x['cords'][0] != x['cords'][1] and any(x['picked']):
                    other = x['cords'][1] if x['cords'][0] == c else x['cords'][0]
                    turns[other] = turns.get(other, 0) + hand[k]
            if any(abs(v) >= 2 for v in turns.values()):
                held.add(c)
            stays = {}
            for k in kept:
                x = self.found[k]
                if c in x['cords']:
                    other = x['cords'][1] if x['cords'][0] == c else x['cords'][0]
                    stays[other] = stays.get(other, 0) + 1
            if stays.get(c, 0) or any(v >= 2 for o, v in stays.items() if o != c):
                held.add(c)
        linked = self._links(mine, hand)
        out['knots'] += linked
        named = names if names is not None else _names_ready()
        if named and 1 <= len(mine) <= 4 and any(any(x['picked']) for x in self.found):
            title = self._ready_made(mine)
            if title and title not in out['knots']:
                out['knots'].insert(0, title)

        loose = [c for c in mine if c not in held and not self.chains[c].ring]
        if unsure:
            out['status'] = 'unreadable'
        elif not self.free and out['closed_cords']:
            out['status'] = 'closed'
        elif held:
            out['status'] = 'tight'
        else:
            out['status'] = 'comes_apart'
        if out['status'] in ('tight', 'unreadable') and held:
            for c in loose:
                if self._straight(c):
                    continue
                out['problems'].append(dict(kind='loose_cord', point=None,
                                            strands=[n for n, on in zip(self.chains[c].names, self.chains[c].picked) if on],
                                            detail='nothing holds this cord: pulled, it slides out and ends up straight'))
        if out['status'] in ('tight', 'unreadable') and held:
            # Crossings that hold nothing though the rest holds: a pull may undo them.
            for k in sorted(set(gone)):
                x = self.found[k]
                if not any(x['picked']):
                    continue
                out['problems'].append(dict(kind='lets_go', point=_pt(x['point']), strands=sorted(set(x['strands'])),
                                            detail=f"nothing holds the crossing of {x['strands'][0]} and "
                                                   f"{x['strands'][1]}: pulled, it may come undone"))
        if out['status'] not in ('closed',) and out['closed_cords']:
            for c in mine:
                if self.chains[c].ring or getattr(self.chains[c], 'was_ring', False):
                    out['problems'].append(dict(kind='closed_cord', point=None, strands=list(self.chains[c].names),
                                                detail='a closed cord has no ends to pull: it shrinks until it jams'))
        if self.pins and not self.free and out['status'] != 'closed':
            out['problems'].append(dict(kind='no_free_ends', point=None, strands=[],
                                        detail='every end is joined to a strand that is not picked: the cords '
                                               'shorten between those joints'))
        out['walls'] = self._touched()
        return out

    def _straight(self, c):
        chain = self.chains[c]
        chord = float(np.hypot(*(chain.line[-1] - chain.line[0])))
        return chain.s[-1] - chord < 0.5

    def _links(self, mine, hand):
        """Closed cords that are linked (their linking number)."""
        out = []
        for n, a in enumerate(mine):
            for b in mine[n + 1:]:
                if not (self.chains[a].ring and self.chains[b].ring):
                    continue
                total = sum(hand[k] for k, x in enumerate(self.found) if set(x['cords']) == {a, b})
                if abs(total) >= 2:
                    out.append('linked loops' if abs(total) == 2 else f'linked loops (linking number {abs(total) // 2})')
        return sorted(set(out))

    def _ready_made(self, mine):
        """The ready-made knot the picked cords are laid as (openstrand.bends), or None."""
        invariants, identify = _tools()[1], _tools()[2]
        try:
            from openstrand import bends
            index = {c: n for n, c in enumerate(mine)}
            found = []
            for x in self.found:
                if x['cords'][0] in index and x['cords'][1] in index:
                    y = dict(x)
                    y['cords'] = (index[x['cords'][0]], index[x['cords'][1]])
                    found.append(y)
            if not found:
                return None
            rings = [self.chains[c].ring for c in mine]
            code = invariants.code(found, len(mine), rings)
            alone = []
            for n, c in enumerate(mine):
                chain = self.chains[c]
                own = [x for x in found if x['cords'] == (n, n)]
                visits = sorted([(x['positions'][0], x['over'] == 0) for x in own]
                                + [(x['positions'][1], x['over'] == 1) for x in own])
                line = chain.line[:-1] if chain.ring else chain.line
                z = identify._heights(chain.s[:len(line)], visits)
                alone.append(invariants.alexander(np.c_[line, z], chain.ring))
            known = bends.recognise(code, alone=alone, closed=rings)
            if known and known.get('how') in ('exact', 'structure'):
                return known['title']
        except Exception:  # noqa: BLE001
            return None
        return None

    def _touched(self):
        """Strands that are not picked and that the picked ones cross, touch or are joined to."""
        out = set()
        for x in self.found:
            if x['picked'][0] != x['picked'][1]:
                out.add(x['strands'][1] if x['picked'][0] else x['strands'][0])
        for (m, end) in self.pins:
            piece = self.pieces[m]
            chain = self.chains[piece['chain']]
            j = piece['a'] if end == 0 else piece['b']
            for k in (j - 1, j):
                if 0 <= k < len(chain.names) and not chain.picked[k]:
                    out.add(chain.names[k])
            for a, b in self.welds:
                for joint, other in ((a, b), (b, a)):
                    if joint == (piece['chain'], j):
                        oc = self.chains[other[0]]
                        for k in (other[1] - 1, other[1]):
                            if 0 <= k < len(oc.names) and not oc.picked[k]:
                                out.add(oc.names[k])
        mine = [p['line'] for p in self.pieces]
        if mine:
            pts = np.vstack(mine)
            for wall in self.walls:
                for strand in wall['strands']:
                    if strand['name'] in out:
                        continue
                    chain = self.chains[strand['chain']]
                    part = chain.parts[strand['index']]
                    d = np.hypot(part[:, None, 0] - pts[None, :, 0], part[:, None, 1] - pts[None, :, 1])
                    near = (self.thick + self.width[strand['name']]) / 2 * WALL_REACH + self.gap + 1.0
                    if d.min() < near:
                        out.add(strand['name'])
        return sorted(out, key=lambda name: self.layer.get(name, 0))

    # -------------------------------------------------------------- shapes
    def shape_now(self):
        """The picked strands and their masks as they are: frame 0."""
        out = {}
        for name in self.movable:
            strand = self.by_name[name]
            start, cp1, cp2, end, _ = self._handles(strand)
            centre = strand.get('control_point_center')
            centre = _xy(centre) if isinstance(centre, dict) else (cp1 + cp2) / 2
            out[name] = {'start': _pt(start), 'end': _pt(end), 'control_point1': _pt(cp1), 'control_point2': _pt(cp2),
                         'control_point_center': _pt(centre),
                         'control_point_center_locked': bool(strand.get('control_point_center_locked'))}
        for m in self.masks:
            parts = self.mask_parts.get(m['layer_name'])
            if not parts or not (set(parts) & set(self.movable)):
                continue
            first = self.by_name[parts[0]]
            centre = m.get('control_point_center')
            out[m['layer_name']] = {
                'start': _pt(_xy(first['start'])), 'end': _pt(_xy(first['end'])),
                'control_point1': None, 'control_point2': None,
                'control_point_center': _pt(_xy(centre)) if isinstance(centre, dict) else None,
                'control_point_center_locked': bool(m.get('control_point_center_locked')),
                'deletion_rectangles': copy.deepcopy(m.get('deletion_rectangles') or [])}
        return out

    def crossings_of(self, a, b):
        """Where strands a and b cross as they are now (worked out once)."""
        key = (a, b)
        if key not in self._crossings_of:
            self._crossings_of[key] = _cross_points(self.drawn(a, None), self.drawn(b, None))
        return self._crossings_of[key]

    def drawn(self, name, shape):
        """Points along a strand as the app draws it with the shape given (or as it is)."""
        g = shape.get(name) if shape else None
        if g is None:
            return self._sample(self.by_name[name])
        centre = g['control_point_center'] if (g.get('control_point_center_locked') and self.settings['third']) else None
        return curve_points(self.settings, g['start'], g['control_point1'], g['control_point2'], g['end'], centre)


def _edge_distance(point, polygon):
    """Distance from a point to the outline of a polygon."""
    best = math.inf
    px, py = float(point[0]), float(point[1])
    for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1]):
        dx, dy = x1 - x0, y1 - y0
        n = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / n)) if n else 0.0
        best = min(best, math.hypot(px - x0 - t * dx, py - y0 - t * dy))
    return best


def _close_pairs(points, reach):
    """Pairs i < j of points closer than reach, in (i, j) order, found cell by cell."""
    n = len(points)
    if n < 2:
        return np.zeros(0, dtype=np.intp), np.zeros(0, dtype=np.intp)
    cell = np.floor(points / reach).astype(np.int64)
    cell -= cell.min(0)
    rows = int(cell[:, 1].max()) + 3
    key = (cell[:, 0] + 1) * rows + cell[:, 1] + 1
    order = np.argsort(key, kind='stable')
    sorted_key = key[order]
    found_i, found_j = [], []
    for step in (0, rows, rows + 1, 1, 1 - rows):       # this cell and half of its neighbours
        lo = np.searchsorted(sorted_key, key + step, 'left')
        count = np.searchsorted(sorted_key, key + step, 'right') - lo
        total = int(count.sum())
        if not total:
            continue
        i = np.repeat(np.arange(n), count)
        j = order[np.repeat(lo, count) + np.arange(total) - np.repeat(np.cumsum(count) - count, count)]
        d = points[i] - points[j]
        keep = d[:, 0] ** 2 + d[:, 1] ** 2 < reach * reach
        if step == 0:
            keep &= i < j
        found_i.append(i[keep])
        found_j.append(j[keep])
    if not found_i:
        return np.zeros(0, dtype=np.intp), np.zeros(0, dtype=np.intp)
    i, j = np.concatenate(found_i), np.concatenate(found_j)
    i, j = np.minimum(i, j), np.maximum(i, j)
    order = np.lexsort((j, i))
    return i[order], j[order]


# ------------------------------------------------------------------ the rope
def _rope_class():
    simulate = _tools()[0]

    class Rope(simulate.Rope):
        """The cords of openstrand.simulate with what a design needs on top:
        walls that never move, pieces tied end to end at folds and joints,
        ends that are held or drawn outward, and crossings that may go when a
        real cord would give them up."""

        def __init__(self, cords, width, closed, spacing, spec, reference):
            super().__init__(cords, width, closed, spacing=spacing, pins=None, reference=reference)
            self.spec = spec
            m = spec['movable']
            for c in range(m, len(self.ranges)):
                lo, hi = self.ranges[c]
                self.free[lo:hi] = False
                self.inv[lo:hi] = 0.0
            self.wall_seg = self.seg_cord >= m
            shares = spec.get('shares')
            self.seg_scale = None if shares is None else np.array(shares, dtype=float)[self.seg_cord]
            for c in range(m):
                if not self.closed[c]:
                    for end in (0, 1):
                        self.free[self.end_index(c, end)] = False     # moved by their own rules
            for (c, end), xy in spec['pins'].items():
                idx = self.end_index(c, end)
                self.inv[idx] = 0.0
                self.P[idx, :2] = xy
            self.ties = [np.array([self.end_index(c, end) for c, end in group]) for group in spec['ties']]
            self.pairs2 = np.array([t for t in self.ties if len(t) == 2], dtype=int).reshape(-1, 2)
            self.more = [t for t in self.ties if len(t) != 2]
            self.pin_node = np.array([self.end_index(c, end) for c, end in spec['pins']], dtype=int)
            self.pin_xy = np.array([xy for xy in spec['pins'].values()], dtype=float).reshape(-1, 2)
            self.seg_tie = np.full((len(self.A), 2), -1, dtype=int)
            for g, group in enumerate(spec['ties']):
                for c, end in group:
                    s0, s1 = self.seg_ranges[c]
                    self.seg_tie[s0:s1, end] = g
            self.is_stiff = np.zeros(len(self.ranges), dtype=bool)
            self.is_stiff[spec['stiff']] = True
            # Straight pieces: their points, which piece each is of, how far along it, its two ends.
            self.stiff = len(spec['stiff'])
            spans = [self.ranges[c] for c in spec['stiff']]
            self.s_node = np.concatenate([np.arange(lo, hi) for lo, hi in spans]) if spans else np.zeros(0, dtype=int)
            self.s_piece = np.concatenate([np.full(hi - lo, n) for n, (lo, hi) in enumerate(spans)]) if spans \
                else np.zeros(0, dtype=int)
            self.s_f = np.concatenate([np.linspace(0.0, 1.0, hi - lo) for lo, hi in spans]) if spans else np.zeros(0)
            self.s_lo = np.array([lo for lo, hi in spans], dtype=int)
            self.s_hi = np.array([hi - 1 for lo, hi in spans], dtype=int)
            self.s_count = np.array([hi - lo for lo, hi in spans], dtype=float)
            self.s_f1 = np.bincount(self.s_piece, self.s_f, minlength=self.stiff) if spans else np.zeros(0)
            self.s_f2 = np.bincount(self.s_piece, self.s_f ** 2, minlength=self.stiff) if spans else np.zeros(0)
            self.touch = np.zeros(len(self.P), dtype=bool)    # points a contact pushed sideways this step
            self.calm = False           # True: the quick straightening leaves parts in contact alone
            self.removed = []           # crossings given up since the start
            self.now = None             # per cord: (crossing, arc position, on top there) as last matched
            self.points = {}            # crossing -> where it is now

        def resampled(self):
            rope = Rope(self.cords(), self.width, self.closed, self.h, self.spec, self.reference)
            rope.removed = list(self.removed)
            rope.calm = self.calm
            if rope.calm and self.stiff < self.spec['movable']:
                rope.feel()
            return rope

        def feel(self):
            """Which points lie against something, without moving anything."""
            self.touch[:] = False
            if self._plan is None and not self.plan_contacts():
                return
            before = self.P.copy()
            self.collide()
            self.P = before

        def shorten_implicit(self, lam=6.0, limit=0.15):
            """The base model's quick straightening, for the parts that lie
            free only. Where the cord lies against something it is left to the
            slow shortening and the contacts: pulled toward the straight line
            and pushed back out every step, a jammed knot never comes to rest
            and creeps across the canvas."""
            held = self.touch & self.free if self.calm else np.zeros(len(self.P), dtype=bool)
            self.free[held] = False
            try:
                super().shorten_implicit(lam, limit)
            finally:
                self.free[held] = True
            self.touch[:] = False

        # -------------------------------------------------- the crossing code
        def _match(self, per, ref):
            """Rope._align against a given code, also returning which crossing
            of the code each crossing now is."""
            if [len(p) for p in per] != [len(r) for r in ref]:
                return None
            to_ref, from_ref, over = {}, {}, {}
            for c, (cur, row) in enumerate(zip(per, ref)):
                n = len(cur)
                shifts = range(n) if (self.closed[c] and n) else [0]
                for shift in shifts:
                    a, b, o, ok = dict(to_ref), dict(from_ref), dict(over), True
                    for idx in range(n):
                        _, k, side = cur[(idx + shift) % n]
                        rid, is_over = row[idx]
                        if a.setdefault(k, rid) != rid or b.setdefault(rid, k) != k:
                            ok = False
                            break
                        if is_over and o.setdefault(k, side) != side:
                            ok = False
                            break
                    if ok:
                        to_ref, from_ref, over = a, b, o
                        break
                else:
                    return None
            if len(over) != len(to_ref):
                return None
            return over, to_ref

        def _align(self, per):
            found = self._match(per, self.reference)
            if found is None:
                found = self._given_up(per)
                if found is None:
                    return None
            over, to_ref = found
            self.now = [[(to_ref[k], s, over[k] == side) for s, k, side in passes] for passes in per]
            self._over, self._per = over, per
            return over

        def _given_up(self, per):
            """The crossings are fewer than the code's: if the missing ones are
            crossings a cord gives up freely, the code without them."""
            short = [len(r) - len(p) for p, r in zip(per, self.reference)]
            if min(short, default=0) < 0 or not any(short):
                return None

            def search(ref, depth):
                found = self._match(per, ref)
                if found is not None:
                    return ref, found
                if depth == 0:
                    return None
                counts = [len(r) - len(p) for p, r in zip(per, ref)]
                moves = _free_moves(ref, self.closed, self.spec['links'])
                # Where one part lies on another, the two crossings need not go
                # in the same step: a small loop of one of them may close first.
                moves += [(k,) for move in moves if len(move) == 2 for k in move]
                for move in moves:
                    smaller = _without(ref, move)
                    if any(len(r) < len(p) for p, r in zip(per, smaller)):
                        continue
                    if not any(counts):
                        continue
                    got = search(smaller, depth - 1)
                    if got is not None:
                        return got
                return None
            got = search(self.reference, min(4, sum(short) // 2))
            if got is None:
                return None
            ref, found = got
            before = {k for row in self.reference for k, _ in row}
            self.removed += sorted(before - {k for row in ref for k, _ in row})
            self.reference = ref
            return found

        # ----------------------------------------------------------- contacts
        def find_pairs(self):
            """Pieces of cord close enough to touch soon (the base model's
            find_pairs, looked up cell by cell instead of every piece against
            every other, and no further out than contacts need)."""
            P = self.P
            mid = (P[self.A, :2] + P[self.B, :2]) / 2
            i, j = _close_pairs(mid, PAIR_REACH * self.width + self.h)
            skip = int(math.ceil(math.pi * simulate.MIN_BEND * self.width / self.h)) + 1
            near = self._gap(i, j) > skip
            self._pairs = (i[near], j[near])
            self._plan = None
            i, j = self._pairs
            if not len(i):
                return
            keep = ~(self.wall_seg[i] & self.wall_seg[j])
            if self.ties:
                keep &= ~self._legs(i, j)
            self._pairs = (i[keep], j[keep])
            self._plan = None

        def _lengths(self):
            return np.hypot(*(self.P[self.B, :2] - self.P[self.A, :2]).T)

        def _legs(self, i, j):
            """Pairs of pieces of two legs of one fold, near the fold: they
            lie on each other there, as a folded strand does."""
            w, h = self.width, self.h
            reach = np.full(len(self.ties), 2.0 * w)
            for g, group in enumerate(self.spec['ties']):
                if len(group) != 2:
                    continue
                ways = []
                for c, end in group:
                    lo, hi = self.ranges[c]
                    k = min(hi - lo - 1, 12)
                    a = self.P[lo if end == 0 else hi - 1, :2]
                    b = self.P[lo + k if end == 0 else hi - 1 - k, :2]
                    ways.append(_unit(b - a))
                opening = math.acos(max(-1.0, min(1.0, float(ways[0] @ ways[1]))))
                if opening < math.radians(180 - CORNER):
                    reach[g] = min(1.15 * w / (2 * math.sin(max(opening, 0.05) / 2)) + 2 * h, 60 * w)
            seglen = self._lengths()
            along = np.zeros((len(self.A), 2))
            for s0, s1 in self.seg_ranges:
                run = np.cumsum(seglen[s0:s1])
                along[s0:s1, 0] = run - seglen[s0:s1]
                along[s0:s1, 1] = run[-1] - run if s1 > s0 else 0.0
            out = np.zeros(len(i), dtype=bool)
            other = self.seg_cord[i] != self.seg_cord[j]
            for a in (0, 1):
                for b in (0, 1):
                    ti, tj = self.seg_tie[i, a], self.seg_tie[j, b]
                    same = other & (ti >= 0) & (ti == tj)
                    if same.any():
                        r = reach[np.where(same, ti, 0)]
                        out |= same & (along[i, a] <= r) & (along[j, b] <= r)
            return out

        def plan_contacts(self):
            """The base model's plan_contacts (crossings, parts near a
            crossing, the rest), sorted cord pair by cord pair: a weave has
            thousands of close pairs and a hundred crossings, too many to
            compare each with each on every step."""
            if self._pairs is None:
                self.find_pairs()
            i, j = self._pairs
            hit, t, u = simulate._intersect(self.P, self.A, self.B, i, j)
            ci, cj = i[hit], j[hit]
            over = self._align(self._passes(ci, cj, t[hit], u[hit]))
            if over is None:
                return False
            c_over = np.array([over[k] == 0 for k in range(len(ci))], dtype=bool)
            ni, nj = i[~hit], j[~hit]
            near, n_over = self._near(ni, nj, ci, cj, c_over)
            self._plan = dict(ci=ci, cj=cj, c_over=c_over, ni=ni[near], nj=nj[near], n_over=n_over[near],
                              oi=ni[~near], oj=nj[~near])
            self._where(ci, cj, t[hit])
            return True

        def _near(self, ni, nj, ci, cj, c_over):
            """For each close pair that does not cross: whether it lies within
            reach (along both cords) of a crossing of its two cords, and which
            of the two is on top there."""
            near = np.zeros(len(ni), dtype=bool)
            n_over = np.zeros(len(ni), dtype=bool)
            if not len(ci) or not len(ni):
                return near, n_over
            reach, cord, local = self.window, self.seg_cord, self.seg_local
            count = len(self.ranges)
            ring = np.array(self.closed, dtype=bool)
            pair_key, cross_key = cord[ni] * count + cord[nj], cord[ci] * count + cord[cj]
            order = np.argsort(cross_key, kind='stable')
            keys = cross_key[order]
            lo = np.searchsorted(keys, pair_key, 'left')
            many = np.searchsorted(keys, pair_key, 'right') - lo
            li, lj = local[ni], local[nj]
            size_i, size_j = self.seg_count[cord[ni]], self.seg_count[cord[nj]]
            ring_i, ring_j, same = ring[cord[ni]], ring[cord[nj]], cord[ni] == cord[nj]

            def apart(a, b, size, is_ring):
                g = np.abs(a - b)
                return np.where(is_ring, np.minimum(g, size - g), g)
            best = np.full(len(ni), 1 << 30)
            for m in range(int(many.max()) if len(many) else 0):
                has = many > m
                k = order[np.minimum(lo + m, len(order) - 1)]
                xi, xj, top = local[ci[k]], local[cj[k]], c_over[k]
                d = np.maximum(apart(li, xi, size_i, ring_i), apart(lj, xj, size_j, ring_j))
                better = has & (d < best)
                best = np.where(better, d, best)
                n_over = np.where(better, top, n_over)
                if same.any():
                    d = np.maximum(apart(li, xj, size_i, ring_i), apart(lj, xi, size_j, ring_j))
                    better = has & same & (d < best)
                    best = np.where(better, d, best)
                    n_over = np.where(better, ~top, n_over)
            return best <= reach, n_over

        def code_matches(self):
            i, j, t, u = self._crossings()
            if self._align(self._passes(i, j, t, u)) is None:
                return False
            self._where(i, j, t)
            return True

        def _where(self, i, j, t):
            P = self.P
            at = P[self.A[i], :2] + t[:, None] * (P[self.B[i], :2] - P[self.A[i], :2])
            self._hits = (i, j, at)

        def collide(self):
            if self._plan is None and not self.plan_contacts():
                raise StretchError('the crossings no longer match the design')
            before = self.P[:, :2].copy()
            # A strand is flat: where two parts cross, and close to there, they
            # need only FLAT of a width between them (the base model's cord is
            # round, and a weave of round cords cannot close up to a width apart).
            # Side by side, parts keep the full width.
            plan, full = self._plan, self.width
            none, no = np.zeros(0, dtype=np.intp), np.zeros(0, dtype=bool)
            try:
                self._plan = dict(plan, oi=none, oj=none)
                self.width = full * self.spec['thick']
                worst = super().collide()
                self.width = full
                self._plan = dict(plan, ci=none, cj=none, c_over=no, ni=none, nj=none, n_over=no)
                worst = max(worst, super().collide())
            finally:
                self._plan, self.width = plan, full
            self.touch |= np.abs(self.P[:, :2] - before).max(1) > 1e-7
            # Never quite on the table: the base model lets a part lying on the
            # table stand still while the part on it takes the whole push, sideways too.
            np.maximum(self.P[:, 2], FLOOR * self.width, out=self.P[:, 2])
            if self.stiff:
                self._rigid(before)
            if self.ties:
                mark = self.P[:, :2].copy()
                folds = self._hooks()
                if self.stiff and len(folds):
                    self._rigid(mark, folds)
            self.hold()
            return worst

        def _rigid(self, before, keep=()):
            """A straight strand stays straight: what the contacts did to its
            points becomes the shift and turn of the whole piece that does the
            same to the points they pushed, and as little as possible besides.
            Contacts push a strand sideways and turn it; along itself it only
            moves by its ends (the pull, and the tension at its folds)."""
            P, node, piece, f, n = self.P, self.s_node, self.s_piece, self.s_f, self.stiff
            was = before[node]
            push = P[node, :2] - was
            hit = np.abs(push).max(1) > 1e-9
            own = np.zeros_like(push)
            if len(keep):
                # A fold pushed off the strand it hooks keeps that push (it runs
                # along its legs), and moves with its legs besides.
                folds = np.isin(node, keep)
                own[folds] = push[folds]
                hit &= ~folds
            if not hit.any():
                return
            h = hit.astype(float)
            m = np.bincount(piece, h, minlength=n)
            soft = 0.15 * m / self.s_count
            s0 = m + soft * self.s_count
            s1 = np.bincount(piece, h * f, minlength=n) + soft * self.s_f1
            s2 = np.bincount(piece, h * f * f, minlength=n) + soft * self.s_f2
            r0 = np.column_stack([np.bincount(piece, h * push[:, k], minlength=n) for k in (0, 1)])
            r1 = np.column_stack([np.bincount(piece, h * f * push[:, k], minlength=n) for k in (0, 1)])
            det = s0 * s2 - s1 * s1
            ok = np.abs(det) > 1e-12
            safe = np.where(ok, det, 1.0)
            shift = np.where(ok[:, None], (s2[:, None] * r0 - s1[:, None] * r1) / safe[:, None],
                             r0 / np.maximum(s0, 1e-12)[:, None])
            turn = np.where(ok[:, None], (s0[:, None] * r1 - s1[:, None] * r0) / safe[:, None], 0.0)
            along = before[self.s_hi] - before[self.s_lo]
            along /= np.maximum(np.hypot(along[:, 0], along[:, 1]), 1e-12)[:, None]
            turn -= (turn * along).sum(1)[:, None] * along
            shift -= (shift * along).sum(1)[:, None] * along
            moved = m[piece] > 0
            P[node[moved], :2] = (was + own + shift[piece] + f[:, None] * turn[piece])[moved]

        def _hooks(self):
            """A fold hooks the strand its two legs pass over and under: the
            fold itself stays half a width clear of that strand's centre line.
            Returns the fold points it pushed."""
            hits = getattr(self, '_hits', None)
            over = getattr(self, '_over', None)
            if hits is None or over is None or not len(self.pairs2) or len(over) != len(hits[0]):
                return []
            ci, cj, at = hits
            if not len(ci):
                return []
            P, A, B, w = self.P, self.A, self.B, self.width
            cached = getattr(self, '_hook_cache', None)
            if cached is None or cached[0] is not ci:
                # Per cord, the other strand's piece at its first and at its last crossing.
                first, last = {}, {}
                per = getattr(self, '_per', None) or []
                for c, passes in enumerate(per):
                    for into, (_, k, side) in ((first, passes[0]), (last, passes[-1])) if passes else ():
                        mine, other = (int(ci[k]), int(cj[k])) if side == 0 else (int(cj[k]), int(ci[k]))
                        into[c] = (mine, other, over[k] == side)
                rows = []
                for g, group in enumerate(self.spec['ties']):
                    if len(group) != 2:
                        continue
                    near = [(first if end == 0 else last).get(c) for c, end in group]
                    if near[0] is None or near[1] is None:
                        continue
                    (_, oa, top_a), (_, ob, top_b) = near
                    if (top_a == top_b or self.seg_cord[oa] != self.seg_cord[ob]
                            or abs(oa - ob) > 3 * self.window):
                        continue            # not a hook: both legs pass it the same way, or two strands
                    for seg in range(min(oa, ob), max(oa, ob) + 1):
                        rows.append((g, seg))
                rows = np.array(rows, dtype=int).reshape(-1, 2)
                self._hook_cache = cached = (ci, rows)
            rows = cached[1]
            if not len(rows):
                return []
            tie_of = {g: n for n, g in enumerate(g for g, grp in enumerate(self.spec['ties']) if len(grp) == 2)}
            which = np.array([tie_of[g] for g in rows[:, 0]])
            nodes = self.pairs2[which]
            corner = P[nodes[:, 0], :2]
            seg = rows[:, 1]
            p, q = P[A[seg], :2], P[B[seg], :2]
            d = q - p
            t = np.clip(((corner - p) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
            off = corner - (p + d * t[:, None])
            gap = np.hypot(off[:, 0], off[:, 1])
            # The nearest piece of the hooked strand, fold by fold.
            order = np.lexsort((gap, which))
            lead = order[np.concatenate([[True], which[order][1:] != which[order][:-1]])]
            # Half the hooked strand's own width (the fold lies along its edge).
            half = 0.5 * w if self.seg_scale is None else 0.5 * w * self.seg_scale[seg]
            lead = lead[(gap[lead] < (half if self.seg_scale is None else half[lead])) & (gap[lead] > 1e-9)]
            if not len(lead):
                return []
            need = (half if self.seg_scale is None else half[lead]) - gap[lead]
            normal = off[lead] / gap[lead][:, None]
            sa, sb = A[seg[lead]], B[seg[lead]]
            wa, wb = (1 - t[lead]) * self.inv[sa], t[lead] * self.inv[sb]
            mine = np.maximum(self.inv[nodes[lead, 0]], self.inv[nodes[lead, 1]])
            total = mine + wa * wa + wb * wb
            push = np.where(total > 1e-12, need / np.maximum(total, 1e-12), 0.0)
            for col in (0, 1):
                np.add.at(P, (nodes[lead, col], slice(0, 2)), normal * (push * mine)[:, None])
            np.add.at(P, (sa, slice(0, 2)), -normal * (push * wa)[:, None])
            np.add.at(P, (sb, slice(0, 2)), -normal * (push * wb)[:, None])
            return [int(k) for k in nodes[lead].ravel()]

        # -------------------------------------------------------- ties and ends
        def pull_ties(self, k=0.3, limit=0.15):
            """Tension at a fold or joint: it moves toward the middle of its
            neighbours along the pieces that meet there."""
            cap = limit * self.width
            for g, group in enumerate(self.spec['ties']):
                nodes = self.ties[g]
                beside = np.array([self.P[idx + (1 if end == 0 else -1), :2] for (c, end), idx in zip(group, nodes)])
                here = self.P[nodes[0], :2]
                move = (beside.mean(0) - here) * k
                size = float(np.hypot(*move))
                if size > cap:
                    move *= cap / size
                self.P[nodes, :2] = here + move

        def join(self):
            P = self.P
            if len(self.pairs2):
                mid = (P[self.pairs2[:, 0], :2] + P[self.pairs2[:, 1], :2]) / 2
                P[self.pairs2[:, 0], :2] = mid
                P[self.pairs2[:, 1], :2] = mid
            for nodes in self.more:
                P[nodes, :2] = P[nodes, :2].mean(0)

        def hold(self):
            """Held ends where they are held, tied ends together, straight strands straight."""
            P = self.P
            if len(self.pin_node):
                P[self.pin_node, :2] = self.pin_xy
            self.join()
            if self.stiff:
                a, b = P[self.s_lo, :2], P[self.s_hi, :2]
                P[self.s_node, :2] = a[self.s_piece] + self.s_f[:, None] * (b - a)[self.s_piece]

        def shrink(self, groups, gentle=1.0, limit=0.1):
            """Closed cords have no ends to pull: each set of them that hangs
            together is drawn in toward its middle, every part by the same
            share (SONO's shrinking), no point more than limit widths a step.
            The contacts then push apart what came too close."""
            for group in groups:
                idx = np.concatenate([np.arange(*self.ranges[c]) for c in group])
                xy = self.P[idx, :2]
                middle = xy.mean(0)
                far = float(np.hypot(*(xy - middle).T).max())
                if far > 1e-9:
                    share = min(0.03, limit * self.width / far) * gentle
                    self.P[idx, :2] = middle + (xy - middle) * (1 - share)

        def cord_lengths(self):
            seglen = self._lengths()
            return np.array([seglen[s0:s1].sum() for s0, s1 in self.seg_ranges])

        def move_ends(self, gentle=1.0, limit=0.15, back=False, whole=False):
            """Each free end is drawn outward by the cord its run has given up,
            so the run keeps its length, in line with where its tail leaves
            the knot."""
            pulls = self.spec['pulls']
            if not pulls:
                return 0.0
            lengths = self.cord_lengths()
            cap = limit * self.width * gentle
            share = {}
            for r, run in enumerate(self.spec['runs']):
                if run['ends']:
                    share[r] = (run['length'] - float(lengths[run['cords']].sum())) / run['ends']
            moved = 0.0
            for pull in pulls:
                c, end, way = pull['cord'], pull['end'], pull['way']
                idx = self.end_index(c, end)
                # Back in as fast as a point may move; out only as hard as the pull is.
                step = float(np.clip(share[pull['run']], -limit * self.width,
                                     0.0 if back else 1e9 if whole else cap))
                if step < 0:
                    # Never so far that the end slips back through its last crossing.
                    room = 0.0
                    if self.now is not None and c < len(self.now) and self.now[c]:
                        tail = self.now[c][0][1] if end == 0 else float(lengths[c]) - self.now[c][-1][1]
                        room = max(0.0, tail - self.width)
                    elif self.now is not None:
                        room = max(0.0, float(lengths[c]) - self.width)
                    step = max(step, -room)
                if back and step == 0.0:
                    continue
                p = self.P[idx, :2] + step * way
                anchor = self._anchor(c, end)
                if anchor is not None:
                    off = p - anchor
                    side = off - (off @ way) * way
                    size = float(np.hypot(*side))
                    if size > cap:
                        side *= cap / size
                    p = p - side
                self.P[idx, :2] = p
                moved += step
            return moved

        def _anchor(self, c, end):
            """A point of the tail an end is lined up with: half way between
            the end and where its cord first crosses anything (else its other
            end). Lined up with the crossing itself, a tail that leaves the
            knot beside it would stay bent and push the whole knot along."""
            lo, hi = self.ranges[c]
            if self.is_stiff[c]:
                return self.P[hi - 1 if end == 0 else lo, :2].copy()    # a straight strand: its other end
            xy = self.P[lo:hi, :2] if end == 0 else self.P[lo:hi, :2][::-1]
            s = _arc(xy)
            tail = s[-1]
            if self.now is not None and c < len(self.now) and self.now[c]:
                tail = self.now[c][0][1] if end == 0 else s[-1] - self.now[c][-1][1]
            at = min(max(0.5 * tail, 2 * self.h), s[-1])
            return np.array([np.interp(at, s, xy[:, 0]), np.interp(at, s, xy[:, 1])])

        def settle(self, g=None):
            z = self.P[:, 2]
            z[self.inv > 0] -= (simulate.GRAVITY if g is None else g) * self.width
            np.maximum(z, FLOOR * self.width, out=z)

        def signature(self, count=9):
            """A few points along every movable piece, the same share of the way
            along it each time: how far the cords have moved between two states."""
            out = []
            for c in range(self.spec['movable']):
                lo, hi = self.ranges[c]
                xy = self.P[lo:hi, :2]
                if self.closed[c]:
                    # A ring has no first point to count from: its middle and its box.
                    box = np.array([xy.mean(0), xy.min(0), xy.max(0)])
                    out.append(np.repeat(box, count // 3, axis=0))
                    continue
                s = _arc(xy)
                at = np.linspace(0, s[-1], count)
                out.append(np.column_stack([np.interp(at, s, xy[:, 0]), np.interp(at, s, xy[:, 1])]))
            return np.vstack(out) if out else np.zeros((0, 2))

        def state(self):
            m = self.spec['movable']
            core = None
            hits = getattr(self, '_hits', None)
            if hits is not None and len(hits[0]):
                core = hits[2].mean(0)
            return dict(cords=[self.P[lo:hi, :2].copy() for lo, hi in self.ranges[:m]], core=core,
                        now=[list(row) for row in (self.now or [[] for _ in self.ranges])[:m]])

        def gaps(self):
            """How much cord lies between each two crossings that follow each other along a cord."""
            out = []
            pulled = {(pull['cord'], pull['end']) for pull in self.spec['pulls']}
            lengths = self.cord_lengths()
            for c, row in enumerate((self.now or [])[:self.spec['movable']]):
                at = [entry[1] for entry in row]
                if at and not self.closed[c]:       # and from a fold or a held end to its first crossing
                    at = ([] if (c, 0) in pulled else [0.0]) + at + ([] if (c, 1) in pulled else [float(lengths[c])])
                out += [b - a for a, b in zip(at, at[1:])]
            return np.array(out)

        def now_has_crossings(self):
            if self.now is None:
                self.code_matches()
            return any(self.now[c] for c in range(self.spec['movable'])) if self.now else False

    return Rope


_ROPE = None


def _rope():
    global _ROPE
    if _ROPE is None:
        _ROPE = _rope_class()
    return _ROPE


def _keyed(row):
    """A cord's passes as ((crossing, on top there), position): a cord that
    crosses itself passes that crossing twice, once over and once under."""
    return [((k, bool(top)), float(pos)) for k, pos, top in row]


def _pull_ways(scene):
    """Which way each free end is pulled: the way its tail points. The two
    ends of one cord are pulled exactly apart when their tails point about
    opposite ways, and along the line through them when the tails stand at an
    angle (pulled each its own way, the cord would be dragged off sideways);
    both ends of a bight in a bend point the same way, and are pulled that way."""
    ways = {}
    run_of = {m: r for r, run in enumerate(scene.runs) for m in run}
    by_run = {}
    for m, end in scene.free:
        by_run.setdefault(run_of[m], []).append((m, end))
    for r, ends in by_run.items():
        tails = []
        for m, end in ends:
            line = scene.pieces[m]['line']
            tip = line[0] if end == 0 else line[-1]
            inner = line[::1] if end == 0 else line[::-1]
            way = np.zeros(2)
            for p in inner[1:]:
                if float(np.hypot(*(tip - p))) > 1e-6:
                    way = _unit(tip - p)
                    break
            tails.append((tip, way))
        for (m, end), (tip, way) in zip(ends, tails):
            ways[(m, end)] = way
        if len(ends) == 2:
            (p1, t1), (p2, t2) = tails
            turn = float(t1 @ t2)
            if turn < -math.cos(math.radians(25)):
                d = _unit(t1 - t2)                      # all but opposite: exactly opposite
            elif turn < 0.5 and float(np.hypot(*(p1 - p2))) > 1e-6:
                d = _unit(p1 - p2)                      # at an angle: apart, along the line through the ends
            else:
                continue                                # side by side (a bight): each along its tail
            ways[ends[0]], ways[ends[1]] = d, -d
    return ways, run_of


class _Pull:
    """One stretch: the rope built from a scene and pulled until it jams."""

    def __init__(self, scene, ends='keep_length', slack=None):
        """slack: per run, cord it has besides what its pieces measure (strands
        that were drawn curved and are pulled as the straight ribbons they are):
        the free ends are drawn out by it too, so the cord keeps its length."""
        simulate = _tools()[0]
        self.scene, self.mode = scene, ends
        self.width = scene.reach
        # Straight strands need fewer points than curved ones (two between crossings a width apart).
        every_straight = self.every_straight = bool(scene.pieces) and all(p['straight'] for p in scene.pieces)
        self.h = self.width * (STRAIGHT_SPACING if every_straight else simulate.SPACING)
        pieces = scene.pieces + scene.walls
        cords = [p['line'] for p in pieces]
        closed = [p['ring'] for p in pieces]
        ways, run_of = _pull_ways(scene)
        pins = dict(scene.pins)
        pulls = []
        for m, end in scene.free:
            if ends == 'hold':
                pins[(m, end)] = scene.pieces[m]['line'][0 if end == 0 else -1].copy()
            else:
                pulls.append(dict(cord=m, end=end, way=ways[(m, end)], run=run_of[m]))
        runs = [dict(cords=np.array(run), length=0.0, ends=sum(1 for p in pulls if p['run'] == r))
                for r, run in enumerate(scene.runs)]
        stiff = [m for m, p in enumerate(scene.pieces) if p['straight']]
        # Folded or straight strands are flat ribbons; a cord tied in a knot is round.
        thick = FLAT if (stiff or scene.ties) else 1.0
        # Each cord's own width as a share of the widest (None when all are the same):
        # two parts that touch keep half of each one's width between their centre lines.
        shares = [min((p['width'] + scene.gap) / max(self.width, 1e-9), 1.5) for p in pieces]   # 1.5: within PAIR_REACH
        shares = None if all(abs(share - 1.0) < 1e-9 for share in shares) else shares
        self.spec = dict(movable=len(scene.pieces), pins=pins, ties=scene.ties, pulls=pulls, runs=runs, stiff=stiff,
                         thick=thick, links=[tuple(group) for group in scene.ties if len(group) == 2], shares=shares)
        self.closed = closed
        self.rope = _rope()(cords, self.width, closed, self.h, self.spec, [[] for _ in cords])
        lengths = self.rope.cord_lengths()
        for r, run in enumerate(runs):
            run['length'] = float(lengths[run['cords']].sum()) + float((slack or {}).get(r, 0.0))
        self.scale = [float(lengths[m]) / max(p['length'], 1e-9) for m, p in enumerate(pieces)]
        self.pieces = pieces
        self.problems = []
        self._read_code()
        # Closed cords that hang together (they cross each other), for Rope.shrink.
        ring = [m for m, p in enumerate(scene.pieces) if p['ring']]
        owner = {m: m for m in ring}

        def find(x):
            while owner[x] != x:
                x = owner[x]
            return x
        where = {}
        for c in ring:
            for k, _ in self.rope.reference[c]:
                if k in where and find(where[k]) != find(c):
                    owner[find(c)] = find(where[k])
                where[k] = c
        sets = {}
        for m in ring:
            sets.setdefault(find(m), []).append(m)
        self.rings = list(sets.values())
        self.first = dict(lengths=lengths[:len(scene.pieces)].copy(),
                          passes=[dict(_keyed(row)) for row in self.rope.now[:len(scene.pieces)]])
        self.steps = 0
        self.retries = 0
        self.already = False        # True: it was tight to begin with, and nothing was moved
        self.stopped_by = 'jammed'
        self.reached = 1.0
        self.history = []

    def _owner(self, cord, position):
        piece = self.pieces[cord]
        s = position / self.scale[cord]
        if piece['ring']:
            s %= max(piece['length'], 1e-9)
        for strand in piece['strands']:
            if s <= strand['hi'] + 1e-9:
                return strand['name']
        return piece['strands'][-1]['name']

    def _read_code(self):
        """The crossing code of the rope as built, over and under as the app draws them."""
        rope, scene = self.rope, self.scene
        rope.find_pairs()
        i, j, t, u = rope._crossings()
        per = rope._passes(i, j, t, u)
        where = {}
        for c, passes in enumerate(per):
            for s, k, side in passes:
                where.setdefault(k, {})[side] = (c, s)
        P = rope.P
        top, self.owners = {}, {}
        for k in range(len(i)):
            point = P[rope.A[i[k]], :2] + t[k] * (P[rope.B[i[k]], :2] - P[rope.A[i[k]], :2])
            sa = self._owner(where[k][0][0], where[k][0][1])
            sb = self._owner(where[k][1][0], where[k][1][1])
            over, _ = scene.on_top(sa, sb, point)
            top[k] = 0 if over == sa else 1
            self.owners[k] = (sa, sb, over)
        rope.reference = [[(k, top[k] == side) for _, k, side in passes] for passes in per]
        # Heights to start from: up at every over pass, down at every under pass.
        simulate = _tools()[0]
        for c, passes in enumerate(per):
            if not passes:
                continue
            lo, hi = rope.ranges[c]
            s = _arc(P[lo:hi])
            levels = [simulate.LEVEL if top[k] == side else -simulate.LEVEL for _, k, side in passes]
            P[lo:hi, 2] = simulate.profile(s, [x[0] for x in passes], levels, rope.width) * rope.width
        P[:, 2] -= P[:, 2].min() - FLOOR * rope.width
        if not rope.code_matches():
            raise StretchError('the crossings of the cords could not be read')

    # ------------------------------------------------------------- pulling
    def run(self, progress=None, cancel=None, max_steps=MAX_STEPS, time_limit=TIME_LIMIT):
        simulate = _tools()[0]
        Rope = _rope()
        rope = self.rope
        began = time.time()
        tell = progress or (lambda *a: None)
        rope.hold()
        # Every over part lifted clear first, nothing moved sideways: where a
        # fold hooks a strand three parts lie on each other, and only the
        # contacts can sort out which goes how high.
        rope.find_pairs()
        if not rope.plan_contacts():
            raise StretchError('the cords touch where they should cross')
        flat = rope.P[:, :2].copy()
        for _ in range(80):
            worst = rope.collide()
            rope.P[:, :2] = flat
            if worst < 0.02 * self.width:
                break
        rope.touch[:] = False
        if not rope.code_matches():
            raise StretchError('the cords touch where they should cross')
        self._keep(rope, 0.0)
        sig = rope.signature()
        marks = [sig]
        knots = [rope.gaps()]
        longs = [float(rope.cord_lengths()[:self.spec['movable']].sum())]
        path = 0.0
        good = (rope.cords(), copy.deepcopy(rope.reference), list(rope.removed), 0, 1)
        gentle, retries, calm = 1.0, 0, 0
        steps, calm_from = 0, None
        if self.every_straight:
            rope.calm, calm_from = True, 0          # nothing to straighten quickly: straight strands are stiff
        self.stopped_by = 'max_steps'
        # Is it tight already? A few steps of the weak pull say: if nothing
        # gives, the full pull is left out (it would squeeze the parts into
        # each other and let them out again, never to quite the same place).
        tried = (rope.cords(), copy.deepcopy(rope.reference), list(rope.removed), rope.calm)
        still = True
        half, start = None, (rope.gaps(), sig)
        for k in range(1, PROBE + 1):
            rope, ok = self._step(rope, PROBE_PULL, k, passes=2 if self.every_straight else COLLIDES + 1)
            if not ok:
                still = False
                break
            if k == PROBE // 2:
                # The first steps press a tight knot a little closer and no more; a
                # loose one goes on giving. So: what moves in the second half?
                half = (rope.gaps(), rope.signature())
        if still:
            knot, mark = rope.gaps(), rope.signature()
            if knot.shape != half[0].shape or mark.shape != half[1].shape:
                still = False
            else:
                # Stiff strands hardly give when pressed: for them, still means still.
                limit = (STRAIGHT_PROBE_STILL if self.every_straight else PROBE_STILL) * self.width

                def moved(since):
                    if len(knot) and since[0].shape == knot.shape:      # the cord between crossings is
                        return float(np.abs(knot - since[0]).max())      # what a knot has to give
                    change = mark - since[1]
                    return float(np.hypot(*(change - change.mean(0)).T).max())
                # Nothing more in the second half, and not much in all: a design
                # that closed up within these few steps was not tight.
                still = moved(half) < limit and moved(start) < PROBE_GIVE * limit
        rope = Rope(tried[0], self.width, self.closed, self.h, self.spec, tried[1])
        rope.removed, rope.calm = list(tried[2]), tried[3]
        rope.find_pairs()
        rope.plan_contacts()
        rope.code_matches()
        if still:
            self.rope, self.steps, self.stopped_by, self.reached = rope, 0, 'jammed', 1.0
            self.already = True
            tell(0.95, 'pulling')
            return self
        while steps < max_steps:
            if cancel is not None and cancel():
                self.stopped_by = 'cancelled'
                break
            if time.time() - began > time_limit:
                self.stopped_by = 'time'
                break
            steps += 1
            rope, ok = self._step(rope, gentle, steps)
            if not ok:
                retries += 1
                self.retries = retries
                cords, reference, removed, steps, kept = good
                rope = Rope(cords, self.width, self.closed, self.h, self.spec, copy.deepcopy(reference))
                rope.removed = list(removed)
                rope.calm = calm_from is not None
                rope.find_pairs()
                rope.plan_contacts()
                rope.code_matches()
                del self.history[kept:]
                del marks[kept:]
                del knots[kept:]
                del longs[kept:]
                path = self.history[-1]['path']
                gentle, calm = max(gentle * 0.5, 1 / 32), 0
                if retries > 30:                    # it will not give: this is as tight as it gets
                    self.stopped_by = 'jammed'
                    break
                continue
            calm += 1
            if calm >= 60 and gentle < 1.0:
                gentle, calm = min(1.0, gentle * 2), 0
            sig = rope.signature()
            path += float(np.hypot(*(sig - marks[-1]).T).mean()) if len(sig) else 0.0
            marks.append(sig)
            knots.append(rope.gaps())
            longs.append(float(rope.cord_lengths()[:self.spec['movable']].sum()))
            self._keep(rope, path)
            if steps % 10 == 0:
                good = (rope.cords(), copy.deepcopy(rope.reference), list(rope.removed), steps, len(self.history))
            since = len(marks) - 1 - (calm_from or 0)
            if since > PATIENCE and len(sig):
                # Still: nothing has changed shape (a jammed knot may yet creep as a whole).
                change = sig - marks[-1 - PATIENCE]
                moved = float(np.hypot(*(change - change.mean(0)).T).max())
                # The knot itself is the cord between its crossings. Once none of that
                # is taken up any more there is no room left between the strands: it is
                # tight, though the cords may still slide through it or turn it round
                # as a whole (pulled at a slant, a stitch has no place to rest).
                knot, was = knots[-1], knots[-1 - PATIENCE]
                tight = bool(len(knot)) and knot.shape == was.shape and float(np.abs(knot - was).sum()) < STILL * self.width
                if calm_from is None:
                    # The quick pull has done what it can: finish calmly, so
                    # the knot comes to rest (see Rope.shorten_implicit).
                    if moved < QUICK_STILL * self.width or tight or steps >= QUICK_STEPS:
                        rope.calm, calm_from = True, len(marks) - 1
                        rope.feel()
                elif tight or moved < (STRAIGHT_STILL if self.every_straight else STILL) * self.width:
                    self.stopped_by = 'jammed'
                    break
                elif not self.spec['pulls'] and longs[-1] > longs[-1 - PATIENCE] * (1 - SHORTER):
                    self.stopped_by = 'jammed'      # no end is drawn out: jammed once it gets no shorter
                    break
            # With a long time allowed the share of it used says little: steps count too
            # (most designs jam within a few hundred), never reaching the end before it is one.
            tell(min(0.95, max(steps / max_steps, (time.time() - began) / time_limit, 0.9 * steps / (steps + 150.0))),
                 'pulling')
        # Finish with a pull too weak to press parts into each other: what the
        # full pull squeezed together comes apart again to a width, no further.
        if self.stopped_by != 'cancelled':
            # The ends may still be behind (they move a little a step): out
            # they go by all the cord the knot gave up, the tails being straight.
            kept = rope.P.copy()
            rope.move_ends(1.0, whole=True)
            rope.hold()
            rope._pairs = None
            if not rope.code_matches():
                rope.P = kept
                rope._pairs = None
                rope.code_matches()
            last = (rope.cords(), copy.deepcopy(rope.reference), list(rope.removed))
            if not rope.calm:
                rope.calm = True
                rope.feel()
            # A large design takes longer to come apart again (a push passes from
            # part to part a step at a time): more steps the more pieces there are.
            least = FINISH // 2 if self.every_straight else FINISH
            for k in range(1, int(least * max(1.0, len(self.scene.pieces) / FINISH_PIECES)) + 1):
                rope, ok = self._step(rope, FINISH_PULL, k, passes=COLLIDES)
                if not ok:
                    rope = Rope(last[0], self.width, self.closed, self.h, self.spec, last[1])
                    rope.removed = list(last[2])
                    rope.find_pairs()
                    rope.plan_contacts()
                    rope.code_matches()
                    break
                if k % 6 == 0:
                    last = (rope.cords(), copy.deepcopy(rope.reference), list(rope.removed))
            # Tails and other parts that touch nothing: dead straight.
            if not self.every_straight and rope._plan is not None:
                kept = rope.P.copy()
                rope.feel()
                rope.shorten_implicit(200.0, 1000.0)
                rope.hold()
                rope.move_ends(1.0, whole=True)         # straightened, a tail is shorter: out again
                rope.hold()
                rope._plan = None
                if not rope.code_matches() or rope.overlap() > 0.2:
                    rope.P = kept
                    rope._plan = None
                    rope.code_matches()
        sig = rope.signature()
        path += float(np.hypot(*(sig - marks[-1]).T).mean()) if len(sig) else 0.0
        self._keep(rope, path)
        self.rope, self.steps = rope, steps
        if self.stopped_by == 'jammed':
            self.reached = 1.0
        else:
            early = float(np.hypot(*(marks[min(PATIENCE, len(marks) - 1)] - marks[0]).T).max()) if len(marks) > 1 else 0.0
            late = float(np.hypot(*(marks[-1] - marks[max(0, len(marks) - 1 - PATIENCE)]).T).max()) if len(marks) > 1 else 0.0
            self.reached = float(np.clip(1.0 - late / max(early, late, 1e-9), 0.0, 0.99)) if late > 0 else 1.0
        if self.stopped_by == 'jammed' and not rope.now_has_crossings():
            self.stopped_by = 'straight'
        tell(0.95, 'pulling')
        return self

    def _step(self, rope, gentle, count, passes=0):
        """One step of the pull, as simulate.tighten takes it: tension, the
        ends drawn out, contacts, and the crossing code checked. Returns the
        rope (a fresh one when its points were spread evenly again) and
        whether the crossings are still the design's."""
        before = None
        if self.every_straight:
            # Stiff strands pass a push along from one to the next only one
            # contact a step, so a wide weave closes slowly: keep some of the
            # last step's motion going (a little: nothing may jump a crossing).
            before = rope.P[:, :2].copy()
            last = getattr(rope, 'last_move', None)
            if last is not None and last.shape == before.shape:
                extra = MOMENTUM * last
                size = np.hypot(extra[:, 0], extra[:, 1])
                big = size > 0.06 * self.width * gentle
                extra[big] *= (0.06 * self.width * gentle / size[big])[:, None]
                rope.P[:, :2] += extra * (rope.inv > 0)[:, None]
                rope.hold()
        if self.every_straight:                 # nothing to shorten but at the folds
            for _ in range(SHORTENS):
                rope.pull_ties(0.3 * gentle, 0.15 * gentle)
        else:
            rope.shrink(self.rings, gentle)
            rope.shorten_implicit(6.0 * gentle, 0.15 * gentle)
            for _ in range(SHORTENS):
                rope.shorten(0.3 * gentle)
                rope.pull_ties(0.3 * gentle, 0.15 * gentle)
            rope.bend()
        rope.settle()
        rope.move_ends(gentle)
        rope.hold()
        if count % 3 == 0 or rope._pairs is None:
            rope.find_pairs()
        if not rope.plan_contacts():
            return rope, False
        for _ in range(passes if passes else (1 if self.every_straight else COLLIDES)):
            rope.collide()
        if not self.every_straight:
            rope.smooth()
        rope.collide()
        rope.move_ends(gentle, back=True)       # what the contacts pushed out again goes back in at the ends
        rope.hold()
        if before is not None:
            rope.last_move = rope.P[:, :2] - before
        if count % 6 == 0:
            rope = rope.resampled()
        return rope, rope.code_matches()

    def _keep(self, rope, path):
        state = rope.state()
        state['path'] = path
        self.history.append(state)

    def picks(self, count, upto=None):
        """count states evenly spaced along the way the cords moved, the last one
        the end (or state number upto, when the strands can draw no further)."""
        history = self.history if upto is None else self.history[:upto + 1]
        paths = np.array([s['path'] for s in history])
        total = paths[-1]
        out = []
        for k in range(1, count + 1):
            if total <= 0:
                out.append(history[-1])
                continue
            out.append(history[int(np.argmin(np.abs(paths - total * k / count)))])
        out[-1] = history[-1]
        return out


# ----------------------------------------------------------- from cords to strands
class _Fitter:
    """Turns states of the rope into strand shapes: each strand keeps its place
    between the crossings either side of it, and is fitted to the cord there."""

    def __init__(self, scene, pull):
        self.scene, self.pull = scene, pull
        NativeCurve = _tools()[3]
        s = scene.settings
        self.curve = NativeCurve(s['base'], s['mult'], s['exp'])
        self.width = scene.thick
        self.errors = {}
        self.was_straight = {}
        for name in scene.movable:
            strand = scene.by_name[name]
            start, cp1, cp2, end, centre = scene._handles(strand)
            chord = end - start
            n = float(chord @ chord)
            straight = centre is None and n > 1e-9
            where = []
            if straight:
                for cp in (cp1, cp2):
                    t = float((cp - start) @ chord) / n
                    off = float(np.hypot(*(cp - start - t * chord)))
                    if off > 0.01:
                        straight = False
                    where.append(t)
            self.was_straight[name] = tuple(where) if straight else None

    def _cut(self, xy, s, a, b, ring, count=FIT_POINTS):
        total = s[-1]
        if ring and b < a:
            b += total
        at = np.linspace(a, b, count)
        if ring:
            at = at % total
        return np.column_stack([np.interp(at, s, xy[:, 0]), np.interp(at, s, xy[:, 1])])

    def lines(self, state, share):
        """Per movable strand: the points of the cord it draws in this state,
        from its start to its end, and the cord's direction at both."""
        scene, pull = self.scene, self.pull
        out = {}
        room = JOINT_ROOM * self.width
        for m, piece in enumerate(scene.pieces):
            xy = state['cords'][m]
            ring = piece['ring']
            if ring:
                xy = np.vstack([xy, xy[:1]])
            s = _arc(xy)
            total = s[-1]
            scale = pull.scale[m]
            first = pull.first['passes'][m]
            now = [(k, pos) for k, pos in _keyed(state['now'][m]) if k in first]
            long0 = float(pull.first['lengths'][m])
            if ring and now:
                k0, p0 = now[0]
                x = [(first[k] - first[k0]) % long0 for k, _ in now] + [long0]
                y = [(pos - p0) % total for _, pos in now] + [total]
                order = np.argsort(x)
                x, y = np.array(x)[order], np.maximum.accumulate(np.array(y)[order])
                place = lambda a: (np.interp((a - first[k0]) % long0, x, y) + p0) % total
                marks = np.array(sorted(pos for _, pos in now))
            else:
                x = np.array([0.0] + [first[k] for k, _ in now] + [long0])
                y = np.array([0.0] + [pos for _, pos in now] + [total])
                x = np.maximum.accumulate(x + np.arange(len(x)) * 1e-9)
                y = np.maximum.accumulate(y)
                place = lambda a: float(np.interp(a, x, y))
                marks = y[1:-1]
            strands = piece['strands']
            def clear(at):
                """A joint's place, kept clear of the crossings either side of it:
                the stretch between two crossings is drawn in from both, so the
                joints in it stay in order and apart."""
                if not len(marks):
                    return at
                below = marks[marks <= at]
                above = marks[marks > at]
                lo = below[-1] if len(below) else (marks[-1] - total if ring else None)
                hi = above[0] if len(above) else (marks[0] + total if ring else None)
                if lo is not None and hi is not None:
                    keep = min(room, (hi - lo) / 3)
                    want = lo + keep + (at - lo) / max(hi - lo, 1e-9) * (hi - lo - 2 * keep)
                elif lo is not None:
                    keep = min(room, (total - lo) / 3)
                    want = lo + keep + (at - lo) / max(total - lo, 1e-9) * (total - lo - keep)
                else:
                    keep = min(room, hi / 3)
                    want = at / max(hi, 1e-9) * (hi - keep)
                at = at + share * (want - at)
                return at % total if ring else at
            joints = [0.0 if not ring else clear(place(strands[0]['lo'] * scale))]
            for strand in strands[:-1]:
                joints.append(clear(place(strand['hi'] * scale)))
            joints.append(total if not ring else joints[0])
            for n, strand in enumerate(strands):
                a, b = joints[n], joints[n + 1]
                if ring and n == len(strands) - 1 and b <= a:
                    b += total
                pts = self._cut(xy, s, a, b, ring)
                out[strand['name']] = dict(points=pts, forward=strand['forward'], piece=m, order=n)
        # Directions at the joints: shared by the two strands of a joint inside a piece.
        for m, piece in enumerate(scene.pieces):
            names = [strand['name'] for strand in piece['strands']]
            for n, name in enumerate(names):
                pts = out[name]['points']
                t0, t1 = _unit(pts[1] - pts[0]), _unit(pts[-1] - pts[-2])
                if n > 0 or piece['ring']:
                    prev = out[names[n - 1]]['points']
                    t0 = _unit(pts[1] - prev[-2])
                if n < len(names) - 1 or piece['ring']:
                    nxt = out[names[(n + 1) % len(names)]]['points']
                    t1 = _unit(nxt[1] - pts[-2])
                out[name]['ways'] = (t0, t1)
        for name, got in out.items():
            if not got['forward']:
                got['points'] = got['points'][::-1]
                t0, t1 = got['ways']
                got['ways'] = (-t1, -t0)
        return out

    middle = True       # strands may have their middle control point placed (stretch's middle)

    def shapes(self, states, shares, shifts, plain_only=()):
        """The strand shapes of several states at once (one fit for all).
        plain_only: strands to draw with their two handles alone (True: all)."""
        self.centred = [set() for _ in states]      # per state: the strands drawn with their middle point
        jobs, plain = [], []
        tolerance = max(1.0, STRAIGHT * self.width)
        for n, (state, share, shift) in enumerate(zip(states, shares, shifts)):
            lines = self.lines(state, share)
            shape = {}
            for name, got in lines.items():
                pts = got['points'] + shift
                start, end = pts[0], pts[-1]
                chord = end - start
                length = float(np.hypot(*chord))
                bow = 0.0
                if length > 1e-9:
                    bow = float(np.abs((pts[:, 0] - start[0]) * chord[1] - (pts[:, 1] - start[1]) * chord[0]).max() / length)
                    back = float(((pts - start) @ chord).min() / length)
                else:
                    back = -1.0
                if length > 1e-9 and bow <= tolerance and back > -tolerance:
                    a, b = self.was_straight.get(name) or (0.0, 1.0)
                    shape[name] = self._shape(start, start + a * chord if a else start,
                                              end - (1 - b) * chord if b != 1 else end, end)
                    self.errors[(n, name)] = bow
                else:
                    jobs.append((n, name, pts, got['ways']))
            plain.append(shape)
        if jobs:
            P = np.array([job[2] for job in jobs])
            m = np.full(len(jobs), P.shape[1])
            way = lambda v: tuple(float(x) for x in v) if np.any(v) else None
            led = self.curve.fit_spans(P, m, [way(job[3][0]) for job in jobs], [way(job[3][1]) for job in jobs])
            loose = self.curve.fit_spans(P, m, [None] * len(jobs), [None] * len(jobs))
            centred = {}                        # strands drawn with their middle point: where it was a frame ago
            for (n, name, pts, ways), a, b in zip(jobs, led, loose):
                pick = a
                # With the cord's own direction at both ends where it can (no kink at
                # a joint); ends left free only where that strays much further.
                if a[0] is None or (b[0] is not None and a[1] > max(2.0 * b[1], 0.12 * self.width)):
                    pick = b
                if pick[0] is None:
                    start, end = pts[0], pts[-1]
                    curve = (start, start + (end - start) / 3, start + (end - start) * 2 / 3, end)
                    chord = end - start
                    length = max(float(np.hypot(*chord)), 1e-9)
                    error = float(np.abs((pts[:, 0] - start[0]) * chord[1] - (pts[:, 1] - start[1]) * chord[0]).max() / length)
                else:
                    curve, error = pick[0], pick[1]
                shape = self._shape(pts[0], curve[1], curve[2], pts[-1])
                plain[n][name] = shape
                self.errors[(n, name)] = float(error)
                if not (self.scene.settings['third'] and self.middle) or plain_only is True or name in plain_only:
                    continue
                # Two handles draw one bend. Where the cord turns more than that within
                # this strand, the middle control point is placed as well.
                settings = self.scene.settings
                strays = _strays(settings, shape, pts)
                before = centred.get(name)
                if before is None and strays <= max(1.5, CENTRE_FROM * self.width):
                    continue
                starts = [before] if before is not None else []
                starts += [None, np.concatenate([curve[1], np.asarray(_along(curve_points(
                    settings, pts[0], curve[1], curve[2], pts[-1]), 3)[1]), curve[2]])]
                best = None
                for start in starts:
                    found = _fit_centre(settings, pts, ways, start)
                    if found is None:
                        continue
                    with_centre = {'start': _pt(pts[0]), 'end': _pt(pts[-1]), 'control_point1': _pt(found[0]),
                                   'control_point2': _pt(found[2]), 'control_point_center': _pt(found[1]),
                                   'control_point_center_locked': True}
                    far = _strays(settings, with_centre, pts)
                    if best is None or far < best[0]:
                        best = (far, with_centre, np.concatenate(found))
                    if before is not None and start is before and far <= max(1.5, CENTRE_FROM * self.width):
                        break                   # the place it had a frame ago still fits: no need to look further
                if best is not None and (best[0] < CENTRE_GAIN * strays or (before is not None and best[0] <= strays)):
                    plain[n][name] = best[1]
                    self.errors[(n, name)] = float(best[0])
                    centred[name] = best[2]
                    self.centred[n].add(name)
        return plain

    @staticmethod
    def _shape(start, cp1, cp2, end):
        cp1, cp2 = np.asarray(cp1, dtype=float), np.asarray(cp2, dtype=float)
        return {'start': _pt(start), 'end': _pt(end), 'control_point1': _pt(cp1), 'control_point2': _pt(cp2),
                'control_point_center': _pt((cp1 + cp2) / 2), 'control_point_center_locked': False}


def _masks(scene, first, shape):
    """The masks of a shape: their ends follow their first strand, and every
    erase box rides on the crossing it erases (as MaskedStrand.carry_boxes)."""
    identify = _tools()[2]
    out = {}
    for m in scene.masks:
        name = m['layer_name']
        if name not in first:
            continue
        a, b = scene.mask_parts[name]
        was = first[name]
        lead = shape.get(a)
        entry = {'start': lead['start'] if lead else was['start'], 'end': lead['end'] if lead else was['end'],
                 'control_point1': None, 'control_point2': None,
                 'control_point_center': was['control_point_center'],
                 'control_point_center_locked': was['control_point_center_locked'],
                 'deletion_rectangles': copy.deepcopy(was['deletion_rectangles'])}
        if a in scene.by_name and b in scene.by_name and (entry['deletion_rectangles'] or lead or b in shape):
            before = scene.crossings_of(a, b)
            # where the two strands' ends were (a strand that is not picked is in no frame)
            ends = {n: first[n] if n in first else {end: _pt(_xy(scene.by_name[n][end])) for end in ('start', 'end')}
                    for n in (a, b)}
            after_a, after_b = scene.drawn(a, shape), scene.drawn(b, shape)
            after = _cross_points(after_a, after_b)
            if after and before and isinstance(was['control_point_center'], tuple):
                old = np.array(was['control_point_center'])
                k = int(np.argmin([np.hypot(*(c[0] - old)) for c in before]))
                if len(after) == len(before):
                    entry['control_point_center'] = _pt(after[k][0] + (old - before[k][0]))
            for rect in entry['deletion_rectangles']:
                corners = identify._corners(rect)
                if not corners:
                    continue
                middle = np.mean(np.array(corners), axis=0)
                # A box on the joint of its two strands (it keeps the mask off the place
                # where one is attached to the other) goes with that joint, not with a crossing.
                joint = None
                for end_a in ('start', 'end'):
                    for end_b in ('start', 'end'):
                        was_a, was_b = np.array(ends[a][end_a]), np.array(ends[b][end_b])
                        if np.hypot(*(was_a - was_b)) < 1.5:
                            away = float(np.hypot(*(was_a - middle)))
                            if joint is None or away < joint[0]:
                                joint = (away, was_a, np.array((shape.get(a) or ends[a])[end_a]))
                nearest = min((float(np.hypot(*(c[0] - middle))) for c in before), default=math.inf)
                on = [k for k, c in enumerate(before) if identify._inside(c[0], corners)]
                room = 0.35 * max(scene.width.get(a, 0.0), scene.width.get(b, 0.0)) + 1.0
                if joint is not None and joint[0] < nearest:
                    shift = joint[2] - joint[1]
                    move = lambda p: _pt(np.asarray(p, dtype=float) + shift)
                elif before and len(after) == len(before) and not on:
                    # A box on no crossing (it tidies the mask somewhere between them) drifts
                    # with the crossings around it, the nearer the more.
                    weight = np.array([1.0 / (np.hypot(*(c[0] - middle)) + 1.0) for c in before])
                    shift = sum(w * (c1[0] - c0[0]) for w, c0, c1 in zip(weight, before, after)) / weight.sum()
                    move = lambda p: _pt(np.asarray(p, dtype=float) + shift)
                elif before and len(after) == len(before):
                    k = int(np.argmin([np.hypot(*(c[0] - middle)) for c in before]))
                    (c0, a0, b0, _), (c1, a1, b1, _) = before[k], after[k]
                    det = a1[0] * b1[1] - a1[1] * b1[0]
                    if abs(det) < 0.05:
                        det = math.copysign(0.05, det if det else 1.0)
                    move = lambda p: _pt(c1 + (b1 * (a0[0] * (p[1] - c0[1]) - a0[1] * (p[0] - c0[0]))
                                               - a1 * (b0[0] * (p[1] - c0[1]) - b0[1] * (p[0] - c0[0]))) / det)
                else:
                    # No crossing to ride on: the box goes with the nearest point of its first strand.
                    old_a = scene.drawn(a, None)
                    k = int(np.argmin(np.hypot(*(old_a - middle).T)))
                    shift = after_a[k] - old_a[k]
                    move = lambda p: _pt(np.asarray(p, dtype=float) + shift)
                if before and len(after) == len(before):
                    wide = (scene.width.get(a, 0.0), scene.width.get(b, 0.0))
                    move = _kept_clear(corners, move, [c[0] for c in before], after, on, room, wide)
                _move_box(rect, move)
        out[name] = entry
    return out


def _kept_clear(corners, move, before, after, on, room, wide):
    """A moved erase box must erase what it erased: the crossings it was on (on:
    their numbers) stay inside it, the others of its two strands stay outside,
    and none comes nearer its edge than room (there the app's drawing and the
    reading of it are in doubt) unless it was so before. In a knot pulled
    small a box of the size it was drawn would cover the crossings next to its
    own. So it is made smaller about its own crossings and brought over them
    until it is clear again; failing that, a box on one crossing becomes the
    patch where its two strands (wide: their widths) lie on each other there,
    and a box on none a small one out of the crossings' way. after: the
    crossings as (point, direction of the one strand, of the other, ...).
    Returns the move to use."""
    identify = _tools()[2]
    points = [np.asarray(c[0], dtype=float) for c in after]

    def amiss(box, crossings):
        out = set()
        for k, c in enumerate(crossings):
            inside = identify._inside(c, box)
            if inside != (k in on) or _edge_distance(c, box) < room:
                out.add(k)
        return out
    allowed = amiss([np.asarray(p, dtype=float) for p in corners], before)
    box = [np.asarray(move(p), dtype=float) for p in corners]
    if amiss(box, points) <= allowed:
        return move
    centre = np.mean(box, axis=0)
    anchor = np.mean([points[k] for k in on], axis=0) if on else centre
    tries = []
    for n in range(1, 13):
        for over in ((0.0, 0.5, 1.0) if on else (0.0,)):
            tries.append([anchor + (p + over * (anchor - centre) - anchor) * 0.8 ** n for p in box])
    if len(on) == 1:
        c, along, across = points[on[0]], np.asarray(after[on[0]][1], dtype=float), np.asarray(after[on[0]][2], dtype=float)
        along, across = along / max(np.hypot(*along), 1e-9), across / max(np.hypot(*across), 1e-9)
        lean = max(0.3, abs(along[0] * across[1] - along[1] * across[0]))
        for more in (1.15, 1.0, 0.85, 0.7):
            u, v = along * more * wide[1] / (2 * lean), across * more * wide[0] / (2 * lean)
            tries.append([c - u - v, c + u - v, c + u + v, c - u + v])
    elif not on:
        for _ in range(3):
            for c in points:
                away = centre - c
                if np.hypot(*away) < room + 4.0:
                    centre = c + (away / np.hypot(*away) if np.hypot(*away) > 1e-6 else np.array([1.0, 0.0])) * (room + 4.0)
        tries.append([centre + (p - anchor) * 3.0 / max(np.hypot(*(p - anchor)), 1e-9) for p in box])
    best = min(tries, key=lambda made: len(amiss(made, points) - allowed))     # the first of the least amiss
    to = {tuple(np.round(np.asarray(p, dtype=float), 6)): q for p, q in zip(corners, best)}
    shift = np.mean(best, axis=0) - centre
    return lambda p: _pt(to.get(tuple(np.round(np.asarray(p, dtype=float), 6)), np.asarray(move(p), dtype=float) + shift))


def _move_box(rect, move):
    keys = ('top_left', 'top_right', 'bottom_right', 'bottom_left')
    if all(k in rect for k in ('top_left', 'bottom_right')):
        for key in keys:
            if key in rect:
                kind = type(rect[key])
                x, y = move(rect[key])
                rect[key] = [x, y] if kind is list else (x, y)
    elif all(k in rect for k in ('x', 'y', 'width', 'height')):
        x, y = move((float(rect['x']) + float(rect['width']) / 2, float(rect['y']) + float(rect['height']) / 2))
        rect['x'], rect['y'] = x - float(rect['width']) / 2, y - float(rect['height']) / 2


def _reads(scene):
    """How the picked cords cross, cord by cord and in order: the two strands
    of each crossing and the one on top."""
    return [[(tuple(sorted(scene.found[k]['strands'])), scene.found[k]['strands'][scene.found[k]['over']])
             for k, _ in row] for row in scene.code_rows()]


def _straightened(scene, first):
    """The design with the strands drawn straight that pulling straightens: a
    curved strand that runs from one sharp turn (or end of its cord) to the
    next is a flat ribbon between two folds, drawn loose. They are drawn
    straight together, all those of the cords that hang together by their
    crossings, and only when the cords then cross just as they did: the same
    strands in the same order along every cord, the same one on top. (One
    strand of a twisted pair drawn straight alone would keep its crossings
    too, and be wrong.) Returns (project, scene), or None when nothing is
    drawn straight."""
    welded = {j for pair in scene.welds for j in pair}
    group = list(range(len(scene.chains)))          # cords that cross or are glued to each other

    def find(c):
        while group[c] != c:
            group[c] = group[group[c]]
            c = group[c]
        return c
    for x in scene.found:
        group[find(x['cords'][0])] = find(x['cords'][1])
    for (c1, _), (c2, _) in scene.welds:
        group[find(c1)] = find(c2)
    wanted = {}
    for c, chain in enumerate(scene.chains):
        n = len(chain.names)

        def sharp(j):
            """A joint between two picked strands of this cord where it turns sharply."""
            if (j in (0, n) and not chain.ring) or (c, j) in welded:
                return False
            return chain.picked[(j - 1) % n] and chain.picked[j % n] and chain.turn(j) > CORNER

        def ends_here(j):
            if (j in (0, n) and not chain.ring) or (c, j) in welded:
                return True
            return not (chain.picked[(j - 1) % n] and chain.picked[j % n]) or chain.turn(j) > CORNER
        mine = {k for k in range(n) if chain.picked[k] and not chain.straight[k] and ends_here(k) and ends_here(k + 1)}
        # Straight is only a strand whose sharp turns are then folds: the strand beyond each is straight too.
        while True:
            lone = {k for k in mine
                    if any(sharp(j) and not (chain.straight[i % n] or i % n in mine) for j, i in ((k, k - 1), (k + 1, k + 1)))}
            if not lone:
                break
            mine -= lone
        if mine:
            wanted.setdefault(find(c), []).extend(chain.names[k] for k in sorted(mine))
    if not wanted:
        return None
    reads = _reads(scene)

    def drawn_straight(names):
        shape = copy.deepcopy(first)
        for name in names:
            g = shape[name]
            g['control_point1'], g['control_point2'] = g['start'], g['end']
            g['control_point_center'] = _pt((np.array(g['start']) + np.array(g['end'])) / 2)
            g['control_point_center_locked'] = False
        shape.update(_masks(scene, first, shape))
        project = applied(scene.project, shape)
        try:
            made = _Scene(project, scene.movable, scene.gap)
        except Exception:  # noqa: BLE001
            return None
        return (project, made) if _reads(made) == reads else None

    every = [name for names in wanted.values() for name in names]
    got = drawn_straight(every)
    if got is None and len(wanted) > 1:
        kept = []
        for names in wanted.values():
            if drawn_straight(kept + names) is not None:
                kept += names
        got = drawn_straight(kept) if kept else None
    return got


# ------------------------------------------------------------------------ the API
def analyse(project, picked, gap=0.0):
    """What pulling the picked strands would do; see the module's notes for
    the statuses. Quick: no cord is moved."""
    try:
        return _Scene(project, picked, gap).report()
    except Exception as error:  # noqa: BLE001
        return dict(status='nothing', free_ends=0, closed_cords=0, cords=0, knots=[], walls=[],
                    problems=[dict(kind='error', point=None, strands=[], detail=f'the design could not be read: {error}')])


def stretch(project, picked, gap=0.0, ends='keep_length', keep_centre=True, frames=24, progress=None, cancel=None,
            time_limit=None, middle=True):
    """Pull the picked strands tight. Returns dict(frames, report): frames
    from the shape now (frames[0]) to pulled tight (frames[-1]), evenly spaced
    along the way the cords move; report as analyse() gives it, plus

    reached        1.0: jammed everywhere; less: stopped on the way
    stopped_by     'jammed', 'straight' (nothing held: the cords are straight),
                   'time' and 'max_steps' (stopped on the way: stretch again to
                   go on), 'strands' (the strands are too few to draw the cord
                   any tighter: the frames end at the tightest they can draw
                   with every crossing as it was), 'cancelled', 'nothing', 'error'
    fit_error      px: how far the strands as drawn stray from the pulled cord
    length_change  cord length after / before (1.0 with ends='keep_length')
    steps, seconds

    A design that is tight already comes back unchanged (every frame the
    shape now, steps 0). ends: 'keep_length' draws the free ends outward so
    every cord keeps its length; 'hold' keeps them where they are and lets
    the cord get shorter. keep_centre: the middle of the knot stays where it
    is (only when nothing holds the picked strands in place: no strand that
    is not picked touches them, no end is held). progress(share, stage) with
    stage 'reading', 'pulling', 'fitting', 'done'; cancel() is asked before
    every step. time_limit: seconds of pulling allowed (TIME_LIMIT when not
    given, which keeps a call quick; a caller that shows progress and can
    cancel may allow a large weave the half minute it needs). middle: a
    strand whose two handles cannot follow the cord may have its middle
    (third) control point placed as well, where the project has the third
    control point on; False keeps to the two handles."""
    began = time.time()
    tell = progress or (lambda *a: None)
    count = max(2, int(frames or 2))
    if ends not in ('keep_length', 'hold'):
        raise ValueError("ends is 'keep_length' or 'hold'")
    tell(0.0, 'reading')
    try:
        scene = _Scene(project, picked, gap)
        report = scene.report()
    except Exception as error:  # noqa: BLE001
        report = analyse(project, picked, gap)
        report.update(reached=0.0, stopped_by='error', fit_error=0.0, length_change=1.0, steps=0,
                      seconds=time.time() - began)
        if not any(p['kind'] == 'error' for p in report['problems']):
            report['problems'].append(dict(kind='error', point=None, strands=[], detail=str(error)))
        return dict(frames=[{} for _ in range(count)], report=report)
    first = scene.shape_now()
    report.update(reached=1.0, stopped_by='nothing', fit_error=0.0, length_change=1.0, steps=0, seconds=0.0)
    if not scene.pieces:
        report['seconds'] = time.time() - began
        return dict(frames=[copy.deepcopy(first) for _ in range(count)], report=report)
    # A ribbon drawn loose between its folds is pulled as the straight ribbon it is;
    # the design as drawn stays frame 0, and its masks and erase boxes are carried from there.
    drawn, slack = scene, {}
    try:
        straight = _straightened(scene, first)
    except Exception:  # noqa: BLE001
        straight = None
    if straight is not None:
        scene = straight[1]
        long = {name: float(chain.at[k + 1] - chain.at[k]) for chain in drawn.chains for k, name in enumerate(chain.names)}
        now = {name: float(chain.at[k + 1] - chain.at[k]) for chain in scene.chains for k, name in enumerate(chain.names)}
        for r, run in enumerate(scene.runs):
            names = [strand['name'] for m in run for strand in scene.pieces[m]['strands']]
            slack[r] = max(0.0, sum(long.get(name, 0.0) - now.get(name, 0.0) for name in names))
    try:
        pull = _Pull(scene, ends, slack)
        if time_limit is None:
            limits = {}
        else:
            seconds = max(0.1, float(time_limit))
            limits = dict(time_limit=seconds, max_steps=max(MAX_STEPS, int(MAX_STEPS * seconds / TIME_LIMIT)))
        pull.run(lambda f, stage: tell(0.05 + 0.75 * f, stage), cancel, **limits)
    except Exception as error:  # noqa: BLE001
        report.update(reached=0.0, stopped_by='error', seconds=time.time() - began)
        report['problems'].append(dict(kind='error', point=None, strands=[],
                                       detail=f'the strands could not be pulled: {error}'))
        return dict(frames=[copy.deepcopy(first) for _ in range(count)], report=report)
    if pull.already:                    # tight as it is: nothing moves, not by a rounding
        report.update(reached=1.0, stopped_by='jammed', seconds=time.time() - began)
        tell(1.0, 'done')
        still = first if scene is drawn else scene.shape_now()      # but for the strands drawn straight
        return dict(frames=[copy.deepcopy(first)] + [copy.deepcopy(still) for _ in range(count - 1)], report=report)
    tell(0.8, 'fitting')
    shares = [k / (count - 1) for k in range(1, count)]
    fixed = bool(pull.spec['pins']) or bool(report['walls']) or not keep_centre
    fitter = _Fitter(scene, pull)
    fitter.middle = bool(middle)

    def reads_right(state, shape):
        """Drawn by the app, this frame has the crossings the cord had then."""
        return not _check(drawn, pull, shape, {k for row in state['now'] for k, _, _ in row})

    def fit(states, shares):
        """The frames of these states, masks and all."""
        cores = all(state.get('core') is not None for state in [pull.history[0]] + states)
        centre0 = _centre(pull.history[0], cores)
        shifts = [np.zeros(2) if fixed else centre0 - _centre(state, cores) for state in states]
        frames = fitter.shapes(states, shares, shifts)
        used = [set(names) for names in fitter.centred]
        for shape in frames:
            shape.update(_masks(drawn, first, shape))
        # A strand drawn with its middle point can come out with a small loop at a joint
        # (a crossing too many). Such a frame goes back to two handles: first the strands
        # at the wrong crossings, then all, and stays as it was if that reads no better.
        for n, state in enumerate(states):
            if not used[n]:
                continue
            wrong = _check(drawn, pull, frames[n], {k for row in state['now'] for k, _, _ in row})
            if not wrong:
                continue
            kept_errors = dict(fitter.errors)
            for plain_only in ({name for p in wrong for name in p['strands']} & used[n], True):
                if not plain_only:
                    continue
                other = fitter.shapes([state], [shares[n]], [shifts[n]], plain_only)[0]
                other.update(_masks(drawn, first, other))
                errors = {name: e for (k, name), e in fitter.errors.items() if k == 0}
                fitter.errors = dict(kept_errors)
                if reads_right(state, other):
                    frames[n] = other
                    fitter.errors.update({(n, name): e for name, e in errors.items()})
                    break
        return frames

    states = pull.picks(count - 1)
    out = [first] + fit(states, shares)
    wrong = _check(drawn, pull, out[-1])
    limit = None
    if wrong and len(pull.history) > 1:
        # The strands are too few to draw the cord pulled tight (three strands cannot
        # draw a jammed knot). So: the tightest the cord got that they can still draw,
        # the same crossings and all. First the frame that goes wrong, then between
        # it and the one before, state by state.
        number = {id(state): n for n, state in enumerate(pull.history)}
        bad = next((n for n, state in enumerate(states) if not reads_right(state, out[n + 1])), None)
        if bad is not None:
            low = number[id(states[bad - 1])] if bad else 0
            high = number[id(states[bad])]
            while high - low > 1:
                middle = (low + high) // 2
                if reads_right(pull.history[middle], fit([pull.history[middle]], [1.0])[0]):
                    low = middle
                else:
                    high = middle
            limit = low
            while limit > 0:
                states = pull.picks(count - 1, upto=limit)
                out = [first] + fit(states, shares)
                if reads_right(states[-1], out[-1]):
                    break
                limit -= max(1, limit // 8)         # not quite in order along the way: back a little
            if limit <= 0:
                limit, states, out = 0, [pull.history[0]] * (count - 1), [copy.deepcopy(first) for _ in range(count)]
    last = count - 2
    # A frame on the way that the strands cannot draw with every crossing as the cord had it
    # then is held as the frame before it (a frame they draw to the point needs no reading).
    if limit != 0:
        for n in range(last):
            if max([e for (k, _), e in fitter.errors.items() if k == n] or [0.0]) > 1.0 \
                    and not reads_right(states[n], out[n + 1]):
                out[n + 1] = copy.deepcopy(out[n])
    worst = max([e for (n, _), e in fitter.errors.items() if n == last] or [0.0]) if limit != 0 else 0.0
    before = float(pull.first['lengths'].sum()) + sum(slack.values())
    end = pull.history[-1 if limit is None else limit]
    after = float(sum(_arc(np.vstack([c, c[:1]]) if p['ring'] else c)[-1]
                      for c, p in zip(end['cords'], scene.pieces)))
    report.update(reached=float(pull.reached), stopped_by=pull.stopped_by, fit_error=float(worst),
                  length_change=after / max(before, 1e-9), steps=int(pull.steps))
    if limit is None:
        report['problems'] += wrong
    else:
        way = float(pull.history[-1]['path'])
        share = float(pull.history[limit]['path']) / way if way > 0 else 0.0
        report.update(reached=float(np.clip(pull.reached * share, 0.0, 0.99)), stopped_by='strands')
        report['problems'].append(dict(
            kind='too_few_strands', point=None, strands=sorted({name for p in wrong for name in p['strands']}),
            detail=f'these strands cannot bend any tighter: stopped {int(round(100 * report["reached"]))}% of the '
                   'way, the tightest they can draw with every crossing as it was. Split the long strands of the '
                   'knot into shorter ones to go further'))
    report['seconds'] = time.time() - began
    tell(1.0, 'done')
    return dict(frames=out, report=report)


def _centre(state, crossings=True):
    """The middle a stretch keeps in place: of the crossings, else of the cords."""
    if crossings and state.get('core') is not None:
        return state['core']
    pts = np.vstack(state['cords'])
    return (pts.min(0) + pts.max(0)) / 2


def _check(scene, pull, shape, kept=None):
    """Read the stretched design back the way the app draws it: every crossing
    the cords kept (kept: at the time of this shape; at the end when not
    given) must still be there, between the same strands, the same one on top."""
    try:
        after = _Scene(applied(scene.project, shape), scene.movable, scene.gap)
    except Exception as error:  # noqa: BLE001
        return [dict(kind='check', point=None, strands=[], detail=f'the result could not be read back: {error}')]
    want = {}
    if kept is None:
        kept = {k for row in pull.rope.reference for k, _ in row}
    for k, (sa, sb, top) in pull.owners.items():
        if k in kept:
            key = (tuple(sorted((sa, sb))), top)
            want[key] = want.get(key, 0) + 1
    got = {}
    where = {}
    for x in after.found:
        if not any(x['picked']):
            continue
        sa, sb = x['strands']
        key = (tuple(sorted((sa, sb))), sa if x['over'] == 0 else sb)
        got[key] = got.get(key, 0) + 1
        where[key] = x['point']
    problems = []
    for key in sorted(set(want) | set(got)):
        if want.get(key, 0) != got.get(key, 0):
            (sa, sb), top = key
            problems.append(dict(kind='changed_crossing', point=_pt(where[key]) if key in where else None,
                                 strands=[sa, sb],
                                 detail=f'after the fit, {sa} and {sb} cross {got.get(key, 0)} time(s) with {top} '
                                        f'on top instead of {want.get(key, 0)}: the strands there are too few '
                                        'to follow the tight cord'))
    return problems


def blend(before, after, t):
    """The shape a share t of the way from one frame to another (0: before, 1: after)."""
    t = float(t)

    def mix(a, b):
        if a is None or b is None:
            return b if t >= 0.5 else a
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    out = {}
    for name in after:
        b = after[name]
        a = before.get(name, b)
        entry = {}
        for key in ('start', 'end', 'control_point1', 'control_point2', 'control_point_center'):
            entry[key] = mix(a.get(key), b.get(key))
        entry['control_point_center_locked'] = bool((b if t >= 0.5 else a).get('control_point_center_locked'))
        if 'deletion_rectangles' in b:
            rects = copy.deepcopy(b['deletion_rectangles'])
            old = a.get('deletion_rectangles') or []
            if len(old) == len(rects):
                for rect, was in zip(rects, old):
                    for key in ('top_left', 'top_right', 'bottom_right', 'bottom_left'):
                        if key in rect and key in was:
                            kind = type(rect[key])
                            x, y = mix(was[key], rect[key])
                            rect[key] = [x, y] if kind is list else (x, y)
                    for key in ('x', 'y'):
                        if key in rect and key in was and 'top_left' not in rect:
                            rect[key] = was[key] + (rect[key] - was[key]) * t
            entry['deletion_rectangles'] = rects
        out[name] = entry
    return out


def applied(project, shape):
    """A copy of the project with a shape written into its strands (as the app would save it)."""
    data = copy.deepcopy(project)
    as_dict = lambda p: {'x': float(p[0]), 'y': float(p[1])}
    for strand in data.get('strands') or []:
        g = shape.get(strand.get('layer_name'))
        if g is None:
            continue
        strand['start'], strand['end'] = as_dict(g['start']), as_dict(g['end'])
        if strand.get('type') == 'MaskedStrand':
            if g.get('control_point_center') is not None:
                strand['control_point_center'] = as_dict(g['control_point_center'])
            strand['deletion_rectangles'] = copy.deepcopy(g.get('deletion_rectangles') or [])
            continue
        strand['control_points'] = [as_dict(g['control_point1']), as_dict(g['control_point2'])]
        strand['control_point_center'] = as_dict(g['control_point_center'])
        strand['control_point_center_locked'] = bool(g.get('control_point_center_locked'))
        if 'length' in strand or 'angle' in strand:
            dx, dy = g['end'][0] - g['start'][0], g['end'][1] - g['start'][1]
            strand['length'], strand['angle'] = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))
        _flags(strand, g, lambda obj, key, value: obj.__setitem__(key, value), lambda obj, key: key in obj)
    return data


def _flags(target, g, put, has):
    """The flags the app keeps beside the control points: set as a person
    moving the handles there would leave them."""
    away = lambda a, b: abs(a[0] - b[0]) >= 1.0 or abs(a[1] - b[1]) >= 1.0
    if away(g['control_point1'], g['start']):
        if has(target, 'triangle_has_moved'):
            put(target, 'triangle_has_moved', True)
        if has(target, 'control_point2_shown'):
            put(target, 'control_point2_shown', True)
    if has(target, 'control_point2_activated') and away(g['control_point1'], g['start']):
        put(target, 'control_point2_activated', away(g['control_point2'], g['end']))


def apply(canvas_strands, geometry):
    """Write a shape onto the live strands (matched by layer_name): ends and
    control points, attached starts glued to their parents, masks and their
    erase boxes, and every changed strand's shape updated."""
    from PyQt5.QtCore import QPointF
    point = lambda p: QPointF(float(p[0]), float(p[1]))
    by_name = {getattr(s, 'layer_name', None): s for s in canvas_strands}
    plain, masks = [], []
    for name, g in geometry.items():
        strand = by_name.get(name)
        if strand is None:
            continue
        (masks if hasattr(strand, 'first_selected_strand') else plain).append((strand, g))
    for strand, g in plain:
        strand.updating_position = True         # no half-moved shapes while the points are set
    try:
        for strand, g in plain:
            strand.start = point(g['start'])
            strand.end = point(g['end'])
            strand.control_point1 = point(g['control_point1'])
            strand.control_point2 = point(g['control_point2'])
            strand.control_point_center = point(g['control_point_center'])
            strand.control_point_center_locked = bool(g.get('control_point_center_locked'))
            _flags(strand, g, setattr, hasattr)
    finally:
        for strand, g in plain:
            strand.updating_position = False
    moved = {id(strand) for strand, _ in plain}
    for strand, g in plain:                     # exactly on the parent's end, whatever rounding did
        parent = getattr(strand, 'parent', None)
        if parent is not None and hasattr(strand, 'attachment_side') and id(parent) in moved:
            strand.start = QPointF(parent.start if strand.attachment_side == 0 else parent.end)
    for strand, g in plain:
        if hasattr(strand, 'length') and hasattr(strand, 'angle') and hasattr(strand, 'attachment_side'):
            dx, dy = strand.end.x() - strand.start.x(), strand.end.y() - strand.start.y()
            strand.length, strand.angle = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))
        strand.update_shape()
        if hasattr(strand, 'update_side_line'):
            strand.update_side_line()
    for mask, g in masks:
        rects = g.get('deletion_rectangles')
        if rects is not None:
            mask.deletion_rectangles = copy.deepcopy(rects)
        if hasattr(mask, 'force_shadow_update'):
            mask.force_shadow_update()
        elif hasattr(mask, 'update_mask_path'):
            mask.update_mask_path()
        if hasattr(mask, 'calculate_center_point'):
            mask.calculate_center_point()
