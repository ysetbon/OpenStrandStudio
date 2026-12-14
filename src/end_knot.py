"""Stopper knot: an overhand knot tied in a free end ("Stylize End Side").

A styled free end (see end_style.py) can carry a *finish*; ``knot`` is the
first one. The strand runs on past its endpoint, ties an overhand knot in
itself and leaves a short tail. The endpoint never moves: the knot lies ahead
of it, along the end's own direction, and the tail carries the end's shape,
tilt, depth and side line.

The knot is one smooth centre line in the local frame of the end (origin at
the endpoint, ``+x`` outward, see end_style.py), a curvature-continuous
spline through a few fixed places, so the cord bends evenly. It is the
strand's own cord, at the strand's own width:

* its **footprint** is the stroke of that centre line, added to the strand's
  body by ``end_style.EndStyleGeometry``, so the selection, the shadow and
  the masks follow the knot like any other part of the strand;
* its **crossings** are painted over that body in three runs of the same
  line, each a single stroke, so no seam shows inside a run: the first half
  of the line (it only needs its Strand Style pattern, the body has already
  painted its colours), the second half over it (the loop goes over the
  standing part, the tail over the loop), and last the stretch that goes
  over the tail's way out, kept off the place where it dives under the loop.
  That makes the three alternating crossings of an overhand knot.

The Strand Style of the strand (bands and texture) runs through the knot,
the pattern carried on from the strand's own.
"""

import math

from PyQt5.QtCore import Qt, QPoint, QPointF
from PyQt5.QtGui import QColor, QImage, QPainter, QPaintEngine, QPainterPath, QPainterPathStroker, QTransform


# The size of the knot: one unit of the places below, as a share of the
# strand's whole thickness (fill and both strokes). Tighter than this and the
# cord piles up on itself; the eye in the middle closes at about 0.7.
SIZE = 0.85

# Where the centre line goes, in units about the middle of the knot: in from
# the strand, down under the left of the loop, over its own way out, round the
# lower right, up the right side, over the top, down the left side (over the
# way in), round the lower left, under itself and out over the right side.
_WAY = ((-1.9, 0.0), (-1.05, 0.12), (-0.25, 0.5), (0.45, 1.1), (1.0, 1.15), (1.3, 0.45), (1.05, -0.55),
        (0.0, -1.2), (-1.05, -0.55), (-1.3, 0.45), (-1.0, 1.15), (-0.45, 1.1), (0.25, 0.5), (1.05, 0.12),
        (1.9, 0.0))

# Runs of the line, as (first span, one past the last span). A span lies
# between two neighbouring places of _WAY.
FIRST_HALF = (0, 7)     # the way in, to the top of the loop
SECOND_HALF = (7, 14)   # the rest of the loop and the way out (the tail follows)
OVER = (1, 4)           # the stretch of the way in that lies over the way out
UNDER = (7, 10)         # the left side of the loop: the way in goes under it

# The tail past the knot, as a share of the unit, and the least of it that an
# end trimmed back keeps, as a share of the strand's whole thickness
TAIL = 0.6
MIN_TAIL = 0.3

# How far a run's fill starts before the run itself (and ends after it, where
# the run ends on the strand), so the antialiased edge of its stroke never
# shows through as a hairline
LEAD = 2.0

# The most pixels a run's layer may take (see _paint_layer); past that the
# run is painted straight on, as on a vector device
MAX_LAYER = 4096 * 4096


def _spline(points):
    """A curvature-continuous cubic spline through the points (chord-length
    parameter, both ends leaving straight along x), as cubic spans
    (start, control 1, control 2, end). The curvature has no jump at a point,
    so the cord bends evenly, with no flats and corners."""
    count = len(points)
    chords = [max(1e-6, math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]))
              for i in range(count - 1)]
    slopes = []
    for axis in (0, 1):
        values = [point[axis] for point in points]
        lower = [0.0] * count
        diagonal = [1.0] * count
        upper = [0.0] * count
        right = [0.0] * count
        right[0] = right[-1] = 1.0 if axis == 0 else 0.0
        for i in range(1, count - 1):
            lower[i] = chords[i]
            diagonal[i] = 2.0 * (chords[i - 1] + chords[i])
            upper[i] = chords[i - 1]
            right[i] = 3.0 * (chords[i] * (values[i] - values[i - 1]) / chords[i - 1]
                              + chords[i - 1] * (values[i + 1] - values[i]) / chords[i])
        for i in range(1, count):
            factor = lower[i] / diagonal[i - 1]
            diagonal[i] -= factor * upper[i - 1]
            right[i] -= factor * right[i - 1]
        slope = [0.0] * count
        slope[-1] = right[-1] / diagonal[-1]
        for i in range(count - 2, -1, -1):
            slope[i] = (right[i] - upper[i] * slope[i + 1]) / diagonal[i]
        slopes.append(slope)
    spans = []
    for i in range(count - 1):
        a, b = points[i], points[i + 1]
        spans.append((a,
                      (a[0] + chords[i] * slopes[0][i] / 3.0, a[1] + chords[i] * slopes[1][i] / 3.0),
                      (b[0] - chords[i] * slopes[0][i + 1] / 3.0, b[1] - chords[i] * slopes[1][i + 1] / 3.0),
                      b))
    return spans


def _split(span, t):
    """A cubic span cut at parameter ``t``: its two parts."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = span
    lerp = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    a, b, c = lerp((x0, y0), (x1, y1)), lerp((x1, y1), (x2, y2)), lerp((x2, y2), (x3, y3))
    d, e = lerp(a, b), lerp(b, c)
    f = lerp(d, e)
    return ((x0, y0), a, d, f), (f, e, c, (x3, y3))


def _piece(span, length, last):
    """The first (or with ``last`` the last) ``length`` px of a span along
    its own curve, as a cubic span of QPointF."""
    span = tuple((p.x(), p.y()) if isinstance(p, QPointF) else tuple(p) for p in span)
    whole = _span_length(span)
    if length >= whole:
        return tuple(QPointF(*p) for p in span)
    low, high = 0.0, 1.0
    for _ in range(40):
        t = 0.5 * (low + high)
        head, tail = _split(span, t)
        if (_span_length(tail) if last else _span_length(head)) > length:
            low, high = (t, high) if last else (low, t)
        else:
            low, high = (low, t) if last else (t, high)
    head, tail = _split(span, 0.5 * (low + high))
    return tuple(QPointF(*p) for p in (tail if last else head))


def _span_length(span):
    path = QPainterPath(QPointF(*span[0]))
    path.cubicTo(QPointF(*span[1]), QPointF(*span[2]), QPointF(*span[3]))
    return path.length()


# The spans in units, the strand's endpoint at (0, 0) and the knot ahead of
# it, and how far along the line each span begins. Worked out the first time
# a knot is made (measuring a path needs Qt up).
_UNIT = {}


def _unit_spans():
    if not _UNIT:
        shift = -_WAY[0][0]
        spans = _spline([(x + shift, y) for x, y in _WAY])
        starts = [0.0]
        for span in spans:
            starts.append(starts[-1] + _span_length(span))
        _UNIT['spans'] = spans
        _UNIT['starts'] = starts
        _UNIT['length'] = _WAY[-1][0] + shift
    return _UNIT


def back_reach(profile, half):
    """How far behind its own plane an end's edge cuts, across the strand
    and a little to each side of it: the tail is made that much longer, so a
    tilted or notched end never cuts into the knot."""
    if len(profile) < 2:
        return 0.0
    first, last = profile[0], profile[-1]
    lowest = min(point.x() for point in profile)
    rise = last.y() - first.y()
    if abs(rise) > 1e-9:
        slope = (last.x() - first.x()) / rise
        for y in (-1.5 * half, 1.5 * half):
            lowest = min(lowest, first.x() + slope * (y - first.y()))
    return max(0.0, -lowest)


class Knot:
    """The knot of one end: its centre line in canvas coordinates and the
    runs that paint its crossings."""

    def __init__(self, point, angle, total, width, offset=0.0, reach=0.0):
        """``point`` and ``angle`` are the end's frame (see
        end_style.end_frame), ``total`` the strand's whole thickness and
        ``width`` its fill's. ``offset`` is the end's extend / trim: with a
        knot it makes the tail longer or shorter. ``reach`` is what the end's
        edge needs behind it (see back_reach)."""
        unit = _unit_spans()
        self.total = float(total)
        self.width = float(width)
        self.unit = SIZE * self.total
        self.tail = max(MIN_TAIL * self.total, TAIL * self.unit + float(offset)) + float(reach)
        self.knot_length = unit['length'] * self.unit
        self.tip_x = self.knot_length + self.tail
        # Where along the tail the edge at its tip may begin to cut
        self.cut_x = max(self.knot_length, self.tip_x - float(reach) - 1.0)
        self.angle = angle
        self.transform = QTransform()
        self.transform.translate(point.x(), point.y())
        self.transform.rotate(math.degrees(angle))
        self.tip = self.transform.map(QPointF(self.tip_x, 0.0))
        self._spans = [tuple(QPointF(x * self.unit, y * self.unit) for x, y in span) for span in unit['spans']]
        self._starts = [start * self.unit for start in unit['starts']]
        self._paths = {}
        self._strokes = {}
        self._prepared = {}

    # -- the centre line ------------------------------------------------
    def distance_to(self, span):
        """How far along the line a span begins."""
        return self._starts[span]

    def line(self, first, last, lead=0.0, tail=False, ahead=0.0, trail=0.0, stop=None):
        """The centre line from span ``first`` to span ``last`` (not
        included), in canvas coordinates. ``lead`` px are added before it
        and ``trail`` px after it, along the knot's own line (straight on
        past its ends); ``tail`` runs it on to the tail's tip and ``ahead``
        px past that, or only as far along the tail as ``stop``. A lead that
        follows the line lies exactly on what the run before painted there,
        bands and all, so where the run starts over it nothing changes."""
        key = (first, last, round(lead, 3), bool(tail), round(ahead, 3), round(trail, 3),
               None if stop is None else round(stop, 3))
        path = self._paths.get(key)
        if path is None:
            start = self._spans[first][0]
            local = QPainterPath()
            if lead > 0 and first > 0:
                piece = _piece(self._spans[first - 1], lead, last=True)
                local.moveTo(piece[0])
                local.cubicTo(piece[1], piece[2], start)
            elif lead > 0:
                control = self._spans[first][1] - start
                length = math.hypot(control.x(), control.y()) or 1.0
                local.moveTo(QPointF(start.x() - control.x() / length * lead, start.y() - control.y() / length * lead))
                local.lineTo(start)
            else:
                local.moveTo(start)
            for span in self._spans[first:last]:
                local.cubicTo(span[1], span[2], span[3])
            if tail:
                local.lineTo(QPointF(self.tip_x + max(0.0, ahead) if stop is None else stop, 0.0))
            elif trail > 0 and last < len(self._spans):
                piece = _piece(self._spans[last], trail, last=False)
                local.cubicTo(piece[1], piece[2], piece[3])
            elif trail > 0:
                end = self._spans[last - 1][3]
                control = end - self._spans[last - 1][2]
                length = math.hypot(control.x(), control.y()) or 1.0
                local.lineTo(QPointF(end.x() + control.x() / length * trail, end.y() + control.y() / length * trail))
            path = self._paths[key] = self.transform.map(local)
        return path

    def whole_line(self):
        """The whole centre line, from a hair before the endpoint (so the
        knot and the body overlap) to the tail's tip."""
        return self.line(0, len(self._spans), lead=1.0, tail=True)

    def stroke(self, width, join=Qt.MiterJoin, before_tip=False):
        """The knot stroked ``width`` wide with flat ends: what it adds to
        the strand's body of that width. ``before_tip`` stops it where the
        edge at the tail's tip may begin to cut (see tip_stroke)."""
        if before_tip:
            line = self.line(0, len(self._spans), lead=1.0, tail=True, stop=self.cut_x)
            return self._stroke(line, width, ('before tip', round(width, 3), int(join)), join)
        return self._stroke(self.whole_line(), width, ('whole', round(width, 3), int(join)), join)

    def tip_stroke(self, width):
        """The last of the tail, stroked ``width`` wide: a plain rectangle
        that starts a little before where stroke(before_tip=True) stops."""
        key = ('tip', round(width, 3))
        outline = self._strokes.get(key)
        if outline is None:
            local = QPainterPath(QPointF(self.cut_x - 2.0, 0.0))
            local.lineTo(QPointF(self.tip_x, 0.0))
            outline = self._stroke(self.transform.map(local), width, key)
        return outline

    def tip_probe(self):
        """A point of the tail just before the edge at its tip may cut."""
        return self.transform.map(QPointF(self.cut_x - 1.0, 0.0))

    def bounds(self, width, join=Qt.MiterJoin):
        """The rectangle the knot itself fills (without its tail) when it
        is stroked ``width`` wide."""
        key = ('bounds', round(width, 3), int(join))
        rect = self._paths.get(key)
        if rect is None:
            outline = self._stroke(self.line(0, len(self._spans)), width, ('knot', round(width, 3), int(join)), join)
            rect = self._paths[key] = outline.boundingRect()
        return rect

    def _stroke(self, line, width, key, join=Qt.MiterJoin):
        outline = self._strokes.get(key)
        if outline is None:
            stroker = QPainterPathStroker()
            stroker.setWidth(width)
            stroker.setJoinStyle(join)
            stroker.setCapStyle(Qt.FlatCap)
            outline = stroker.createStroke(line)
            outline.setFillRule(Qt.WindingFill)
            self._strokes[key] = outline
        return outline

    def probes(self):
        """Points on the centre line inside the knot: a footprint of the
        strand must hold them."""
        line = self.line(0, len(self._spans))
        points = [line.pointAtPercent(share / 8.0) for share in range(1, 8)]
        # ... and the tail, where it leaves the knot
        points.append(self.transform.map(QPointF(self.knot_length + 0.5 * MIN_TAIL * self.total, 0.0)))
        return points

    def sampled_distance(self, span, step):
        """How far along the line span ``span`` begins, measured as Strand
        Style measures it: along the centre line sampled ``step`` px apart
        (see strand_style._sample_path), which runs a little shorter than
        the curve on a tight bend. The texture of a run is laid out from its
        own samples, so the run that starts here must take its place in the
        pattern from the same measure, or the pattern jumps at the join."""
        key = ('sampled', span, round(step, 4))
        distance = self._paths.get(key)
        if distance is None:
            distance = _polyline_length(self.line(0, span), step) if span > 0 else 0.0
            self._paths[key] = distance
        return distance

    def sampled_lead(self, span, lead, step):
        """How long the lead of a run that starts at span ``span`` is, by
        the same measure (see sampled_distance)."""
        if lead <= 0:
            return 0.0
        key = ('sampled lead', span, round(lead, 4), round(step, 4))
        length = self._paths.get(key)
        if length is None:
            end = min(span + 1, len(self._spans))
            length = _polyline_length(self.line(span, end, lead=lead), step) - _polyline_length(self.line(span, end), step)
            self._paths[key] = length
        return length

    # -- the runs ----------------------------------------------------------
    def runs(self, ahead):
        """The runs in painting order, each as (name, span range, the line
        its stroke follows, the line its fill follows, how far the fill's
        line starts before the run). ``ahead`` is how far the end's edge
        reaches past the tail's tip: the last half runs on under it."""
        key = ('runs', round(ahead, 3))
        runs = self._paths.get(key)
        if runs is None:
            reach = max(0.0, ahead) + LEAD
            runs = self._paths[key] = (
                ('first', FIRST_HALF, None, self.line(*FIRST_HALF), 0.0),
                ('second', SECOND_HALF, self.line(*SECOND_HALF, tail=True, ahead=reach),
                 self.line(*SECOND_HALF, lead=LEAD, tail=True, ahead=reach), LEAD),
                ('over', OVER, self.line(*OVER), self.line(*OVER, lead=LEAD, trail=LEAD), LEAD),
            )
        return runs

    def outline(self, name, line, width):
        return self._stroke(line, width, (name, round(width, 3)))

    def under_clip(self, bounds):
        """Everything but the left side of the loop: the stretch that goes
        over the way out is painted inside this, so it still dives under the
        loop where it came in."""
        key = ('under', bounds.x(), bounds.y(), bounds.width(), bounds.height())
        clip = self._paths.get(key)
        if clip is None:
            clip = QPainterPath()
            clip.addRect(bounds)
            clip = clip.subtracted(self._stroke(self.line(*UNDER), self.total, ('under', round(self.total, 3))))
            self._paths[key] = clip
        return clip


def _polyline_length(line, step):
    """The length of a line sampled as Strand Style samples it."""
    import strand_style
    points, _normals = strand_style._sample_path(line, step)
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def _frame(strand, style, side, distance):
    """Where a run that starts ``distance`` px into the knot lies in the
    strand's pattern (see strand_style.pattern_frame): the knot carries the
    pattern on from the strand's end, or back from its start."""
    import strand_style
    phase, direction = strand_style._frame_of(strand, style, strand_style._pass_frames())
    if side == 0:
        return phase - direction * distance, -direction
    return phase + direction * (strand_style._path_length(strand) + distance), direction


def _marks(strand, knot, side, name, spans, line, lead, ahead, style, fill):
    """The Strand Style of a run (bands and texture), prepared and kept
    with the knot until the look or the place in the pattern changes."""
    import strand_style
    step = strand_style._band_step(knot.width)
    # Where the run's first sample lies in the pattern, measured along the
    # samples, as the texture measures (see Knot.sampled_distance)
    distance = knot.sampled_distance(spans[0], step) - knot.sampled_lead(spans[0], lead, step)
    frame = _frame(strand, style, side, distance)
    key = (name, strand_style._style_key(style), fill.rgba(), frame, round(ahead, 3))
    prepared = knot._prepared.get(key)
    if prepared is None:
        points, normals = strand_style._sample_path(line, step)
        prepared = strand_style._styled(points, normals, knot.width, fill, style, frame) if len(points) > 1 else []
        knot._prepared = {k: v for k, v in knot._prepared.items() if k[0] != name}
        knot._prepared[key] = prepared
    return prepared


def paint(painter, strand, geometry, style=None, stroke_clip=None, fill_clip=None):
    """Paint the crossings of every knot of ``strand`` over the body it has
    just painted. ``style`` is the Strand Style record to shade with (None:
    the plain look). ``stroke_clip`` and ``fill_clip`` keep the strokes and
    the fills inside a path each (a mask paints only its own piece).

    A see-through strand keeps the plain outline of the knot: runs painted
    over one another would show where they overlap."""
    knots = getattr(geometry, 'knots', None)
    if not knots:
        return
    fill = QColor(strand.color)
    stroke = QColor(strand.stroke_color)
    if fill.alpha() < 255 or stroke.alpha() < 255:
        return
    bounds = geometry.body.boundingRect().adjusted(-4.0, -4.0, 4.0, 4.0)
    outer_clips = [clip for clip in [geometry.body, stroke_clip] + geometry.keep_outer_clips() if clip is not None]
    inner_clips = [clip for clip in [geometry.fill_body(), fill_clip] + geometry.keep_inner_clips()
                   if clip is not None]
    for side, knot in knots.items():
        end = geometry.ends.get(side)
        ahead = max(0.0, end.max_x) if end is not None else 0.0
        for name, spans, stroke_line, fill_line, lead in knot.runs(ahead):
            extra = [knot.under_clip(bounds)] if name == 'over' else []
            if stroke_line is not None:
                painter.save()
                try:
                    for clip in outer_clips + extra:
                        painter.setClipPath(clip, Qt.IntersectClip)
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(stroke)
                    painter.drawPath(knot.outline(name + ' stroke', stroke_line, knot.total))
                finally:
                    painter.restore()
            fill_outline = knot.outline(name + ' fill', fill_line, knot.width)
            prepared = []
            if style is not None:
                try:
                    prepared = _marks(strand, knot, side, name, spans, fill_line, lead, ahead, style, fill)
                except Exception:
                    prepared = []
            if stroke_line is None and not prepared:
                continue  # the body has already painted this run's colours
            painter.save()
            try:
                for clip in inner_clips + extra:
                    painter.setClipPath(clip, Qt.IntersectClip)
                painter.setPen(Qt.NoPen)
                if stroke_line is None or not _paint_layer(painter, fill_outline, fill, prepared):
                    _paint_straight(painter, fill_outline, None if stroke_line is None else fill, prepared)
            finally:
                painter.restore()


def _paint_straight(painter, outline, fill, prepared):
    """A run's fill (if any) and then its marks, clipped to its outline."""
    if fill is not None:
        painter.setBrush(fill)
        painter.drawPath(outline)
    if prepared:
        painter.setClipPath(outline, Qt.IntersectClip)
        for color, mark in prepared:
            painter.setBrush(color)
            painter.drawPath(mark)


def _paint_layer(painter, outline, fill, prepared):
    """A run's fill and marks put together in a layer of their own, then
    laid on in one go: the run's edge is antialiased once, so where it starts
    over the same cord and the same pattern (the lead, see LEAD) nothing
    changes and no hairline shows. Painted straight on the fill and then the
    marks would each blend the edge pixels, and the two blends leave a faint
    line of the plain fill colour. Only on a raster device, and not for a
    painter that records paths for a vector file (the SVG export's records
    on a small image of its own, see export/recording_painter.py): a vector
    export keeps its paths. Returns False when the run was not painted."""
    if getattr(painter, 'keeps_vectors', False):
        return False
    engine = painter.paintEngine()
    if engine is None or engine.type() != QPaintEngine.Raster:
        return False
    # Everything in device pixels: the painter's whole transform (which
    # takes in a high-DPI device's own scale) goes into the layer, and the
    # layer goes on with none
    transform = painter.combinedTransform()
    area = transform.mapRect(outline.boundingRect())
    if painter.hasClipping():
        area = area.intersected(transform.mapRect(painter.clipBoundingRect()))
    rect = area.toAlignedRect().adjusted(-1, -1, 1, 1)
    if rect.isEmpty():
        return True
    if rect.width() * rect.height() > MAX_LAYER:
        return False
    painter.save()
    try:
        painter.resetTransform()
        device_scale, invertible = painter.combinedTransform().inverted()
    finally:
        painter.restore()
    if not invertible:
        return False
    layer = QImage(rect.width(), rect.height(), QImage.Format_ARGB32_Premultiplied)
    layer.fill(Qt.transparent)
    inner = QPainter(layer)
    try:
        inner.setRenderHint(QPainter.Antialiasing)
        inner.translate(-rect.x(), -rect.y())
        inner.setTransform(transform, True)
        inner.setPen(Qt.NoPen)
        inner.setBrush(fill)
        inner.drawPath(outline)
        # Each mark only where the run is, and only as much as the run is
        inner.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        for color, mark in prepared:
            inner.setBrush(color)
            inner.drawPath(mark)
    finally:
        inner.end()
    painter.save()
    try:
        painter.setTransform(device_scale)
        painter.drawImage(QPoint(rect.x(), rect.y()), layer)
    finally:
        painter.restore()
    return True
