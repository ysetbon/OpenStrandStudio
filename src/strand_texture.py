"""Strand Style textures: the pattern a style draws on a strand's fill.

A texture is the ``texture`` value of a Strand Style record (see
strand_style.py), drawn inside the fill together with the bevel bands:

* ``rope``: the lay of a twisted rope (macramé cotton, hemp, jute), a row of
  slanted marks across the strand, each the edge of one of the rope's strands
  as it winds round.
* ``braid``: the sheath of a braided cord (paracord), marks that run in from
  both edges and meet down the middle.
* ``leather``: a leather lace, a row of stitches along each edge.
* ``gloss``: the sheen of a satin cord or a plastic lace, a bright streak
  where the strand faces the light.
* ``wood``: grain, thin lines that run along the strand and waver a little.
* ``stripes``: a two-colour cord (striped paracord, baker's twine), a lighter
  band that winds round the strand.
* ``yarn``: a soft plied yarn, twine or embroidery floss, many fine fibres
  that lean along the strand, with a darker line where two plies meet.
* ``strap``: a flat woven strap (webbing, a ribbon), short ribs laid like
  bricks between two lines that run along the edges.

Like the bands, a texture is laid out along the strand's centre line, so it
follows every bend, and it only ever paints inside the fill.

Everything here works on a sampled centre line (points and unit normals, as
strand_style._sample_path gives them) and returns "marks": lists of
(QColor, pen width, [polyline, ...]). ``strand_style`` turns them into filled
outlines and paints them, as it does the bands.

``frame`` is where the centre line lies in the pattern, as (phase,
direction): its start is ``phase`` px along the pattern and it runs with the
pattern (direction 1) or against it (-1). A strand attached to another
carries the pattern on from it (see strand_style.pattern_frame), so a rope
made of several strands shows one unbroken lay.
"""

import math

from PyQt5.QtGui import QColor


TEXTURES = ('none', 'rope', 'braid', 'leather', 'gloss', 'wood', 'stripes', 'yarn', 'strap')

# Rope: the distance between two marks and how far a mark leans along the
# strand, both as a share of the strand's width (at 100 % size)
ROPE_PITCH = 0.62
ROPE_SLANT = 0.80
ROPE_STEPS = 10  # line pieces of one mark

# Braid: the distance between two marks of one side, and how far a mark runs
# along the strand on its way to the middle (shares of the width)
BRAID_PITCH = 0.50
BRAID_SLANT = 0.55
BRAID_STEPS = 6

# Leather: how far in from the edge the stitches run, and a stitch's length and
# the gap to the next (shares of the width)
STITCH_INSET = 0.17
STITCH_LENGTH = 0.26
STITCH_GAP = 0.20

# Gloss: how far from the middle the streak lies where the strand faces the
# light squarely (a share of the half width), and its width (of the width)
GLOSS_REACH = 0.52
GLOSS_WIDTH = 0.085

# Wood: grain lines across the width as (offset -1..1 of the half width,
# strength 0..1, wave length and wave height as shares of the width, where the
# wave starts (turns), and how much of the length the line is drawn for).
# Fixed, not random: the same strand always shows the same grain.
WOOD_GRAIN = (
    (-0.86, 0.55, 7.5, 0.030, 0.10, 1.00),
    (-0.63, 1.00, 5.5, 0.045, 0.62, 1.00),
    (-0.44, 0.45, 9.0, 0.035, 0.31, 0.55),
    (-0.21, 0.80, 6.5, 0.050, 0.85, 1.00),
    (0.02, 0.50, 8.0, 0.040, 0.47, 0.70),
    (0.24, 1.00, 5.0, 0.045, 0.05, 1.00),
    (0.47, 0.60, 7.0, 0.035, 0.73, 0.60),
    (0.66, 0.90, 6.0, 0.040, 0.22, 1.00),
    (0.87, 0.50, 8.5, 0.030, 0.55, 1.00),
)
WOOD_PERIOD = 11.0  # a broken grain line repeats every this many widths

# Stripes: the distance from one band to the next and how far a band leans
# along the strand (shares of the width), and how much of the pitch it covers
STRIPE_PITCH = 1.00
STRIPE_SLANT = 0.90
STRIPE_SHARE = 0.43
STRIPE_STEPS = 10

# Yarn: the distance between two fibres and how far one leans (shares of the
# width), how many fibres make a ply, and how far a fibre may lie from its
# even place (a share of the fibre pitch)
YARN_PITCH = 0.15
YARN_SLANT = 0.70
YARN_PLY = 5
YARN_STRAY = 0.30
YARN_STEPS = 6

# Strap: the columns of ribs across the strand, the distance between two ribs
# of a column (a share of the width) and where the edge lines run (a share of
# the half width)
STRAP_COLUMNS = 3
STRAP_PITCH = 0.20
STRAP_EDGE = 0.76


def _mix(color, target, amount):
    amount = max(0.0, min(1.0, amount))
    c, t = QColor(color), QColor(target)
    return QColor(int(round(c.red() + (t.red() - c.red()) * amount)),
                  int(round(c.green() + (t.green() - c.green()) * amount)),
                  int(round(c.blue() + (t.blue() - c.blue()) * amount)), c.alpha())


def mark_color(fill, amount):
    """The fill moved ``amount`` (0..1) towards black, or towards white when
    the fill is too dark for a darker mark to show."""
    fill = QColor(fill)
    return _mix(fill, QColor(255, 255, 255) if fill.lightness() < 70 else QColor(0, 0, 0), amount)


def light_color(fill, amount):
    """The fill moved ``amount`` (0..1) towards white, or towards black when
    the fill is too light for a lighter mark to show."""
    fill = QColor(fill)
    return _mix(fill, QColor(0, 0, 0) if fill.lightness() > 205 else QColor(255, 255, 255), amount)


class Line:
    """A sampled centre line read by distance along it: ``at(s)`` gives the
    point and unit normal ``s`` px from its start (straight on past either
    end), ``bend(s)`` its signed curvature there."""

    def __init__(self, points, normals):
        self.points = points
        self.normals = normals
        self.lengths = [0.0]
        for i in range(1, len(points)):
            self.lengths.append(self.lengths[-1] + math.hypot(points[i][0] - points[i - 1][0],
                                                              points[i][1] - points[i - 1][1]))
        self.length = self.lengths[-1]
        self._index = 0

    def _segment(self, s):
        """Index i with lengths[i] <= s <= lengths[i + 1] (marks are asked for
        in order, so the search starts where the last one ended)."""
        lengths = self.lengths
        i = min(self._index, len(lengths) - 2)
        while i > 0 and lengths[i] > s:
            i -= 1
        while i < len(lengths) - 2 and lengths[i + 1] < s:
            i += 1
        self._index = i
        return i

    def at(self, s):
        points, normals = self.points, self.normals
        if s <= 0.0:
            (x, y), (nx, ny) = points[0], normals[0]
            return (x + ny * s, y - nx * s), (nx, ny)  # the direction of travel is (ny, -nx)
        if s >= self.length:
            (x, y), (nx, ny) = points[-1], normals[-1]
            over = s - self.length
            return (x + ny * over, y - nx * over), (nx, ny)
        i = self._segment(s)
        span = self.lengths[i + 1] - self.lengths[i]
        t = (s - self.lengths[i]) / span if span > 1e-9 else 0.0
        (ax, ay), (bx, by) = points[i], points[i + 1]
        (anx, any_), (bnx, bny) = normals[i], normals[i + 1]
        nx, ny = anx + (bnx - anx) * t, any_ + (bny - any_) * t
        length = math.hypot(nx, ny) or 1.0
        return (ax + (bx - ax) * t, ay + (by - ay) * t), (nx / length, ny / length)

    def bend(self, s):
        if s <= 0.0 or s >= self.length or len(self.points) < 2:
            return 0.0
        i = self._segment(s)
        span = self.lengths[i + 1] - self.lengths[i]
        if span <= 1e-9:
            return 0.0
        (ax, ay), (bx, by) = self.normals[i], self.normals[i + 1]
        return math.atan2(ax * by - ay * bx, ax * bx + ay * by) / span


class Pattern:
    """A line placed in its pattern. Marks are laid out in pattern
    coordinates: ``u`` px along the pattern and ``v`` px across it. The line
    covers ``first`` .. ``last`` of the pattern, its ``extend`` included."""

    def __init__(self, line, frame, extend):
        self.line = line
        self.phase, self.direction = frame
        ends = (self.phase + self.direction * -extend[0], self.phase + self.direction * (line.length + extend[1]))
        self.first, self.last = min(ends), max(ends)

    def along(self, u):
        """Distance along the line of pattern place ``u``."""
        return self.direction * (u - self.phase)

    def point(self, u, v):
        (x, y), (nx, ny) = self.line.at(self.along(u))
        across = self.direction * v
        return x + nx * across, y + ny * across

    def folded(self, u, v):
        """Whether (u, v) lies inside a turn tighter than its own offset:
        nothing can be drawn there."""
        return self.direction * v * self.line.bend(self.along(u)) >= 1.0

    def every(self, pitch, before=0.0, after=0.0, shift=0.0):
        """The places ``shift`` + a whole number of ``pitch`` that the line
        covers, from ``before`` px short of it to ``after`` px past it."""
        k = math.ceil((self.first - before - shift) / pitch)
        while shift + k * pitch <= self.last + after:
            yield shift + k * pitch
            k += 1


def rope_marks(pattern, width, fill, strength, scale):
    """The lay of a rope: one slanted mark every pitch along the line. A
    mark is the edge of one strand of the rope winding round it, seen from
    the side: steep across the middle, turning along the rope at both edges."""
    pitch = max(3.0, width * ROPE_PITCH * scale)
    slant = width * ROPE_SLANT * scale
    half = width / 2.0
    marks, shadows = [], []
    for u0 in pattern.every(pitch, slant, slant):
        mark, shadow = [], []
        for step in range(ROPE_STEPS + 1):
            angle = -math.pi / 2.0 + math.pi * step / ROPE_STEPS
            u, v = u0 + slant * angle / math.pi, half * math.sin(angle)
            mark.append(pattern.point(u, v))
            # the shadow lies along the mark on the side the lay comes from
            shadow.append(pattern.point(u - pitch * 0.17, v))
        marks.append(mark)
        shadows.append(shadow)
    if not marks:
        return [], []
    thickness = max(1.0, min(3.0, width * 0.055))
    under = [(mark_color(fill, 0.22 * strength), pitch * 0.34, shadows)]
    over = [(mark_color(fill, 0.25 + 0.60 * strength), thickness, marks)]
    return under, over


def braid_marks(pattern, width, fill, strength, scale):
    """The sheath of a braided cord: from each edge a mark runs in to the
    middle, leaning along the cord, the two sides half a pitch apart, so the
    marks meet in a zigzag down the middle."""
    pitch = max(3.0, width * BRAID_PITCH * scale)
    slant = width * BRAID_SLANT * scale
    half = width / 2.0
    marks, shadows = [], []
    for side, shift in ((1, 0.0), (-1, pitch / 2.0)):
        for u0 in pattern.every(pitch, slant + pitch, pitch, shift):
            mark, shadow = [], []
            for step in range(BRAID_STEPS + 1):
                t = step / BRAID_STEPS  # 0 at the edge, 1 where it meets the other side's mark
                u = u0 + slant * math.sin(t * math.pi / 2.0)
                # a little past the middle: there the next mark of the other side begins
                v = side * half * (1.0 - 1.12 * t)
                mark.append(pattern.point(u, v))
                shadow.append(pattern.point(u - pitch * 0.2, v))
            marks.append(mark)
            shadows.append(shadow)
    if not marks:
        return [], []
    thickness = max(1.0, min(2.5, width * 0.05))
    under = [(mark_color(fill, 0.20 * strength), pitch * 0.30, shadows)]
    over = [(mark_color(fill, 0.25 + 0.55 * strength), thickness, marks)]
    return under, over


def leather_marks(pattern, width, fill, strength, scale):
    """A leather lace: a row of stitches along each edge, each a short dash
    of thread lying in a groove."""
    half = width / 2.0
    inset = width * STITCH_INSET
    stitch = max(2.0, width * STITCH_LENGTH * scale)
    pitch = stitch + max(1.5, width * STITCH_GAP * scale)
    thread, grooves = [], []
    for side in (1, -1):
        v = side * (half - inset)
        for u0 in pattern.every(pitch, stitch, 0.0):
            pieces = max(1, int(math.ceil(stitch / 3.0)))
            places = [u0 + stitch * k / pieces for k in range(pieces + 1)]
            if any(pattern.folded(u, v) for u in places):
                continue
            thread.append([pattern.point(u, v) for u in places])
            ends = (places[0] - 0.8, places[-1] + 0.8)
            grooves.append([pattern.point(u, v) for u in (ends[0],) + tuple(places[1:-1]) + (ends[1],)])
    if not thread:
        return [], []
    thickness = max(1.0, min(3.0, width * 0.06))
    over = [(mark_color(fill, 0.35 * strength), thickness + 1.6, grooves),
            (light_color(fill, 0.30 + 0.60 * strength), thickness, thread)]
    return [], over


def gloss_marks(pattern, width, fill, strength, scale, light, step):
    """The sheen of a smooth cord: a bright streak along the strand, lying
    towards the side that faces the light and crossing the middle where the
    strand turns past it. A soft wider streak lies under the bright one."""
    half = width / 2.0
    line = pattern.line
    first, last = pattern.along(pattern.first), pattern.along(pattern.last)
    first, last = min(first, last), max(first, last)
    count = max(1, int(math.ceil((last - first) / max(2.0, step))))
    streak = []
    for index in range(count + 1):
        s = first + (last - first) * index / count
        (x, y), (nx, ny) = line.at(s)
        across = half * GLOSS_REACH * (nx * light[0] + ny * light[1])
        if across * line.bend(s) >= 1.0:
            across = 0.0
        streak.append((x + nx * across, y + ny * across))
    narrow = max(1.0, width * GLOSS_WIDTH * scale)
    over = [(light_color(fill, 0.10 + 0.25 * strength), narrow * 2.6, [streak]),
            (light_color(fill, 0.30 + 0.60 * strength), narrow, [streak])]
    return [], over


def wood_marks(pattern, width, fill, strength, scale, step):
    """Grain: lines along the strand at set places across it, each wavering
    gently. Some are drawn only for part of the length, and a line stops
    where the strand turns too tightly for it to exist."""
    half = width / 2.0
    count = max(1, int(math.ceil((pattern.last - pattern.first) / max(2.0, step))))
    thickness = max(0.8, min(2.0, width * 0.035))
    by_color = {}
    for offset, weight, wave_length, wave_height, wave_start, drawn in WOOD_GRAIN:
        wave = max(8.0, width * wave_length * scale)
        height = width * wave_height
        period = width * WOOD_PERIOD * scale
        color = mark_color(fill, (0.10 + 0.34 * weight) * strength)
        lines = by_color.setdefault(color.rgba(), (color, []))[1]
        current = []
        for index in range(count + 1):
            u = pattern.first + (pattern.last - pattern.first) * index / count
            v = offset * half * 0.92 + height * math.sin(2.0 * math.pi * (u / wave + wave_start))
            visible = drawn >= 1.0 or ((u / period + wave_start) % 1.0) < drawn
            if not visible or pattern.folded(u, v):
                if len(current) > 1:
                    lines.append(current)
                current = []
                continue
            current.append(pattern.point(u, v))
        if len(current) > 1:
            lines.append(current)
    under = [(color, thickness, lines) for color, lines in by_color.values() if lines]
    return under, []


def stripes_marks(pattern, width, fill, strength, scale):
    """A two-colour cord: a lighter band that winds round the strand, drawn
    like the lay of a rope but as wide as the fill left between two bands."""
    pitch = max(4.0, width * STRIPE_PITCH * scale)
    slant = width * STRIPE_SLANT * scale
    half = width / 2.0
    reach = slant + pitch
    bands = []
    for u0 in pattern.every(pitch, reach, reach):
        band = []
        for step in range(STRIPE_STEPS + 1):
            angle = -math.pi / 2.0 + math.pi * step / STRIPE_STEPS
            band.append(pattern.point(u0 + slant * angle / math.pi, half * math.sin(angle)))
        bands.append(band)
    if not bands:
        return [], []
    return [(light_color(fill, 0.30 + 0.60 * strength), pitch * STRIPE_SHARE, bands)], []


def _chance(index, salt=0):
    """A fixed number 0..1 for a whole number: the same fibre always strays
    the same way."""
    return ((int(index) * 2654435761 + salt * 40503) % 4294967296) / 4294967296.0


def yarn_marks(pattern, width, fill, strength, scale):
    """A soft plied yarn: fine fibres that lean along the strand, some a
    little darker and some a little lighter than the fill and none quite in
    its even place, with a darker line where one ply ends and the next begins."""
    pitch = max(1.6, width * YARN_PITCH * scale)
    slant = width * YARN_SLANT * scale
    half = width / 2.0
    plies, dark, pale = [], [], []
    for u0 in pattern.every(pitch, slant + pitch, slant + pitch):
        index = int(round(u0 / pitch))
        edge = index % YARN_PLY == 0
        if not edge:
            u0 += pitch * YARN_STRAY * (2.0 * _chance(index) - 1.0)
        # a fibre shows for part of the way across; the edge of a ply all the way
        first = 0 if edge else int(_chance(index, 1) * 2.4)
        last = YARN_STEPS if edge else YARN_STEPS - int(_chance(index, 2) * 2.4)
        fibre = []
        for step in range(first, last + 1):
            angle = -math.pi / 2.0 + math.pi * step / YARN_STEPS
            fibre.append(pattern.point(u0 + slant * angle / math.pi, half * math.sin(angle)))
        (plies if edge else dark if index % 2 else pale).append(fibre)
    if not (plies or dark or pale):
        return [], []
    thin = max(0.8, min(1.6, pitch * 0.34))
    under = [(mark_color(fill, 0.06 + 0.22 * strength), thin, dark),
             (light_color(fill, 0.08 + 0.26 * strength), thin, pale)]
    over = [(mark_color(fill, 0.16 + 0.44 * strength), max(1.0, min(2.2, width * 0.05)), plies)]
    return [mark for mark in under if mark[2]], [mark for mark in over if mark[2]]


def strap_marks(pattern, width, fill, strength, scale, step):
    """A flat woven strap: between two lines along the edges, columns of
    short ribs across the strand, each column half a pitch from its
    neighbours, as the threads of a weave go over and under one another."""
    half = width / 2.0
    pitch = max(2.5, width * STRAP_PITCH * scale)
    inner = half * STRAP_EDGE
    column = 2.0 * inner / STRAP_COLUMNS
    gap = min(column * 0.12, 1.2)
    ribs = []
    for number in range(STRAP_COLUMNS):
        low, high = -inner + column * number + gap, -inner + column * (number + 1) - gap
        for u in pattern.every(pitch, pitch, pitch, pitch / 2.0 if number % 2 else 0.0):
            if pattern.folded(u, low) or pattern.folded(u, high):
                continue
            ribs.append([pattern.point(u, low), pattern.point(u, high)])
    count = max(1, int(math.ceil((pattern.last - pattern.first) / max(2.0, step))))
    edges = []
    for v in (-inner, inner):
        current = []
        for index in range(count + 1):
            u = pattern.first + (pattern.last - pattern.first) * index / count
            if pattern.folded(u, v):
                if len(current) > 1:
                    edges.append(current)
                current = []
                continue
            current.append(pattern.point(u, v))
        if len(current) > 1:
            edges.append(current)
    marks_ = [(mark_color(fill, 0.08 + 0.34 * strength), max(0.8, min(2.0, pitch * 0.30)), ribs),
              (mark_color(fill, 0.18 + 0.50 * strength), max(1.0, min(2.2, width * 0.05)), edges)]
    return [], [mark for mark in marks_ if mark[2]]


def marks(texture, points, normals, width, fill, strength, scale, frame=(0.0, 1), extend=(0.0, 0.0), step=3.0,
          light=(-0.7071, -0.7071)):
    """(under, over) marks of a texture for a sampled centre line: ``under``
    is painted before the bevel bands and ``over`` after them. ``strength``
    is 0..1, ``scale`` 1.0 for the pattern's normal size and ``light`` the
    unit vector towards the light (canvas coordinates, y down)."""
    if (texture not in TEXTURES or texture == 'none' or width <= 0 or strength <= 0
            or len(points) < 2 or len(normals) != len(points)):
        return [], []
    pattern = Pattern(Line(points, normals), frame, extend)
    scale = max(0.05, float(scale))
    if texture == 'rope':
        return rope_marks(pattern, width, fill, strength, scale)
    if texture == 'braid':
        return braid_marks(pattern, width, fill, strength, scale)
    if texture == 'leather':
        return leather_marks(pattern, width, fill, strength, scale)
    if texture == 'gloss':
        return gloss_marks(pattern, width, fill, strength, scale, light, step)
    if texture == 'stripes':
        return stripes_marks(pattern, width, fill, strength, scale)
    if texture == 'yarn':
        return yarn_marks(pattern, width, fill, strength, scale)
    if texture == 'strap':
        return strap_marks(pattern, width, fill, strength, scale, step)
    return wood_marks(pattern, width, fill, strength, scale, step)
