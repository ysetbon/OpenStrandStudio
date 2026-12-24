"""Shadow shapes are kept from one paint to the next.

Working out where every strand's shadow falls takes most of a paint with
shadows on, and only depends on the strands. The canvas keeps the shapes of
its last paint (src/kept_shadows.py) and paints them again for as long as
the strands are the same: when the canvas is dragged or zoomed, a strand is
selected, the tool or the grid is switched, the window is uncovered.

What must hold, and is checked here against a paint that works everything
out, as every paint did before (the same picture to the last bit, compared
at the full resolution the canvas draws at):

- a paint that uses kept shapes draws the picture a plain paint draws;
- it does so in every view: panned, zoomed, with a selection, in every mode;
- anything that changes a strand, the layer order, a mask or a setting is
  seen by the very next paint, whoever changed it and however: through the
  app, by writing an attribute, by changing a point in place, with or
  without asking for a redraw;
- shapes are never used for strands other than the ones they were worked
  out for, also when new strands take the place (and the ids) of old ones;
- a paint during which the strands change keeps nothing;
- the first move of a canvas drag works no shadow out.

Runs the real MainWindow offscreen.
"""
import contextlib
import gc
import json
import os
import random
import sys
import tempfile
import weakref
from collections import deque
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="oss_test_settings_")

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
os.chdir(SRC_DIR)  # the app loads icons relative to src

import pytest
from PyQt5.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QMouseEvent, QPainterPath, QPen, QPixmap, QPolygonF, QWheelEvent
from PyQt5.QtWidgets import QApplication, QWidget

import end_style
import kept_shadows
import shader_utils
from main_window import MainWindow
from masked_strand import MaskedStrand
from render_utils import RenderUtils
from save_load_manager import apply_loaded_strands, load_strands_from_data

APP = QApplication.instance() or QApplication([])

WOVEN = ROOT / "tests" / "shadow_scenes" / "woven_2x2_top_diagonal.json"   # 21 layers, masks
ERASED = ROOT / "tests" / "shadow_scenes" / "mask_with_erased_crossing.json"  # a mask with an erased box
HALF_ERASED = ROOT / "tests" / "shadow_scenes" / "erased_mask" / "half_erased_crossing.json"
TWISTED = SRC_DIR / "samples" / "twisted_pairs.json"                        # 14 layers, masks
KNOT = ROOT / "knot_samples" / "knots" / "json" / "knot_7_3.json"           # 26 layers, masks
BRAID = SRC_DIR / "samples" / "three_strand_braid.json"
CLOVER = SRC_DIR / "samples" / "chinese_cloverleaf.json"
THICK = SRC_DIR / "samples" / "thick_and_thin.json"
SCENES = [WOVEN, ERASED, HALF_ERASED, TWISTED, KNOT, BRAID, CLOVER, THICK]

SETTINGS = {}  # the canvas's settings as the app starts with them

# Shadow passes that worked a pair of strands out (shader_utils._pair_shadow)
WORKED_OUT = [0]
_pair_shadow = shader_utils._pair_shadow


def _counting_pair_shadow(*args, **kwargs):
    WORKED_OUT[0] += 1
    return _pair_shadow(*args, **kwargs)


shader_utils._pair_shadow = _counting_pair_shadow


def pump(ms=30):
    done = [False]
    QTimer.singleShot(ms, lambda: done.__setitem__(0, True))
    while not done[0]:
        APP.processEvents()


@contextlib.contextmanager
def keeping(mode):
    """Paint with shapes kept ('on'), never kept ('off', as every paint was
    before) or kept and checked against fresh ones ('check')."""
    before = kept_shadows.MODE, shader_utils._KEEP_SHAPES
    kept_shadows.MODE, shader_utils._KEEP_SHAPES = mode, mode != 'off'
    try:
        yield
    finally:
        kept_shadows.MODE, shader_utils._KEEP_SHAPES = before


@pytest.fixture(scope="module")
def window():
    assert kept_shadows.MODE in ('on', 'check'), "these tests need OPENSTRAND_KEPT_SHADOWS on"
    win = MainWindow()
    win.show()
    win.resize(1150, 820)
    pump(200)
    for name in ('default_shadow_color', 'control_point_base_fraction', 'curve_response_exponent',
                 'extension_length', 'strand_style_enabled'):
        value = getattr(win.canvas, name)
        SETTINGS[name] = QColor(value) if isinstance(value, QColor) else value
    yield win
    win._confirm_close_with_dirty_tabs = lambda *a, **k: True
    win.close()
    win.deleteLater()
    pump(60)


@pytest.fixture(autouse=True)
def _kept_on():
    with keeping('on'):
        yield


def load(win, path, shadow=True, mode="view", zoom=1.0):
    """Open a file as the app does, with the strands in the middle."""
    canvas = win.canvas
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if "states" in data:
        data = data["states"][data.get("current_step", 1) - 1]["data"]
    loaded = load_strands_from_data(data, canvas)
    canvas.strands = []
    apply_loaded_strands(canvas, loaded[0], loaded[1])
    canvas.deselect_all_strands()
    if canvas.pan_mode:
        canvas.toggle_pan_mode()
    getattr(win, "set_%s_mode" % mode)()
    if canvas.shadow_enabled != shadow:
        canvas.toggle_shadow()
    canvas.show_grid = True
    canvas.show_control_points = False
    canvas.should_draw_names = False
    canvas.shadow_selected_only = False
    canvas.use_supersampling = True
    canvas.supersampling_factor = 2
    canvas.num_steps, canvas.max_blur_radius = 3, 29.99
    for name, value in SETTINGS.items():  # what a test before this one changed
        setattr(canvas, name, QColor(value) if isinstance(value, QColor) else value)
    canvas.zoom_factor = zoom
    canvas.center_all_strands()
    canvas.update()
    pump(60)
    return canvas


def uses(canvas):
    return getattr(canvas, 'kept_shadow_uses', 0)


def picture(canvas, announced=True):
    """What the canvas draws now, at the resolution it draws at. With
    *announced* False nobody asks for a redraw first: the paint comes from
    outside, as when the window is uncovered."""
    if announced:
        canvas.update()
    else:
        QWidget.update(canvas)
    canvas.grab()
    image = canvas.render_buffer
    bits = image.constBits()
    bits.setsize(image.byteCount())
    return bytes(bits)


def plain(canvas, announced=True):
    """The same picture painted as every paint was before: every shape
    worked out, nothing kept and nothing reused."""
    with keeping('off'):
        return picture(canvas, announced)


def settled(canvas):
    """Paint until the canvas holds shapes for the scene as it is (a first
    paint after a change may itself bring a strand's own notes up to date,
    and so keeps nothing)."""
    for _attempt in range(4):
        picture(canvas)
        kept = canvas.__dict__.get('_kept_shadows')
        if kept is not None and kept['mark'] == kept_shadows.scene_mark(canvas)[0]:
            return
    raise AssertionError("the canvas never keeps its shadow shapes")


def check(canvas, what, reused=None, announced=True):
    """Paint, and compare with a plain paint. *reused* True: the paint must
    have used kept shapes and worked none out; False: the other way round."""
    before_uses, before_worked = uses(canvas), WORKED_OUT[0]
    shown = picture(canvas, announced)
    used, worked = uses(canvas) - before_uses, WORKED_OUT[0] - before_worked
    if reused is True:
        assert used == 1 and worked == 0, "%s: kept shapes used %d times, %d pairs worked out" % (what, used, worked)
    if reused is False:
        assert used == 0, "%s: shapes of another scene were used" % what
    # Asked for the same way: the canvas's update() itself brings the
    # strands' attachment marks up to date.
    assert shown == plain(canvas, announced), "%s: not the picture a plain paint draws" % what
    return shown


def plain_strands(canvas):
    return [strand for strand in canvas.strands if not isinstance(strand, MaskedStrand)]


def masks(canvas):
    return [strand for strand in canvas.strands if isinstance(strand, MaskedStrand)]


def crossing_strand(canvas):
    """A strand whose shadow falls on another one."""
    with keeping('on'):
        settled(canvas)
    shapes = canvas._kept_shadows['shapes']
    for strand in plain_strands(canvas):
        for key, value in shapes.items():
            if isinstance(key, tuple) and key[:2] == ('collected', id(strand)) and value and not value['clip'].isEmpty():
                return strand
    return plain_strands(canvas)[0]  # its shadows only fall on mask partners


def mouse(canvas, kind, pos, button, buttons):
    QApplication.sendEvent(canvas, QMouseEvent(kind, QPointF(pos), button, buttons, Qt.NoModifier))


# ----------------------------------------------------------------------------
# A paint with kept shapes draws the same picture
# ----------------------------------------------------------------------------

@pytest.mark.parametrize("scene", SCENES, ids=lambda path: path.stem)
def test_kept_shapes_draw_the_picture_a_plain_paint_draws(window, scene):
    canvas = load(window, scene)
    first = check(canvas, "first paint")
    settled(canvas)
    assert WORKED_OUT[0] > 0
    again = check(canvas, "with kept shapes", reused=True)
    assert again == first
    assert check(canvas, "a third time", reused=True) == first


@pytest.mark.parametrize("scene", [WOVEN, ERASED, KNOT], ids=lambda path: path.stem)
def test_kept_shapes_are_what_is_painted(window, scene):
    """The comparisons above mean something: a kept shape that is wrong shows."""
    canvas = load(window, scene)
    caster = crossing_strand(canvas)
    right = check(canvas, "before", reused=True)
    for key, value in canvas._kept_shadows['shapes'].items():
        if isinstance(key, tuple) and key[:2] == ('collected', id(caster)) and value:
            value['stroke_path'].translate(9, 5)
            if value['core'] is not None:
                value['core'].translate(9, 5)
    assert picture(canvas) != right, "the kept shapes were not what the paint used"
    kept_shadows.forget(canvas)
    assert check(canvas, "worked out again") == right


def _frozen(value, depth=6):
    """A kept shape (or a list or dict of them) as plain values."""
    if isinstance(value, QPainterPath):
        return kept_shadows._path_bytes(value)
    if isinstance(value, QColor):
        return value.getRgbF()
    if isinstance(value, QRectF):
        return (value.x(), value.y(), value.width(), value.height())
    if depth > 0 and isinstance(value, dict):
        return tuple(sorted((repr(key), _frozen(item, depth - 1)) for key, item in value.items()
                            if not (isinstance(key, str) and key.startswith('_'))))
    if depth > 0 and isinstance(value, (list, tuple)):
        return tuple(_frozen(item, depth - 1) for item in value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return id(value)


@pytest.mark.parametrize("scene", [WOVEN, KNOT, ERASED], ids=lambda path: path.stem)
def test_kept_shapes_stay_as_they_were_worked_out(window, scene):
    """Nothing that uses a kept shape may change it: a path that a paint
    added to would grow with every paint
    (docs/todo_1_108/shadow_performance_attempt.md tells of such a try)."""
    canvas = load(window, scene, mode="select")
    settled(canvas)
    shapes = canvas._kept_shadows['shapes']
    before = {key: _frozen(value) for key, value in shapes.items() if key[0] != 'cut_on'}
    assert len(before) > 10
    used = uses(canvas)
    for index, strand in enumerate(canvas.strands):
        if not isinstance(strand, MaskedStrand):
            canvas.select_strand(index)
        canvas.zoom_factor = (0.6, 1.0, 1.5)[index % 3]
        canvas.pan_offset_x += 17
        picture(canvas)
        picture(canvas, announced=False)
    assert uses(canvas) - used >= len(canvas.strands), "the paints used the kept shapes"
    assert canvas._kept_shadows['shapes'] is shapes
    changed = [key for key, value in before.items() if key not in shapes or _frozen(shapes[key]) != value]
    assert not changed, "kept shapes changed while they were used: %s" % changed[:5]


def test_a_panned_or_zoomed_canvas_uses_the_kept_shapes(window):
    canvas = load(window, WOVEN)
    settled(canvas)
    seen = set()
    for dx, dy, zoom in ((40, -25, 1.0), (-300, 120, 1.0), (0, 0, 0.5), (60, 10, 0.5), (0, 0, 1.7), (-80, 45, 2.5),
                         (3, 3, 0.25)):
        canvas.pan_offset_x += dx
        canvas.pan_offset_y += dy
        canvas.zoom_factor = zoom
        seen.add(check(canvas, "panned by %s, %s at zoom %s" % (dx, dy, zoom), reused=True))
    assert len(seen) == 7, "every view is another picture"


def test_the_apps_own_zoom_uses_the_kept_shapes(window):
    canvas = load(window, TWISTED)
    settled(canvas)
    for step in (canvas.zoom_in, canvas.zoom_in, canvas.zoom_out, canvas.zoom_out, canvas.zoom_out, canvas.reset_zoom):
        step()
        pump(20)
        check(canvas, step.__name__, reused=True)
    for delta in (120, 120, -120, -240):
        QApplication.sendEvent(canvas, QWheelEvent(QPointF(350, 300), QPointF(350, 300), QPoint(0, 0),
                                                   QPoint(0, delta), Qt.NoButton, Qt.ControlModifier,
                                                   Qt.NoScrollPhase, False))
        pump(20)
        check(canvas, "wheel %d" % delta, reused=True)


@pytest.mark.parametrize("scene", [WOVEN, ERASED, KNOT], ids=lambda path: path.stem)
def test_selecting_a_strand_uses_the_kept_shapes(window, scene):
    canvas = load(window, scene, mode="select")
    settled(canvas)
    unselected = picture(canvas)
    for index, strand in enumerate(canvas.strands):
        if isinstance(strand, MaskedStrand):
            continue
        canvas.select_strand(index)
        pump(10)
        shown = check(canvas, "%s selected" % strand.layer_name, reused=True)
        assert shown != unselected, "a selected strand looks selected"
    canvas.deselect_all_strands()
    check(canvas, "nothing selected", reused=True)


def test_shadow_of_the_selected_strand_only_uses_the_kept_shapes(window):
    """The selection decides which shadows a paint paints, not their shapes."""
    canvas = load(window, WOVEN, mode="select")
    settled(canvas)
    everything = picture(canvas)
    canvas.shadow_selected_only = True
    seen = set()
    for index, strand in enumerate(canvas.strands):
        if isinstance(strand, MaskedStrand):
            continue
        canvas.select_strand(index)
        pump(10)
        settled(canvas)
        seen.add(check(canvas, "only the shadow of %s" % strand.layer_name, reused=True))
    assert len(seen) > 3 and everything not in seen
    canvas.shadow_selected_only = False
    canvas.deselect_all_strands()
    settled(canvas)
    check(canvas, "all shadows again", reused=True)


@pytest.mark.parametrize("scene", [WOVEN, ERASED], ids=lambda path: path.stem)
def test_every_tool_uses_the_kept_shapes(window, scene):
    canvas = load(window, scene)
    settled(canvas)
    for mode in ("select", "move", "attach", "mask", "rotate", "angle_adjust", "view"):
        switch = getattr(window, "set_%s_mode" % mode, None)
        if switch is None:
            continue
        switch()
        pump(30)
        check(canvas, "%s mode" % mode, reused=True)
    canvas.toggle_pan_mode()
    pump(20)
    check(canvas, "hand tool", reused=True)
    canvas.toggle_pan_mode()


def test_grid_and_control_points_use_the_kept_shapes(window):
    canvas = load(window, WOVEN)
    settled(canvas)
    with_grid = picture(canvas)
    canvas.toggle_grid()
    assert check(canvas, "no grid", reused=True) != with_grid
    canvas.toggle_grid()
    canvas.toggle_control_points()
    assert check(canvas, "control points", reused=True) != with_grid
    canvas.toggle_control_points()
    assert check(canvas, "as before", reused=True) == with_grid


def test_a_paint_nobody_asked_for_uses_the_kept_shapes(window):
    """The window is uncovered, a tooltip goes away: no update() runs."""
    canvas = load(window, KNOT)
    settled(canvas)
    check(canvas, "uncovered", reused=True, announced=False)


def test_a_resized_canvas_uses_the_kept_shapes(window):
    canvas = load(window, TWISTED)
    settled(canvas)
    window.resize(1010, 760)
    pump(120)
    try:
        check(canvas, "smaller window", reused=True)
    finally:
        window.resize(1150, 820)
        pump(120)
    check(canvas, "window as before", reused=True)


# ----------------------------------------------------------------------------
# Every change is seen by the next paint
# ----------------------------------------------------------------------------

def _move_end(canvas):
    strand = crossing_strand(canvas)
    strand.end = QPointF(strand.end.x() + 37, strand.end.y() - 22)
    strand.update_shape()


def _move_end_in_place(canvas):
    strand = crossing_strand(canvas)
    strand._end.setX(strand._end.x() + 31)
    strand.update_shape()


def _move_control_point(canvas):
    strand = crossing_strand(canvas)
    strand.control_point1 = QPointF(strand.control_point1.x() + 45, strand.control_point1.y() + 30)
    strand.update_shape()


def _widen(canvas):
    strand = crossing_strand(canvas)
    strand.width += 14
    strand.update_shape()


def _thicker_outline(canvas):
    strand = crossing_strand(canvas)
    strand.stroke_width += 5
    strand.update_shape()


def _see_through(canvas):
    for strand in plain_strands(canvas):
        strand.color = QColor(strand.color.red(), strand.color.green(), strand.color.blue(), 90)
        strand.stroke_color = QColor(0, 0, 0, 0)


def _hide(canvas):
    crossing_strand(canvas).is_hidden = True


def _hide_shadow(canvas):
    crossing_strand(canvas).hide_shadow = True


def _shadow_only(canvas):
    crossing_strand(canvas).shadow_only = True


def _see_through_circle(canvas):
    for strand in plain_strands(canvas):
        strand.circle_stroke_color = QColor(0, 0, 0, 0)


def _arrow(canvas):
    strand = crossing_strand(canvas)
    strand.full_arrow_visible = True
    strand.arrow_casts_shadow = True


def _to_front(canvas):
    canvas.move_strand_to_front(plain_strands(canvas)[0])


def _to_back(canvas):
    canvas.move_strand_to_back(crossing_strand(canvas))


def _swap_in_the_list(canvas):
    plain_indexes = [i for i, strand in enumerate(canvas.strands) if not isinstance(strand, MaskedStrand)]
    a, b = plain_indexes[0], plain_indexes[-1]
    canvas.strands[a], canvas.strands[b] = canvas.strands[b], canvas.strands[a]


def _delete(canvas):
    canvas.delete_strand(canvas.strands.index(crossing_strand(canvas)))


def _drop_from_the_list(canvas):
    canvas.strands.remove(crossing_strand(canvas))


def _delete_a_mask(canvas):
    canvas.strands.remove(masks(canvas)[0])


def _hide_a_mask(canvas):
    masks(canvas)[0].is_hidden = True


def _erase_part_of_a_mask(canvas):
    mask = masks(canvas)[0]
    box = mask.get_mask_path().boundingRect()
    mask.deletion_rectangles = list(getattr(mask, 'deletion_rectangles', None) or []) + [{
        'top_left': (box.left() - 2, box.top() - 2), 'top_right': (box.center().x(), box.top() - 2),
        'bottom_left': (box.left() - 2, box.bottom() + 2), 'bottom_right': (box.center().x(), box.bottom() + 2)}]


def _erase_part_of_a_mask_in_place(canvas):
    mask = masks(canvas)[0]
    box = mask.get_mask_path().boundingRect()
    if not isinstance(getattr(mask, 'deletion_rectangles', None), list):
        mask.deletion_rectangles = []
        picture(canvas)
        picture(canvas)
    mask.deletion_rectangles.append({
        'top_left': (box.left() - 2, box.top() - 2), 'top_right': (box.right() + 2, box.top() - 2),
        'bottom_left': (box.left() - 2, box.center().y()), 'bottom_right': (box.right() + 2, box.center().y())})


def _blur(canvas):
    canvas.max_blur_radius = 12.0


def _steps(canvas):
    canvas.num_steps = 5


def _shadow_colour(canvas):
    canvas.default_shadow_color = QColor(120, 0, 0, 200)


def _curvature(canvas):
    canvas.control_point_base_fraction = canvas.control_point_base_fraction + 0.6
    canvas.curve_response_exponent = canvas.curve_response_exponent + 0.7
    for strand in plain_strands(canvas):
        strand.control_point_base_fraction = canvas.control_point_base_fraction
        strand.curve_response_exponent = canvas.curve_response_exponent


def _extension(canvas):
    canvas.extension_length = canvas.extension_length + 60
    for strand in plain_strands(canvas):
        strand.start_extension_visible = strand.end_extension_visible = True


def _strand_style(canvas):
    canvas.strand_style_enabled = not canvas.strand_style_enabled


def _mask_shadow_switch(canvas):
    manager = canvas.layer_state_manager
    overrides = manager.layer_state.setdefault('shadow_overrides', {})
    caster = crossing_strand(canvas)
    for strand in plain_strands(canvas):
        if strand is not caster:
            overrides.setdefault(caster.layer_name, {})[strand.layer_name] = {
                'visibility': False, 'allow_full_shadow': False, 'subtracted_layers': []}


EDITS = [_move_end, _move_end_in_place, _move_control_point, _widen, _thicker_outline, _see_through, _hide,
         _hide_shadow, _shadow_only, _see_through_circle, _arrow, _to_front, _to_back, _swap_in_the_list,
         _delete, _drop_from_the_list, _delete_a_mask, _hide_a_mask, _erase_part_of_a_mask,
         _erase_part_of_a_mask_in_place, _blur, _steps, _shadow_colour, _curvature, _extension, _strand_style,
         _mask_shadow_switch]


@pytest.mark.parametrize("announced", [True, False], ids=["redraw asked for", "nobody asked for a redraw"])
@pytest.mark.parametrize("edit", EDITS, ids=lambda edit: edit.__name__.strip('_'))
def test_a_change_is_seen_by_the_next_paint(window, edit, announced):
    canvas = load(window, WOVEN)
    settled(canvas)
    before = check(canvas, "before", reused=True)
    edit(canvas)
    after = check(canvas, "after %s" % edit.__name__, reused=False, announced=announced)
    settled(canvas)
    assert check(canvas, "kept after %s" % edit.__name__, reused=True) == plain(canvas)
    if edit not in (_strand_style, _mask_shadow_switch, _swap_in_the_list, _see_through_circle, _curvature):
        assert after != before, "%s changes the picture" % edit.__name__


@pytest.mark.parametrize("scene", [ERASED, HALF_ERASED, KNOT, TWISTED], ids=lambda path: path.stem)
def test_changes_are_seen_in_other_scenes(window, scene):
    for edit in (_move_end, _widen, _hide, _to_front, _hide_a_mask, _erase_part_of_a_mask, _blur):
        canvas = load(window, scene)
        settled(canvas)
        check(canvas, "before", reused=True)
        edit(canvas)
        check(canvas, "after %s" % edit.__name__, reused=False)
        settled(canvas)
        check(canvas, "kept after %s" % edit.__name__, reused=True)


def test_shadows_switched_off_and_on(window):
    canvas = load(window, WOVEN)
    settled(canvas)
    with_shadows = check(canvas, "shadows on", reused=True)
    canvas.toggle_shadow()
    without = check(canvas, "shadows off", reused=False)
    assert without != with_shadows
    assert check(canvas, "still off", reused=False) == without
    canvas.toggle_shadow()
    assert check(canvas, "shadows on again") != without
    settled(canvas)
    check(canvas, "kept again", reused=True)


def test_a_strand_moved_with_the_mouse(window):
    """Moved in Move mode: nothing is kept or used while it moves, and the
    paint after the release works the new shapes out."""
    canvas = load(window, WOVEN, mode="move")
    window.layer_panel.undo_redo_manager.save_state()  # what undo goes back to
    strand = crossing_strand(canvas)
    settled(canvas)
    before = picture(canvas)
    was = QPointF(strand.control_point1)
    start = canvas.canvas_to_screen(was).toPoint()
    used = uses(canvas)
    mouse(canvas, QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
    for step in range(1, 7):
        mouse(canvas, QEvent.MouseMove, start + QPoint(9 * step, 6 * step), Qt.NoButton, Qt.LeftButton)
        pump(20)
        assert canvas.current_mode.is_moving
        canvas.grab()
    assert uses(canvas) == used, "kept shapes were used while a strand moved"
    worked = WORKED_OUT[0]
    mouse(canvas, QEvent.MouseButtonRelease, start + QPoint(54, 36), Qt.LeftButton, Qt.NoButton)
    pump(60)
    assert (strand.control_point1.x(), strand.control_point1.y()) != (was.x(), was.y()), "the strand was bent"
    after = check(canvas, "after the move")
    assert after != before and WORKED_OUT[0] > worked, "the moved strand's shapes were worked out"
    settled(canvas)
    check(canvas, "kept after the move", reused=True)
    worked = WORKED_OUT[0]
    window.layer_panel.undo_redo_manager.undo()
    pump(80)
    canvas = window.canvas
    undone = check(canvas, "after undo")
    assert undone != after and WORKED_OUT[0] > worked
    settled(canvas)
    check(canvas, "kept after undo", reused=True)
    worked = WORKED_OUT[0]
    window.layer_panel.undo_redo_manager.redo()
    pump(80)
    assert check(canvas, "after redo") != undone and WORKED_OUT[0] > worked


def test_nothing_is_kept_or_used_while_a_strand_moves(window):
    canvas = load(window, WOVEN, mode="move")
    settled(canvas)
    canvas.current_mode.is_moving = True
    try:
        used = uses(canvas)
        worked = WORKED_OUT[0]
        check(canvas, "moving")
        assert uses(canvas) == used and WORKED_OUT[0] > worked
    finally:
        canvas.current_mode.is_moving = False
    check(canvas, "not moving any more", reused=True)


def test_another_file_never_gets_the_old_shapes(window):
    pictures = {}
    for scene in (WOVEN, KNOT, WOVEN, ERASED, KNOT, ERASED):
        worked = WORKED_OUT[0]
        canvas = load(window, scene)
        shown = check(canvas, "%s just opened" % scene.stem)
        assert WORKED_OUT[0] > worked, "the file's own shapes were worked out"
        assert pictures.setdefault(scene, shown) == shown
        settled(canvas)
        check(canvas, "%s kept" % scene.stem, reused=True)


def test_new_strands_in_the_place_of_old_ones(window):
    """Shapes are filed by the strand's id. Strands that are opened again
    are other objects, which Python may give the ids of the old ones: the
    old ones are held on to for as long as their shapes are."""
    canvas = load(window, TWISTED)
    settled(canvas)
    old = [weakref.ref(strand) for strand in canvas.strands]
    old_ids = {id(strand) for strand in canvas.strands}
    for _round in range(6):
        worked = WORKED_OUT[0]
        canvas = load(window, TWISTED)
        gc.collect()
        check(canvas, "opened again")
        assert WORKED_OUT[0] > worked, "the new strands' own shapes were worked out"
        settled(canvas)
        check(canvas, "kept", reused=True)
    assert old_ids.isdisjoint(id(strand) for strand in canvas.strands) or all(ref() is None for ref in old)
    gc.collect()
    assert all(ref() is None for ref in old), "the strands of a file that was closed are let go"


def test_a_paint_during_which_a_strand_changes_keeps_nothing(window):
    canvas = load(window, WOVEN)
    settled(canvas)
    strand = plain_strands(canvas)[-1]
    draw = strand.draw

    def changing(painter, *args, **kwargs):
        strand.width += 1
        return draw(painter, *args, **kwargs)

    strand.draw = changing
    try:
        picture(canvas)
        assert '_kept_shadows' not in canvas.__dict__, "shapes of a scene in two states were kept"
        picture(canvas)
        assert '_kept_shadows' not in canvas.__dict__
    finally:
        del strand.draw
    settled(canvas)
    check(canvas, "kept once the strand holds still", reused=True)


def test_a_strand_being_attached_with_the_mouse(window):
    """The strand that follows the mouse is not on the canvas's list yet. It
    is read all the same, so every step of it is seen."""
    canvas = load(window, WOVEN, mode="attach")
    settled(canvas)
    count = len(canvas.strands)
    start = None
    for strand in plain_strands(canvas):
        for name in ('end', 'start'):
            # Press on an end; one that is free starts a new strand
            at = canvas.canvas_to_screen(getattr(strand, name)).toPoint()
            mouse(canvas, QEvent.MouseMove, at, Qt.NoButton, Qt.NoButton)
            mouse(canvas, QEvent.MouseButtonPress, at, Qt.LeftButton, Qt.LeftButton)
            pump(30)
            mouse(canvas, QEvent.MouseMove, at + QPoint(-4, -5), Qt.NoButton, Qt.LeftButton)
            pump(20)
            if canvas.current_strand is not None or getattr(canvas.current_mode, 'is_attaching', False):
                start = at
                break
            mouse(canvas, QEvent.MouseButtonRelease, at, Qt.LeftButton, Qt.NoButton)
            pump(30)
        if start is not None:
            break
    assert start is not None, "a new strand was started from a free end"
    seen = set()
    for step in range(1, 8):
        mouse(canvas, QEvent.MouseMove, start + QPoint(-23 * step, -31 * step), Qt.NoButton, Qt.LeftButton)
        pump(20)
        seen.add(check(canvas, "attaching, step %d" % step, announced=False))
        assert check(canvas, "attaching, step %d, painted again" % step, announced=False) in seen
    assert len(seen) >= 3, "the new strand follows the mouse (in steps of the grid)"
    mouse(canvas, QEvent.MouseButtonRelease, start + QPoint(-161, -217), Qt.LeftButton, Qt.NoButton)
    pump(80)
    assert len(canvas.strands) > count, "a strand was attached"
    assert canvas.current_strand is None
    check(canvas, "attached")
    settled(canvas)
    check(canvas, "kept with the new strand", reused=True)


def test_a_strand_only_another_strand_holds_is_read_too(window):
    """A mask's strand that is not on the canvas's own list still shapes the
    mask: it is read through the mask."""
    canvas = load(window, WOVEN)
    lone = masks(canvas)[0].first_selected_strand
    canvas.strands.remove(lone)
    settled(canvas)
    assert id(lone) in kept_shadows.scene_mark(canvas)[2]
    before = check(canvas, "before", reused=True)
    lone.end = QPointF(lone.end.x() + 41, lone.end.y() + 27)
    lone.update_shape()
    assert check(canvas, "its end moved", reused=False, announced=False) != before


def test_a_new_strand_being_drawn(window):
    """A strand drawn on empty canvas exists only for the paint that shows
    it. Its shapes are worked out every time, and never kept: the next one
    made may get its id."""
    canvas = load(window, WOVEN, mode="attach")
    settled(canvas)
    box = canvas.get_bounding_rect()
    canvas.is_drawing_new_strand = True
    canvas.new_strand_set_number = 77
    try:
        seen = set()
        for step in range(6):
            canvas.new_strand_start_point = QPointF(box.left() - 30, box.top() + 20 + 9 * step)
            canvas.new_strand_end_point = QPointF(box.right() + 30 - 40 * step, box.bottom() - 25 * step)
            seen.add(check(canvas, "new strand, step %d" % step, announced=False))
            check(canvas, "new strand, step %d, painted again" % step, announced=False)
            kept = canvas.__dict__.get('_kept_shadows')
            if kept is not None:
                known = kept_shadows.scene_mark(canvas)[2]
                assert all(key[1] in known for key in kept['shapes']
                           if isinstance(key, tuple) and key[0] == 'collected'), "shapes of a passing strand were kept"
        assert len(seen) == 6
    finally:
        canvas.is_drawing_new_strand = False
        canvas.new_strand_start_point = canvas.new_strand_end_point = None
    settled(canvas)
    check(canvas, "nothing being drawn", reused=True)


def test_shapes_are_kept_only_for_strands_that_were_read(window):
    canvas = load(window, KNOT)
    settled(canvas)
    shapes = canvas._kept_shadows['shapes']
    known = kept_shadows.scene_mark(canvas)[2]
    assert known >= {id(strand) for strand in canvas.strands}
    # Whatever the mark names by its id is held on to with the shapes, so
    # that nothing else can get that id while they are kept
    held = {id(item) for group in canvas._kept_shadows['refs'] for item in group}
    assert known <= held
    assert sum(1 for key in shapes if isinstance(key, tuple) and key[0] == 'collected') >= len(plain_strands(canvas))
    # Left by a paint that was cut short: filed under objects nobody read
    stray = object()
    shapes[('collected', id(stray), 3, 29.99, 0)] = {'stroke_path': QPainterPath()}
    shapes[('footprint', id(stray))] = QPainterPath()
    shapes[('cut_on', id(stray), 'x', id(masks(canvas)[0]))] = {}
    shapes[('highlight_region', id(masks(canvas)[0]))] = None
    shapes['highlights'] = []
    check(canvas, "with strays", reused=True)
    assert not [key for key in shapes if isinstance(key, tuple) and key[1] == id(stray)]
    assert 'highlights' not in shapes and not [key for key in shapes if key[0] == 'highlight_region']


# ----------------------------------------------------------------------------
# The canvas drag this was built for
# ----------------------------------------------------------------------------

@pytest.mark.parametrize("scene", [WOVEN, KNOT], ids=lambda path: path.stem)
def test_a_canvas_drag_works_no_shadow_out(window, scene):
    canvas = load(window, scene, mode="move")
    settled(canvas)
    worked = WORKED_OUT[0]
    start = QPoint(420, 330)
    mouse(canvas, QEvent.MouseButtonPress, start, Qt.RightButton, Qt.RightButton)
    APP.processEvents()
    for step in range(1, 9):
        mouse(canvas, QEvent.MouseMove, start + QPoint(13 * step, -7 * step), Qt.NoButton, Qt.RightButton)
        APP.processEvents()
        canvas.grab()
    mouse(canvas, QEvent.MouseButtonRelease, start + QPoint(104, -56), Qt.RightButton, Qt.NoButton)
    pump(canvas.PAN_SETTLE_MS + 150)
    assert WORKED_OUT[0] == worked, "%d pairs worked out during a drag of the canvas" % (WORKED_OUT[0] - worked)
    check(canvas, "after the drag", reused=True)


def test_a_canvas_drag_right_after_an_edit(window):
    """The paint that shows an edit leaves its shapes behind for the drag."""
    canvas = load(window, WOVEN, mode="move")
    settled(canvas)
    _move_end(canvas)
    picture(canvas)
    picture(canvas)
    worked = WORKED_OUT[0]
    start = QPoint(420, 330)
    mouse(canvas, QEvent.MouseButtonPress, start, Qt.MiddleButton, Qt.MiddleButton)
    for step in range(1, 5):
        mouse(canvas, QEvent.MouseMove, start + QPoint(21 * step, 9 * step), Qt.NoButton, Qt.MiddleButton)
        APP.processEvents()
        canvas.grab()
    mouse(canvas, QEvent.MouseButtonRelease, start + QPoint(84, 36), Qt.MiddleButton, Qt.NoButton)
    pump(canvas.PAN_SETTLE_MS + 150)
    assert WORKED_OUT[0] == worked
    check(canvas, "after the drag", reused=True)


# ----------------------------------------------------------------------------
# Switched off, and checking itself
# ----------------------------------------------------------------------------

def test_switched_off_nothing_is_kept(window):
    canvas = load(window, WOVEN)
    kept_shadows.forget(canvas)
    with keeping('off'):
        used = uses(canvas)
        first = picture(canvas)
        worked = WORKED_OUT[0]
        assert picture(canvas) == first
        assert WORKED_OUT[0] > worked, "every paint works its shapes out"
        assert '_kept_shadows' not in canvas.__dict__ and uses(canvas) == used
    assert check(canvas, "switched on again") == first


def test_check_mode_finds_nothing_wrong(window):
    canvas = load(window, WOVEN)
    wrong = getattr(canvas, 'kept_shadow_mismatches', 0)
    with keeping('check'):
        settled(canvas)
        used = uses(canvas)
        for index in (0, 3, 5):
            canvas.select_strand(index)
            canvas.zoom_factor *= 1.2
            canvas.pan_offset_x -= 30
            picture(canvas)
        _move_end(canvas)
        settled(canvas)
        picture(canvas)
        assert uses(canvas) - used >= 4, "check mode compared kept with fresh shapes"
    assert getattr(canvas, 'kept_shadow_mismatches', 0) == wrong


def test_check_mode_finds_a_wrong_shape(window, tmp_path, monkeypatch, capsys):
    canvas = load(window, WOVEN)
    caster = crossing_strand(canvas)
    log = tmp_path / "mismatches.log"
    monkeypatch.setenv('OPENSTRAND_KEPT_SHADOWS_LOG', str(log))
    wrong = getattr(canvas, 'kept_shadow_mismatches', 0)
    with keeping('check'):
        settled(canvas)
        picture(canvas)
        assert getattr(canvas, 'kept_shadow_mismatches', 0) == wrong
        for key, value in canvas._kept_shadows['shapes'].items():
            if isinstance(key, tuple) and key[:2] == ('collected', id(caster)) and value:
                value['clip'].translate(0.001, 0)
        picture(canvas)
    assert getattr(canvas, 'kept_shadow_mismatches', 0) == wrong + 1
    assert caster.layer_name in log.read_text()
    assert 'kept shadow shapes differ' in capsys.readouterr().err
    kept_shadows.forget(canvas)


def test_a_setting_nobody_listed_is_part_of_the_mark(window):
    """Whatever is not named as view only counts: a new attribute of the
    canvas or of a strand, known to nobody here, changes the mark."""
    canvas = load(window, TWISTED)
    settled(canvas)
    check(canvas, "before", reused=True)
    canvas.some_new_setting = 3
    try:
        check(canvas, "a new canvas attribute", reused=False)
        settled(canvas)
        canvas.some_new_setting = 4
        check(canvas, "its value changed", reused=False)
    finally:
        del canvas.some_new_setting
    settled(canvas)
    strand = plain_strands(canvas)[2]
    strand.some_new_property = [QPointF(1, 2), {'a': (3, 4)}]
    try:
        check(canvas, "a new strand attribute", reused=False)
        settled(canvas)
        strand.some_new_property[1]['a'] = (3, 5)
        check(canvas, "changed deep inside", reused=False)
        settled(canvas)
        strand.some_new_property[0].setY(7)
        check(canvas, "a point changed in place", reused=False)
        settled(canvas)

        class Holder:
            """An object of its own that a strand could come to hold."""

        strand.some_new_property = Holder()
        strand.some_new_property.inner = Holder()
        strand.some_new_property.inner.width = 4
        check(canvas, "an object of its own", reused=False)
        settled(canvas)
        check(canvas, "kept with it", reused=True)
        strand.some_new_property.inner.width = 5
        check(canvas, "changed inside that object", reused=False)
    finally:
        del strand.some_new_property


def test_view_only_names_are_few_and_known(window):
    """Only these are left out of the mark. Each is changed in a test above
    and compared with a plain paint; a name added here needs the same."""
    assert kept_shadows.VIEW_ONLY == {
        'pan_offset_x', 'pan_offset_y', 'pan_start_pos', 'pan_start_offset', 'pan_mode',
        'right_button_panning', 'view_mode_panning', '_pre_right_pan_cursor',
        'zoom_factor', 'zoom_percentage', 'min_zoom_achieved',
        '_pan_cache', '_pan_drag_moved', '_pan_settling', '_picture_changes', 'render_buffer',
        '_selected_strand', 'selected_strand_index', 'last_selected_strand_index', 'selected_attached_strand',
        'current_mode', 'current_mode_name', 'show_grid', 'show_control_points',
        '_kept_shadows', 'kept_shadow_mismatches', 'kept_shadow_uses', '_painting_in_progress'}
    assert kept_shadows.STRAND_VIEW_ONLY == {'_is_selected'}
    assert kept_shadows.STRAND_NOTES == {'_mask_zone_memo', '_strand_style_cache'}


# ----------------------------------------------------------------------------
# The mark
# ----------------------------------------------------------------------------

def test_the_mark_reads_values_not_objects():
    def mark(value):
        return kept_shadows._mark(value, [])

    assert mark(QPointF(1.5, 2)) == mark(QPointF(1.5, 2))
    assert mark(QPointF(1.5, 2)) != mark(QPointF(1.5, 2.0000001))
    assert mark(QColor(10, 20, 30, 40)) == mark(QColor(10, 20, 30, 40))
    assert mark(QColor(10, 20, 30, 40)) != mark(QColor(10, 20, 30, 41))
    assert mark([QPointF(1, 2), {'k': (QRectF(0, 0, 3, 4),)}]) == mark([QPointF(1, 2), {'k': (QRectF(0, 0, 3, 4),)}])
    assert mark([QPointF(1, 2), {'k': (QRectF(0, 0, 3, 4),)}]) != mark([QPointF(1, 2), {'k': (QRectF(0, 0, 3, 5),)}])
    assert mark({1, 2, 3}) == mark({3, 2, 1}) and mark({1, 2}) != mark({1, 2, 3})
    first, second = QPainterPath(), QPainterPath()
    for path in (first, second):
        path.moveTo(0, 0)
        path.cubicTo(1, 2, 3, 4, 5, 6)
    assert mark(first) == mark(second)
    second.setFillRule(Qt.WindingFill)
    assert mark(first) != mark(second)
    second.setFillRule(Qt.OddEvenFill)
    second.lineTo(5, 6.0000001)
    assert mark(first) != mark(second)


def test_the_mark_holds_on_to_what_it_names_by_identity():
    class Thing:
        pass

    refs = []
    thing = Thing()
    assert kept_shadows._mark(thing, refs) == (0, id(thing)) and refs == [thing]
    # So are functions, widgets, Qt's constants and pictures: no shape is read from them.
    for item in (len, QApplication.instance(), Qt.DashLine, QPixmap(4, 4), QImage(4, 4, QImage.Format_RGB32)):
        assert kept_shadows._mark(item, refs) == kept_shadows._mark(item, refs)


def _styles_on(canvas):
    canvas.strand_style_enabled = True


def _ends_styled(canvas):
    for strand in plain_strands(canvas):
        for side in (0, 1):
            strand.set_end_style(side, dict(end_style.default_style(), shape='rounded'))
    assert sum(len(strand.styled_end_sides()) for strand in plain_strands(canvas)) > 3


@pytest.mark.parametrize("prepare", [None, _styles_on, _ends_styled], ids=["plain", "strand styles", "styled ends"])
def test_the_paint_that_shows_an_edit_leaves_its_shapes(window, prepare):
    """One paint works the shapes out after an edit, not the one after it
    too: what a paint notes on a strand for its style is not a change."""
    canvas = load(window, WOVEN)
    if prepare is not None:
        prepare(canvas)
        canvas.update()
    settled(canvas)
    for strand in plain_strands(canvas)[:3]:
        strand.control_point1 = strand.control_point1 + QPointF(9, 5)
        strand.update_shape()
        canvas.update()
        before = WORKED_OUT[0]
        picture(canvas)
        assert WORKED_OUT[0] > before
        canvas.zoom_factor *= 1.01
        check(canvas, "the paint after %s changed" % strand.layer_name, reused=True)


def test_what_the_mark_cannot_read_counts_as_changed(window):
    """Data that could change in place without the mark seeing it equals
    nothing, not even itself: it costs the reuse, never an old shadow."""
    deep = {'deep': [[[[[[[1]]]]]]]}
    for item in (deep, QPen(Qt.red), QPolygonF([QPointF(1, 2)]), bytearray(b'ab'), deque([1])):
        assert kept_shadows._mark(item, []) != kept_shadows._mark(item, []), item

    canvas = load(window, TWISTED)
    strand = plain_strands(canvas)[2]
    strand.some_new_property = deep
    try:
        canvas.repaint()
        canvas.repaint()
        check(canvas, "held by a strand", reused=False)
    finally:
        del strand.some_new_property
    settled(canvas)
    check(canvas, "and gone again", reused=True)


def test_shapes_are_reused_after_a_move_left_its_picture_behind(window):
    """Moving a strand leaves a QPixmap on the canvas (background_cache)."""
    canvas = load(window, TWISTED)
    before = canvas.__dict__.get('background_cache')
    canvas.background_cache = RenderUtils.create_widget_cache_pixmap(canvas)
    try:
        settled(canvas)
        check(canvas, "with a move's picture on the canvas", reused=True)
    finally:
        canvas.background_cache = before


# ----------------------------------------------------------------------------
# Anything, in any order
# ----------------------------------------------------------------------------

@pytest.mark.parametrize("seed", [1, 2, 3, 4])
@pytest.mark.parametrize("scene", [WOVEN, ERASED], ids=lambda path: path.stem)
def test_any_sequence_of_views_and_edits(window, scene, seed):
    canvas = load(window, scene)
    rng = random.Random(seed * 7919 + len(scene.stem))
    modes = ["select", "move", "attach", "mask", "rotate", "view"]

    def pan():
        canvas.pan_offset_x += rng.randint(-120, 120)
        canvas.pan_offset_y += rng.randint(-90, 90)

    def zoom():
        canvas.zoom_factor = rng.choice([0.4, 0.75, 1.0, 1.3, 2.0])

    def select():
        index = rng.randrange(len(canvas.strands))
        if not isinstance(canvas.strands[index], MaskedStrand):
            canvas.select_strand(index)

    def deselect():
        canvas.deselect_all_strands()

    def mode():
        getattr(window, "set_%s_mode" % rng.choice(modes))()
        pump(10)

    def grid():
        canvas.show_grid = not canvas.show_grid

    def hide():
        strand = rng.choice(canvas.strands)
        strand.is_hidden = not strand.is_hidden

    def no_shadow():
        strand = rng.choice(plain_strands(canvas))
        strand.hide_shadow = not strand.hide_shadow

    def nudge():
        strand = rng.choice(plain_strands(canvas))
        strand.end = QPointF(strand.end.x() + rng.randint(-30, 30), strand.end.y() + rng.randint(-30, 30))
        strand.update_shape()

    def width():
        strand = rng.choice(plain_strands(canvas))
        strand.width = max(6, strand.width + rng.choice([-6, 6, 12]))
        strand.update_shape()

    def selected_only():
        canvas.shadow_selected_only = not canvas.shadow_selected_only

    def front():
        canvas.move_strand_to_front(rng.choice(plain_strands(canvas)))

    def nothing():
        pass

    steps = [pan, pan, zoom, select, select, deselect, mode, grid, hide, no_shadow, nudge, width, selected_only,
             front, nothing, nothing]
    done = []
    for _step in range(28):
        step = rng.choice(steps)
        step()
        done.append(step.__name__)
        check(canvas, "seed %d after %s" % (seed, ", ".join(done[-6:])), announced=rng.random() < 0.7)
    canvas.shadow_selected_only = False
    window.set_view_mode()
