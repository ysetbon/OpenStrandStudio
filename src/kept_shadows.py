"""Shadow shapes kept from one paint of the canvas to the next.

Working out where every strand's shadow falls (shader_utils.draw_strand_shadow)
takes most of a paint when shadows are on, and the answer only depends on the
strands: not on where the canvas is panned to, how far it is zoomed or which
strand is selected. So the canvas keeps the shapes of its last paint and a
paint of the same strands only paints them again.

"The same strands" is decided here, by a mark of the scene: every attribute
of every strand, the canvas's own plain settings and the layer order, by
value. Anything not listed in VIEW_ONLY that changes, changes the mark, and
the shapes are worked out again as before; an attribute nobody thought of can
only cost a recomputation, never show an old shadow. The mark is taken when a
paint starts and again when it ends, and the shapes are only kept when both
agree, so a paint that changes strands while it draws keeps nothing.

OPENSTRAND_KEPT_SHADOWS=off turns keeping off (every paint works its shapes
out, as it always did). OPENSTRAND_KEPT_SHADOWS=check works them out anyway
on every paint that would have used kept ones and compares the two: a
difference is counted on the canvas (kept_shadow_mismatches), printed, and
appended to the file named by OPENSTRAND_KEPT_SHADOWS_LOG when that is set.
"""
import os
import sys
from enum import Enum

from PyQt5.QtCore import (QByteArray, QDataStream, QIODevice, QLineF, QObject, QPoint, QPointF, QRect, QRectF,
                          QSize, QSizeF)
from PyQt5.QtGui import QColor, QPainterPath, QPaintDevice, QTransform

MODE = os.environ.get('OPENSTRAND_KEPT_SHADOWS', 'on').strip().lower()
if MODE not in ('on', 'off', 'check'):
    MODE = 'on'

# Canvas attributes that say how the picture is looked at, what is selected
# or what the mouse is doing, not what the strands are. Shadow shapes are
# worked out in the strands' own coordinates and never read these: the
# selection and the mode only decide, when a paint runs, which shadows it
# paints (shader_utils._shadow_shown_for, Strand.draw), and a strand being
# moved, turned or bent switches keeping off (the canvas's
# _shadows_can_be_kept). tests/test_kept_shadows.py changes each of them and
# compares with a paint that works everything out.
VIEW_ONLY = frozenset((
    # where the canvas is panned and zoomed to
    'pan_offset_x', 'pan_offset_y', 'pan_start_pos', 'pan_start_offset', 'pan_mode',
    'right_button_panning', 'view_mode_panning', '_pre_right_pan_cursor',
    'zoom_factor', 'zoom_percentage', 'min_zoom_achieved',
    '_pan_cache', '_pan_drag_moved', '_pan_settling', '_picture_changes', 'render_buffer',
    # what is selected and which tool is in use
    '_selected_strand', 'selected_strand_index', 'last_selected_strand_index', 'selected_attached_strand',
    'current_mode', 'current_mode_name',
    # what is drawn besides the strands
    'show_grid', 'show_control_points',
    # this module's own
    '_kept_shadows', 'kept_shadow_mismatches', 'kept_shadow_uses', '_painting_in_progress',
))

# The same for a strand: whether it is selected.
STRAND_VIEW_ONLY = frozenset(('_is_selected',))

# Notes the drawing code leaves on a strand for itself while it paints, whose
# being there or not never changes a shape:
#   _mask_zone_memo      a mask's zone, checked against what it was made from
#                        before it is used (shader_utils._zone_of)
#   _strand_style_cache  the bands and pattern of a strand's style, by its path
#                        and style (strand_style._cache); no shadow reads it
# The paint that shows an edit fills them again: read as part of the scene,
# they would make that paint keep nothing.
STRAND_NOTES = frozenset(('_mask_zone_memo', '_strand_style_cache'))
_STRAND_SKIPPED = STRAND_VIEW_ONLY | STRAND_NOTES

# How deep lists and dicts are read by value. One nested deeper is not read,
# and counts as changed every time (_unread).
DEPTH = 6


def _path_bytes(path):
    """Every element of *path* and its fill rule, exactly."""
    data = QByteArray()
    stream = QDataStream(data, QIODevice.WriteOnly)
    stream << path
    return bytes(data)


_PLAIN = frozenset((bool, int, float, str, bytes, type(None)))

_BY_VALUE = {
    QPointF: lambda v: (1, v.x(), v.y()),
    QPoint: lambda v: (1, v.x(), v.y()),
    QColor: lambda v: (2, v.spec(), v.getRgbF()),
    QRectF: lambda v: (3, v.x(), v.y(), v.width(), v.height()),
    QRect: lambda v: (3, v.x(), v.y(), v.width(), v.height()),
    QSizeF: lambda v: (4, v.width(), v.height()),
    QSize: lambda v: (4, v.width(), v.height()),
    QLineF: lambda v: (5, v.x1(), v.y1(), v.x2(), v.y2()),
    QPainterPath: lambda v: (6, _path_bytes(v)),
    QTransform: lambda v: (7, v.m11(), v.m12(), v.m13(), v.m21(), v.m22(), v.m23(), v.m31(), v.m32(), v.m33()),
}


def _unread(value):
    """Whether *value* is data that can change in place without the mark
    seeing it: a list or dict nested too deep, a pen, a polygon, a bytearray.
    Not so an object the mark follows or only names (a strand, a widget, a
    mode, a function), nor one of Qt's or Python's constants, nor a picture:
    no shape is worked out from pixels, and a move leaves one on the canvas
    (background_cache)."""
    if isinstance(value, (list, tuple, dict, set, frozenset)):
        return True
    if isinstance(value, (QObject, QPaintDevice, type, int, float, str, bytes, Enum)) or callable(value):
        return False
    return type(value).__module__.partition('.')[0] in ('PyQt5', 'builtins', 'collections', 'array')


def _mark(value, refs, depth=DEPTH):
    """*value* by value where it is plain data, by identity otherwise. An
    object marked by identity is added to *refs*, which the mark's owner
    keeps: while it lives no other object can take its id. Data that can be
    read neither way (_unread) gets a mark that equals no other."""
    kind = type(value)
    if kind in _PLAIN:
        return value
    by_value = _BY_VALUE.get(kind)
    if by_value is not None:
        return by_value(value)
    if depth > 0:
        if isinstance(value, (list, tuple)):
            return (8, tuple([_mark(item, refs, depth - 1) for item in value]))
        if isinstance(value, dict):
            return (9, tuple([(_mark(key, refs, depth - 1), _mark(item, refs, depth - 1))
                              for key, item in value.items()]))
        if isinstance(value, (set, frozenset)):
            return (10, frozenset([_mark(item, refs, depth - 1) for item in value]))
    if _unread(value):
        return object()
    refs.append(value)
    return (0, id(value))


def _object_mark(item, refs, skip=frozenset()):
    """Every attribute of *item*, by value."""
    own = getattr(item, '__dict__', None)
    if own is None:
        refs.append(item)
        return (0, id(item))
    return (id(item), type(item),
            tuple([(name, _mark(value, refs)) for name, value in own.items() if name not in skip]))


def _is_strand(item):
    """A Strand of any kind (looked up on the class: a mask answers for
    attributes it does not have with its strands' ones)."""
    kind = type(item)
    return hasattr(kind, 'get_path') and hasattr(kind, 'draw') and hasattr(kind, 'boundingRect')


def _is_data(item):
    """A plain Python object that holds data of its own (not a widget, a
    class, a function or a module)."""
    return (hasattr(item, '__dict__') and not isinstance(item, (QObject, type))
            and not callable(item) and type(item).__module__ != 'builtins' and not hasattr(item, '__file__'))


def scene_mark(canvas):
    """(mark, refs, known): a value that stays equal exactly while nothing
    the shadow shapes can depend on has changed, the objects it names by
    identity, and the ids of the strands it has read.

    Every strand that can be reached is read, not only the canvas's list:
    the strand being drawn with the mouse, a mask's two strands, a parent
    that is not on the canvas itself. So is any object of its own a strand
    holds: it may be changed in place."""
    refs = []
    parts = [_object_mark(canvas, refs, VIEW_ONLY)]
    manager = getattr(canvas, 'layer_state_manager', None)
    if manager is not None:
        try:
            parts.append(_mark(manager.getOrder(), refs))
            parts.append(_mark(manager.getConnections(), refs))
            parts.append(_mark(getattr(manager, 'layer_state', None), refs))
        except Exception:
            parts.append((0, id(manager), len(refs)))
    known = set()
    read = {id(canvas)}
    held = []  # what the strands themselves name by identity
    at = 0
    while at < len(refs) or held:
        if at < len(refs):
            item = refs[at]
            at += 1
            if not _is_strand(item):
                continue
        else:
            item = held.pop()
            refs.append(item)
            at = len(refs)
            if not (_is_strand(item) or _is_data(item)):
                continue
        if id(item) in read:
            continue
        read.add(id(item))
        if _is_strand(item):
            known.add(id(item))
        parts.append(_object_mark(item, held, _STRAND_SKIPPED))
    return tuple(parts), refs, known


# Entries of a paint's scratch space (shader_utils._frame_cache) that name
# another entry by identity: not comparable between two paints.
_NOT_COMPARED = ('cut_on', 'masks_by_pair')


def _same(first, second, depth=6):
    """Whether two shapes (or lists and dicts of them) are exactly equal."""
    if type(first) is not type(second):
        return False
    if isinstance(first, QPainterPath):
        return _path_bytes(first) == _path_bytes(second)
    if depth > 0:
        if isinstance(first, dict):
            return first.keys() == second.keys() and all(_same(first[key], second[key], depth - 1) for key in first)
        if isinstance(first, (list, tuple)):
            return len(first) == len(second) and all(_same(a, b, depth - 1) for a, b in zip(first, second))
    try:
        return bool(first == second) or first is second
    except Exception:
        return first is second


def _comparable(shapes):
    """*shapes* without the entries that cannot be compared between paints
    and without the notes a shape carries for its own use ('_subpaths')."""
    result = {}
    for key, value in shapes.items():
        if isinstance(key, tuple) and key and key[0] in _NOT_COMPARED:
            continue
        if isinstance(value, dict):
            value = {name: item for name, item in value.items()
                     if not (isinstance(name, str) and name.startswith('_'))}
        result[key] = value
    return result


# Entries of the scratch space that belong to one paint only: what was
# painted so far (selection outlines) and areas in device pixels, which
# depend on the pan and zoom.
_ONE_PAINT_ONLY = ('highlight_region', 'clip_out')


def _strip(shapes, known):
    """Leave in *shapes* only what may be used by another paint: nothing
    that belongs to one paint, and nothing filed under an object the mark
    has not read (a strand made for one paint, whose id the next one made
    may get) or under a shape that is gone."""
    shapes.pop('highlights', None)
    gone = [key for key in shapes if isinstance(key, tuple) and key and (
        key[0] in _ONE_PAINT_ONLY
        or (key[0] not in _NOT_COMPARED and len(key) > 1 and key[1] not in known))]
    for key in gone:
        del shapes[key]
    held = {id(value) for key, value in shapes.items()
            if isinstance(key, tuple) and key and key[0] == 'collected' and value is not None}
    masks_map = id(shapes.get('masks_map'))
    gone = [key for key in shapes if isinstance(key, tuple) and key and (
        (key[0] == 'cut_on' and (key[1] not in held or key[-1] not in known))
        or (key[0] == 'masks_by_pair' and key[1] != masks_map))]
    for key in gone:
        del shapes[key]


def begin_paint(painter, canvas):
    """Give *painter* the shapes kept for *canvas* when the scene is still
    the one they were worked out for; else a fresh space, kept when the paint
    ends (end_paint). Returns what end_paint needs."""
    if MODE == 'off' or not getattr(canvas, 'shadow_enabled', True):
        return None
    try:
        mark, refs, known = scene_mark(canvas)
    except Exception:
        return None
    kept = canvas.__dict__.get('_kept_shadows')
    reuse = kept is not None and kept['mark'] == mark
    if reuse and MODE == 'on':
        shapes = kept['shapes']
        _strip(shapes, known)
        canvas.kept_shadow_uses = getattr(canvas, 'kept_shadow_uses', 0) + 1
    else:
        shapes = {}
    try:
        painter._mask_shadow_cache = shapes
    except Exception:
        return None
    return {'mark': mark, 'refs': refs, 'shapes': shapes, 'reuse': reuse}


def end_paint(canvas, state):
    """Keep the shapes of the paint that just ended, unless the scene changed
    while it was drawn."""
    if state is None:
        return
    try:
        mark, refs, known = scene_mark(canvas)
    except Exception:
        canvas.__dict__.pop('_kept_shadows', None)
        return
    if mark != state['mark']:
        # Drawn from strands in two different states: keep nothing.
        canvas.__dict__.pop('_kept_shadows', None)
        return
    _strip(state['shapes'], known)
    if state['reuse'] and MODE == 'check':
        _compare(canvas, canvas.__dict__['_kept_shadows']['shapes'], state['shapes'])
        canvas.kept_shadow_uses = getattr(canvas, 'kept_shadow_uses', 0) + 1
        return  # keep the older ones: every later paint is compared with them
    if not state['reuse']:
        canvas.__dict__['_kept_shadows'] = {'mark': mark, 'refs': (state['refs'], refs),
                                            'shapes': state['shapes']}


def forget(canvas):
    """Drop the shapes kept for *canvas*."""
    canvas.__dict__.pop('_kept_shadows', None)


COMPARED = [0, 0]  # in check mode: paints compared, and shapes compared in them


def _compare(canvas, kept, fresh):
    """Count and report every shape of *fresh* that *kept* holds differently."""
    kept, fresh = _comparable(kept), _comparable(fresh)
    COMPARED[0] += 1
    COMPARED[1] += sum(1 for key in fresh if key in kept)
    wrong = [key for key in fresh if key in kept and not _same(kept[key], fresh[key])]
    if not wrong:
        return
    canvas.kept_shadow_mismatches = getattr(canvas, 'kept_shadow_mismatches', 0) + len(wrong)
    names = {id(strand): getattr(strand, 'layer_name', '?') for strand in getattr(canvas, 'strands', [])}
    lines = ['kept shadow shapes differ from fresh ones: %s' % ', '.join(
        '%s(%s)' % (key[0] if isinstance(key, tuple) else key,
                    names.get(key[1], '?') if isinstance(key, tuple) and len(key) > 1 else '')
        for key in wrong[:12])]
    text = '\n'.join(lines)
    print('[kept_shadows] ' + text, file=sys.stderr)
    log = os.environ.get('OPENSTRAND_KEPT_SHADOWS_LOG')
    if log:
        try:
            import traceback
            with open(log, 'a') as handle:
                handle.write('%s\n  test: %s\n%s\n' % (
                    text, os.environ.get('PYTEST_CURRENT_TEST', '?'), ''.join(traceback.format_stack(limit=12))))
        except Exception:
            pass


def _report_compared():
    log = os.environ.get('OPENSTRAND_KEPT_SHADOWS_LOG')
    if log and COMPARED[0]:
        try:
            with open(log, 'a') as handle:
                handle.write('compared %d paints, %d shapes (%s)\n' % (COMPARED[0], COMPARED[1], sys.argv[-1]))
        except Exception:
            pass


if MODE == 'check':
    import atexit
    atexit.register(_report_compared)
