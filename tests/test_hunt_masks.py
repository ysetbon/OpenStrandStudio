"""Masks and Edit Mask: a hunt for remaining bugs.

Covers MaskedStrand (mask path, erase boxes, reset, centre points, draw),
MaskMode (picking two strands), Edit Mask in the real window, save/load,
undo/redo, and how a mask follows its strands (moved, widened, styled,
hidden, deleted, renamed).

Tests that pass document behaviour that works. Each test marked
``xfail(strict=True)`` is a reproduced bug: it fails now and passes once the
bug is fixed (the reason names the cause).

With OSS_VISUALS=1 the visual tests also write PNGs to VISUALS_DIR (an
expected/actual pair for the bugs).
"""
import contextlib
import copy
import io
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
TESTS_DIR = Path(__file__).resolve().parent
for folder in (SRC_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import numpy as np
import pytest
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPath

# The real-window fixture (MainWindow on tests/levels/continue_2x2.json)
from test_layer_levels import APP, pump, window  # noqa: F401
from test_mask_edit_modes import drag as edit_drag, press_escape

import shader_utils
import strand_style
from mask_mode import MaskMode
from masked_strand import MaskedStrand
from save_load_manager import load_strands_from_data, serialize_project_state
from strand import Strand

VISUALS = os.environ.get("OSS_VISUALS") == "1"
VISUALS_DIR = Path(os.environ.get(
    "OSS_VISUALS_DIR", os.path.join(tempfile.gettempdir(), "oss_visuals", "masks")))

RED = (220, 60, 60)
BLUE = (60, 90, 220)
SIZE = (400, 300)


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
class Panel:
    def __init__(self):
        self.set_colors = {}
        self.locked_layers = set()
        self.lock_mode = False
        self.layer_buttons = []

    def parent(self):
        return None

    def apply_lock_state(self, locked_layers, lock_mode):
        pass

    def update_layer_buttons_lock_state(self):
        pass

    def simulate_refresh_button_click(self):
        pass

    def refresh(self):
        pass

    def rebuild_layer_buttons(self):
        pass


class Canvas:
    """The bits of the canvas that strands, masks, save/load and undo read."""

    def __init__(self, strands=()):
        self.strands = list(strands)
        self.groups = {}
        self.strand_colors = {}
        self.selected_strand = None
        self.selected_attached_strand = None
        self.selected_strand_index = None
        self.newest_strand = None
        self.shadow_enabled = False
        self.show_control_points = False
        self.strand_width = 46
        self.stroke_color = QColor("black")
        self.stroke_width = 4
        self.max_blur_radius = 29.99
        self.num_steps = 3
        self.shadow_selected_only = False
        self.default_shadow_color = QColor(0, 0, 0, 150)
        self.enable_third_control_point = False
        self.zoom_factor = 1.0
        self.pan_offset_x = 0
        self.pan_offset_y = 0
        self.layer_panel = Panel()
        self.layer_panel.canvas = self

    def update(self):
        pass

    def deselect_strand(self):
        pass

    def clear_strands(self):
        self.strands = []

    def add(self, *strands):
        for s in strands:
            s.canvas = self
            self.strands.append(s)


class LayerState:
    """The layer order and shadow switches the shadow passes read."""

    def __init__(self, strands):
        self.strands = strands

    def getOrder(self):
        return [s.layer_name for s in self.strands]

    def getConnections(self):
        return {}

    def get_shadow_override(self, casting, receiving):
        return None

    def get_shadow_visibility(self, casting, receiving):
        return True

    def get_subtracted_layers(self, casting, receiving):
        return []


def with_shadows(canvas):
    canvas.shadow_enabled = True
    canvas.layer_state_manager = LayerState(canvas.strands)
    return canvas


def make(start, end, name, color=RED, width=46, stroke_width=4):
    s = Strand(QPointF(*start), QPointF(*end), width, QColor(*color), QColor(0, 0, 0),
               stroke_width, int(name.split("_")[0]), name)
    s.control_point1 = QPointF((2 * start[0] + end[0]) / 3, (2 * start[1] + end[1]) / 3)
    s.control_point2 = QPointF((start[0] + 2 * end[0]) / 3, (start[1] + 2 * end[1]) / 3)
    s.control_point_center = QPointF((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    s.closed_connections = [False, False]
    s.update_shape()
    s.update_side_line()
    return s


def crossing(under_x=200, over_end=(360, 150)):
    """Red 1_1 (horizontal, y=150) over blue 2_1 (vertical at under_x), and the
    mask 1_1_2_1 that lifts 1_1 at their crossing."""
    a = make((40, 150), over_end, "1_1", RED)
    b = make((under_x, 20), (under_x, 280), "2_1", BLUE)
    canvas = Canvas()
    mask = MaskedStrand(a, b)
    canvas.add(a, b, mask)
    return canvas, a, b, mask


def box(x0, y0, x1, y1):
    return {"top_left": (x0, y0), "top_right": (x1, y0),
            "bottom_left": (x0, y1), "bottom_right": (x1, y1)}


def raster(path, size=SIZE):
    """Pixels fully covered by path (no antialiasing), as a bool array."""
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing, False)
    painter.fillPath(path, QColor("black"))
    painter.end()
    ptr = image.constBits()
    ptr.setsize(image.byteCount())
    return np.frombuffer(ptr, np.uint8).reshape(size[1], size[0], 4)[..., 3].copy() > 0


def area(path):
    return int(raster(path).sum())


def render(strands, size=SIZE, scale=1.0):
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing, True)
    if scale != 1.0:
        painter.scale(scale, scale)
    for s in strands:
        s.draw(painter)
    painter.end()
    return image


def rgb(image, x, y):
    c = image.pixelColor(x, y)
    return (c.red(), c.green(), c.blue())


def close(a, b, tolerance=30):
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))


def save_png(image, name):
    if VISUALS:
        VISUALS_DIR.mkdir(parents=True, exist_ok=True)
        image.save(str(VISUALS_DIR / name))


def round_trip(canvas):
    """Save the canvas the way the app does (through JSON) and load it into a
    fresh canvas. Returns (strands, new canvas)."""
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    fresh = Canvas()
    loaded = load_strands_from_data(state, fresh)
    return loaded[0], fresh


def masks_of(strands):
    return [s for s in strands if isinstance(s, MaskedStrand)]


def saved_state_with(canvas, rects):
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    entry = next(s for s in state["strands"] if s["type"] == "MaskedStrand")
    entry["deletion_rectangles"] = rects
    return state


# ----------------------------------------------------------------------------
# The mask path and erase boxes
# ----------------------------------------------------------------------------
def test_the_mask_is_the_crossing_and_a_box_over_it_erases_it():
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path())
    shadow = area(mask.get_masked_shadow_path())
    assert 46 * 46 <= full <= 46 * 60  # the over strand's fill across the under strand
    mask.deletion_rectangles.append(box(160, 110, 240, 190))
    assert area(mask.get_mask_path()) == 0
    assert area(mask.get_mask_path_stroke()) == 0
    # The shadow piece is wider (blur margin): the box takes out its middle
    assert area(mask.get_masked_shadow_path()) < shadow - 80 * 80 + 100


def test_half_a_box_erases_half_the_crossing():
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path())
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    assert abs(area(mask.get_mask_path()) - full / 2) < full * 0.05


@pytest.mark.parametrize("rect", [
    box(170, 120, 170, 180),          # zero width
    box(170, 150, 230, 150),          # zero height
    box(0, 0, 0, 0),                  # a click, not a drag
    box(5, 5, 15, 15),                # far from the crossing
], ids=["zero-width", "zero-height", "point", "far-away"])
def test_degenerate_or_distant_boxes_erase_nothing(rect):
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path())
    mask.deletion_rectangles.append(rect)
    assert area(mask.get_mask_path()) == full


def test_a_box_drawn_from_the_bottom_right_erases_like_any_other():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(240, 190, 160, 110))  # corners reversed
    assert area(mask.get_mask_path()) == 0


def test_the_documented_box_formats_are_all_understood_by_the_mask_path():
    # get_mask_path reads corner boxes and x/y/width/height boxes
    canvas, a, b, mask = crossing()
    for rect in (box(160, 110, 240, 190),
                 {"x": 160, "y": 110, "width": 80, "height": 80}):
        mask.deletion_rectangles = [rect]
        assert area(mask.get_mask_path()) == 0, rect


def test_many_boxes_stay_fast():
    import time
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles = [box(10 + i * 0.1, 10, 11 + i * 0.1, 11) for i in range(500)]
    started = time.perf_counter()
    mask.get_mask_path()
    render([a, b, mask])
    assert time.perf_counter() - started < 2.0


def test_reset_mask_clears_the_boxes_and_brings_the_crossing_back():
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path())
    mask.deletion_rectangles.append(box(160, 110, 240, 190))
    mask.reset_mask()
    assert mask.deletion_rectangles == []
    assert area(mask.get_mask_path()) == full


def test_strands_that_stop_crossing_keep_their_boxes_for_when_they_cross_again():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    half = area(mask.get_mask_path())
    b.start, b.end = QPointF(395, 20), QPointF(395, 280)
    b.control_point1, b.control_point2 = QPointF(395, 100), QPointF(395, 200)
    b.control_point_center = QPointF(395, 150)
    b.update_shape()
    assert mask.get_mask_path().isEmpty()
    mask.update_mask_path()
    image = render([a, b, mask])  # nothing to paint, nothing breaks
    assert len(mask.deletion_rectangles) == 1
    assert close(rgb(image, 395, 60), BLUE)
    b.start, b.end = QPointF(200, 20), QPointF(200, 280)
    b.control_point1, b.control_point2 = QPointF(200, 100), QPointF(200, 200)
    b.control_point_center = QPointF(200, 150)
    b.update_shape()
    assert area(mask.get_mask_path()) == half


def test_the_mask_follows_a_wider_strand():
    canvas, a, b, mask = crossing()
    before = area(mask.get_mask_path())
    a.width = 80
    a.update_shape()
    assert area(mask.get_mask_path()) > before * 1.5


@pytest.mark.parametrize("shape", ["angled", "rounded", "pointed", "notched", "concave"])
def test_the_mask_stays_inside_a_styled_end(shape):
    a = make((40, 150), (260, 150), "1_1", RED)
    b = make((245, 20), (245, 280), "2_1", BLUE)
    canvas = Canvas()
    mask = MaskedStrand(a, b)
    canvas.add(a, b, mask)
    a.set_end_style(1, {"shape": shape, "depth": 0.8})
    fill = raster(mask.get_mask_path())
    stroke = raster(mask.get_mask_path_stroke())
    assert fill.sum() > 300
    assert (fill & ~raster(a.get_footprint_path(inner=True))).sum() == 0
    assert (stroke & ~raster(a.get_footprint_path())).sum() == 0
    assert not mask.get_masked_shadow_path().isEmpty()


def test_an_erased_box_rides_along_when_the_under_strand_moves():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))  # left half erased
    half = area(mask.get_mask_path())
    anchors = mask.capture_box_anchors()
    for step in range(1, 11):
        x = 200 + 6 * step
        b.start, b.end = QPointF(x, 20), QPointF(x, 280)
        b.control_point1, b.control_point2 = QPointF(x, 100), QPointF(x, 200)
        b.control_point_center = QPointF(x, 150)
        b.update_shape()
        mask.carry_boxes(anchors, refresh_center=False)
    left, right = mask.deletion_rectangles[0]["top_left"][0], mask.deletion_rectangles[0]["top_right"][0]
    assert abs(left - 220) < 1 and abs(right - 260) < 1
    assert abs(area(mask.get_mask_path()) - half) < 0.05 * half


# ----------------------------------------------------------------------------
# Drawing: colour, bevel, hidden, shadow
# ----------------------------------------------------------------------------
def test_the_mask_paints_its_top_strand_colour_and_follows_it():
    canvas, a, b, mask = crossing()
    image = render([a, b, mask])
    assert close(rgb(image, 200, 150), RED)
    a.color = QColor(30, 160, 60)
    image = render([a, b, mask])
    assert close(rgb(image, 200, 150), (30, 160, 60))


def test_a_hidden_mask_paints_nothing():
    canvas, a, b, mask = crossing()
    mask.is_hidden = True
    image = render([a, b, mask])
    assert close(rgb(image, 200, 150), BLUE)


def test_an_erased_mask_shows_the_under_strand_through_the_hole():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    image = render([a, b, mask])
    assert close(rgb(image, 190, 150), BLUE)
    assert close(rgb(image, 210, 150), RED)


def test_the_mask_bevel_follows_the_top_strand_and_its_own_style():
    canvas, a, b, mask = crossing()
    canvas.strand_style_enabled = True
    canvas.default_strand_style = strand_style.factory_default()
    a.strand_style = strand_style.preset_style("tube")
    assert strand_style.effective_style(mask)["preset"] == "tube"
    mask.strand_style = strand_style.preset_style("soft")
    assert strand_style.effective_style(mask)["preset"] == "soft"
    image = render([a, b, mask])
    assert image.pixelColor(200, 150) != image.pixelColor(200, 129)  # shaded, not flat


def test_mask_fields_survive_save_and_load():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    mask.hide_shadow = True
    mask.shadow_only = True
    mask.is_hidden = True
    mask.strand_style = strand_style.preset_style("soft")
    expected = area(mask.get_mask_path())
    strands, fresh = round_trip(canvas)
    (loaded,) = masks_of(strands)
    assert loaded.first_selected_strand.layer_name == "1_1"
    assert loaded.second_selected_strand.layer_name == "2_1"
    assert loaded.hide_shadow and loaded.shadow_only and loaded.is_hidden
    assert loaded.strand_style == mask.strand_style
    assert area(loaded.get_mask_path()) == expected


def test_a_saved_mask_whose_strand_is_missing_is_dropped_quietly():
    canvas, a, b, mask = crossing()
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    state["strands"] = [s for s in state["strands"] if s["layer_name"] != "2_1"]
    for i, s in enumerate(state["strands"]):
        s["index"] = i
    strands = load_strands_from_data(state, Canvas())[0]
    assert [s.layer_name for s in strands] == ["1_1"]


def test_undo_and_redo_step_through_erases_and_a_reset(tmp_path):
    from undo_redo_manager import UndoRedoManager
    canvas, a, b, mask = crossing()
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))

    def save(action):
        manager._last_save_time = 0
        manager.save_state(action=action, source="test")

    def live():
        return masks_of(canvas.strands)[0]

    save("init")
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    save("erase")
    mask.deletion_rectangles.append(box(200, 110, 240, 190))
    save("erase")
    live().reset_mask()
    save("reset")
    assert manager.current_step == 4
    with contextlib.redirect_stdout(io.StringIO()):
        manager.undo()
        assert len(live().deletion_rectangles) == 2 and live().get_mask_path().isEmpty()
        manager.undo()
        assert len(live().deletion_rectangles) == 1
        manager.undo()
        assert live().deletion_rectangles == []
        manager.redo()
        manager.redo()
        assert len(live().deletion_rectangles) == 2
    assert live().first_selected_strand is canvas.strands[0]


@pytest.mark.parametrize("change", ["strand_style", "hide_shadow", "shadow_only", "is_hidden", "box"])
def test_a_change_to_nothing_but_the_mask_is_an_undo_step(tmp_path, change):
    from undo_redo_manager import UndoRedoManager
    canvas, a, b, mask = crossing()
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))
    manager._last_save_time = 0
    manager.save_state(action="init", source="test")
    if change == "strand_style":
        mask.strand_style = strand_style.preset_style("soft")
    elif change == "box":
        mask.deletion_rectangles.append(box(160, 110, 200, 190))
    else:
        setattr(mask, change, True)
    assert not manager._would_be_identical_save()


@pytest.mark.parametrize("flag", ["hide_shadow", "shadow_only"])
def test_a_shadow_switch_on_a_canvas_without_masks_is_an_undo_step(tmp_path, flag):
    """Hide Shadow and Shadow Only were never compared. A canvas with a mask
    hid that (its centre always read as changed); one without a mask lost
    the undo step."""
    from undo_redo_manager import UndoRedoManager
    canvas, a, b, mask = crossing()
    canvas.strands.remove(mask)
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))
    manager._last_save_time = 0
    manager.save_state(action="init", source="test")
    assert manager._would_be_identical_save()
    setattr(a, flag, True)
    assert not manager._would_be_identical_save()
    manager._last_save_time = 0
    manager.save_state(action=flag, source="test")
    assert manager.current_step == 2


def test_saving_an_unchanged_canvas_with_a_mask_adds_no_undo_step(tmp_path):
    from undo_redo_manager import UndoRedoManager
    canvas, a, b, mask = crossing()
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))
    for _ in range(3):
        manager._last_save_time = 0
        manager.save_state(action="noop", source="test")
    assert manager.current_step == 1


def test_a_mask_centred_on_the_origin_is_not_seen_as_changed(tmp_path):
    """QPointF(0, 0) is falsy in PyQt: the comparison fell back to the base
    centre and found a difference on every save."""
    from undo_redo_manager import UndoRedoManager
    canvas, a, b, mask = crossing()
    mask.calculate_center_point()
    mask.edited_center_point = QPointF(0, 0)
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))
    for _ in range(3):
        manager._last_save_time = 0
        manager.save_state(action="noop", source="test")
    assert manager.current_step == 1


def test_saving_an_unchanged_canvas_without_a_mask_adds_no_undo_step(tmp_path):
    from undo_redo_manager import UndoRedoManager
    canvas, a, b, mask = crossing()
    canvas.strands.remove(mask)
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))
    for _ in range(3):
        manager._last_save_time = 0
        manager.save_state(action="noop", source="test")
    assert manager.current_step == 1


# ----------------------------------------------------------------------------
# Mask mode (picking two strands)
# ----------------------------------------------------------------------------
def test_mask_mode_never_masks_a_strand_with_itself():
    canvas, a, b, mask = crossing()
    canvas.setCursor = lambda *args: None
    mode = MaskMode(canvas, None)
    made = []
    mode.mask_created.connect(lambda s1, s2: made.append((s1, s2)))
    mode.handle_strand_selection(a)
    mode.handle_strand_selection(a)
    assert made == [] and mode.selected_strands == [a]


# ----------------------------------------------------------------------------
# Bugs: persistence and erase boxes
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("rect", [
    {"x": 160, "y": 110, "width": 40, "height": 80},
    {"top_left": [160, 110], "bottom_right": [200, 190]},
], ids=["x-y-width-height", "two-corners"])
def test_loading_a_box_in_another_documented_format(rect):
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path())
    strands = load_strands_from_data(saved_state_with(canvas, [rect]), Canvas())[0]
    (loaded,) = masks_of(strands)
    assert abs(area(loaded.get_mask_path()) - full / 2) < full * 0.05


def test_add_deletion_rectangle_erases():
    canvas, a, b, mask = crossing()
    mask.add_deletion_rectangle({"x": 160, "y": 110, "width": 80, "height": 80})
    assert area(mask.get_mask_path()) == 0


def test_a_two_corner_box_erases_its_rectangle():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles = [{"top_left": (160, 110), "bottom_right": (240, 190)}]
    assert area(mask.get_mask_path()) == 0


def test_a_box_with_a_nan_corner_is_ignored():
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path())
    mask.deletion_rectangles = [box(float("nan"), 120, 230, 180)]
    damaged = area(mask.get_mask_path())
    if VISUALS:
        save_png(render([a, b, mask]), "bug_nan_box_actual.png")
        mask.deletion_rectangles = []
        save_png(render([a, b, mask]), "bug_nan_box_expected.png")
    assert damaged == full


TWO_CORNERS = {"top_left": (160, 110), "bottom_right": (240, 190)}
X_Y_W_H = {"x": 160, "y": 110, "width": 80, "height": 80}


@pytest.mark.parametrize("rect", [TWO_CORNERS, X_Y_W_H], ids=["two-corners", "x-y-width-height"])
def test_the_outline_path_reads_every_box_format(rect):
    """get_mask_path_stroke has its own copy of the box loop: a two-corner
    box erased nothing from the mask's outline."""
    canvas, a, b, mask = crossing()
    assert area(mask.get_mask_path_stroke()) > 0
    mask.deletion_rectangles = [copy.deepcopy(rect)]
    assert area(mask.get_mask_path_stroke()) == 0


def test_the_outline_path_ignores_a_box_with_a_nan_corner():
    canvas, a, b, mask = crossing()
    full = area(mask.get_mask_path_stroke())
    mask.deletion_rectangles = [box(float("nan"), 120, 230, 180)]
    assert area(mask.get_mask_path_stroke()) == full


@pytest.mark.parametrize("rect", [box(160, 110, 240, 190), TWO_CORNERS, X_Y_W_H],
                         ids=["four-corners", "two-corners", "x-y-width-height"])
def test_the_shadow_is_erased_where_the_mask_is_for_every_box_format(rect):
    """The mask's shadow is cut by the same boxes as the mask itself."""
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles = [copy.deepcopy(rect)]
    whole = QPainterPath()
    whole.addRect(QRectF(160, 110, 80, 80))
    assert (raster(shader_utils._erased_area(mask)) == raster(whole)).all()


def test_the_shadows_erased_area_ignores_a_box_with_a_nan_corner():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles = [{"top_left": (160, 110), "top_right": (float("nan"), 110),
                                 "bottom_left": (160, 190), "bottom_right": (240, 190)}]
    assert shader_utils._erased_area(mask).isEmpty()


@pytest.mark.parametrize("rect", [TWO_CORNERS, X_Y_W_H], ids=["two-corners", "x-y-width-height"])
def test_a_loaded_box_always_has_its_four_corners(rect):
    """Move Group, Rotate Group and the shadow read the four corners."""
    canvas, a, b, mask = crossing()
    strands = load_strands_from_data(saved_state_with(canvas, [copy.deepcopy(rect)]), Canvas())[0]
    (loaded,) = masks_of(strands)
    (got,) = loaded.deletion_rectangles
    corners = [tuple(got[key]) for key in ("top_left", "top_right", "bottom_right", "bottom_left")]
    assert corners == [(160, 110), (240, 110), (240, 190), (160, 190)]


@pytest.mark.parametrize("rect", [TWO_CORNERS, X_Y_W_H], ids=["two-corners", "x-y-width-height"])
def test_a_single_mask_entry_is_read_with_four_corner_boxes_too(rect):
    """deserialize_strand reads a mask entry on its own (the project loader
    does not use it for masks, but it must not disagree with it)."""
    from save_load_manager import deserialize_strand
    canvas, a, b, mask = crossing()
    state = saved_state_with(canvas, [copy.deepcopy(rect)])
    entry = next(s for s in state["strands"] if s["type"] == "MaskedStrand")
    loaded = deserialize_strand(entry, Canvas(), strand_dict={"1_1": a, "2_1": b})
    (got,) = loaded.deletion_rectangles
    assert box_corners(got) == [(160, 110), (240, 110), (240, 190), (160, 190)]
    assert got is not entry["deletion_rectangles"][0]
    assert set(got) >= {"top_left", "top_right", "bottom_left", "bottom_right"}


def test_a_loaded_box_that_cannot_be_read_is_dropped():
    canvas, a, b, mask = crossing()
    good = box(160, 110, 200, 190)
    damaged = [{"top_left": [160, 110]}, {"x": 1, "y": 2, "width": "wide", "height": 3}, "box", None]
    state = saved_state_with(canvas, [damaged[0], copy.deepcopy(good), *damaged[1:]])
    (loaded,) = masks_of(load_strands_from_data(state, Canvas())[0])
    assert len(loaded.deletion_rectangles) == 1
    assert box_corners(loaded.deletion_rectangles[0]) == box_corners(good)


def test_loading_leaves_the_saved_state_as_it_was():
    canvas, a, b, mask = crossing()
    state = saved_state_with(canvas, [copy.deepcopy(TWO_CORNERS), copy.deepcopy(X_Y_W_H)])
    before = copy.deepcopy(state)
    load_strands_from_data(state, Canvas())
    assert state == before


def box_corners(rect):
    """tl, tr, br, bl of a box in any documented format (worked out here, so
    the test does not lean on the code it checks)."""
    if "top_left" in rect:
        tl, br = tuple(rect["top_left"]), tuple(rect["bottom_right"])
        tr = tuple(rect.get("top_right", (br[0], tl[1])))
        bl = tuple(rect.get("bottom_left", (tl[0], br[1])))
        return [tl, tr, br, bl]
    x, y, w, h = rect["x"], rect["y"], rect["width"], rect["height"]
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


@pytest.mark.parametrize("rect", [box(160, 110, 240, 190), TWO_CORNERS, X_Y_W_H],
                         ids=["four-corners", "two-corners", "x-y-width-height"])
def test_moving_a_mask_moves_a_box_of_any_format_by_the_same_amount(rect):
    """update(new centre) read four named corners only: the other formats
    raised KeyError the first time their mask was moved."""
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles = [copy.deepcopy(rect)]
    mask.calculate_center_point()
    base = QPointF(mask.base_center_point)
    before = box_corners(rect)
    mask.update(QPointF(base.x() + 30, base.y() - 20))
    moved = mask.deletion_rectangles[0]
    assert box_corners(moved) == [(x + 30, y - 20) for x, y in before]
    if "x" in rect:  # the box's own numbers follow too, not only the corners added to it
        assert (moved["x"], moved["y"], moved["width"], moved["height"]) == (190, 90, 80, 80)


def test_moving_a_mask_leaves_an_unreadable_box_as_it_is():
    canvas, a, b, mask = crossing()
    damaged = box(float("nan"), 120, 230, 180)
    mask.deletion_rectangles = [damaged, box(170, 110, 200, 190)]
    mask.calculate_center_point()
    base = QPointF(mask.base_center_point)
    mask.update(QPointF(base.x() + 10, base.y()))
    assert mask.deletion_rectangles[1]["top_left"] == (180, 110)
    assert math.isnan(mask.deletion_rectangles[0]["top_left"][0])


def test_update_without_movement_leaves_the_boxes_alone():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(170, 110, 200, 190))
    mask.calculate_center_point()
    before = copy.deepcopy(mask.deletion_rectangles)
    expected = render([a, b, mask])
    mask.update(None)
    actual = render([a, b, mask])
    save_png(expected, "bug_update_drift_expected.png")
    save_png(actual, "bug_update_drift_actual.png")
    assert mask.deletion_rectangles == before


def test_moving_a_mask_to_the_origin_moves_its_boxes_there():
    """QPointF(0, 0) is a position like any other (it is falsy in PyQt)."""
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(170, 110, 200, 190))
    mask.calculate_center_point()
    base = QPointF(mask.base_center_point)
    mask.update(QPointF(0, 0))
    assert box_corners(mask.deletion_rectangles[0]) == pytest.approx(
        [(x - base.x(), y - base.y()) for x, y in box_corners(box(170, 110, 200, 190))])


def test_a_loaded_mask_keeps_its_own_centre():
    canvas, a, b, mask = crossing(under_x=120)
    mask.deletion_rectangles.append(box(90, 120, 120, 180))
    strands, fresh = round_trip(canvas)
    (loaded,) = masks_of(strands)
    loaded.update_mask_path()
    centre = loaded.base_center_point
    state = serialize_project_state(strands, {}, fresh)
    saved = next(s for s in state["strands"] if s["type"] == "MaskedStrand")["control_point_center"]
    assert math.hypot(centre.x() - 120, centre.y() - 150) < 25
    assert math.hypot(saved["x"] - 120, saved["y"] - 150) < 25


def test_a_loaded_mask_keeps_its_own_centre_through_a_full_update():
    """What the window does after a load: clear the absolute-coordinates flag,
    then force a complete update."""
    canvas, a, b, mask = crossing(under_x=120)
    mask.deletion_rectangles.append(box(90, 120, 120, 180))
    strands, fresh = round_trip(canvas)
    (loaded,) = masks_of(strands)
    loaded.using_absolute_coords = False
    loaded.force_complete_update()
    for centre in (loaded.base_center_point, loaded.edited_center_point):
        assert math.hypot(centre.x() - 120, centre.y() - 150) < 25


def test_a_saved_state_is_a_snapshot_of_the_boxes():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    state = serialize_project_state(canvas.strands, {}, canvas)
    saved = next(s for s in state["strands"] if s["type"] == "MaskedStrand")["deletion_rectangles"]
    mask.deletion_rectangles.append(box(200, 110, 240, 190))
    mask.deletion_rectangles[0]["top_left"] = (0, 0)
    assert len(saved) == 1 and tuple(saved[0]["top_left"]) == (160, 110)


def test_two_loads_of_one_state_do_not_share_boxes():
    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    first = masks_of(load_strands_from_data(state, Canvas())[0])[0]
    second = masks_of(load_strands_from_data(state, Canvas())[0])[0]
    first.deletion_rectangles.append(box(200, 110, 240, 190))
    assert len(second.deletion_rectangles) == 1


# ----------------------------------------------------------------------------
# Bugs: drawing
# ----------------------------------------------------------------------------
def test_shadow_selected_only_holds_when_zoomed(monkeypatch):
    canvas, a, b, mask = crossing()
    with_shadows(canvas)
    canvas.shadow_selected_only = True
    calls = []
    real = shader_utils.draw_mask_lift_shadow
    monkeypatch.setattr(shader_utils, "draw_mask_lift_shadow",
                        lambda *args, **kw: (calls.append(1), real(*args, **kw)))
    counts = {}
    for zoom in (1.0, 1.5):
        canvas.zoom_factor = zoom
        calls.clear()
        image = render([a, b, mask], scale=zoom, size=(600, 450))
        counts[zoom] = len(calls)
        if VISUALS and zoom == 1.5:
            save_png(image, "bug_shadow_selected_only_zoomed_actual.png")
            mask.hide_shadow = True
            save_png(render([a, b, mask], scale=zoom, size=(600, 450)),
                     "bug_shadow_selected_only_zoomed_expected.png")
            mask.hide_shadow = False
    assert counts[1.0] == 0
    assert counts[1.5] == 0


@pytest.mark.parametrize("selected_only, selected, expected", [
    (False, None, 1),      # shadows for every strand: the mask casts its own
    (True, "mask", 1),     # selected only, and the mask is the selected one
    (True, "other", 0),    # selected only, another strand selected
    (True, None, 0),       # selected only, nothing selected
], ids=["all", "mask-selected", "other-selected", "none-selected"])
@pytest.mark.parametrize("zoom", [1.0, 1.5])
def test_a_mask_casts_its_shadow_exactly_when_it_should(monkeypatch, selected_only, selected, expected, zoom):
    """The other half of the zoom fix: one rule for the plain and the zoomed
    draw must still paint the shadow wherever it belongs, not only drop it."""
    canvas, a, b, mask = crossing()
    with_shadows(canvas)
    canvas.shadow_selected_only = selected_only
    canvas.selected_strand = {"mask": mask, "other": a, None: None}[selected]
    canvas.zoom_factor = zoom
    calls = []
    real = shader_utils.draw_mask_lift_shadow
    monkeypatch.setattr(shader_utils, "draw_mask_lift_shadow",
                        lambda *args, **kw: (calls.append(1), real(*args, **kw)))
    render([a, b, mask], scale=zoom, size=(600, 450))
    assert len(calls) == expected


def test_hide_shadow_drops_the_masks_shadow_at_any_zoom(monkeypatch):
    canvas, a, b, mask = crossing()
    with_shadows(canvas)
    mask.hide_shadow = True
    calls = []
    real = shader_utils.draw_mask_lift_shadow
    monkeypatch.setattr(shader_utils, "draw_mask_lift_shadow",
                        lambda *args, **kw: (calls.append(1), real(*args, **kw)))
    for zoom in (1.0, 1.5):
        canvas.zoom_factor = zoom
        render([a, b, mask], scale=zoom, size=(600, 450))
    assert calls == []


@pytest.mark.xfail(strict=True, reason=(
    "OPEN QUESTION (not decided as a bug): hiding the top strand leaves its mask painting a piece of it over the "
    "under strand; MaskedStrand.draw (masked_strand.py:532-559) never looks at its "
    "strands' is_hidden"))
def test_hiding_the_top_strand_hides_its_piece_too():
    canvas, a, b, mask = crossing()
    a.is_hidden = True
    actual = render([a, b, mask])
    expected = render([a, b])
    save_png(expected, "bug_hidden_top_strand_expected.png")
    save_png(actual, "bug_hidden_top_strand_actual.png")
    assert close(rgb(actual, 200, 150), BLUE)


# ----------------------------------------------------------------------------
# Visuals that document working behaviour (only with OSS_VISUALS=1)
# ----------------------------------------------------------------------------
@pytest.mark.skipif(not VISUALS, reason="set OSS_VISUALS=1 to render the pictures")
def test_render_visuals():
    for shape in ("pointed", "rounded", "notched"):
        a = make((40, 150), (260, 150), "1_1", RED)
        b = make((245, 20), (245, 280), "2_1", BLUE)
        canvas = Canvas()
        mask = MaskedStrand(a, b)
        canvas.add(a, b, mask)
        a.set_end_style(1, {"shape": shape, "depth": 0.8})
        save_png(render([a, b, mask]), f"mask_over_{shape}_end.png")

    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 200, 190))
    save_png(render([a, b, mask]), "erased_half_before_move.png")
    anchors = mask.capture_box_anchors()
    for step in range(1, 11):
        x = 200 + 6 * step
        b.start, b.end = QPointF(x, 20), QPointF(x, 280)
        b.control_point1, b.control_point2 = QPointF(x, 100), QPointF(x, 200)
        b.control_point_center = QPointF(x, 150)
        b.update_shape()
        mask.carry_boxes(anchors, refresh_center=False)
    save_png(render([a, b, mask]), "erased_half_after_moving_under_strand_60px.png")

    canvas, a, b, mask = crossing()
    mask.deletion_rectangles.append(box(160, 110, 240, 190))
    a.width = 80
    a.update_shape()
    save_png(render([a, b, mask]), "erased_box_after_widening_top_strand.png")

    a = make((40, 150), (260, 150), "1_1", RED)
    b = make((245, 20), (245, 280), "2_1", BLUE)
    canvas = Canvas()
    mask = MaskedStrand(a, b)
    canvas.add(a, b, mask)
    with_shadows(canvas)
    a.set_end_style(1, {"shape": "pointed", "depth": 0.8})
    save_png(render([a, b, mask]), "mask_lift_shadow_with_pointed_end.png")


# ----------------------------------------------------------------------------
# The real window: Edit Mask, Mask mode, deleting and renaming strands
# ----------------------------------------------------------------------------
def by_name(win):
    return {s.layer_name: s for s in win.canvas.strands}


def first_mask_index(win):
    return next(i for i, s in enumerate(win.canvas.strands) if isinstance(s, MaskedStrand))


def test_deleting_a_strand_removes_every_mask_built_on_it(window):  # noqa: F811
    canvas = window.canvas
    gone = by_name(window)["1_3"]
    assert any(m.first_selected_strand is gone or m.second_selected_strand is gone
               for m in masks_of(canvas.strands))
    with contextlib.redirect_stdout(io.StringIO()):
        canvas.remove_strand(gone)
    pump(100)
    for m in masks_of(canvas.strands):
        assert m.first_selected_strand in canvas.strands and m.second_selected_strand in canvas.strands


def test_an_erase_is_saved_on_leaving_edit_mask_and_undoes(window):  # noqa: F811
    canvas, panel = window.canvas, window.layer_panel
    manager = panel.undo_redo_manager
    manager._last_save_time = 0
    manager.save_state(action="init", source="test")
    index = first_mask_index(window)
    name = canvas.strands[index].layer_name
    panel.request_edit_mask(index)
    edit_drag(canvas, (300, 300), (360, 350))
    press_escape(window)
    assert len(by_name(window)[name].deletion_rectangles) == 1
    manager.undo_button.click()
    pump(200)
    assert by_name(window)[name].deletion_rectangles == []
    manager.redo_button.click()
    pump(200)
    assert len(by_name(window)[name].deletion_rectangles) == 1
    canvas.reset_mask(canvas.strands.index(by_name(window)[name]))
    assert by_name(window)[name].deletion_rectangles == []
    manager.undo_button.click()
    pump(200)
    assert len(by_name(window)[name].deletion_rectangles) == 1


def test_mask_mode_makes_a_mask_from_a_fresh_pair(window):  # noqa: F811
    canvas, panel = window.canvas, window.layer_panel
    existing = masks_of(canvas.strands)[0]
    top, under = existing.second_selected_strand, existing.first_selected_strand  # reversed
    panel.set_layer_tab("masks")
    panel.new_mask_button.click()
    pump()
    canvas.mask_mode.handle_strand_selection(top)
    canvas.mask_mode.handle_strand_selection(under)
    pump(200)
    assert any(m.first_selected_strand is top and m.second_selected_strand is under
               for m in masks_of(canvas.strands))


def test_mask_mode_recovers_after_picking_a_pair_that_already_has_a_mask(window):  # noqa: F811
    canvas, panel = window.canvas, window.layer_panel
    existing = masks_of(canvas.strands)[0]
    top, under = existing.second_selected_strand, existing.first_selected_strand
    panel.set_layer_tab("masks")
    panel.new_mask_button.click()
    pump()
    mode = canvas.mask_mode
    mode.handle_strand_selection(existing.first_selected_strand)
    mode.handle_strand_selection(existing.second_selected_strand)  # already masked
    pump(200)
    mode.handle_strand_selection(top)
    mode.handle_strand_selection(under)
    pump(200)
    assert any(m.first_selected_strand is top and m.second_selected_strand is under
               for m in masks_of(canvas.strands))


def test_undo_during_edit_mask_does_not_orphan_the_edit(window):  # noqa: F811
    canvas, panel = window.canvas, window.layer_panel
    manager = panel.undo_redo_manager
    manager._last_save_time = 0
    manager.save_state(action="init", source="test")
    canvas.strands[0].is_hidden = True
    manager._last_save_time = 0
    manager.save_state(action="hide", source="test")
    index = first_mask_index(window)
    name = canvas.strands[index].layer_name
    panel.request_edit_mask(index)
    edit_drag(canvas, (300, 300), (360, 350))
    if manager.undo_button.isEnabled():
        manager.undo_button.click()
        pump(200)
    edit_drag(canvas, (500, 300), (560, 350))
    if canvas.mask_edit_mode:
        assert canvas.editing_masked_strand in canvas.strands
    press_escape(window)
    assert len(by_name(window)[name].deletion_rectangles) >= 1


def test_undo_and_redo_are_held_during_edit_mask_and_freed_after(window):  # noqa: F811
    """The buttons (and so the Z and X keys, which click them) are off while
    a mask is edited, a direct call does nothing either, and both come back
    when Edit Mask is left."""
    canvas, panel = window.canvas, window.layer_panel
    manager = panel.undo_redo_manager
    manager._last_save_time = 0
    manager.save_state(action="init", source="test")
    # An erase and its undo: now there is a step to undo and one to redo
    panel.request_edit_mask(first_mask_index(window))
    edit_drag(canvas, (300, 300), (360, 350))
    press_escape(window)
    manager.undo_button.click()
    pump(200)
    assert manager.undo_button.isEnabled() and manager.redo_button.isEnabled()
    step, last = manager.current_step, manager.max_step

    panel.request_edit_mask(first_mask_index(window))
    assert canvas.mask_edit_mode
    assert not manager.undo_button.isEnabled() and not manager.redo_button.isEnabled()
    edit_drag(canvas, (300, 300), (360, 350))
    editing = canvas.editing_masked_strand
    strands = list(canvas.strands)
    manager.undo()
    manager.redo()
    pump(200)
    assert (manager.current_step, manager.max_step) == (step, last)
    assert canvas.strands == strands and canvas.editing_masked_strand is editing
    assert len(editing.deletion_rectangles) == 1
    assert not manager.undo_button.isEnabled() and not manager.redo_button.isEnabled()

    press_escape(window)
    assert not canvas.mask_edit_mode
    assert manager.undo_button.isEnabled()
    assert manager.current_step == step + 1  # the erase, saved on leaving


def test_masks_survive_a_reload_after_strands_were_renamed(window):  # noqa: F811
    canvas = window.canvas
    with contextlib.redirect_stdout(io.StringIO()):
        canvas.remove_strand(by_name(window)["4_2"])  # 4_3 keeps its name for now
        pump(100)
        canvas.remove_strand(by_name(window)["1_1"])  # renumbers set 4: 4_3 -> 4_2
        pump(100)
    live = sorted((m.first_selected_strand.layer_name, m.second_selected_strand.layer_name)
                  for m in masks_of(canvas.strands))
    assert ("4_2", "2_2") in live  # the mask once made on 4_3 and 2_2
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    reloaded = masks_of(load_strands_from_data(state, Canvas())[0])
    assert sorted((m.first_selected_strand.layer_name, m.second_selected_strand.layer_name)
                  for m in reloaded) == live
