"""Dragging the canvas moves the picture already drawn.

A drag of the canvas (the right or the middle button in any mode, the left
button with the hand tool or in View mode) changes nothing but where the
picture sits. A full paint still works every strand and every shadow out
again, which with shadows on took about a second a mouse move on a weave of
56 layers. So the first paint of a drag draws the picture wider than the
canvas, and the paints that follow only move it (StrandDrawingCanvas.
_show_pan_cache).

What must hold, and is checked here against a plain full paint of the same
view:

- the moved picture is the picture a full paint draws there, with shadows,
  masks, a selection, control points, the grid and names, zoomed in or out,
  in every mode, also where the drag brings in what lay beyond the edge;
- a drag costs one full paint at most, and none when the picture is ready;
- anything that asks for a redraw is seen at once: an edit, a zoom, a
  resize, another file;
- outside a drag the canvas is painted as it always was.

Runs the real MainWindow offscreen.
"""
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="oss_test_settings_")

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
os.chdir(SRC_DIR)  # the app loads icons relative to src

import numpy as np
import pytest
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PyQt5.QtGui import QImage, QMouseEvent, QWheelEvent
from PyQt5.QtWidgets import QApplication, QWidget

from main_window import MainWindow
from save_load_manager import apply_loaded_strands, load_strands_from_data
from strand_drawing_canvas import StrandDrawingCanvas

APP = QApplication.instance() or QApplication([])

WOVEN = ROOT / "tests" / "shadow_scenes" / "woven_2x2_top_diagonal.json"   # 21 layers, masks
ERASED = ROOT / "tests" / "shadow_scenes" / "mask_with_erased_crossing.json"  # a mask with an erased box
TWISTED = SRC_DIR / "samples" / "twisted_pairs.json"                        # 14 layers, masks
KNOT = ROOT / "knot_samples" / "knots" / "json" / "knot_7_3.json"           # 26 layers, masks

# A moved picture against a full paint of the same view. A wrong picture (a
# strand or a shadow missing, the picture a pixel off) differs by tens of
# levels along every edge, so the level is what is held tight. The last bit
# is not always the same, and is not between two full paints either: Qt
# rounds an antialiased edge by where it lands in the image. Measured: at
# 75% to 130% zoom the same to the last bit in most drags, and one level of
# 255 apart on 0.004% of the values in the others; zoomed out to 40%, where
# the grid's lines are thinner than a pixel, one level on 0.5% of the values
# (and on 0.1% between two full paints 40 pixels apart).
MAX_LEVEL = 2
MAX_SHARE = 0.01


def pump(ms=30):
    done = [False]
    QTimer.singleShot(ms, lambda: done.__setitem__(0, True))
    while not done[0]:
        APP.processEvents()


def settle(canvas):
    """Wait for the redraw that follows a drag."""
    pump(StrandDrawingCanvas.PAN_SETTLE_MS + 150)


@pytest.fixture(scope="module")
def window():
    win = MainWindow()
    win.show()
    win.resize(1150, 820)
    pump(200)
    canvas = win.canvas
    # A full paint lays the overlays once; a moved picture never does
    canvas.full_paints = 0
    lay_overlays = canvas._draw_overlays

    def counting(painter):
        canvas.full_paints += 1
        return lay_overlays(painter)

    canvas._draw_overlays = counting
    yield win
    win._confirm_close_with_dirty_tabs = lambda *a, **k: True
    win.close()
    win.deleteLater()
    pump(60)


def load(win, path, shadow=True, mode="view", zoom=1.0, pan=(0, 0)):
    """Open a file as the app does, then set the view: the strands in the
    middle of the canvas, moved by *pan*."""
    canvas = win.canvas
    release_all(canvas)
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
    canvas.use_supersampling = True
    canvas.supersampling_factor = 2
    canvas.zoom_factor = zoom
    canvas.center_all_strands()
    canvas.pan_offset_x += pan[0]
    canvas.pan_offset_y += pan[1]
    canvas.update()
    pump(60)
    middle = canvas.canvas_to_screen(canvas.get_bounding_rect().center())
    assert canvas.rect().adjusted(150, 150, -150, -150).contains(middle.toPoint()), "the strands are in view"
    return canvas


def pixels(canvas):
    """What the canvas shows, painted now."""
    image = canvas.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    bits = image.bits()
    bits.setsize(image.byteCount())
    rows = np.frombuffer(bits, np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].astype(np.int16).copy()


def full_paint_at(canvas, pan):
    """The picture a full paint draws with the canvas at *pan* (not in a drag)."""
    assert canvas.pan_start_pos is None
    kept = canvas.pan_offset_x, canvas.pan_offset_y
    canvas.pan_offset_x, canvas.pan_offset_y = pan
    canvas.update()
    before = canvas.full_paints
    picture = pixels(canvas)
    assert canvas.full_paints == before + 1, "a paint outside a drag is a full one"
    assert canvas._pan_cache is None
    canvas.pan_offset_x, canvas.pan_offset_y = kept
    canvas.update()
    return picture


def assert_same_picture(shown, expected, what=""):
    assert shown.shape == expected.shape
    apart = np.abs(shown - expected)
    share = float((apart > 0).mean())
    assert int(apart.max()) <= MAX_LEVEL and share <= MAX_SHARE, (
        "%s: %d values differ (%.4f%%), by up to %d of 255"
        % (what, int((apart > 0).sum()), 100 * share, int(apart.max())))


def differs(a, b):
    return int((np.abs(a - b) > 40).sum()) > 2000


def hide_all(canvas, hidden):
    """An edit nobody can miss: every strand hidden, or shown again."""
    for strand in canvas.strands:
        strand.is_hidden = hidden


def mouse(canvas, kind, pos, button, buttons):
    QApplication.sendEvent(canvas, QMouseEvent(kind, QPointF(pos), button, buttons, Qt.NoModifier))


class Drag:
    """A drag of the canvas with one of the four ways to pan."""

    def __init__(self, win, way="right", start=(420, 330)):
        self.win, self.canvas, self.way = win, win.canvas, way
        self.start = QPoint(*start)
        self.button = {"right": Qt.RightButton, "middle": Qt.MiddleButton,
                       "hand": Qt.LeftButton, "view": Qt.LeftButton}[way]
        self.at = self.start

    def press(self):
        canvas = self.canvas
        if self.way == "hand" and not canvas.pan_mode:
            canvas.toggle_pan_mode()
            pump(30)
        if self.way == "view":
            self.win.set_view_mode()
            pump(30)
        self.origin = (canvas.pan_offset_x, canvas.pan_offset_y)
        mouse(canvas, QEvent.MouseButtonPress, self.start, self.button, self.button)
        assert canvas.pan_start_pos is not None
        return self

    def to(self, dx, dy):
        self.at = self.start + QPoint(dx, dy)
        mouse(self.canvas, QEvent.MouseMove, self.at, Qt.NoButton, self.button)
        APP.processEvents()
        return self

    def release(self):
        mouse(self.canvas, QEvent.MouseButtonRelease, self.at, self.button, Qt.NoButton)
        assert self.canvas.pan_start_pos is None
        return self


def release_all(canvas):
    """Leave no drag behind, whatever a failed test left."""
    for button in (Qt.RightButton, Qt.MiddleButton, Qt.LeftButton):
        if canvas.pan_start_pos is not None:
            mouse(canvas, QEvent.MouseButtonRelease, QPoint(5, 5), button, Qt.NoButton)
    canvas.pan_start_pos = None
    canvas.view_mode_panning = canvas.right_button_panning = False
    canvas._pan_drag_moved = False
    canvas._pan_settle_timer.stop()


def check_drag(win, way, moves, what):
    """Drag through *moves* (offsets from the press); every stop must show
    the picture a full paint draws there, with one full paint at most."""
    canvas = win.canvas
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    expected = [full_paint_at(canvas, (start[0] + dx, start[1] + dy)) for dx, dy in moves]
    pixels(canvas)
    drag = Drag(win, way).press()
    before = canvas.full_paints
    for (dx, dy), picture in zip(moves, expected):
        drag.to(dx, dy)
        assert (canvas.pan_offset_x, canvas.pan_offset_y) == (start[0] + dx, start[1] + dy)
        assert_same_picture(pixels(canvas), picture, "%s, moved by (%d, %d)" % (what, dx, dy))
    assert canvas.full_paints - before <= 1, "%s: %d full paints in one drag" % (what, canvas.full_paints - before)
    drag.release()
    settle(canvas)
    assert_same_picture(pixels(canvas), expected[-1], "%s, after the drag" % what)
    return drag


# ----------------------------------------------------------------------------
# The moved picture is the picture
# ----------------------------------------------------------------------------

@pytest.mark.parametrize("way", ["right", "middle", "hand", "view"])
def test_every_way_to_pan_moves_the_picture(window, way):
    canvas = load(window, WOVEN, mode="view" if way == "view" else "move")
    check_drag(window, way, [(9, 4), (-37, 61), (150, -90), (-260, 140)], way)
    if canvas.pan_mode:
        canvas.toggle_pan_mode()


@pytest.mark.parametrize("shadow", [True, False])
@pytest.mark.parametrize("scene", [WOVEN, ERASED, TWISTED, KNOT], ids=lambda p: p.stem)
def test_scenes_with_and_without_shadows(window, scene, shadow):
    load(window, scene, shadow=shadow)
    check_drag(window, "right", [(23, -11), (-180, 75), (310, 205)], "%s shadow=%s" % (scene.stem, shadow))


@pytest.mark.parametrize("zoom", [0.4, 0.75, 1.3, 2.6])
def test_zoomed_in_and_out(window, zoom):
    load(window, KNOT, zoom=zoom)
    check_drag(window, "right", [(40, 12), (-170, 96), (222, -301)], "zoom %s" % zoom)


def test_a_view_that_starts_on_part_of_a_pixel(window):
    # Fit-to-view leaves the canvas on a fraction of a pixel; a drag moves it by whole ones
    load(window, WOVEN, zoom=1.15, pan=(37.4, -12.75))
    check_drag(window, "right", [(5, 5), (-93, 41), (140, -66)], "fractional start")


@pytest.mark.parametrize("mode", ["view", "move", "attach", "select", "mask", "rotate"])
def test_every_mode_with_everything_shown(window, mode):
    canvas = load(window, WOVEN, mode=mode)
    canvas.show_control_points = True
    canvas.should_draw_names = True
    # A selected strand is drawn with its highlight, through a layer of its own
    index = next(i for i, s in enumerate(canvas.strands) if not hasattr(s, "get_mask_path"))
    canvas.select_strand(index)
    getattr(window, "set_%s_mode" % mode)()
    canvas.update()
    pump(60)
    check_drag(window, "right", [(31, 17), (-210, 120), (333, -180)], "%s mode" % mode)
    canvas.show_control_points = False
    canvas.should_draw_names = False
    canvas.deselect_all_strands()


def test_a_selected_mask_and_a_hidden_layer(window):
    canvas = load(window, TWISTED, mode="move")
    mask = next(i for i, s in enumerate(canvas.strands) if hasattr(s, "get_mask_path"))
    canvas.select_strand(mask)
    plain = next(s for s in canvas.strands if not hasattr(s, "get_mask_path"))
    plain.is_hidden = True
    canvas.update()
    pump(40)
    try:
        check_drag(window, "right", [(-44, 28), (190, -130)], "selected mask")
    finally:
        plain.is_hidden = False


def test_while_a_mask_is_edited(window):
    # The left button erases there; the middle button still pans
    canvas = load(window, TWISTED, mode="mask")
    index = next(i for i, s in enumerate(canvas.strands) if hasattr(s, "get_mask_path"))
    canvas.enter_mask_edit_mode(index)
    pump(40)
    assert canvas.mask_edit_mode
    try:
        check_drag(window, "middle", [(18, -9), (-150, 88), (97, 143)], "mask edit")
    finally:
        canvas.exit_mask_edit_mode()
        pump(40)


def test_what_lay_beyond_the_edge_comes_in(window):
    # Zoomed in, the knot is wider than the canvas; the drag brings in what lay outside
    canvas = load(window, KNOT, zoom=3.0)
    content = canvas.get_bounding_rect()
    assert content.width() * 3.0 > canvas.width() + 300, "the knot reaches well past both edges"
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    far = (-(canvas.width() // 2) + 5, -(canvas.height() // 2) + 5)
    there = full_paint_at(canvas, (start[0] + far[0], start[1] + far[1]))
    strip = there[:, -4 * 200:]          # the 200 columns the drag brings in from the right
    assert int((strip.max(axis=1) - strip.min(axis=1)).max()) > 60, "strands are drawn there"
    # The wider picture is drawn at the first small move; the long one only moves it
    check_drag(window, "right", [(2, 1), far, (-far[0] - 9, -far[1] - 9)], "brought in from beyond the edge")


def test_a_random_walk(window):
    rng = random.Random(20260117)
    for scene, zoom in ((WOVEN, 1.0), (KNOT, 1.7), (TWISTED, 0.6)):
        canvas = load(window, scene, zoom=zoom)
        reach_x, reach_y = canvas.width() // 2 - 5, canvas.height() // 2 - 5
        # The wider picture is drawn at the first small move, and reaches half a canvas each way
        moves = [(2, 1)] + [(rng.randint(-reach_x, reach_x), rng.randint(-reach_y, reach_y)) for _ in range(7)]
        check_drag(window, rng.choice(["right", "middle"]), moves, "%s walk" % scene.stem)


def test_many_small_moves_are_never_a_full_paint(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(1, 0)                                   # the wider picture is drawn here
    before = canvas.full_paints
    drawn = []
    for strand in canvas.strands:                   # and no strand is drawn again
        real = strand.draw
        strand.draw = lambda *a, _real=real, **k: (drawn.append(1), _real(*a, **k))[1]
    try:
        for i in range(2, 120):
            drag.to(i, -i // 2)
        assert canvas.full_paints == before
        assert not drawn
    finally:
        for strand in canvas.strands:
            del strand.draw
        drag.release()
        settle(canvas)


# ----------------------------------------------------------------------------
# What a drag costs
# ----------------------------------------------------------------------------

def test_a_drag_past_the_margin_draws_the_picture_again(window):
    canvas = load(window, WOVEN)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    far = canvas.width() // 2 + 60          # past the half canvas drawn on each side
    expected = full_paint_at(canvas, (start[0] + far, start[1]))
    further = full_paint_at(canvas, (start[0] + far + 25, start[1] + 9))
    drag = Drag(window, "right").press()
    drag.to(10, 0)
    before = canvas.full_paints
    drag.to(far, 0)
    assert canvas.full_paints == before + 1
    assert canvas._pan_cache["origin"] == (start[0] + far, start[1])
    assert_same_picture(pixels(canvas), expected, "past the margin")
    drag.to(far + 25, 9)                    # and is moved again from there
    assert canvas.full_paints == before + 1
    assert_same_picture(pixels(canvas), further, "after the margin")
    drag.release()
    settle(canvas)


def test_a_drag_right_up_to_the_margin(window):
    canvas = load(window, WOVEN)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    drag = Drag(window, "right").press()
    drag.to(1, 1)
    margin_x, margin_y = canvas._pan_cache["margin"]
    assert (margin_x, margin_y) == (canvas.width() // 2, canvas.height() // 2)
    drag.release()
    settle(canvas)
    # The four corners of what the wider picture holds, from where it was drawn
    for dx, dy in ((margin_x, margin_y), (-margin_x, -margin_y), (margin_x, -margin_y), (-margin_x, margin_y)):
        load(window, WOVEN)
        expected = full_paint_at(canvas, (start[0] + 1 + dx, start[1] + 1 + dy))
        drag = Drag(window, "right").press()
        drag.to(1, 1)
        before = canvas.full_paints
        drag.to(1 + dx, 1 + dy)
        assert canvas.full_paints == before, "the margin's own edge is still inside it"
        assert_same_picture(pixels(canvas), expected, "corner (%d, %d)" % (dx, dy))
        drag.release()
        settle(canvas)


def test_a_click_without_a_move_draws_nothing(window):
    canvas = load(window, WOVEN, mode="move")
    pixels(canvas)
    before = canvas.full_paints
    drag = Drag(window, "right").press()
    APP.processEvents()
    drag.release()
    assert not canvas._pan_settle_timer.isActive()
    settle(canvas)
    assert canvas.full_paints == before
    assert canvas._pan_cache is None


def test_a_short_drag_is_never_followed_by_a_full_paint(window):
    # The picture still reaches far past the canvas: it stays, ready for the next drag
    canvas = load(window, WOVEN)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    expected = full_paint_at(canvas, (start[0] + 1 + 60, start[1] + 1 - 45))
    drag = Drag(window, "right").press()
    drag.to(1, 1)
    before = canvas.full_paints
    drag.to(61, -44)
    drag.release()
    assert canvas._pan_settle_timer.isActive()
    settle(canvas)
    pump(StrandDrawingCanvas.PAN_SETTLE_MS * 2)
    assert canvas.full_paints == before
    assert canvas._pan_cache["origin"] == (start[0] + 1, start[1] + 1)
    assert_same_picture(pixels(canvas), expected, "at rest after a short drag")


def test_a_drag_that_used_up_the_margin_is_followed_by_one_full_paint(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(1, 1)
    margin_x, margin_y = canvas._pan_cache["margin"]
    before = canvas.full_paints
    drag.to(1 + margin_x // 2 + 20, 1)                  # more than half of the margin is gone on one side
    drag.release()
    assert canvas._pan_settle_timer.isActive()
    assert canvas.full_paints == before                 # not at once
    settle(canvas)
    assert canvas.full_paints == before + 1             # once
    pump(StrandDrawingCanvas.PAN_SETTLE_MS * 2)
    assert canvas.full_paints == before + 1
    assert canvas._pan_cache["origin"] == (canvas.pan_offset_x, canvas.pan_offset_y)
    for side, (dx, dy) in {"up": (0, -(margin_y // 2 + 20)), "up to half": (margin_x // 2, margin_y // 2)}.items():
        load(window, WOVEN)
        drag = Drag(window, "right").press()
        drag.to(1, 1)
        before = canvas.full_paints
        drag.to(1 + dx, 1 + dy)
        drag.release()
        settle(canvas)
        assert canvas.full_paints == before + (0 if side == "up to half" else 1), side


def test_a_new_drag_right_after_goes_on_with_the_same_picture(window):
    canvas = load(window, WOVEN)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    far = canvas.width() // 4 + 40                      # more than half of the margin
    expected = full_paint_at(canvas, (start[0] + far - 33, start[1] + 51))
    drag = Drag(window, "right").press()
    drag.to(1, 1)
    before = canvas.full_paints
    drag.to(far, 20)
    drag.release()
    assert canvas._pan_settle_timer.isActive()
    drag = Drag(window, "right").press()                # before the redraw was due
    drag.to(-33, 31)
    assert not canvas._pan_settle_timer.isActive()
    pump(StrandDrawingCanvas.PAN_SETTLE_MS * 2)
    assert canvas.full_paints == before, "no redraw in the middle of a drag"
    assert_same_picture(pixels(canvas), expected, "second drag")
    drag.release()
    settle(canvas)
    assert canvas.full_paints == before + 1             # and one after it, the margin being half gone


def test_the_next_drags_start_with_the_picture_ready(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(1, 1)
    drag.release()
    settle(canvas)
    before = canvas.full_paints
    for i in range(6):                                   # drag, let go, drag again
        drag = Drag(window, "right").press()
        drag.to(20 + i, -15)
        drag.to(25, 10 + i)
        assert canvas.full_paints == before, "a full paint in drag %d" % (i + 2)
        drag.release()
        settle(canvas)
    assert canvas.full_paints == before, "nor between them: six short drags, 150 pixels in all"
    margin_x, _ = canvas._pan_cache["margin"]
    drag = Drag(window, "right").press()                 # the one that takes the margin past its half
    drag.to(margin_x // 2, 0)
    assert canvas.full_paints == before
    drag.release()
    settle(canvas)
    assert canvas.full_paints == before + 1
    drag = Drag(window, "right").press()                 # and the next one has a fresh margin
    drag.to(-margin_x + 30, 0)
    assert canvas.full_paints == before + 1
    drag.release()
    settle(canvas)


def test_moving_the_mouse_between_drags_keeps_the_picture(window):
    canvas = load(window, WOVEN, mode="move")
    drag = Drag(window, "right").press()
    drag.to(50, 30)
    drag.release()
    settle(canvas)
    assert canvas._pan_cache is not None
    before = canvas.full_paints
    for i in range(8):                                   # the mouse goes back for the next drag
        mouse(canvas, QEvent.MouseMove, QPoint(600 - 20 * i, 500 - 15 * i), Qt.NoButton, Qt.NoButton)
        APP.processEvents()
    if canvas._pan_cache is not None:
        assert canvas.full_paints == before


def test_the_hand_tool_has_the_picture_ready_for_its_first_drag(window):
    canvas = load(window, WOVEN, mode="move")
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    expected = full_paint_at(canvas, (start[0] - 120, start[1] + 64))
    canvas.toggle_pan_mode()
    pump(60)
    assert canvas._pan_cache is not None
    before = canvas.full_paints
    drag = Drag(window, "hand").press()
    drag.to(-30, 10)
    drag.to(-120, 64)
    assert canvas.full_paints == before
    assert_same_picture(pixels(canvas), expected, "hand tool")
    drag.release()
    settle(canvas)
    canvas.toggle_pan_mode()
    pump(40)
    assert canvas._pan_cache is None, "putting the hand down paints the canvas as before"
    assert canvas.render_buffer.width() == canvas.width() * 2


def test_the_wider_picture_is_given_up_after_the_drag(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(50, 30)
    assert canvas.render_buffer.width() > canvas.width() * 2
    drag.release()
    settle(canvas)
    canvas.update()                                      # the next change to the canvas
    pump(40)
    assert canvas._pan_cache is None
    assert (canvas.render_buffer.width(), canvas.render_buffer.height()) == (canvas.width() * 2, canvas.height() * 2)


def test_memory_for_the_wider_picture_is_capped(window, monkeypatch):
    canvas = load(window, WOVEN)
    canvas_bytes = canvas.width() * canvas.height() * 4 * 4
    assert canvas._pan_margin() == (0, 0), "no margin outside a drag"
    canvas._pan_settling = True
    try:
        assert canvas._pan_margin() == (canvas.width() // 2, canvas.height() // 2)
        monkeypatch.setattr(StrandDrawingCanvas, "PAN_CACHE_MAX_BYTES", canvas_bytes * 2)
        margin_x, margin_y = canvas._pan_margin()
        assert 0 < margin_x < canvas.width() // 2
        assert (canvas.width() + 2 * margin_x) * (canvas.height() + 2 * margin_y) * 16 <= canvas_bytes * 2
        monkeypatch.setattr(StrandDrawingCanvas, "PAN_CACHE_MAX_BYTES", canvas_bytes)
        assert canvas._pan_margin() == (0, 0)
    finally:
        canvas._pan_settling = False


def test_with_no_room_for_a_margin_a_drag_is_painted_as_before(window, monkeypatch):
    canvas = load(window, WOVEN)
    monkeypatch.setattr(StrandDrawingCanvas, "PAN_CACHE_MAX_BYTES", 1024)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    expected = full_paint_at(canvas, (start[0] + 80, start[1] - 35))
    drag = Drag(window, "right").press()
    before = canvas.full_paints
    drag.to(30, -10)
    drag.to(80, -35)
    assert canvas.full_paints == before + 2
    assert canvas._pan_cache is None
    assert_same_picture(pixels(canvas), expected, "no margin")
    drag.release()
    assert not canvas._pan_settle_timer.isActive()


# ----------------------------------------------------------------------------
# Anything that asks for a redraw is seen at once
# ----------------------------------------------------------------------------

def test_an_edit_during_a_drag_is_seen(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(40, 25)
    before_edit = pixels(canvas)
    before = canvas.full_paints
    try:
        hide_all(canvas, True)
        canvas.update()
        APP.processEvents()
        assert canvas.full_paints == before + 1
        assert differs(before_edit, pixels(canvas)), "the edit is on the canvas"
        drag.to(90, -30)                                # and the drag goes on, moving the new picture
        assert canvas.full_paints == before + 1
        hide_all(canvas, False)
        canvas.update()
        APP.processEvents()
        assert canvas.full_paints == before + 2
        drag.to(130, 44)
        shown = pixels(canvas)
        pan = (canvas.pan_offset_x, canvas.pan_offset_y)
        drag.release()
        settle(canvas)
        assert_same_picture(shown, full_paint_at(canvas, pan), "edited during the drag")
    finally:
        hide_all(canvas, False)
        canvas.update()


def test_repaint_is_a_redraw_too(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(40, 25)
    before = canvas.full_paints
    canvas.repaint()
    assert canvas.full_paints == before + 1
    drag.release()
    settle(canvas)


def test_an_edit_between_drags_is_not_painted_over_by_the_old_picture(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(50, 30)
    drag.release()
    settle(canvas)
    assert canvas._pan_cache is not None
    canvas.toggle_shadow()                               # asks for a redraw itself
    canvas.update()
    pump(40)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    expected = full_paint_at(canvas, (start[0] + 31, start[1] + 12))
    drag = Drag(window, "right").press()
    drag.to(31, 12)
    assert_same_picture(pixels(canvas), expected, "shadows switched off between drags")
    drag.release()
    settle(canvas)


def test_a_redraw_asked_for_in_the_middle_of_a_paint_is_not_lost(window):
    canvas = load(window, WOVEN)
    real = canvas.draw_grid
    asked = []

    def grid_that_asks(painter):
        if not asked:
            asked.append(1)
            canvas.update()                              # as a strand that finds its state stale does
        return real(painter)

    drag = Drag(window, "right").press()
    canvas.draw_grid = grid_that_asks
    try:
        before = canvas.full_paints
        drag.to(40, 25)                                  # this paint is asked to be done again
        assert asked
        assert canvas._pan_cache is None                 # so its picture is not kept
        pump(40)
        assert canvas.full_paints == before + 2
        assert canvas._pan_cache is not None             # the paint that followed stands
        drag.to(60, 10)
        assert canvas.full_paints == before + 2
    finally:
        del canvas.draw_grid
        drag.release()
        settle(canvas)


def test_a_zoom_during_a_drag(window):
    canvas = load(window, KNOT)
    drag = Drag(window, "middle").press()
    drag.to(40, 25)
    before = canvas.full_paints
    wheel = QWheelEvent(QPointF(400, 300), canvas.mapToGlobal(QPoint(400, 300)), QPoint(0, 0), QPoint(0, 120),
                        Qt.MiddleButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(canvas, wheel)
    APP.processEvents()
    zoomed = canvas.zoom_factor
    if zoomed == 1.0:                                    # the wheel does not zoom here: zoom as the buttons do
        canvas.zoom_factor = zoomed = 1.5
        canvas.update()
        APP.processEvents()
    assert canvas.full_paints > before
    drag.to(75, -40)
    shown = pixels(canvas)
    pan = (canvas.pan_offset_x, canvas.pan_offset_y)
    drag.release()
    settle(canvas)
    assert canvas.zoom_factor == zoomed
    assert_same_picture(shown, full_paint_at(canvas, pan), "zoomed during the drag")


def test_a_resize_during_a_drag(window):
    canvas = load(window, WOVEN)
    size = window.size()
    drag = Drag(window, "right").press()
    drag.to(40, 25)
    try:
        window.resize(size.width() + 90, size.height() + 60)
        pump(80)
        assert canvas._pan_cache is None or canvas._pan_cache["size"] == (canvas.width(), canvas.height())
        drag.to(75, -40)
        shown = pixels(canvas)
        pan = (canvas.pan_offset_x, canvas.pan_offset_y)
        drag.release()
        settle(canvas)
        assert_same_picture(shown, full_paint_at(canvas, pan), "resized during the drag")
    finally:
        release_all(canvas)
        window.resize(size)
        pump(80)


def test_a_zoom_nobody_announced_is_still_seen(window):
    canvas = load(window, KNOT)
    drag = Drag(window, "right").press()
    drag.to(40, 25)
    before = canvas.full_paints
    canvas.zoom_factor = 1.5                             # set, and no update() after it
    QWidget.update(canvas)
    APP.processEvents()
    assert canvas.full_paints == before + 1, "a picture drawn at another zoom is not moved"
    assert canvas._pan_cache["zoom"] == 1.5
    shown = pixels(canvas)
    pan = (canvas.pan_offset_x, canvas.pan_offset_y)
    drag.release()
    settle(canvas)
    assert_same_picture(shown, full_paint_at(canvas, pan), "zoom set behind the canvas's back")


def test_a_resize_nobody_announced_is_still_seen(window):
    canvas = load(window, WOVEN)
    size = window.size()
    drag = Drag(window, "right").press()
    drag.to(40, 25)
    before = canvas.full_paints
    was = (canvas.width(), canvas.height())
    canvas._picture_changed = lambda: None               # whatever a resize asks for goes unheard
    try:
        window.resize(size.width() + 90, size.height() + 60)
        pump(80)
        assert (canvas.width(), canvas.height()) != was
        assert canvas.full_paints > before, "a picture drawn for another canvas size is not moved"
        assert canvas._pan_cache["size"] == (canvas.width(), canvas.height())
    finally:
        del canvas._picture_changed
        release_all(canvas)
        window.resize(size)
        pump(80)
        canvas.update()


def test_another_file_between_drags(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(50, 30)
    drag.release()
    settle(canvas)
    load(window, KNOT)
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    expected = full_paint_at(canvas, (start[0] - 25, start[1] + 18))
    drag = Drag(window, "right").press()
    drag.to(-25, 18)
    assert_same_picture(pixels(canvas), expected, "another file")
    drag.release()
    settle(canvas)


# ----------------------------------------------------------------------------
# Outside a drag, and where a picture cannot be moved, nothing has changed
# ----------------------------------------------------------------------------

def test_outside_a_drag_every_paint_is_a_full_one(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(50, 30)
    drag.release()
    settle(canvas)
    assert canvas._pan_cache is not None
    shown = pixels(canvas)                               # a paint Qt asks for: nothing called update()
    try:
        hide_all(canvas, True)                           # changed behind the canvas's back
        before = canvas.full_paints
        QWidget.update(canvas)
        APP.processEvents()
        assert canvas.full_paints == before + 1
        assert differs(shown, pixels(canvas)), "the canvas is drawn from the strands, not from the kept picture"
    finally:
        hide_all(canvas, False)
        canvas.update()


def test_the_canvas_is_painted_as_before_when_not_dragged(window):
    canvas = load(window, WOVEN)
    canvas.update()
    pixels(canvas)
    assert canvas._pan_cache is None
    assert canvas._pan_margin() == (0, 0)
    assert (canvas.render_buffer.width(), canvas.render_buffer.height()) == (canvas.width() * 2, canvas.height() * 2)


def test_a_long_way_with_the_hand_tool(window):
    canvas = load(window, WOVEN, mode="move")
    start = (canvas.pan_offset_x, canvas.pan_offset_y)
    drag = Drag(window, "hand").press()
    before = canvas.full_paints
    for step in range(1, 13):
        drag.to(90 * step, -70 * step)                   # three canvases away, a few margins crossed
    assert (canvas.pan_offset_x, canvas.pan_offset_y) == (start[0] + 1080, start[1] - 840)
    assert 2 <= canvas.full_paints - before <= 5, "drawn again only where a margin ran out"
    drag.to(1080 - 320, -840 + 310)                      # and back towards the strands
    shown = pixels(canvas)
    pan = (canvas.pan_offset_x, canvas.pan_offset_y)
    drag.release()
    settle(canvas)
    canvas.toggle_pan_mode()
    assert_same_picture(shown, full_paint_at(canvas, pan), "at the pan limit")


def test_a_view_moved_by_part_of_a_pixel_is_drawn_not_moved(window):
    canvas = load(window, WOVEN)
    drag = Drag(window, "right").press()
    drag.to(40, 25)
    before = canvas.full_paints
    canvas.pan_offset_x += 0.5                           # as a pan limit that falls between pixels does
    QWidget.update(canvas)
    APP.processEvents()
    assert canvas.full_paints == before + 1
    drag.release()
    settle(canvas)


@pytest.mark.parametrize("factor", [1, 3])
def test_other_whole_supersampling(window, factor):
    canvas = load(window, WOVEN)
    canvas.set_supersampling_factor(factor)
    pump(40)
    try:
        check_drag(window, "right", [(14, 9), (-120, 77)], "supersampling %d" % factor)
    finally:
        canvas.set_supersampling_factor(2)


def test_a_supersampling_that_is_not_whole_is_painted_as_before(window):
    canvas = load(window, WOVEN)
    canvas.set_supersampling_factor(1.5)
    pump(40)
    try:
        start = (canvas.pan_offset_x, canvas.pan_offset_y)
        expected = full_paint_at(canvas, (start[0] + 61, start[1] + 22))
        drag = Drag(window, "right").press()
        before = canvas.full_paints
        drag.to(20, 10)
        drag.to(61, 22)
        assert canvas.full_paints == before + 2 and canvas._pan_cache is None
        assert_same_picture(pixels(canvas), expected, "supersampling 1.5")
        drag.release()
    finally:
        canvas.set_supersampling_factor(2)


def test_without_supersampling_a_drag_is_painted_as_before(window):
    canvas = load(window, WOVEN)
    canvas.toggle_supersampling()
    pump(40)
    try:
        assert not canvas.use_supersampling
        start = (canvas.pan_offset_x, canvas.pan_offset_y)
        expected = full_paint_at(canvas, (start[0] + 61, start[1] + 22))
        drag = Drag(window, "right").press()
        before = canvas.full_paints
        drag.to(20, 10)
        drag.to(61, 22)
        assert canvas.full_paints == before + 2 and canvas._pan_cache is None
        assert_same_picture(pixels(canvas), expected, "no supersampling")
        drag.release()
        assert not canvas._pan_settle_timer.isActive()
    finally:
        canvas.toggle_supersampling()


def test_no_wider_picture_while_a_strand_is_moved_or_rotated(window):
    canvas = load(window, WOVEN, mode="move")
    canvas._pan_settling = True
    mode = canvas.current_mode
    try:
        assert canvas._pan_margin() != (0, 0)
        mode.is_moving = True                            # those paints lay canvas-sized layers of their own
        assert canvas._pan_margin() == (0, 0)
        mode.is_moving = False
        window.set_rotate_mode()
        canvas._pan_settling = True
        canvas.current_mode.is_rotating = True
        assert canvas._pan_margin() == (0, 0)
        canvas.current_mode.is_rotating = False
    finally:
        mode.is_moving = False
        canvas._pan_settling = False
        window.set_move_mode()


def test_a_fresh_canvas_takes_update_before_it_is_set_up():
    # QWidget's own setup can ask for a paint before __init__ has run through
    canvas = StrandDrawingCanvas.__new__(StrandDrawingCanvas)
    assert canvas._pan_cache is None and canvas._picture_changes == 0
    StrandDrawingCanvas._picture_changed(canvas)
    assert canvas._picture_changes == 1


# ----------------------------------------------------------------------------
# A display scaled by the system (125%, 150%, 200%)
# ----------------------------------------------------------------------------

SCALED = r"""
import json, os, sys, tempfile
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="oss_test_settings_")
sys.path.insert(0, %(tests)r)
import test_pan_cache as t
win = t.MainWindow(); win.show(); win.resize(1150, 820); t.pump(200)
canvas = win.canvas
canvas.full_paints = 0
lay = canvas._draw_overlays
def counting(painter):
    canvas.full_paints += 1
    return lay(painter)
canvas._draw_overlays = counting
t.load(win, t.WOVEN)
ratio = canvas.devicePixelRatioF()
t.check_drag(win, "right", [(9, 4), (-37, 61), (150, -90)], "display scale %%s" %% ratio)
print("RATIO", ratio)
"""


@pytest.mark.parametrize("scale", ["1.25", "1.5", "2"])
def test_a_scaled_display(scale):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=scale)
    done = subprocess.run([sys.executable, "-c", SCALED % {"tests": str(ROOT / "tests")}],
                          env=env, cwd=str(SRC_DIR), capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    assert "RATIO %s" % float(scale) in done.stdout, done.stdout[-500:]
