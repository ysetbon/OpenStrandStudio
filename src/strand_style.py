"""Strand Style: a bevel shading, and a texture, painted on a strand's fill.

A style only paints inside the fill. It never changes the strand's width,
stroke width, stroke colour, shadows, end styles or the shape of a mask: those
keep their own settings. Two bands run along the inside of the fill, one on
each side of the strand. The side that faces the light gets a lighter band and
the other side a darker one, worked out along the curve, so a strand that
turns shades the right way all along. A texture (the lay of a rope, the
sheath of a braided cord, the stitches of a leather lace, the sheen of a satin
cord, the grain of wood, the stripes of a two-colour cord, the fibres of a
yarn, the weave of a strap: see strand_texture.py) is drawn along the same
curve.

Records
-------
A style record is a small dict::

    {'preset': 'bevel', 'edge': 16, 'highlight': 40, 'shade': 36, 'light': 135,
     'texture': 'none', 'pattern': 60, 'scale': 100}

``edge`` is the width of each band as a percentage of the strand's width,
``highlight`` and ``shade`` how much lighter and darker the bands are (0-100),
and ``light`` the direction the light comes from in degrees (0 = from the
right, 90 = from above, 135 = from the top left). ``texture`` is 'none' or
one of strand_texture.TEXTURES ('rope', 'braid', 'leather', 'gloss', 'wood',
'stripes', 'yarn', 'strap'),
``pattern`` how strongly it is drawn (0-100) and ``scale`` its size as a
percentage (100 = the pattern's own size for the strand's width).

A record with a texture is named after it ('rope', 'wood') whatever its bands
are; one without is named after the preset its bands match, else 'custom'.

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
from contextlib import contextmanager
from functools import wraps

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPainterPath, QPainterPathStroker

import strand_texture


FIELDS = ('edge', 'highlight', 'shade', 'light', 'pattern', 'scale')
LIMITS = {'edge': (0, 45), 'highlight': (0, 100), 'shade': (0, 100), 'light': (0, 359),
          'pattern': (0, 100), 'scale': (25, 300)}
# What a preset sets. The other fields are the person's own and stay as they
# are when another preset is chosen.
PRESET_FIELDS = ('edge', 'highlight', 'shade')
TEXTURES = strand_texture.TEXTURES
# The fields that only act on a texture
TEXTURE_FIELDS = ('pattern', 'scale')

PRESET_ORDER = ('classic', 'bevel', 'tube', 'soft', 'rope', 'braid', 'leather', 'gloss', 'wood',
                'stripes', 'yarn', 'strap')
PRESETS = {
    'classic': {'edge': 0, 'highlight': 0, 'shade': 0, 'texture': 'none'},
    'bevel': {'edge': 16, 'highlight': 40, 'shade': 36, 'texture': 'none'},
    'tube': {'edge': 30, 'highlight': 55, 'shade': 50, 'texture': 'none'},
    'soft': {'edge': 10, 'highlight': 20, 'shade': 18, 'texture': 'none'},
    'rope': {'edge': 26, 'highlight': 35, 'shade': 45, 'texture': 'rope'},
    'braid': {'edge': 24, 'highlight': 30, 'shade': 42, 'texture': 'braid'},
    'leather': {'edge': 8, 'highlight': 14, 'shade': 30, 'texture': 'leather'},
    'gloss': {'edge': 28, 'highlight': 25, 'shade': 45, 'texture': 'gloss'},
    'wood': {'edge': 10, 'highlight': 18, 'shade': 24, 'texture': 'wood'},
    'stripes': {'edge': 10, 'highlight': 24, 'shade': 34, 'texture': 'stripes'},
    'yarn': {'edge': 14, 'highlight': 14, 'shade': 30, 'texture': 'yarn'},
    'strap': {'edge': 6, 'highlight': 12, 'shade': 22, 'texture': 'strap'},
}
for _preset in PRESETS.values():
    _preset.update(light=135, pattern=60, scale=100)
del _preset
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
    """The record's name: its texture when it has one, else the preset whose
    bands equal the record's, or 'custom'."""
    if record.get('texture', 'none') != 'none':
        return record['texture']
    for name in PRESET_ORDER:
        if PRESETS[name]['texture'] == 'none' and all(PRESETS[name][field] == record[field] for field in PRESET_FIELDS):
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
    except (TypeError, ValueError, OverflowError):
        return None  # OverflowError: an infinite number from a damaged file
    texture = style.get('texture', base['texture'])
    record['texture'] = texture if isinstance(texture, str) and texture in TEXTURES else 'none'
    record['preset'] = matching_preset(record)
    return record


def copy_style(style):
    record = normalize_style(style)
    return dict(record) if record is not None else None


def styles_equal(a, b):
    a, b = normalize_style(a), normalize_style(b)
    if a is None or b is None:
        return a is b
    return all(a[field] == b[field] for field in FIELDS + ('texture',))


def has_bands(style):
    """Whether a (clean) record paints bevel bands."""
    return style['edge'] > 0 and (style['highlight'] > 0 or style['shade'] > 0)


def has_texture(style):
    """Whether a (clean) record paints a texture."""
    return style['texture'] != 'none' and style['pattern'] > 0


def is_flat(style):
    """True when the record paints nothing: no bands (none, or with no tint)
    and no texture."""
    style = normalize_style(style)
    return style is None or not (has_bands(style) or has_texture(style))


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
def _sample_path(path, step):
    """The centre line as (points, unit normals), no two points further
    apart than ``step``. The normals come from the curve itself, not from
    the flattened line: off a wide strand a small error in direction shows
    as a band that misses the end line."""
    points, tangents = [], []

    def add(x, y, tx, ty):
        if points and abs(x - points[-1][0]) < 1e-6 and abs(y - points[-1][1]) < 1e-6:
            return
        length = math.hypot(tx, ty)
        points.append((x, y))
        tangents.append((tx / length, ty / length) if length > 1e-9 else None)

    current = None
    count = path.elementCount()
    i = 0
    while i < count:
        element = path.elementAt(i)
        kind = int(element.type)
        if kind == 0 or current is None:
            current = (element.x, element.y)
        elif kind == 2 and i + 2 < count:
            c1 = (element.x, element.y)
            second, third = path.elementAt(i + 1), path.elementAt(i + 2)
            c2, p3 = (second.x, second.y), (third.x, third.y)
            i += 2
            p0 = current
            legs = ((c1[0] - p0[0], c1[1] - p0[1]), (c2[0] - c1[0], c2[1] - c1[1]), (p3[0] - c2[0], p3[1] - c2[1]))
            # the curve never moves faster than 3 x its longest control leg
            longest = max(math.hypot(dx, dy) for dx, dy in legs)
            pieces = max(4, min(2000, int(math.ceil(3.0 * longest / step))))
            last = None
            for k in range(pieces + 1):
                t = k / pieces
                u = 1.0 - t
                x = u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0]
                y = u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1]
                # thin out where the curve moves slowly (always keep its ends)
                if 0 < k < pieces and last is not None and math.hypot(x - last[0], y - last[1]) < step * 0.6:
                    continue
                a, b, c = u * u, 2 * u * t, t * t
                add(x, y, a * legs[0][0] + b * legs[1][0] + c * legs[2][0],
                    a * legs[0][1] + b * legs[1][1] + c * legs[2][1])
                last = (x, y)
            current = p3
        else:
            dx, dy = element.x - current[0], element.y - current[1]
            length = math.hypot(dx, dy)
            if length > 1e-9:
                pieces = max(1, int(math.ceil(length / step)))
                for k in range(pieces + 1):
                    add(current[0] + dx * k / pieces, current[1] + dy * k / pieces, dx, dy)
            current = (element.x, element.y)
        i += 1
    if len(points) < 2:
        return points, []
    fallback = _normals(points)
    normals = [(-tangent[1], tangent[0]) if tangent is not None else fallback[index]
               for index, tangent in enumerate(tangents)]
    return points, normals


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


_STEP_COLORS = {}


def _color_steps(fill, style, is_highlight):
    """How many colour steps a band of this fill needs from plain to its
    full tint: enough that one step is about 1.5 levels of its strongest
    colour channel (no banding to see), and no more, as every step along a
    curve is one more piece to paint."""
    if is_highlight:
        span = (255 - min(fill.red(), fill.green(), fill.blue())) * style['highlight'] / 100.0 * HIGHLIGHT_MIX
    else:
        span = max(fill.red(), fill.green(), fill.blue()) * style['shade'] / 100.0 * SHADE_MIX
    return max(4, min(COLOR_STEPS, int(math.ceil(span / 1.5))))


def _step_color(fill, style, is_highlight, step, steps):
    """The band colour for one colour step of ``steps`` (cached: the same
    few colours are asked for on every repaint)."""
    key = (fill.rgba(), style['highlight'], style['shade'], is_highlight, step, steps)
    color = _STEP_COLORS.get(key)
    if color is None:
        if len(_STEP_COLORS) > 4096:
            _STEP_COLORS.clear()
        strength = step / float(steps)
        if is_highlight:
            color = mix(fill, QColor(255, 255, 255), style['highlight'] / 100.0 * HIGHLIGHT_MIX * strength)
        else:
            color = mix(fill, QColor(0, 0, 0), style['shade'] / 100.0 * SHADE_MIX * strength)
        _STEP_COLORS[key] = color
    return color


def _group_runs(samples, band, fill, style):
    """Runs of (QColor, band width, points) from (point, lit) samples: a new
    run whenever the colour steps.

    A run reaches two samples into the next one: the next run, painted after
    it, then starts on top of its solid colour. (Runs that only met at one
    sample showed their two anti-aliased ends there as a faint hairline
    across the band.)"""
    steps = {True: _color_steps(fill, style, True), False: _color_steps(fill, style, False)}
    groups = []  # [key, first index, last index]
    current_key = None
    for index, (_point, lit) in enumerate(samples):
        strength, is_highlight = band_tint(lit)
        key = (is_highlight, int(round(strength * steps[is_highlight])))
        if key != current_key:
            groups.append([key, index, index])
            current_key = key
        else:
            groups[-1][2] = index
    last = len(samples) - 1
    runs = []
    for (is_highlight, step), first, end in groups:
        end = min(last, end + 2)
        if end > first:
            runs.append((_step_color(fill, style, is_highlight, step, steps[is_highlight]), band,
                         [samples[i][0] for i in range(first, end + 1)]))
    return runs


def _band_step(width):
    return max(2.0, min(4.0, width / 6.0))


def band_runs(centerline, width, fill, style, extend=(0.0, 0.0)):
    """The bands to paint for a centre line (a QPainterPath): a list of
    (QColor, band width, [(x, y), ...]) runs, both sides together. A run
    that has to be clipped carries its clip paths as a fourth item."""
    if width <= 0:
        return []
    points, normals = _sample_path(centerline, _band_step(width))
    return _bands(points, normals, width, fill, style, extend)


# An edge point this much (px) inside the strand's own body is not an edge
EDGE_SLACK = 1.0


def _folds_on_itself(points, normals, width):
    """Whether the body of this centre line can cover its own edge: it turns
    tighter than its half width somewhere, or turns right back on itself."""
    total = 0.0
    half = width / 2.0
    for i in range(1, len(points)):
        (ax, ay), (bx, by) = normals[i - 1], normals[i]
        turn = abs(math.atan2(ax * by - ay * bx, ax * bx + ay * by))
        total += turn
        if turn > 1e-9:
            step = math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])
            if step / turn < half + 1.0:
                return True
    return total > math.radians(170)


def _refine(points, normals, cusps, max_turn=math.radians(4)):
    """Extra samples where the line turns fast, so the colour of a band on
    the outside of a tight bend changes in fine steps, not in facets."""
    out_points, out_normals, out_cusps = [points[0]], [normals[0]], set()
    if 0 in cusps:
        out_cusps.add(0)
    for i in range(1, len(points)):
        (ax, ay), (bx, by) = normals[i - 1], normals[i]
        turn = math.atan2(ax * by - ay * bx, ax * bx + ay * by)
        if abs(turn) > max_turn and i not in cusps and (i - 1) not in cusps:
            pieces = min(24, int(math.ceil(abs(turn) / max_turn)))
            base = math.atan2(ay, ax)
            for k in range(1, pieces):
                t = k / pieces
                angle = base + turn * t
                out_points.append((points[i - 1][0] + (points[i][0] - points[i - 1][0]) * t,
                                   points[i - 1][1] + (points[i][1] - points[i - 1][1]) * t))
                out_normals.append((math.cos(angle), math.sin(angle)))
        if i in cusps:
            out_cusps.add(len(out_points))
        out_points.append(points[i])
        out_normals.append(normals[i])
    return out_points, out_normals, out_cusps


def _curvature(points, normals):
    """Signed curvature (1 / radius) at each sample: positive where the line
    turns towards its normal."""
    count = len(points)
    out = []
    for i in range(count):
        a, b = max(0, i - 1), min(count - 1, i + 1)
        (ax, ay), (bx, by) = normals[a], normals[b]
        turn = math.atan2(ax * by - ay * bx, ax * bx + ay * by)
        length = sum(math.hypot(points[k + 1][0] - points[k][0], points[k + 1][1] - points[k][1]) for k in range(a, b))
        out.append(turn / length if length > 1e-9 else 0.0)
    return out


def _length(points, first, last):
    """Length of the line from sample ``first`` to sample ``last``."""
    return sum(math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]) for i in range(first, last))


def _cusps(points):
    """Indices where the line doubles back sharply (a cusp of the curve):
    it has no direction there, so the bands are broken round it."""
    found = set()
    for i in range(1, len(points) - 1):
        ax, ay = points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]
        bx, by = points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]
        if abs(math.atan2(ax * by - ay * bx, ax * bx + ay * by)) > math.radians(45):
            found.update((i - 1, i, i + 1))
    return found


def _half_plane(point, normal, reach):
    """A (large) polygon covering the side of the line through ``point``
    that ``normal`` points to."""
    nx, ny = normal
    tx, ty = -ny, nx
    path = QPainterPath(QPointF(point[0] + tx * reach, point[1] + ty * reach))
    path.lineTo(QPointF(point[0] + tx * reach + nx * reach, point[1] + ty * reach + ny * reach))
    path.lineTo(QPointF(point[0] - tx * reach + nx * reach, point[1] - ty * reach + ny * reach))
    path.lineTo(QPointF(point[0] - tx * reach, point[1] - ty * reach))
    path.closeSubpath()
    return path


def _fold_mitre(before, after, side, band, width):
    """Where a band is broken by a fold (its edge runs inside the strand's
    own body between the samples ``before`` and ``after``): how to make the
    two ends meet. Returns ((extra length, clip) for the end before the fold,
    the same for the end after it), or None to leave both ends as they are.

    The two edges cross at the notch of the fold. Each end is carried on
    past the notch and cut on the line that halves the notch, so the two
    bands meet like the corner of a picture frame."""
    (ax, ay), (anx, any_) = before
    (bx, by), (bnx, bny) = after
    half = width / 2.0
    # edge points and directions of travel
    ea = (ax + anx * half * side, ay + any_ * half * side)
    eb = (bx + bnx * half * side, by + bny * half * side)
    ta = (any_, -anx)
    tb = (bny, -bnx)
    cross = ta[0] * tb[1] - ta[1] * tb[0]
    if abs(cross) < 0.17:
        return None  # nearly parallel edges (a long hairpin): no corner to make
    # ea + s * ta == eb - u * tb
    dx, dy = eb[0] - ea[0], eb[1] - ea[1]
    s = (dx * tb[1] - dy * tb[0]) / cross
    u = (dx * ta[1] - dy * ta[0]) / cross
    limit = 3.0 * width
    if not (-2.0 <= s <= limit and -2.0 <= u <= limit):
        return None
    notch = (ea[0] + ta[0] * s, ea[1] + ta[1] * s)
    # into the body, halfway between the two edges' inward directions
    mx, my = -side * (anx + bnx), -side * (any_ + bny)
    length = math.hypot(mx, my)
    if length < 1e-6:
        return None
    mx, my = mx / length, my / length
    qx, qy = -my, mx
    if ta[0] * qx + ta[1] * qy > 0:
        qx, qy = -qx, -qy  # q points back along the first edge
    dot = max(-1.0, min(1.0, ta[0] * tb[0] + ta[1] * tb[1]))
    past = min(2.5 * band, band * abs(math.tan(math.acos(dot) / 2.0))) + 1.0
    reach = 4.0 * width + 50.0
    return ((max(0.0, s) + past, _half_plane(notch, (qx, qy), reach)),
            (max(0.0, u) + past, _half_plane(notch, (-qx, -qy), reach)))


def _bands(points, normals, width, fill, style, extend=(0.0, 0.0)):
    """The band runs for a sampled centre line (see band_runs).

    A band is only painted where the strand's edge really is an edge: where
    the strand folds or loops over itself (a hairpin tighter than its own
    width, a loop) the edge that ends up inside the body gets none, as it has
    no outline there either. At a fold the two ends of the broken band are
    mitred (see _fold_mitre); the run at such an end carries the clip to
    paint it in as a fourth item."""
    style = normalize_style(style)
    if style is None or not has_bands(style) or width <= 0 or len(points) < 2 or len(normals) != len(points):
        return []
    points, normals, cusps = _refine(list(points), list(normals), _cusps(points))
    bend = _curvature(points, normals)
    # straight on past the ends (a styled end is shaded to its tip, and the
    # bands run a little into a joint's disc; the fill clip cuts the rest)
    if extend[0] > 0:
        (x, y), (nx, ny) = points[0], normals[0]
        points.insert(0, (x - ny * extend[0], y + nx * extend[0]))
        normals.insert(0, (nx, ny))
        bend.insert(0, bend[0])
        cusps = {index + 1 for index in cusps}
    if extend[1] > 0:
        (x, y), (nx, ny) = points[-1], normals[-1]
        points.append((x + ny * extend[1], y - nx * extend[1]))
        normals.append((nx, ny))
        bend.append(bend[-1])
    band = width * style['edge'] / 100.0
    offset = width / 2.0 - band / 2.0
    half = width / 2.0
    lx, ly = light_vector(style)
    inside = None
    if width > 2.0 * EDGE_SLACK and _folds_on_itself(points, normals, width):
        inside = _body(points, width - 2.0 * EDGE_SLACK)
        inside.setFillRule(Qt.WindingFill)
    runs = []
    for side in (1, -1):
        # The edge on this side is no edge where the strand turns tighter
        # than its half width towards it (the edge would run backwards), or
        # where it lies inside another part of the strand's body
        open_edge = [side * curvature * half < 1.0 for curvature in bend]
        valid = open_edge
        if inside is not None:
            valid = [ok and not inside.contains(QPointF(x + nx * half * side, y + ny * half * side))
                     for ok, (x, y), (nx, ny) in zip(valid, points, normals)]
        # pieces of the band: [first index, last index] of unbroken samples
        pieces = []
        for index in range(len(points)):
            if index in cusps or not valid[index]:
                continue
            if pieces and pieces[-1][1] == index - 1:
                pieces[-1][1] = index
            else:
                pieces.append([index, index])
        ends = {}  # piece number -> {'start': (length, clip), 'end': (length, clip)}
        for number in range(len(pieces) - 1):
            last, first = pieces[number][1], pieces[number + 1][0]
            mitre = _fold_mitre((points[last], normals[last]), (points[first], normals[first]), side, band, width)
            if mitre is not None:
                ends.setdefault(number, {})['end'] = mitre[0]
                ends.setdefault(number + 1, {})['start'] = mitre[1]
        # A line that turns tightly right at its end: the band is carried
        # straight on to the end (the fill clip cuts it to the end line)
        if pieces:
            count = len(points)
            first, last = pieces[0][0], pieces[-1][1]
            if 0 < first and all(not open_edge[i] and i not in cusps for i in range(first)):
                ends.setdefault(0, {})['start'] = (_length(points, 0, first) + 1.0, None)
            if last < count - 1 and all(not open_edge[i] and i not in cusps for i in range(last + 1, count)):
                ends.setdefault(len(pieces) - 1, {})['end'] = (_length(points, last, count - 1) + 1.0, None)
        for number, (first, last) in enumerate(pieces):
            samples = [((points[i][0] + normals[i][0] * offset * side, points[i][1] + normals[i][1] * offset * side),
                        side * (normals[i][0] * lx + normals[i][1] * ly)) for i in range(first, last + 1)]
            mitred = ends.get(number, {})
            if 'start' in mitred:
                (x, y), lit = samples[0]
                nx, ny = normals[first]
                length = mitred['start'][0]
                samples.insert(0, ((x - ny * length, y + nx * length), lit))
            if 'end' in mitred:
                (x, y), lit = samples[-1]
                nx, ny = normals[last]
                length = mitred['end'][0]
                samples.append(((x + ny * length, y - nx * length), lit))
            piece_runs = _group_runs(samples, band, fill, style)
            if piece_runs and mitred.get('start', (0, None))[1] is not None:
                piece_runs[0] = piece_runs[0][:3] + ((mitred['start'][1],),)
            if piece_runs and mitred.get('end', (0, None))[1] is not None:
                clips = (piece_runs[-1][3] if len(piece_runs[-1]) > 3 else ()) + (mitred['end'][1],)
                piece_runs[-1] = piece_runs[-1][:3] + (clips,)
            runs.extend(piece_runs)
    return runs


def cap_runs(center, direction, width, fill, style, depth=None):
    """The bands round a rounded joint: an arc over the half of the joint's
    disc that faces ``direction`` (outward, away from the strand), shaded by
    which way the rim faces, so the bands of a U-turn go round it.

    ``depth`` is how far the cap reaches outward when it is an ellipse (the
    elliptical end caps option); None for a round cap."""
    style = normalize_style(style)
    if style is None or not has_bands(style) or width <= 0:
        return []
    band = width * style['edge'] / 100.0
    radius = width / 2.0 - band / 2.0
    reach = radius if depth is None else max(0.5, float(depth) - band / 2.0)
    lx, ly = light_vector(style)
    dx, dy = direction
    px, py = -dy, dx
    # Fine steps: round a tight turn the light changes fast, and coarse
    # steps showed as facets
    steps = max(48, int(math.ceil(math.pi * max(radius, reach) / 1.5)))
    samples = []
    for k in range(steps + 1):
        angle = -math.pi / 2.0 + math.pi * k / steps
        along, across = math.cos(angle), math.sin(angle)
        # outward normal of the ellipse at this point
        nx = dx * along / reach + px * across / radius
        ny = dy * along / reach + py * across / radius
        length = math.hypot(nx, ny) or 1.0
        samples.append(((center[0] + dx * along * reach + px * across * radius,
                         center[1] + dy * along * reach + py * across * radius),
                        (nx * lx + ny * ly) / length))
    return _group_runs(samples, band, fill, style)


# ----------------------------------------------------------------------------
# Texture
# ----------------------------------------------------------------------------
def _texture_marks(points, normals, width, fill, style, frame=(0.0, 1), extend=(0.0, 0.0)):
    """(under, over) marks of the record's texture along a sampled centre
    line: ``under`` goes below the bands, ``over`` on top of them."""
    if not has_texture(style):
        return [], []
    return strand_texture.marks(style['texture'], points, normals, width, fill, style['pattern'] / 100.0,
                                style['scale'] / 100.0, frame, extend, _band_step(width), light_vector(style))


def _prepare_marks(marks):
    """Marks as (QColor, outline) pairs ready to draw, like _prepare's: all
    the lines of one colour as one filled outline."""
    prepared = []
    stroker = QPainterPathStroker()
    stroker.setCapStyle(Qt.FlatCap)
    stroker.setJoinStyle(Qt.RoundJoin)
    for color, thickness, lines in marks:
        path = QPainterPath()
        for line in lines:
            if len(line) < 2:
                continue
            path.moveTo(QPointF(*line[0]))
            for point in line[1:]:
                path.lineTo(QPointF(*point))
        if path.isEmpty() or thickness <= 0 or color.alpha() == 0:
            continue
        stroker.setWidth(thickness)
        outline = stroker.createStroke(path)
        outline.setFillRule(Qt.WindingFill)
        prepared.append((color, outline))
    return prepared


def _styled(points, normals, width, fill, style, frame=(0.0, 1), extend=(0.0, 0.0)):
    """Everything a record paints along a sampled centre line, prepared and
    in painting order: the texture's lower marks, the bands, the texture's
    upper marks."""
    under, over = _texture_marks(points, normals, width, fill, style, frame, extend)
    return (_prepare_marks(under) + _prepare(_bands(points, normals, width, fill, style, extend))
            + _prepare_marks(over))


def styled_line(centerline, width, fill, style, extend=(0.0, 0.0)):
    """What a record paints along a centre line (a QPainterPath) that stands
    alone: prepared (QColor, outline) pairs for paint_prepared."""
    style = normalize_style(style)
    if style is None or is_flat(style) or width <= 0:
        return []
    points, normals = _sample_path(centerline, _band_step(width))
    return _styled(points, normals, width, QColor(fill), style, extend=extend)


def _path_length(strand):
    """Length of the strand's centre line (kept until its shape changes)."""
    path = strand.get_path()
    signature = _path_signature(path)
    store = _cache(strand, 'length')
    length = store.get(signature)
    if length is None:
        length = _remember(store, signature, path.length(), limit=1)
    return length


def pattern_frame(strand, known=None):
    """Where a strand lies in its texture's pattern: (phase, direction).
    The strand's start is ``phase`` px along the pattern, which it runs with
    (direction 1) or against (-1).

    A strand of its own starts the pattern. One attached to another carries
    the pattern on from it: from the end of its parent it runs on with it,
    from the start of its parent it runs away the other way. The chain is
    followed to its first strand however long it is: stopping part way would
    give a strand another frame when asked on its own than when asked after
    the strands it hangs from, and so another pattern in a saved image than
    on the canvas.

    ``known`` (a dict, for one repaint) keeps the frames worked out on the
    way, the strand's and those of the strands it hangs from, so the strands
    joined to it need not walk the same chain again."""
    if known is None:
        known = {}
    chain = []
    seen = set()
    frame = None
    while True:
        frame = known.get(id(strand))
        if frame is not None:
            break
        parent = getattr(strand, 'parent', None)
        if parent is None or is_mask(parent) or id(strand) in seen:
            break
        seen.add(id(strand))
        chain.append((strand, parent, getattr(strand, 'attachment_side', 1)))
        strand = parent
    phase, direction = frame if frame is not None else (0.0, 1)
    known.setdefault(id(strand), (phase, direction))
    for child, parent, side in reversed(chain):
        try:
            if side == 0:
                direction = -direction
            else:
                # rounded at every strand: the frame is then the same number
                # wherever on the chain the walk began, and what was made for
                # it (see _body_bands) is found again
                phase = round(phase + direction * _path_length(parent), 2)
        except Exception:
            phase, direction = 0.0, 1
        known[id(child)] = (phase, direction)
    return phase, direction


# The frames worked out during one repaint of a whole canvas (see paint_pass)
_PASS = {'depth': 0, 'frames': None}


@contextmanager
def paint_pass():
    """One repaint of a whole canvas. No strand moves while it lasts, so the
    pattern frame worked out for one strand is kept for the strands attached
    to it: a long chain of attached strands is then walked once, not once
    for every strand of it. Painting outside a pass works the same, only
    each strand walks its own chain."""
    _PASS['depth'] += 1
    if _PASS['depth'] == 1:
        _PASS['frames'] = {}
    try:
        yield
    finally:
        _PASS['depth'] -= 1
        if _PASS['depth'] <= 0:
            _PASS['depth'] = 0
            _PASS['frames'] = None


def in_paint_pass(paint):
    """``paint`` (a paint handler that stands in for the canvas's own, as the
    move and attach modes install while dragging), run as one paint pass."""
    @wraps(paint)
    def run(*args, **kwargs):
        with paint_pass():
            return paint(*args, **kwargs)
    return run


def _pass_frames():
    """The dict of known frames to use for the strand being painted."""
    return _PASS['frames'] if _PASS['frames'] is not None else {}


def _frame_of(strand, style, known=None):
    """pattern_frame, only worked out for a record that has a texture."""
    return pattern_frame(strand, known) if has_texture(style) else (0.0, 1)


# ----------------------------------------------------------------------------
# Painting
# ----------------------------------------------------------------------------
def _path_of(points):
    path = QPainterPath(QPointF(*points[0]))
    for p in points[1:]:
        path.lineTo(QPointF(*p))
    return path


def _prepare(runs):
    """Runs as (QColor, outline) pairs, ready to draw: each run's band as a
    filled outline, already cut to the run's own clips (made once here, not
    on every repaint)."""
    prepared = []
    stroker = QPainterPathStroker()
    stroker.setCapStyle(Qt.FlatCap)
    stroker.setJoinStyle(Qt.RoundJoin)
    for run in runs:
        color, band, points = run[:3]
        if color.alpha() == 0 or len(points) < 2 or band <= 0:
            continue
        stroker.setWidth(band)
        outline = stroker.createStroke(_path_of(points))
        outline.setFillRule(Qt.WindingFill)
        for clip in (run[3] if len(run) > 3 else ()):
            outline = outline.intersected(clip)
        if not outline.isEmpty():
            prepared.append((color, outline))
    return prepared


def _draw(painter, prepared, clip_paths=()):
    """Fill prepared runs, clipped to every path in ``clip_paths``."""
    if not prepared:
        return
    painter.save()
    try:
        for clip in clip_paths:
            if clip is not None:
                painter.setClipPath(clip, Qt.IntersectClip)
        painter.setPen(Qt.NoPen)
        for color, outline in prepared:
            painter.setBrush(color)
            painter.drawPath(outline)
    finally:
        painter.restore()


class _Clipped:
    """A painter that draws one thing after another, each clipped to its own
    list of paths. The paths at the head of the list that two drawings in a
    row share are set once for both: setting a strand's whole fill as a clip
    costs as much as painting a joint. The clip a drawing gets is the one
    _draw gives it: the same paths, cut into one another in the same order.
    (The long way of painting, see REFERENCE, sets every clip anew.)"""

    def __init__(self, painter):
        self.painter = painter
        self.set = []

    def to(self, clip_paths):
        """Clip the painter to these paths (None ones are skipped)."""
        clips = [clip for clip in clip_paths if clip is not None]
        shared = 0
        while shared < len(self.set) and shared < len(clips) and self.set[shared] is clips[shared]:
            shared += 1
        while len(self.set) > shared:
            self.painter.restore()
            self.set.pop()
        for clip in clips[shared:]:
            self.painter.save()
            self.set.append(clip)
            self.painter.setClipPath(clip, Qt.IntersectClip)

    def draw(self, prepared, clip_paths=()):
        """Fill prepared runs, clipped to every path in ``clip_paths``."""
        if not prepared:
            return
        if REFERENCE:
            _draw(self.painter, prepared, clip_paths)
            return
        self.to(clip_paths)
        painter = self.painter
        painter.save()
        try:
            painter.setPen(Qt.NoPen)
            for color, outline in prepared:
                painter.setBrush(color)
                painter.drawPath(outline)
        finally:
            painter.restore()

    def done(self):
        """Give the painter back as it was."""
        self.to(())


def paint_runs(painter, runs, clip_paths=()):
    """Stroke the runs, clipped to every path in ``clip_paths``."""
    _draw(painter, _prepare(runs), clip_paths)


def paint_prepared(painter, prepared, clip_paths=()):
    """Fill prepared (QColor, outline) pairs (see styled_line), clipped to
    every path in ``clip_paths``."""
    _draw(painter, prepared, clip_paths)


def _has_rounded_end(strand, side):
    """Whether the strand may paint a rounded disc at this end: a joint
    (has_circles) or a closed knot connection."""
    circles = getattr(strand, 'has_circles', None) or ()
    closed = getattr(strand, 'closed_connections', None) or ()
    return bool((len(circles) > side and circles[side]) or (len(closed) > side and closed[side]))


def _free_end_extension(strand):
    """How far past each end the bands should run: 2 px into a joint's disc
    (under the bands painted there, so no seam shows where they meet), and
    past a free end only as far as a styled end reaches beyond it."""
    reach = []
    for side in (0, 1):
        if _has_rounded_end(strand, side):
            reach.append(JOINT_OVERLAP)
            continue
        shift = 0.0
        try:
            # A stopper knot paints its own bands along its own line (see
            # end_knot.py): the strand's stop at the endpoint
            knotted = getattr(strand, 'end_has_knot', None)
            if not (knotted and knotted(side)):
                shift = float(strand.get_end_extent_shift(side))
        except Exception:
            pass
        reach.append(max(0.0, shift) + JOINT_OVERLAP)
    return reach[0], reach[1]


def _path_signature(path):
    """A path's elements as a tuple: what its cached bands were made from."""
    return tuple((element.x, element.y, int(element.type))
                 for element in (path.elementAt(i) for i in range(path.elementCount())))


def _style_key(style):
    return tuple(style[field] for field in FIELDS) + (style['texture'],)


def _cache(strand, name):
    store = getattr(strand, '_strand_style_cache', None)
    if store is None:
        store = {}
        try:
            strand._strand_style_cache = store
        except Exception:
            pass
    return store.setdefault(name, {})


def _remember(store, key, value, limit=3):
    if len(store) >= limit:
        store.clear()
    store[key] = value
    return value


# True paints the long way: everything a repaint draws is made anew for it,
# and all of it is drawn. Nothing is kept from one repaint to the next and
# nothing is left out. It is what the pictures are defined by, and slow. The
# short way (False, what the app uses) keeps what it made for as long as it
# still holds, and at a joint draws only what can reach the joint: it must
# paint the same picture to the pixel (see tests/test_strand_style_speed.py).
REFERENCE = False


def _body_bands(strand, path, signature, fill, style, frame=(0.0, 1)):
    """The strand's own bands and texture, prepared: making them is most of
    the work of a repaint, so they are kept. The bands are kept until the
    strand's shape, colour or style changes. The texture's marks also change
    with the strand's place in the pattern, as when a strand further up its
    chain is being dragged: then only the marks are made again."""
    extend = _free_end_extension(strand)
    width = float(strand.width)
    if REFERENCE:
        points, normals = _sample_path(path, _band_step(width))
        return _styled(points, normals, width, fill, style, frame, extend)
    key = (signature, width, fill.rgba(), _style_key(style), extend)
    store = _cache(strand, 'body')
    kept = store.get(key)
    if kept is None:
        points, normals = _sample_path(path, _band_step(width))
        kept = _remember(store, key, {'line': (points, normals), 'frames': {},
                                      'bands': _prepare(_bands(points, normals, width, fill, style, extend))})
    prepared = kept['frames'].get(frame)
    if prepared is None:
        points, normals = kept['line']
        under, over = _texture_marks(points, normals, width, fill, style, frame, extend)
        prepared = _remember(kept['frames'], frame, _prepare_marks(under) + kept['bands'] + _prepare_marks(over))
    return prepared


def _clearance(painter):
    """How near to a clip, in the painter's own units, a shape may come and
    still paint nothing inside it: two pixels of what is painted on (a shape
    further off touches no pixel of the clip, soft edges included). It is
    given as 2, 4, 8, ...: what was left out for one zoom is then still right
    while the zoom changes a little. None in the long way of painting, and
    when the painter's scale cannot be told: nothing is left out then."""
    if REFERENCE:
        return None
    try:
        transform = painter.deviceTransform()
        if not transform.isAffine():
            return None
        a, b, c, d = transform.m11(), transform.m12(), transform.m21(), transform.m22()
    except Exception:
        return None
    # the smallest length a length of 1 can become (the transform may also
    # turn or shear what it paints)
    total = a * a + b * b + c * c + d * d
    area = a * d - b * c
    smallest = math.sqrt(max(0.0, (total - math.sqrt(max(0.0, total * total - 4.0 * area * area))) / 2.0))
    if not smallest > 1e-3:
        return None
    clearance = 2.0
    while clearance * smallest < 2.0:
        clearance *= 2.0
    return clearance


def _may_touch(line, pad, region, bounds):
    """Whether a line can paint inside ``region`` (``bounds``: its bounding
    rectangle). ``pad`` is half the line's thickness and the clearance (see
    _clearance) together. The line's stroke lies within half its thickness of
    its points (flat caps, round joins), so a line whose box, grown by
    ``pad``, misses the region stays the clearance away from it."""
    left = right = line[0][0]
    top = bottom = line[0][1]
    for x, y in line:
        if x < left:
            left = x
        elif x > right:
            right = x
        if y < top:
            top = y
        elif y > bottom:
            bottom = y
    left, right, top, bottom = left - pad, right + pad, top - pad, bottom + pad
    if right < bounds.left() or left > bounds.right() or bottom < bounds.top() or top > bounds.bottom():
        return False
    return region.intersects(QRectF(left, top, right - left, bottom - top))


def _stretches(line, pad, bounds):
    """The stretches of a line that can paint inside the rectangle
    ``bounds`` (``pad`` as in _may_touch): the line itself when all of it
    can. A piece of the line (from one point to the next) is left out when
    both its ends lie more than ``pad`` beyond the same side of the
    rectangle. A stretch then ends at such a point: its stroke differs from
    the whole line's only round that point (a flat end where the line went
    on), and that is the clearance away from the rectangle."""
    left, right = bounds.left() - pad, bounds.right() + pad
    top, bottom = bounds.top() - pad, bounds.bottom() + pad
    stretches = []
    first = None
    px, py = line[0]
    for index in range(1, len(line)):
        x, y = line[index]
        if ((px < left and x < left) or (px > right and x > right)
                or (py < top and y < top) or (py > bottom and y > bottom)):
            if first is not None:
                stretches.append(line[first:index])
                first = None
        elif first is None:
            first = index - 1
        px, py = x, y
    if first is not None:
        stretches.append(line[first:] if first else line)
    return stretches


def _marks_near(marks, region, bounds, clearance):
    """``marks`` without what cannot paint inside ``region``: the lines
    that stay clear of it, and of a line that passes it the parts that do."""
    near = []
    for color, thickness, lines in marks:
        pad = thickness / 2.0 + clearance
        kept = []
        for line in lines:
            if len(line) >= 2 and _may_touch(line, pad, region, bounds):
                kept.extend(_stretches(line, pad, bounds))
        if kept:
            near.append((color, thickness, kept))
    return near


def _runs_near(runs, region, bounds, clearance):
    """Band ``runs`` without what cannot paint inside ``region`` (see
    _marks_near). A run that is cut to clips of its own is kept whole: the
    cut is worked out from all of its outline."""
    near = []
    for run in runs:
        pad = run[1] / 2.0 + clearance
        if len(run[2]) < 2 or not _may_touch(run[2], pad, region, bounds):
            continue
        if len(run) > 3 and run[3]:
            near.append(run)
        else:
            near.extend(run[:2] + (stretch,) + run[3:] for stretch in _stretches(run[2], pad, bounds))
    return near


def paint_strand_bevel(painter, strand, fill_path, extra_clip=None):
    """Paint ``strand``'s bevel over the fill it has just painted
    (``fill_path``, plus ``extra_clip`` for a styled end)."""
    style = effective_style(strand)
    if style is None:
        return
    fill = QColor(strand.color)
    if fill.alpha() < 255:
        return  # bands over a see-through fill would show their overlaps
    path = strand.get_path()
    signature = _path_signature(path)
    frames = _pass_frames()
    frame = _frame_of(strand, style, frames)
    plan = _joint_plan(strand, path, signature, fill, style, frame, frames, _clearance(painter))
    clipped = _Clipped(painter)
    try:
        clipped.draw(_body_bands(strand, path, signature, fill, style, frame), (fill_path, extra_clip, plan['keep']))
        _draw_joints(painter, plan, (extra_clip,), fill_path, clipped=clipped)
    finally:
        clipped.done()


def _end_frame(points, normals, side):
    """(endpoint, outward unit direction) of a sampled line's start (0) or
    end (1)."""
    index = 0 if side == 0 else len(points) - 1
    nx, ny = normals[index]
    # the direction of travel is (ny, -nx); outward is against it at the start
    return points[index], ((-ny, nx) if side == 0 else (ny, -nx))


def _body(points, width):
    """A strand's body without caps: its centre line stroked flat."""
    stroker = QPainterPathStroker()
    stroker.setWidth(width)
    stroker.setCapStyle(Qt.FlatCap)
    stroker.setJoinStyle(Qt.RoundJoin)
    return stroker.createStroke(_path_of(points))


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
    """(first, stop) indices of the stretch of ``points`` round the end that
    sits at ``center``, as far as it stays within ``reach`` (one point more
    kept, so the stretch passes right through the reach)."""
    if len(points) < 2:
        return 0, 0
    from_start = (math.hypot(points[0][0] - center[0], points[0][1] - center[1])
                  <= math.hypot(points[-1][0] - center[0], points[-1][1] - center[1]))
    count = 1
    total = len(points)
    while count < total:
        p = points[count] if from_start else points[total - 1 - count]
        if math.hypot(p[0] - center[0], p[1] - center[1]) > reach:
            break
        count += 1
    count = min(total, count + 1)
    return (0, count) if from_start else (total - count, total)


def _joint_partners(strand, side, point, tolerance=0.75):
    """The other strands (not masks) joined to ``strand`` at this end, with
    an end at ``point``: its parent and the strands attached to the same
    point, its own attached strands, and a knot connection."""
    candidates = []
    parent = getattr(strand, 'parent', None)
    if side == 0 and parent is not None:
        candidates.append(parent)
        candidates.extend(getattr(parent, 'attached_strands', None) or [])
    candidates.extend(getattr(strand, 'attached_strands', None) or [])
    knots = getattr(strand, 'knot_connections', None)
    if knots:
        info = knots.get('start' if side == 0 else 'end')
        if info and info.get('connected_strand') is not None:
            candidates.append(info['connected_strand'])
    found = []
    for other in candidates:
        if (other is strand or other in found or is_mask(other)
                or getattr(other, 'is_hidden', False) or getattr(other, 'shadow_only', False)):
            continue
        for end in (getattr(other, 'start', None), getattr(other, 'end', None)):
            if end is not None and abs(end.x() - point[0]) <= tolerance and abs(end.y() - point[1]) <= tolerance:
                found.append(other)
                break
    return found


def _joint_is_seamless(strand, side):
    """True when the joint's rounded outline is not drawn: the strands then
    read as one, and their bands run through the joint. With the outline
    drawn the end reads as a rounded cap, and the bands go round it."""
    color = getattr(strand, 'start_circle_stroke_color' if side == 0 else 'end_circle_stroke_color', None)
    try:
        return color is not None and QColor(color).alpha() == 0
    except Exception:
        return False


# A seamless joint that bends: the two strands' inside bands meet on the line
# that halves the bend (a mitre). Past a right angle the strand lies more and
# more over its partner, and the cut turns back to the strand's own end line;
# at MITRE_END_COS (45° between the two strands) it is there.
MITRE_END_COS = math.cos(math.radians(45))


def _mitre_normal(inward, partner_inward):
    """Unit normal of the line through a seamless joint that cuts this
    strand's bands from its partner's (it points to the partner's side), or
    None when the cut is the strand's own end line (a straight joint, or a
    strand folded back over its partner)."""
    cos = inward[0] * partner_inward[0] + inward[1] * partner_inward[1]
    if cos <= -0.999 or cos >= MITRE_END_COS:
        return None
    turn = max(0.0, cos / MITRE_END_COS)
    turn = turn * turn * (3.0 - 2.0 * turn)
    bx, by = partner_inward[0] - inward[0], partner_inward[1] - inward[1]
    length = math.hypot(bx, by) or 1.0
    nx = bx / length * (1.0 - turn) - inward[0] * turn
    ny = by / length * (1.0 - turn) - inward[1] * turn
    length = math.hypot(nx, ny)
    if length < 1e-9:
        return None
    return nx / length, ny / length


def _joint_plan(strand, path, signature, fill, style, frame=(0.0, 1), frames=None, clearance=None):
    """What to paint at the strand's rounded ends, prepared and kept until
    something it depends on changes: {'keep': clip for the strand's own
    bands (None unless a seamless joint is mitred), 'ops': [(side, prepared
    runs, region, soft)]}.

    A strand paints a plain disc round each joint it owns, over the strands
    that meet it there. Where the joint's outline is drawn, the end reads as
    a rounded cap and the bands go round its rim. Where the outline is hidden
    (a seamless joint) the strands read as one: inside the disc the bands of
    the strand it meets are put back (in this strand's colour, as it painted
    over them), and carried round the rim on the outside of a turn; where the
    joint bends, the inside bands of the two meet on a mitre line. A texture
    goes wherever the bands go: the partner's inside its body, the strand's
    own carried straight on into the rest of the disc.

    ``soft`` marks runs that may be painted to the edge of their region and
    not only inside the strand's own fill (see _draw_joints).

    ``clearance`` (see _clearance): an op's runs are only those that can
    paint inside its region, as the op is only ever painted clipped to it.
    None: every op has all the runs of its stretch of the line.

    The shapes (see _joint_shapes) are kept until a strand at the joint
    changes its shape, width, colour or style; only the texture's marks are
    made again when the strands move along the pattern."""
    width = float(strand.width)
    sides, places = [], []
    for side in (0, 1):
        if not _has_rounded_end(strand, side):
            sides.append(None)
            places.append(())
            continue
        seamless = _joint_is_seamless(strand, side)
        met = ()
        if seamless:
            end = strand.start if side == 0 else strand.end
            met = _joint_partners(strand, side, (end.x(), end.y()))
        partners = tuple((id(partner), _path_signature(partner.get_path()), float(partner.width),
                          QColor(partner.color).rgba() == fill.rgba()) for partner in met)
        places.append(tuple(_frame_of(partner, style, frames) for partner in met))
        lowered = side == 0 and bool(getattr(strand, '_start_cap_lowered', False))
        depth = None  # of an elliptical cap (the partner's width); None: round
        try:
            partner_width = strand._partner_cap_dims(side)[1]
            if partner_width is not None:
                depth = round(float(partner_width) / 2.0, 2)
        except Exception:
            pass
        sides.append((seamless, lowered, partners, depth))
    places = tuple(places)
    if REFERENCE:
        return _place_joints(_joint_shapes(path, width, fill, style, sides), width, fill, style, frame, places, None)
    key = (signature, width, fill.rgba(), _style_key(style), tuple(sides))
    store = _cache(strand, 'joints')
    shapes = store.get(key)
    if shapes is None:
        shapes = _remember(store, key, _joint_shapes(path, width, fill, style, sides))
    placed = (frame, places, clearance)
    plan = shapes['plans'].get(placed)
    if plan is None:
        plan = _remember(shapes['plans'], placed,
                         _place_joints(shapes, width, fill, style, frame, places, clearance), limit=4)
    return plan


def _moved_frame(frame, distance):
    """The pattern frame of a line that starts ``distance`` px further along."""
    return frame[0] + frame[1] * distance, frame[1]


def _joint_shapes(path, width, fill, style, sides):
    """All of a joint plan that stays the same wherever the strands lie in
    the pattern: {'keep': as in the plan, 'pieces': [piece, ...], 'plans':
    the plans made from these shapes}.

    A piece is a stretch of a centre line that is painted at a joint:
    {'side', 'line': (points, normals), 'extend': how far past its ends the
    texture runs, 'runs': its band runs, 'partner': which of the side's
    partners the line is of (None: the strand's own), 'along': how far along
    that line the stretch starts, 'regions': [(region it is painted in,
    soft, the region's bounding rectangle)], 'bands': the runs prepared}."""
    shapes = {'keep': None, 'pieces': [], 'plans': {}}
    if not any(sides):
        return shapes

    def piece(side, line, extend, runs, partner, along, regions):
        shapes['pieces'].append({
            'side': side, 'line': line, 'extend': extend, 'runs': runs, 'partner': partner, 'along': along,
            'regions': [(region, soft, region.boundingRect()) for region, soft in regions], 'bands': {}})

    step = _band_step(width)
    points, normals = _sample_path(path, step)
    if len(points) < 2:
        return shapes
    cuts = []
    reach = width * 2.5
    for side, described in enumerate(sides):
        if described is None:
            continue
        _seamless, lowered, partners, depth = described
        center, direction = _end_frame(points, normals, side)
        cap = _half_disc(center, direction, max(width / 2.0, depth or 0.0) + 1.0)
        bodies = QPainterPath()
        bodies.setFillRule(Qt.WindingFill)
        same_width = []
        for number, (_id, partner_signature, partner_width, same_colour) in enumerate(partners):
            if abs(partner_width - width) > 0.5:
                continue  # another width: this end is a cap of its own
            partner_points, partner_normals = _sample_path(_path_from_signature(partner_signature), step)
            first, stop = _near(partner_points, center, reach)
            if stop - first >= 2:
                near, near_normals = partner_points[first:stop], partner_normals[first:stop]
                same_width.append((near, near_normals, first == 0, _body(near, partner_width), same_colour,
                                   number, _length(partner_points, 0, first)))
        wedge = None
        if len(same_width) == 1:
            near, near_normals, at_start, body, _same, _number, _along = same_width[0]
            _tip, partner_out = _end_frame(near, near_normals, 0 if at_start else 1)
            normal = _mitre_normal((-direction[0], -direction[1]), (-partner_out[0], -partner_out[1]))
            if normal is not None:
                wedge = _half_disc(center, normal, reach).intersected(body)
                # The strand's own bands stop 1 px inside the wedge, so
                # the partner's bands start on top of them: no hairline
                inset = (center[0] + normal[0], center[1] + normal[1])
                cuts.append(_half_disc(inset, normal, reach).intersected(body))
        for near, near_normals, _at_start, body, same_colour, number, along in same_width:
            bodies.addPath(body)
            # The disc's soft edge let the plain fill show as a hairline
            # across the bands: with the same colour on both sides, these
            # may be painted to the edge of the cap (1 px larger than the disc)
            regions = [(cap.intersected(body), same_colour and not lowered)]
            if wedge is not None:
                regions.append((wedge, False))
            piece(side, (near, near_normals), (0.0, 0.0), _bands(near, near_normals, width, fill, style),
                  number, along, regions)
        outside = cap.subtracted(bodies) if not bodies.isEmpty() else cap
        if not outside.isEmpty():
            # the strand's own texture, carried straight on past its end
            first, stop = _near(points, center, reach)
            past = max(width / 2.0, depth or 0.0) + 2.0
            piece(side, (points[first:stop], normals[first:stop]), (past, 0.0) if side == 0 else (0.0, past),
                  cap_runs(center, direction, width, fill, style, depth), None, _length(points, 0, first),
                  [(outside, False)])
    cuts = [cut for cut in cuts if not cut.isEmpty()]
    if cuts:
        margin = 4.0 * width + 100.0
        keep = QPainterPath()
        keep.addRect(path.boundingRect().adjusted(-margin, -margin, margin, margin))
        for cut in cuts:
            keep = keep.subtracted(cut)
        shapes['keep'] = keep
    return shapes


def _piece_bands(piece, number=None, clearance=None):
    """A piece's band runs, prepared: all of them, or (``clearance`` given)
    those that can paint inside its region ``number``."""
    key = (number, clearance) if clearance is not None else None
    prepared = piece['bands'].get(key)
    if prepared is None:
        runs = piece['runs']
        if clearance is not None:
            region, _soft, bounds = piece['regions'][number]
            runs = _runs_near(runs, region, bounds, clearance)
        prepared = _remember(piece['bands'], key, _prepare(runs), limit=8)
    return prepared


def _place_joints(shapes, width, fill, style, frame, places, clearance):
    """The joint plan (see _joint_plan) made from ``shapes`` for a strand at
    ``frame`` of the pattern whose partners are at ``places`` (a tuple of
    frames for each side)."""
    plan = {'keep': shapes['keep'], 'ops': []}
    for piece in shapes['pieces']:
        side = piece['side']
        points, normals = piece['line']
        start = frame if piece['partner'] is None else places[side][piece['partner']]
        under, over = _texture_marks(points, normals, width, fill, style, _moved_frame(start, piece['along']),
                                     piece['extend'])
        whole = None
        for number, (region, soft, bounds) in enumerate(piece['regions']):
            if clearance is None:
                if whole is None:
                    whole = _prepare_marks(under) + _piece_bands(piece) + _prepare_marks(over)
                prepared = whole
            else:
                prepared = (_prepare_marks(_marks_near(under, region, bounds, clearance))
                            + _piece_bands(piece, number, clearance)
                            + _prepare_marks(_marks_near(over, region, bounds, clearance)))
            plan['ops'].append((side, prepared, region, soft))
    return plan


def _path_from_signature(signature):
    """The path a signature was taken from."""
    path = QPainterPath()
    i = 0
    while i < len(signature):
        x, y, kind = signature[i]
        if kind == 0:
            path.moveTo(x, y)
        elif kind == 2 and i + 2 < len(signature):
            path.cubicTo(x, y, signature[i + 1][0], signature[i + 1][1], signature[i + 2][0], signature[i + 2][1])
            i += 2
        else:
            path.lineTo(x, y)
        i += 1
    return path


def _draw_joints(painter, plan, clip_paths, fill_path=None, sides=(0, 1), clipped=None):
    """Paint a joint plan inside ``clip_paths`` and, when the strand has
    just painted its own fill, inside that ``fill_path`` too. ``clipped``:
    the _Clipped the strand's body was drawn with, to go on with."""
    clip_paths = tuple(clip_paths)
    # (The regions are clipped by the painter, not cut out of the bands
    # beforehand: a band's edge lies exactly on its region's edge, and path
    # intersection gets such touching edges wrong.)
    own = clipped is None
    if own:
        clipped = _Clipped(painter)
    try:
        for side, prepared, region, soft in plan['ops']:
            if side not in sides:
                continue
            if soft and fill_path is not None:
                clipped.draw(prepared, clip_paths + (region,))
            else:
                clipped.draw(prepared, clip_paths + (fill_path, region))
    finally:
        if own:
            clipped.done()


def paint_joint_caps(painter, strand, fill, style, clip_paths, sides=(0, 1), fill_path=None):
    """Shade the rounded joint discs at ``strand``'s ends, inside
    ``clip_paths`` (see _joint_plan)."""
    style = normalize_style(style)
    if style is None or is_flat(style):
        return
    path = strand.get_path()
    frames = _pass_frames()
    plan = _joint_plan(strand, path, _path_signature(path), QColor(fill), style, _frame_of(strand, style, frames),
                       frames, _clearance(painter))
    _draw_joints(painter, plan, clip_paths, fill_path, sides)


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
    path = top.get_path()
    signature = _path_signature(path)
    frames = _pass_frames()
    frame = _frame_of(top, style, frames)
    plan = _joint_plan(top, path, signature, fill, style, frame, frames, _clearance(painter))
    clipped = _Clipped(painter)
    try:
        clipped.draw(_body_bands(top, path, signature, fill, style, frame), (mask_fill_path, plan['keep']))
        _draw_joints(painter, plan, (mask_fill_path,), clipped=clipped)
    finally:
        clipped.done()
