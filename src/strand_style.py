"""Strand Style: a bevel shading painted on a strand's fill.

A style only shades the fill. It never changes the strand's width, stroke
width, stroke colour, shadows, end styles or the shape of a mask: those keep
their own settings. Two bands run along the inside of the fill, one on each
side of the strand. The side that faces the light gets a lighter band and the
other side a darker one, worked out along the curve, so a strand that turns
shades the right way all along.

Records
-------
A style record is a small dict::

    {'preset': 'bevel', 'edge': 16, 'highlight': 40, 'shade': 36, 'light': 135}

``edge`` is the width of each band as a percentage of the strand's width,
``highlight`` and ``shade`` how much lighter and darker the bands are (0-100),
and ``light`` the direction the light comes from in degrees (0 = from the
right, 90 = from above, 135 = from the top left).

Where records live
------------------
* ``strand.strand_style``: None (the strand follows the project default) or a
  record of its own.
* ``mask.strand_style``: None (the mask follows its top strand) or a record of
  its own.
* ``canvas.strand_style_enabled``: the project's on/off switch. Off (the
  default, and what every older file loads as) paints every strand classic.
* ``canvas.default_strand_style``: the project default record.

The project switch and default travel in the project state (see
``serialize_project_style``), so undo, redo, tabs and saved files all carry
them.
"""

import math

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainterPath, QPen, QTransform


FIELDS = ('edge', 'highlight', 'shade', 'light')
LIMITS = {'edge': (0, 45), 'highlight': (0, 100), 'shade': (0, 100), 'light': (0, 359)}

PRESET_ORDER = ('classic', 'bevel', 'tube', 'soft')
PRESETS = {
    'classic': {'edge': 0, 'highlight': 0, 'shade': 0, 'light': 135},
    'bevel': {'edge': 16, 'highlight': 40, 'shade': 36, 'light': 135},
    'tube': {'edge': 30, 'highlight': 55, 'shade': 50, 'light': 135},
    'soft': {'edge': 10, 'highlight': 20, 'shade': 18, 'light': 135},
}
FACTORY_DEFAULT = 'bevel'

# How strongly the sliders act: 100 % highlight mixes 75 % white into the
# fill, 100 % shade mixes 60 % black.
HIGHLIGHT_MIX = 0.75
SHADE_MIX = 0.60
# Colour steps along a band: neighbouring samples with the same step are
# painted as one run.
COLOR_STEPS = 48

PROJECT_STATE_KEY = 'strand_style'

# How far the bands reach into a rounded joint (px)
JOINT_OVERLAP = 2.0


# ----------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------
def preset_style(name):
    """A fresh record for a preset (the factory default for an unknown name)."""
    name = name if name in PRESETS else FACTORY_DEFAULT
    record = dict(PRESETS[name])
    record['preset'] = name
    return record


def factory_default():
    return preset_style(FACTORY_DEFAULT)


def _clamp(field, value):
    lo, hi = LIMITS[field]
    if isinstance(value, bool):
        raise ValueError(field)
    value = int(round(float(value)))
    if field == 'light':
        return value % 360
    return max(lo, min(hi, value))


def matching_preset(record):
    """The preset whose four values equal the record's, or 'custom'."""
    for name in PRESET_ORDER:
        if all(PRESETS[name][field] == record[field] for field in FIELDS if field != 'light'):
            return name
    return 'custom'


def normalize_style(style):
    """A clean record, or None for None and anything unreadable. Missing
    values come from the named preset (bevel when it has none)."""
    if style is None or not isinstance(style, dict):
        return None
    base = preset_style(style.get('preset') if style.get('preset') in PRESETS else FACTORY_DEFAULT)
    record = {}
    try:
        for field in FIELDS:
            record[field] = _clamp(field, style.get(field, base[field]))
    except (TypeError, ValueError):
        return None
    record['preset'] = matching_preset(record)
    return record


def copy_style(style):
    record = normalize_style(style)
    return dict(record) if record is not None else None


def styles_equal(a, b):
    a, b = normalize_style(a), normalize_style(b)
    if a is None or b is None:
        return a is b
    return all(a[field] == b[field] for field in FIELDS)


def is_flat(style):
    """True when the record paints nothing (no band, or bands with no tint)."""
    style = normalize_style(style)
    return style is None or style['edge'] <= 0 or (style['highlight'] <= 0 and style['shade'] <= 0)


def serialize_style(style):
    record = normalize_style(style)
    return dict(record) if record is not None else None


def deserialize_style(data):
    return normalize_style(data)


# ----------------------------------------------------------------------------
# Strands, masks and the project
# ----------------------------------------------------------------------------
def get_strand_style(strand):
    return normalize_style(getattr(strand, 'strand_style', None))


def set_strand_style(strand, style):
    """Give a strand (or mask) its own record; None makes it follow again."""
    strand.strand_style = copy_style(style)


def project_enabled(canvas):
    return bool(getattr(canvas, 'strand_style_enabled', False)) if canvas is not None else False


def project_default(canvas):
    return normalize_style(getattr(canvas, 'default_strand_style', None)) or factory_default()


def ensure_project_attributes(canvas):
    """Give a canvas the two project attributes when it has none yet."""
    if canvas is None:
        return
    if not hasattr(canvas, 'strand_style_enabled'):
        canvas.strand_style_enabled = False
    if normalize_style(getattr(canvas, 'default_strand_style', None)) is None:
        canvas.default_strand_style = factory_default()


def is_mask(strand):
    return hasattr(strand, 'first_selected_strand') and hasattr(strand, 'second_selected_strand')


def mask_follows_top_strand(mask):
    return get_strand_style(mask) is None


def style_source(strand):
    """The record a strand or mask paints with, ignoring the project switch.

    A strand: its own record, else the project default. A mask: its own
    record, else its top (first) strand's."""
    own = get_strand_style(strand)
    if own is not None:
        return own
    if is_mask(strand):
        top = getattr(strand, 'first_selected_strand', None)
        if top is not None:
            return style_source(top)
    return project_default(getattr(strand, 'canvas', None))


def effective_style(strand):
    """The record to paint with, or None for the classic look: the project
    switch is off, the strand has no canvas, or the record is flat."""
    canvas = getattr(strand, 'canvas', None)
    if not project_enabled(canvas):
        return None
    style = style_source(strand)
    return None if is_flat(style) else style


def serialize_project_style(canvas):
    """The project block for the saved state, or None when the project is
    at its factory state (switch off, factory default), so files that do not
    use the feature stay exactly as they were."""
    enabled = project_enabled(canvas)
    default = project_default(canvas)
    if not enabled and styles_equal(default, factory_default()):
        return None
    return {'enabled': enabled, 'default': dict(default)}


def apply_project_style(canvas, data):
    """Restore the project block (None/missing: off, factory default)."""
    if canvas is None:
        return
    if isinstance(data, dict):
        canvas.strand_style_enabled = bool(data.get('enabled', False))
        canvas.default_strand_style = normalize_style(data.get('default')) or factory_default()
    else:
        canvas.strand_style_enabled = False
        canvas.default_strand_style = factory_default()


# ----------------------------------------------------------------------------
# Colours
# ----------------------------------------------------------------------------
def mix(color, target, amount):
    """``color`` moved ``amount`` (0..1) of the way to ``target``; alpha kept."""
    amount = max(0.0, min(1.0, amount))
    c, t = QColor(color), QColor(target)
    mixed = QColor(
        int(round(c.red() + (t.red() - c.red()) * amount)),
        int(round(c.green() + (t.green() - c.green()) * amount)),
        int(round(c.blue() + (t.blue() - c.blue()) * amount)),
        c.alpha())
    return mixed


def light_vector(style):
    """Unit vector, in canvas coordinates (y down), pointing towards the light."""
    angle = math.radians(normalize_style(style)['light'] if style else 135)
    return math.cos(angle), -math.sin(angle)


def band_tint(lit):
    """How strongly a band at ``lit`` (-1 shaded .. +1 facing the light)
    is tinted, and whether it is the highlight: a quick ramp through 0, so a
    strand that turns past the light changes sides smoothly, not in a step."""
    ramp = max(-1.0, min(1.0, lit * 3.0))
    strength = abs(ramp) * (0.45 + 0.55 * abs(lit))
    return strength, ramp >= 0


def band_color(fill, style, lit):
    strength, is_highlight = band_tint(lit)
    if is_highlight:
        amount = style['highlight'] / 100.0 * HIGHLIGHT_MIX * strength
        return mix(fill, QColor(255, 255, 255), amount)
    amount = style['shade'] / 100.0 * SHADE_MIX * strength
    return mix(fill, QColor(0, 0, 0), amount)


# ----------------------------------------------------------------------------
# Geometry
# ----------------------------------------------------------------------------
def _polyline(path):
    """The centre line as one list of (x, y) points (the longest subpath)."""
    best = []
    for polygon in path.toSubpathPolygons(QTransform()):
        points = [(polygon[i].x(), polygon[i].y()) for i in range(polygon.count())]
        # drop repeated points: they have no direction
        clean = []
        for p in points:
            if not clean or abs(p[0] - clean[-1][0]) > 1e-6 or abs(p[1] - clean[-1][1]) > 1e-6:
                clean.append(p)
        if len(clean) > len(best):
            best = clean
    return best


def _densify(points, step):
    """Insert points so no segment is longer than ``step``: the colour can
    then change along a long straight piece too."""
    if len(points) < 2:
        return points
    out = [points[0]]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        pieces = max(1, int(math.ceil(length / step)))
        for k in range(1, pieces + 1):
            t = k / pieces
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    return out


def _normals(points):
    """Unit normal (rotated +90°, y down) at each point, from its neighbours."""
    normals = []
    count = len(points)
    for i in range(count):
        a = points[max(0, i - 1)]
        b = points[min(count - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1.0
        normals.append((-dy / length, dx / length))
    return normals


def _extend(points, start_by, end_by):
    """Lengthen the line straight past its ends (so a styled or trimmed end
    is shaded to its tip; the fill clip cuts the rest)."""
    if len(points) < 2:
        return points
    out = list(points)
    if start_by > 0:
        (x0, y0), (x1, y1) = points[0], points[1]
        length = math.hypot(x1 - x0, y1 - y0) or 1.0
        out.insert(0, (x0 - (x1 - x0) / length * start_by, y0 - (y1 - y0) / length * start_by))
    if end_by > 0:
        (x0, y0), (x1, y1) = points[-2], points[-1]
        length = math.hypot(x1 - x0, y1 - y0) or 1.0
        out.append((x1 + (x1 - x0) / length * end_by, y1 + (y1 - y0) / length * end_by))
    return out


def _group_runs(samples, band, fill, style):
    """Runs of (QColor, band width, points) from (point, lit) samples: a new
    run whenever the colour steps.

    A run reaches two samples into the next one: the next run, painted after
    it, then starts on top of its solid colour. (Runs that only met at one
    sample showed their two anti-aliased ends there as a faint hairline
    across the band.)"""
    groups = []  # [color, first index, last index]
    current_key = None
    for index, (point, lit) in enumerate(samples):
        strength, is_highlight = band_tint(lit)
        key = (is_highlight, int(round(strength * COLOR_STEPS)))
        if key != current_key:
            groups.append([band_color(fill, style, lit), index, index])
            current_key = key
        else:
            groups[-1][2] = index
    last = len(samples) - 1
    runs = []
    for color, first, end in groups:
        end = min(last, end + 2)
        if end > first:
            runs.append((color, band, [samples[i][0] for i in range(first, end + 1)]))
    return runs


def band_runs(centerline, width, fill, style, extend=(0.0, 0.0)):
    """The bands to paint for a centre line: a list of
    (QColor, band width, [(x, y), ...]) runs, both sides together."""
    points = _polyline(centerline)
    return band_runs_for_points(points, width, fill, style, extend)


def band_runs_for_points(points, width, fill, style, extend=(0.0, 0.0)):
    """band_runs for a centre line given as (x, y) points."""
    style = normalize_style(style)
    if style is None or is_flat(style) or width <= 0 or len(points) < 2:
        return []
    points = _densify(_extend(points, *extend), max(2.0, width / 6.0))
    normals = _normals(points)
    band = width * style['edge'] / 100.0
    offset = width / 2.0 - band / 2.0
    lx, ly = light_vector(style)
    runs = []
    for side in (1, -1):
        samples = [((x + nx * offset * side, y + ny * offset * side), side * (nx * lx + ny * ly))
                   for (x, y), (nx, ny) in zip(points, normals)]
        runs.extend(_group_runs(samples, band, fill, style))
    return runs


def cap_runs(center, direction, width, fill, style):
    """The bands round a rounded joint: an arc over the half of the joint's
    disc that faces ``direction`` (outward, away from the strand), shaded by
    which way the rim faces, so the bands of a U-turn go round it."""
    style = normalize_style(style)
    if style is None or is_flat(style) or width <= 0:
        return []
    band = width * style['edge'] / 100.0
    radius = width / 2.0 - band / 2.0
    lx, ly = light_vector(style)
    heading = math.atan2(direction[1], direction[0])
    # Fine steps: round a tight turn the light changes fast, and coarse
    # steps showed as facets
    steps = max(48, int(math.ceil(math.pi * radius / 1.5)))
    samples = []
    for k in range(steps + 1):
        angle = heading - math.pi / 2.0 + math.pi * k / steps
        nx, ny = math.cos(angle), math.sin(angle)
        samples.append(((center[0] + nx * radius, center[1] + ny * radius), nx * lx + ny * ly))
    return _group_runs(samples, band, fill, style)


# ----------------------------------------------------------------------------
# Painting
# ----------------------------------------------------------------------------
def paint_runs(painter, runs, clip_paths=()):
    """Stroke the runs, clipped to every path in ``clip_paths``."""
    if not runs:
        return
    painter.save()
    try:
        for clip in clip_paths:
            if clip is not None:
                painter.setClipPath(clip, Qt.IntersectClip)
        painter.setBrush(Qt.NoBrush)
        for color, band, points in runs:
            if color.alpha() == 0:
                continue
            pen = QPen(color, band)
            pen.setCapStyle(Qt.FlatCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            path = QPainterPath(QPointF(*points[0]))
            for p in points[1:]:
                path.lineTo(QPointF(*p))
            painter.drawPath(path)
    finally:
        painter.restore()


def _free_end_extension(strand):
    """How far past each end the bands should run: a free end shaded to its
    tip, a joint left alone (its circle keeps the plain fill)."""
    reach = float(getattr(strand, 'width', 0)) + 2.0 * float(getattr(strand, 'stroke_width', 0))
    circles = getattr(strand, 'has_circles', [False, False]) or [False, False]
    # At a joint the bands run JOINT_OVERLAP px into the joint's disc, under
    # the bands paint_joint_caps puts there: no seam where they meet
    start = JOINT_OVERLAP if (len(circles) > 0 and circles[0]) else reach
    end = JOINT_OVERLAP if (len(circles) > 1 and circles[1]) else reach
    return start, end


def paint_strand_bevel(painter, strand, fill_path, extra_clip=None):
    """Paint ``strand``'s bevel over the fill it has just painted
    (``fill_path``, plus ``extra_clip`` for a styled end)."""
    style = effective_style(strand)
    if style is None:
        return
    fill = QColor(strand.color)
    if fill.alpha() < 255:
        return  # bands over a see-through fill would show their overlaps
    runs = band_runs(strand.get_path(), float(strand.width), fill, style, _free_end_extension(strand))
    paint_runs(painter, runs, (fill_path, extra_clip))
    paint_joint_caps(painter, strand, fill, style, (fill_path, extra_clip))


def _end_frame(points, side):
    """(endpoint, outward unit direction) of a polyline's start (0) or end (1)."""
    if side == 0:
        tip, inner = points[0], next((p for p in points[1:] if p != points[0]), points[0])
    else:
        tip, inner = points[-1], next((p for p in reversed(points[:-1]) if p != points[-1]), points[-1])
    dx, dy = tip[0] - inner[0], tip[1] - inner[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return tip, None
    return tip, (dx / length, dy / length)


def _body(points_path, width):
    """A strand's body without caps: its centre line stroked flat."""
    from PyQt5.QtGui import QPainterPathStroker
    stroker = QPainterPathStroker()
    stroker.setWidth(width)
    stroker.setCapStyle(Qt.FlatCap)
    stroker.setJoinStyle(Qt.RoundJoin)
    return stroker.createStroke(points_path)


def _half_disc(center, direction, radius):
    """The half of a disc on the ``direction`` side of its centre."""
    disc = QPainterPath()
    disc.addEllipse(QPointF(*center), radius, radius)
    dx, dy = direction
    px, py = -dy, dx
    reach = radius * 2.0
    half = QPainterPath(QPointF(center[0] + px * reach, center[1] + py * reach))
    half.lineTo(QPointF(center[0] + px * reach + dx * reach, center[1] + py * reach + dy * reach))
    half.lineTo(QPointF(center[0] - px * reach + dx * reach, center[1] - py * reach + dy * reach))
    half.lineTo(QPointF(center[0] - px * reach, center[1] - py * reach))
    half.closeSubpath()
    return disc.intersected(half)


def _near(points, center, reach):
    """The stretch of ``points`` within ``reach`` of ``center`` (one point
    either side kept, so the stretch passes right through the reach)."""
    inside = [i for i, (x, y) in enumerate(points) if math.hypot(x - center[0], y - center[1]) <= reach]
    if not inside:
        return []
    first, last = max(0, inside[0] - 1), min(len(points) - 1, inside[-1] + 1)
    return points[first:last + 1]


def _joint_partners(strand, point, tolerance=0.75):
    """The other strands (not masks) with an end at ``point``."""
    canvas = getattr(strand, 'canvas', None)
    found = []
    for other in getattr(canvas, 'strands', []) or []:
        if other is strand or is_mask(other) or getattr(other, 'is_hidden', False):
            continue
        for end in (getattr(other, 'start', None), getattr(other, 'end', None)):
            if end is not None and abs(end.x() - point[0]) <= tolerance and abs(end.y() - point[1]) <= tolerance:
                found.append(other)
                break
    return found


def paint_joint_caps(painter, strand, fill, style, clip_paths, sides=(0, 1)):
    """Shade the rounded joint discs at ``strand``'s ends (has_circles).

    A strand paints a plain disc round each joint it owns, over the strands
    that meet it there. Inside the outward half of that disc this puts back
    the bands of the strands meeting at the joint, and where none of them
    passes (the outside of a turn) continues the bands round the rim."""
    circles = getattr(strand, 'has_circles', None) or [False, False]
    points = None
    width = float(strand.width)
    for side in sides:
        if not (len(circles) > side and circles[side]):
            continue
        if points is None:
            points = _polyline(strand.get_path())
            if len(points) < 2:
                return
        center, direction = _end_frame(points, side)
        if direction is None:
            continue
        cap = _half_disc(center, direction, width / 2.0 + 1.0)
        bodies = QPainterPath()
        bodies.setFillRule(Qt.WindingFill)
        for partner in _joint_partners(strand, center):
            try:
                partner_path = partner.get_path()
                partner_width = float(partner.width)
            except Exception:
                continue
            body = _body(partner_path, partner_width)
            bodies.addPath(body)
            # The partner's bands where this strand's disc covered them, in
            # this strand's colour (the disc is painted in it): only the
            # piece of its centre line near the joint is needed
            runs = band_runs_for_points(_near(_polyline(partner_path), center, width + partner_width),
                                        partner_width, fill, style)
            paint_runs(painter, runs, tuple(clip_paths) + (cap.intersected(body),))
        outside = cap.subtracted(bodies) if not bodies.isEmpty() else cap
        if outside.isEmpty():
            continue
        paint_runs(painter, cap_runs(center, direction, width, fill, style), tuple(clip_paths) + (outside,))


def paint_mask_bevel(painter, mask, mask_fill_path):
    """Paint a mask's bevel: its top strand's bands, in the mask's style (its
    own, else the top strand's), clipped to the mask's fill. The mask path
    already has the edited (erased) parts taken out, so they stay clear."""
    top = getattr(mask, 'first_selected_strand', None)
    if top is None or mask_fill_path is None or mask_fill_path.isEmpty():
        return
    style = effective_style(mask)
    if style is None:
        return
    fill = QColor(top.color)
    if fill.alpha() < 255:
        return
    runs = band_runs(top.get_path(), float(top.width), fill, style, _free_end_extension(top))
    paint_runs(painter, runs, (mask_fill_path,))
