"""Hunting for bugs in groups: duplicate, move, rotate, rename, delete,
save/load and undo/redo, and how they treat masks, attached strands, end
styles (end_style.py) and Strand Style (strand_style.py).

Runs the real MainWindow offscreen, on the designs in tests/levels and
src/samples, and on a small styled design built here.

Tests marked ``xfail(strict=True)`` reproduce a bug that is still in the
code: they fail now and will pass (and then need their mark removed) once
the bug is fixed.

Set OSS_VISUALS=1 to also write PNGs of the visual cases to
OSS_VISUALS_DIR (default: oss_visuals/groups in the system temp folder).
"""
import contextlib
import io
import copy
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="oss_test_settings_")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
os.chdir(SRC_DIR)  # the app loads icons relative to src

import pytest
from PyQt5.QtCore import QPointF, QTimer, Qt
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QApplication, QDialog, QLineEdit

import end_style
import group_layers
import strand_style
from attached_strand import AttachedStrand
from group_layers import GroupMoveDialog, GroupPanel
from main_window import MainWindow
from masked_strand import MaskedStrand
from save_load_manager import apply_project_state, serialize_project_state
from strand import Strand

APP = QApplication.instance() or QApplication([])
TESTS = Path(__file__).resolve().parent
SAMPLES = TESTS / "levels" / "duplicate_samples"
BOX = SAMPLES / "08_no_levels.json"                 # group "box": sets 1 and 2, two masks
BOX_LEVELS = SAMPLES / "01_box_ground_and_level1.json"
OVERHAND = SAMPLES / "15_overhand_knot.json"         # group with masks carrying erase boxes
CLOSED_KNOT = SRC_DIR / "samples" / "closed_knot.json"

VISUALS = os.environ.get("OSS_VISUALS") == "1"
VISUALS_DIR = Path(os.environ.get("OSS_VISUALS_DIR",
                                  os.path.join(tempfile.gettempdir(), "oss_visuals", "groups")))


# --------------------------------------------------------------------------- helpers

def pump(ms=40):
    done = [False]
    QTimer.singleShot(ms, lambda: done.__setitem__(0, True))
    while not done[0]:
        APP.processEvents()


@contextlib.contextmanager
def quiet():
    """The group code prints a line for nearly everything it does."""
    with contextlib.redirect_stdout(io.StringIO()):
        yield


def open_window(state):
    win = MainWindow()
    with quiet():
        apply_project_state(win.canvas, json.loads(json.dumps(state)))
    win.canvas.selected_strand = None
    return win


def close_window(win):
    win._confirm_close_with_dirty_tabs = lambda *a, **k: True
    win.close()
    win.deleteLater()
    pump(10)


def read_state(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if "states" in data:  # a history file: its current step
        return data["states"][data["current_step"] - 1]["data"]
    return data


@pytest.fixture
def make_window():
    windows = []

    def make(source, show=False):
        state = source if isinstance(source, dict) else read_state(source)
        win = open_window(state)
        if show:
            win.resize(1600, 1000)
            win.show()
            pump(120)
        windows.append(win)
        return win

    yield make
    for win in windows:
        close_window(win)


def panel(win):
    return win.canvas.group_layer_manager.group_panel


def layer(win, name):
    return next(s for s in win.canvas.strands if s.layer_name == name)


def names(win):
    return [s.layer_name for s in win.canvas.strands]


def pt(p):
    return None if p is None else (round(p.x(), 3), round(p.y(), 3))


def corners(mask):
    return [tuple(round(v, 3) for v in rect[key])
            for rect in mask.deletion_rectangles
            for key in ("top_left", "top_right", "bottom_left", "bottom_right")]


def geometry(win):
    """Every point that a move or rotation touches, per layer."""
    out = {}
    for s in win.canvas.strands:
        if isinstance(s, MaskedStrand):
            out[s.layer_name] = ("mask", corners(s))
        else:
            out[s.layer_name] = (pt(s.start), pt(s.end), pt(s.control_point1), pt(s.control_point2),
                                 pt(getattr(s, "control_point_center", None)))
    return out


def duplicate(win, group):
    with quiet():
        panel(win).duplicate_group(group)
    pump(30)


def record_pairs(win, group):
    """Duplicate *group*; return [(original, copy)] as copy_strand_properties saw them."""
    gp = panel(win)
    pairs = []
    original = gp.copy_strand_properties

    def recording(o, n):
        pairs.append((o, n))
        return original(o, n)

    gp.copy_strand_properties = recording
    try:
        duplicate(win, group)
    finally:
        gp.copy_strand_properties = original
    return pairs


def move_with_dialog(win, group, steps):
    """What Move Strands does: the dialog's update_positions for each slider
    step (it emits move_updated to the panel), then OK."""
    gp, canvas = panel(win), win.canvas
    with quiet():
        canvas.groups[group] = gp.resolve_group_data(group)
        dialog = GroupMoveDialog(canvas, group)
        dialog.move_updated.connect(gp.update_group_move)
        for dx, dy in steps:
            dialog.total_dx, dialog.total_dy = dx, dy
            dialog.update_positions()
        gp.finish_group_move(group)
        dialog.deleteLater()


def rotate(win, group, *angles):
    """What Rotate Strands does: begin, rotate absolutely to each angle, finish."""
    gp = panel(win)
    with quiet():
        assert gp.begin_group_rotation(group)
        for angle in angles:
            gp._perform_immediate_group_rotation(group, angle)
        gp.finish_group_rotation(group)


def rotate_point(p, centre, degrees):
    a = math.radians(degrees)
    dx, dy = p[0] - centre[0], p[1] - centre[1]
    return (centre[0] + dx * math.cos(a) - dy * math.sin(a),
            centre[1] + dx * math.sin(a) + dy * math.cos(a))


def close_to(a, b, tol=1e-3):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def undo_manager(win):
    return win.canvas.layer_panel.undo_redo_manager


def save_step(win, action="layer.add"):
    um = undo_manager(win)
    with quiet():
        um._last_save_time = 0
        um.save_state(action=action, source="panel")


def saved_and_reopened(win, make_window):
    state = serialize_project_state(win.canvas.strands, win.group_layer_manager.get_group_data(), win.canvas)
    return make_window(json.loads(json.dumps(state)))


# ------------------------------------------------------------------ visuals (opt-in)

def render(strands, size=(1500, 1050), scale=1.0, offset=(0.0, 0.0), translate=None, boxes=False):
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(*offset)
    painter.scale(scale, scale)
    if translate is not None:
        painter.translate(*translate)
    for strand in strands:
        if getattr(strand, "is_hidden", False):
            continue
        was = strand.is_selected
        strand.is_selected = False
        try:
            strand.draw(painter)
        finally:
            strand.is_selected = was
    if boxes:  # outline each mask's erase boxes in red, so where they sit shows
        from PyQt5.QtGui import QPen, QPolygonF
        painter.setPen(QPen(QColor(220, 0, 0), 3))
        painter.setBrush(Qt.NoBrush)
        for strand in strands:
            for rect in getattr(strand, "deletion_rectangles", None) or []:
                painter.drawPolygon(QPolygonF([QPointF(*rect[k]) for k in
                                               ("top_left", "top_right", "bottom_right", "bottom_left")]))
    painter.end()
    return image


def fit_view(strands, size=(1000, 760), margin=60):
    """scale/offset that fit *strands* (their start, end and control points) in *size*."""
    xs, ys = [], []
    for s in strands:
        for p in (s.start, s.end, getattr(s, "control_point1", None), getattr(s, "control_point2", None)):
            if p is not None:
                xs.append(p.x())
                ys.append(p.y())
    w, h = max(xs) - min(xs) + 2 * margin, max(ys) - min(ys) + 2 * margin
    scale = min(size[0] / w, size[1] / h)
    return dict(size=size, scale=scale,
                offset=(-(min(xs) - margin) * scale, -(min(ys) - margin) * scale))


def save_visual(filename, strands, **kwargs):
    if not VISUALS:
        return None
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    path = VISUALS_DIR / filename
    render(strands, **kwargs).save(str(path))
    return path


# ------------------------------------------------------- a small styled design

class _StubPanel:
    locked_layers = set()
    lock_mode = False
    set_colors = {}


class _StubCanvas:
    def __init__(self):
        self.selected_strand = None
        self.strand_colors = {}
        self.layer_panel = _StubPanel()
        self.shadow_enabled = True
        self.show_control_points = False


def styled_design_state():
    """Two crossing sets in group "g": 1_1 (pointed end, Tube style) with an
    attached 1_2 (notched end), 2_1 (rounded start), and mask 1_1_2_1 with
    its own Strand Style and one erase box."""
    fill1, fill2, stroke = QColor(230, 150, 60), QColor(90, 160, 230), QColor(20, 20, 20)
    s1 = Strand(QPointF(120, 320), QPointF(520, 320), 46, QColor(fill1), QColor(stroke), 4, 1, "1_1")
    s1.control_point1, s1.control_point2 = QPointF(240, 250), QPointF(400, 390)
    s1.control_point_center = QPointF(320, 320)
    s1.closed_connections = [False, False]
    s1.has_circles = [False, True]
    s1.strand_style = strand_style.preset_style("tube")
    s1.set_end_style(0, {"shape": "pointed", "depth": 0.6, "line_color": QColor(200, 0, 0)})
    s1.update_shape()
    s1.update_side_line()

    c1 = AttachedStrand(s1, s1.end, 1)
    c1.layer_name = "1_2"
    c1.closed_connections = [False, False]
    c1.update(QPointF(700, 200))
    c1.set_end_style(1, {"shape": "notched", "depth": 0.5, "tilt": 15})
    s1.attached_strands.append(c1)

    s2 = Strand(QPointF(330, 110), QPointF(330, 540), 46, QColor(fill2), QColor(stroke), 4, 2, "2_1")
    s2.control_point1, s2.control_point2 = QPointF(260, 240), QPointF(400, 420)
    s2.control_point_center = QPointF(330, 325)
    s2.closed_connections = [False, False]
    s2.set_end_style(0, {"shape": "rounded", "depth": 1.0})
    s2.update_shape()
    s2.update_side_line()

    mask = MaskedStrand(s1, s2)
    mask.strand_style = strand_style.preset_style("soft")
    mask.deletion_rectangles = [{"top_left": (300, 290), "top_right": (322, 290),
                                 "bottom_left": (300, 312), "bottom_right": (322, 312)}]
    strands = [s1, c1, s2, mask]
    groups = {"g": {"layers": [s.layer_name for s in strands],
                    "strands": [s.layer_name for s in strands],
                    "main_strands": ["1_1", "2_1"]}}
    with quiet():
        return json.loads(json.dumps(serialize_project_state(strands, groups, _StubCanvas())))


# =========================================================================== bugs

@pytest.mark.parametrize("steps", [[(40, -20)], [(10, 0), (20, 5), (30, 10), (40, -20)]],
                         ids=["one_step", "four_steps"])
def test_move_dialog_moves_mask_erase_boxes_by_exactly_the_group_offset(make_window, steps):
    win = make_window(OVERHAND)
    masks = [s for s in win.canvas.strands if isinstance(s, MaskedStrand)]
    assert masks and all(m.deletion_rectangles for m in masks)
    before = {m.layer_name: corners(m) for m in masks}
    move_with_dialog(win, "overhand_knot", steps)
    dx, dy = steps[-1]
    for m in masks:
        expected = [(x + dx, y + dy) for x, y in before[m.layer_name]]
        assert all(close_to(a, b) for a, b in zip(corners(m), expected)), m.layer_name


def centres(mask):
    return pt(mask.base_center_point), pt(mask.edited_center_point)


@pytest.mark.parametrize("steps", [[(40, -20)], [(10, 0), (20, 5), (30, 10), (40, -20)]],
                         ids=["one_step", "four_steps"])
def test_move_dialog_moves_a_masks_centre_with_the_group(make_window, steps):
    """The centre is what the file stores for a mask (control_point_center)."""
    win = make_window(OVERHAND)
    masks = [s for s in win.canvas.strands if isinstance(s, MaskedStrand)]
    assert masks
    for m in masks:
        m.calculate_center_point()
    before = {m.layer_name: centres(m) for m in masks}
    move_with_dialog(win, "overhand_knot", steps)
    dx, dy = steps[-1]
    for m in masks:
        stored = centres(m)
        m.calculate_center_point()
        fresh = centres(m)
        for kept, true, old in zip(stored, fresh, before[m.layer_name]):
            assert close_to(kept, true, tol=0.05), m.layer_name
            assert close_to(kept, (old[0] + dx, old[1] + dy), tol=0.05), m.layer_name


def test_a_reopened_mask_keeps_the_centre_that_was_saved(make_window):
    win = make_window(OVERHAND)
    for m in win.canvas.strands:
        if isinstance(m, MaskedStrand):
            m.calculate_center_point()
    saved = {m.layer_name: pt(m.edited_center_point)
             for m in win.canvas.strands if isinstance(m, MaskedStrand)}
    again = saved_and_reopened(win, make_window)
    masks = [m for m in again.canvas.strands if isinstance(m, MaskedStrand)]
    assert {m.layer_name for m in masks} == set(saved)
    for m in masks:
        assert close_to(pt(m.edited_center_point), saved[m.layer_name], tol=0.05), m.layer_name
        assert close_to(pt(m.base_center_point), saved[m.layer_name], tol=0.05), m.layer_name


def overhand_with_boxes_as(fmt):
    """The overhand knot with every erase box rewritten in an older file format."""
    state = copy.deepcopy(read_state(OVERHAND))
    expected = {}
    for entry in state["strands"]:
        if entry["type"] != "MaskedStrand":
            continue
        boxes = []
        for rect in entry["deletion_rectangles"]:
            xs = [rect[k][0] for k in ("top_left", "top_right", "bottom_left", "bottom_right")]
            ys = [rect[k][1] for k in ("top_left", "top_right", "bottom_left", "bottom_right")]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            boxes.append({"top_left": [x0, y0], "bottom_right": [x1, y1]} if fmt == "two-corners"
                         else {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
            expected.setdefault(entry["layer_name"], []).extend([(x0, y0), (x1, y0), (x0, y1), (x1, y1)])
        entry["deletion_rectangles"] = boxes
    assert expected
    return state, expected


@pytest.mark.parametrize("fmt", ["two-corners", "x-y-width-height"])
def test_move_dialog_moves_a_box_saved_in_an_older_format(make_window, fmt):
    state, expected = overhand_with_boxes_as(fmt)
    win = make_window(state)
    move_with_dialog(win, "overhand_knot", [(40, -20)])
    for m in (s for s in win.canvas.strands if isinstance(s, MaskedStrand)):
        want = [(x + 40, y - 20) for x, y in expected[m.layer_name]]
        assert all(close_to(a, b) for a, b in zip(corners(m), want)), m.layer_name


@pytest.mark.parametrize("fmt", ["two-corners", "x-y-width-height"])
def test_rotating_a_group_turns_a_box_saved_in_an_older_format(make_window, fmt):
    state, expected = overhand_with_boxes_as(fmt)
    plain = make_window(OVERHAND)
    rotate(plain, "overhand_knot", 90)
    want = {m.layer_name: corners(m) for m in plain.canvas.strands if isinstance(m, MaskedStrand)}
    win = make_window(state)
    rotate(win, "overhand_knot", 90)
    for m in (s for s in win.canvas.strands if isinstance(s, MaskedStrand)):
        assert sorted(corners(m)) == pytest.approx(sorted(want[m.layer_name]), abs=1e-3), m.layer_name


def test_move_dialog_moves_strands_by_exactly_the_group_offset(make_window):
    """The strands themselves (and their control points) do follow exactly."""
    win = make_window(OVERHAND)
    before = geometry(win)
    move_with_dialog(win, "overhand_knot", [(10, 0), (25, -15)])
    after = geometry(win)
    for name, points in before.items():
        if points[0] == "mask":
            continue
        for p, q in zip(points, after[name]):
            if p is not None:
                assert close_to(q, (p[0] + 25, p[1] - 15)), name


def test_move_drift_visual(make_window):
    """expected = the design drawn shifted by the offset; actual = after Move."""
    win = make_window(OVERHAND)
    strands = list(win.canvas.strands)
    view = dict(size=(1100, 800), scale=0.75, offset=(-200, 0), boxes=True)
    save_visual("move_mask_erase_boxes_expected.png", strands, translate=(60, 40), **view)
    move_with_dialog(win, "overhand_knot", [(20, 10), (60, 40)])
    save_visual("move_mask_erase_boxes_actual.png", strands, **view)


def test_duplicated_closed_knot_keeps_its_knot(make_window):
    win = make_window(CLOSED_KNOT)
    gp = panel(win)
    with quiet():
        gp.create_group("knot", list(win.canvas.strands))
    duplicate(win, "knot")
    start = layer(win, "2_1").knot_connections.get("start")
    end = layer(win, "2_4").knot_connections.get("end")
    assert start and start["connected_strand"] is layer(win, "2_4") and start["connected_end"] == "end"
    assert end and end["connected_strand"] is layer(win, "2_1") and end.get("is_closing_strand") is True


def test_duplicated_closed_knot_stays_closed_when_its_end_is_dragged(make_window):
    win = make_window(CLOSED_KNOT)
    with quiet():
        panel(win).create_group("knot", list(win.canvas.strands))
    duplicate(win, "knot")
    first, closing = layer(win, "2_1"), layer(win, "2_4")
    copies = [s for s in win.canvas.strands if s.layer_name.startswith("2_")]
    view = fit_view(copies)
    save_visual("closed_knot_copy_before_drag.png", copies, **view)
    closing.end = QPointF(closing.end.x() + 60, closing.end.y() + 60)
    first.update_shape()
    save_visual("closed_knot_copy_after_drag_actual.png", copies, **view)
    assert pt(closing.end) == pt(first.start)


def test_the_original_closed_knot_stays_closed_when_its_end_is_dragged(make_window):
    """Reference for the test above: the original holds."""
    win = make_window(CLOSED_KNOT)
    first, closing = layer(win, "1_1"), layer(win, "1_4")
    view = fit_view(list(win.canvas.strands))
    closing.end = QPointF(closing.end.x() + 60, closing.end.y() + 60)
    first.update_shape()
    save_visual("closed_knot_original_after_drag_expected.png", list(win.canvas.strands), **view)
    assert pt(closing.end) == pt(first.start)


def test_copy_strand_properties_carries_knot_connections_without_bias_control():
    a = Strand(QPointF(0, 0), QPointF(100, 0), 30, QColor("red"), QColor("black"), 3, 1, "1_1")
    b = Strand(QPointF(100, 0), QPointF(100, 100), 30, QColor("red"), QColor("black"), 3, 1, "1_2")
    a.knot_connections = {"end": {"connected_strand": b, "connected_end": "start", "is_closing_strand": True}}
    b.knot_connections = {"start": {"connected_strand": a, "connected_end": "end", "is_closing_strand": False}}
    assert a.bias_control is None
    a2 = Strand(QPointF(0, 0), QPointF(100, 0), 30, QColor("red"), QColor("black"), 3, 2, "2_1")
    b2 = Strand(QPointF(100, 0), QPointF(100, 100), 30, QColor("red"), QColor("black"), 3, 2, "2_2")
    stub = SimpleNamespace(canvas=None)
    with quiet():
        GroupPanel.copy_strand_properties(stub, a, a2)
        GroupPanel.copy_strand_properties(stub, b, b2)
        GroupPanel.update_knot_connections_for_duplicated_group(stub, {a: a2, b: b2})
    assert a2.knot_connections["end"]["connected_strand"] is b2
    assert a2.knot_connections["end"].get("is_closing_strand") is True
    assert b2.knot_connections["start"]["connected_strand"] is a2


def test_edit_shadows_opens_for_a_group(make_window):
    win = make_window(BOX, show=True)
    gp = panel(win)
    with quiet():
        gp.open_group_shadow_editor("box")
    pump(30)
    dialog = getattr(gp, "_group_shadow_dialog", None)
    try:
        assert dialog is not None
        assert {s.layer_name for s in dialog.group_strands} == set(gp.resolve_group_data("box")["layers"])
    finally:
        if dialog is not None:
            dialog.close()


def test_edit_shadows_opens_once_the_group_cache_is_filled(make_window):
    """What the fix needs: with the resolved data in canvas.groups (as a move or
    rotation leaves it) the editor opens with every layer of the group."""
    win = make_window(BOX, show=True)
    gp = panel(win)
    win.canvas.groups["box"] = gp.resolve_group_data("box")
    with quiet():
        gp.open_group_shadow_editor("box")
    pump(30)
    dialog = gp._group_shadow_dialog
    try:
        assert {s.layer_name for s in dialog.group_strands} == set(names(win))
    finally:
        dialog.close()


def hide_start_circle(win, name):
    lp = win.canvas.layer_panel
    strand = layer(win, name)
    button = lp.layer_buttons[names(win).index(name)]
    with quiet():
        button.toggle_strand_circle_visibility(strand, "start", lp)
    assert strand.has_circles[0] is False and strand.manual_circle_visibility[0] is False
    return strand


def test_duplicate_keeps_a_circle_the_user_hid(make_window):
    win = make_window(BOX, show=True)
    original = hide_start_circle(win, "1_2")
    pairs = dict((o.layer_name, n) for o, n in record_pairs(win, "box"))
    copy = pairs["1_2"]
    save_visual("hidden_circle_original_1_2.png", [layer(win, n) for n in names(win) if n.startswith(("1_", "2_"))],
                scale=2.2, offset=(-2260, -456), size=(820, 760))
    save_visual("hidden_circle_copy_3_2_actual.png", [layer(win, n) for n in names(win) if n.startswith(("3_", "4_"))],
                scale=2.2, offset=(-2260, -456), size=(820, 760))
    assert original.has_circles[0] is False
    assert copy.has_circles[0] is False
    assert getattr(copy, "manual_circle_visibility", None) == [False, None]


def test_duplicate_keeps_a_hidden_circle_through_save_and_load(make_window):
    win = make_window(BOX, show=True)
    hide_start_circle(win, "1_2")
    duplicate(win, "box")
    reopened = saved_and_reopened(win, make_window)
    assert layer(reopened, "1_2").has_circles[0] is False
    assert layer(reopened, "3_2").has_circles[0] is False


# ===================================================================== duplicate

def test_duplicate_twice_gives_numbered_names_and_fresh_sets(make_window):
    win = make_window(BOX)
    duplicate(win, "box")
    duplicate(win, "box")
    duplicate(win, "box(1)")
    gp = panel(win)
    assert sorted(gp.groups) == ["box", "box(1)", "box(2)", "box(3)"]
    layer_names = names(win)
    assert len(layer_names) == len(set(layer_names)) == 48
    sets = {g: {n.split("_")[0] for n in gp.resolve_group_data(g)["layers"] if n.count("_") == 1}
            for g in gp.groups}
    assert sets["box"] == {"1", "2"}
    all_sets = [s for v in sets.values() for s in v]
    assert len(all_sets) == len(set(all_sets)) == 8


def test_duplicate_of_unknown_group_changes_nothing(make_window):
    win = make_window(BOX)
    before = names(win)
    duplicate(win, "no such group")
    assert names(win) == before
    assert sorted(panel(win).groups) == ["box"]


def test_duplicate_reuses_the_lowest_free_number(make_window):
    win = make_window(BOX)
    duplicate(win, "box")
    duplicate(win, "box")
    with quiet():
        panel(win).delete_group("box(1)")
    duplicate(win, "box")
    assert sorted(panel(win).groups) == ["box", "box(1)", "box(2)"]


def test_copies_share_no_mutable_value_with_their_originals(make_window):
    win = make_window(styled_design_state())
    pairs = record_pairs(win, "g")
    assert len(pairs) == 4
    checked = 0
    for original, copy in pairs:
        for name in ("start", "end", "control_point1", "control_point2", "control_point_center",
                     "color", "stroke_color", "side_line_color", "shadow_color", "highlight_color",
                     "has_circles", "closed_connections", "end_styles", "strand_style"):
            a, b = getattr(original, name, None), getattr(copy, name, None)
            if a is None or isinstance(a, (bool, int, float, str)):
                continue
            assert a is not b, f"{original.layer_name}.{name} is shared with {copy.layer_name}"
            checked += 1
        for side in (0, 1):
            sa, sb = original.end_styles[side], copy.end_styles[side]
            if sa is not None:
                assert sa is not sb
                if sa.get("line_color") is not None:
                    assert sa["line_color"] is not sb["line_color"]
    assert checked > 30


def test_copies_carry_end_styles_and_strand_style(make_window):
    win = make_window(styled_design_state())
    pairs = record_pairs(win, "g")
    for original, copy in pairs:
        for side in (0, 1):
            assert end_style.styles_equal(original.end_styles[side], copy.end_styles[side]), copy.layer_name
        assert strand_style.styles_equal(original.strand_style, copy.strand_style), copy.layer_name
    by_name = {o.layer_name: c for o, c in pairs}
    assert by_name["1_1"].get_end_style(0)["shape"] == "pointed"
    assert by_name["1_2"].get_end_style(1)["shape"] == "notched"
    assert by_name["2_1"].get_end_style(0)["shape"] == "rounded"
    assert strand_style.styles_equal(by_name["1_1_2_1"].strand_style, strand_style.preset_style("soft"))


def test_editing_a_copys_styles_leaves_the_original_alone(make_window):
    win = make_window(styled_design_state())
    by_name = {o.layer_name: c for o, c in record_pairs(win, "g")}
    copy = by_name["1_1"]
    copy.end_styles[0]["depth"] = 0.1
    copy.end_styles[0]["line_color"].setRgb(1, 2, 3)
    copy.strand_style["edge"] = 1
    original = layer(win, "1_1")
    assert original.end_styles[0]["depth"] == pytest.approx(0.6)
    assert original.end_styles[0]["line_color"] == QColor(200, 0, 0)
    assert strand_style.styles_equal(original.strand_style, strand_style.preset_style("tube"))


def test_copied_mask_keeps_its_erase_box_and_strand_style(make_window):
    win = make_window(styled_design_state())
    by_name = {o.layer_name: c for o, c in record_pairs(win, "g")}
    mask, copy = layer(win, "1_1_2_1"), by_name["1_1_2_1"]
    assert isinstance(copy, MaskedStrand)
    assert copy.first_selected_strand is by_name["1_1"] and copy.second_selected_strand is by_name["2_1"]
    assert corners(copy) == corners(mask)
    assert copy.deletion_rectangles[0] is not mask.deletion_rectangles[0]
    assert copy.get_mask_path().boundingRect() == mask.get_mask_path().boundingRect()


def test_copied_attached_strand_hangs_on_the_copied_parent(make_window):
    win = make_window(styled_design_state())
    by_name = {o.layer_name: c for o, c in record_pairs(win, "g")}
    child, parent = by_name["1_2"], by_name["1_1"]
    assert isinstance(child, AttachedStrand)
    assert child.parent is parent and child in parent.attached_strands
    assert child not in layer(win, "1_1").attached_strands
    assert pt(child.start) == pt(parent.end)
    assert pt(child.end) == pt(layer(win, "1_2").end)


def test_styled_copy_is_drawn_like_the_original(make_window):
    win = make_window(styled_design_state())
    originals = list(win.canvas.strands)
    duplicate(win, "g")
    copies = [s for s in win.canvas.strands if s not in originals]
    view = dict(size=(800, 650))

    def alone(shown, others):
        # hidden layers cast no shadow; otherwise the copy, stacked above the
        # original, shades it (as it does on the canvas)
        for s in others:
            s.is_hidden = True
        try:
            image = render(shown, **view)
            save_visual(f"styled_group_{'original' if shown is originals else 'copy'}.png", shown, **view)
            return image
        finally:
            for s in others:
                s.is_hidden = False

    assert alone(originals, copies) == alone(copies, originals)


def test_styled_copy_survives_save_and_load(make_window):
    win = make_window(styled_design_state())
    duplicate(win, "g")
    copy_group = next(g for g in panel(win).groups if g != "g")
    reopened = saved_and_reopened(win, make_window)
    gp = panel(reopened)
    assert sorted(gp.groups) == sorted(panel(win).groups)
    assert sorted(gp.resolve_group_data(copy_group)["layers"]) == sorted(panel(win).resolve_group_data(copy_group)["layers"])
    for name in names(win):
        a, b = layer(win, name), layer(reopened, name)
        for side in (0, 1):
            assert end_style.styles_equal(a.end_styles[side], b.end_styles[side]), name
        assert strand_style.styles_equal(a.strand_style, b.strand_style), name


def test_moving_and_rotating_the_copy_leaves_the_original_alone(make_window):
    win = make_window(OVERHAND)
    duplicate(win, "overhand_knot")
    copy_group = "overhand_knot(1)"
    original_names = [n for n in names(win) if n.startswith("1_")]
    before = geometry(win)
    rotate(win, copy_group, 37)
    move_with_dialog(win, copy_group, [(55, -12)])
    after = geometry(win)
    assert {n: after[n] for n in original_names} == {n: before[n] for n in original_names}
    assert all(after[n] != before[n] for n in names(win) if n not in original_names)


def test_duplicate_keeps_the_originals_locked(make_window):
    win = make_window(BOX_LEVELS, show=True)
    lp = win.canvas.layer_panel
    locked = ["1_3", "2_5", "2_4_1_5"]
    lp.apply_lock_state({names(win).index(n) for n in locked}, True)
    duplicate(win, "box")
    pump(50)
    assert sorted(names(win)[i] for i in lp.locked_layers) == sorted(locked)


def test_duplicate_and_delete_group_undo_and_redo(make_window):
    win = make_window(BOX, show=True)
    gp, um = panel(win), undo_manager(win)
    save_step(win)
    duplicate(win, "box")
    um._last_save_time = 0
    with quiet():
        gp.delete_group("box")
    pump(30)
    assert sorted(gp.groups) == ["box(1)"] and len(win.canvas.strands) == 24
    with quiet():
        um.undo()
    pump(60)
    assert sorted(gp.groups) == ["box", "box(1)"] and sorted(win.canvas.groups) == ["box", "box(1)"]
    with quiet():
        um.undo()
    pump(60)
    assert sorted(gp.groups) == ["box"] and len(win.canvas.strands) == 12
    with quiet():
        um.redo()
    pump(60)
    assert sorted(gp.groups) == ["box", "box(1)"] and len(win.canvas.strands) == 24
    assert set(gp.resolve_group_data("box(1)")["layers"]) == {n for n in names(win) if n[0] in "34"}
    with quiet():
        um.redo()
    pump(60)
    assert sorted(gp.groups) == ["box(1)"]


# ===================================================================== rotate

@pytest.mark.parametrize("angles", [[360], [90, 0], [45, 90, 180, 270, 360], [-720]],
                         ids=["360", "90_then_0", "quarter_turns", "minus720"])
def test_rotating_back_to_a_full_turn_restores_everything(make_window, angles):
    win = make_window(OVERHAND)
    before = geometry(win)
    rotate(win, "overhand_knot", *angles)
    after = geometry(win)
    for name in before:
        for p, q in zip(before[name][1] if before[name][0] == "mask" else before[name],
                        after[name][1] if after[name][0] == "mask" else after[name]):
            assert (p is None) == (q is None), name
            if p is not None:
                assert close_to(p, q, 1e-2), (name, p, q)


def test_rotating_by_minus_180_lands_where_180_does(make_window):
    a, b = make_window(OVERHAND), make_window(OVERHAND)
    rotate(a, "overhand_knot", 180)
    rotate(b, "overhand_knot", -180)
    ga, gb = geometry(a), geometry(b)
    for name in ga:
        for p, q in zip(ga[name][1] if ga[name][0] == "mask" else ga[name],
                        gb[name][1] if gb[name][0] == "mask" else gb[name]):
            if p is not None:
                assert close_to(p, q, 1e-2), name


def test_rotation_turns_strands_and_erase_boxes_about_one_centre(make_window):
    win = make_window(OVERHAND)
    gp = panel(win)
    before = geometry(win)
    with quiet():
        gp.begin_group_rotation("overhand_knot")
        # the centre the rotation uses, from the stored pre-rotation state
        points = []
        for state in gp.pre_rotation_state.values():
            points += [state["start"], state["end"]]
            for rect in state.get("deletion_rectangles", []):
                points += list(rect.values())
        centre = (sum(p.x() for p in points) / len(points), sum(p.y() for p in points) / len(points))
        gp._perform_immediate_group_rotation("overhand_knot", 90)
        gp.finish_group_rotation("overhand_knot")
    after = geometry(win)
    for name, points in before.items():
        old = points[1] if points[0] == "mask" else points
        new = after[name][1] if points[0] == "mask" else after[name]
        for p, q in zip(old, new):
            if p is not None:
                assert close_to(rotate_point(p, centre, 90), q, 1e-2), name


def test_rotation_keeps_attached_strands_joined_and_end_styles_congruent(make_window):
    win = make_window(styled_design_state())
    parent, child = layer(win, "1_1"), layer(win, "1_2")
    tip_before = parent.get_footprint_path().boundingRect()
    area_before = tip_before.width() * tip_before.height()
    styled_before = render([parent, child, layer(win, "2_1")], size=(800, 650))
    rotate(win, "g", 90)
    assert pt(child.start) == pt(parent.end)
    assert parent.get_end_style(0)["shape"] == "pointed" and child.get_end_style(1)["shape"] == "notched"
    # a quarter turn swaps the footprint's width and height
    tip_after = parent.get_footprint_path().boundingRect()
    assert tip_after.width() == pytest.approx(tip_before.height(), abs=1.0)
    assert tip_after.height() == pytest.approx(tip_before.width(), abs=1.0)
    assert tip_after.width() * tip_after.height() == pytest.approx(area_before, rel=0.02)
    save_visual("rotate_styled_group_90_after.png", list(win.canvas.strands), size=(800, 650))
    rotate(win, "g", -90)
    assert render([parent, child, layer(win, "2_1")], size=(800, 650)) == styled_before


def test_rotate_visual(make_window):
    win = make_window(OVERHAND)
    strands = list(win.canvas.strands)
    view = dict(size=(1100, 900), scale=0.75, offset=(-150, 80))
    save_visual("rotate_overhand_before.png", strands, **view)
    rotate(win, "overhand_knot", 90)
    save_visual("rotate_overhand_90_after.png", strands, **view)


def test_rotation_is_one_undo_step(make_window):
    win = make_window(OVERHAND, show=True)
    save_step(win)
    before = geometry(win)
    undo_manager(win)._last_save_time = 0
    rotate(win, "overhand_knot", 30)
    rotated = geometry(win)
    assert rotated != before
    with quiet():
        undo_manager(win).undo()
    pump(60)
    assert geometry(win) == before
    assert sorted(panel(win).groups) == ["overhand_knot"]
    with quiet():
        undo_manager(win).redo()
    pump(60)
    assert geometry(win) == rotated


# ======================================================================= move

def test_cancelling_a_move_restores_everything(make_window):
    win = make_window(OVERHAND)
    gp, canvas = panel(win), win.canvas
    before = geometry(win)
    with quiet():
        canvas.groups["overhand_knot"] = gp.resolve_group_data("overhand_knot")
        dialog = GroupMoveDialog(canvas, "overhand_knot")
        dialog.move_updated.connect(gp.update_group_move)
        dialog.total_dx, dialog.total_dy = 55, -12
        dialog.update_positions()
        dialog.restore_initial_positions()
        canvas.reset_group_move("overhand_knot")
        dialog.deleteLater()
    assert geometry(win) == before
    for strand in canvas.strands:
        assert "original_start" not in strand.__dict__
        assert "original_deletion_rectangles" not in strand.__dict__


def test_move_is_undone_and_redone(make_window):
    win = make_window(OVERHAND, show=True)
    save_step(win)
    before = geometry(win)
    undo_manager(win)._last_save_time = 0
    move_with_dialog(win, "overhand_knot", [(55, -12)])
    pump(30)
    moved = geometry(win)
    assert moved != before
    with quiet():
        undo_manager(win).undo()
    pump(60)
    assert geometry(win) == before
    with quiet():
        undo_manager(win).redo()
    pump(60)
    assert geometry(win) == moved


def test_moved_group_survives_save_and_load(make_window):
    win = make_window(OVERHAND)
    move_with_dialog(win, "overhand_knot", [(30, 45)])
    reopened = saved_and_reopened(win, make_window)
    assert geometry(reopened) == geometry(win)
    assert sorted(panel(reopened).groups) == ["overhand_knot"]


# ================================================================ rename/delete

def rename(win, old, new, monkeypatch):
    def fake_exec(dialog):
        dialog.findChild(QLineEdit).setText(new)
        return QDialog.Accepted
    monkeypatch.setattr(group_layers, "exec_and_free", fake_exec)
    with quiet():
        panel(win).rename_group(old)
    pump(40)


def test_rename_updates_panel_canvas_tree_rail_and_file(make_window, monkeypatch):
    win = make_window(BOX, show=True)
    gp, lp = panel(win), win.canvas.layer_panel
    layers = gp.resolve_group_data("box")["layers"]
    rename(win, "box", "knot", monkeypatch)
    assert sorted(gp.groups) == ["knot"] and sorted(win.canvas.groups) == ["knot"]
    assert list(gp.group_items) == ["knot"]
    assert gp.tree.topLevelItem(0).data(0, Qt.UserRole) == "knot"
    assert gp.resolve_group_data("knot")["layers"] == layers
    lp.set_group_panel_collapsed(True, animate=False)
    pump(60)
    assert [t.group_name for t in lp.group_rail._tiles] == ["knot"]
    reopened = saved_and_reopened(win, make_window)
    assert sorted(panel(reopened).groups) == ["knot"]
    assert sorted(panel(reopened).resolve_group_data("knot")["layers"]) == sorted(layers)


def test_rename_is_undone_and_redone(make_window, monkeypatch):
    win = make_window(BOX, show=True)
    save_step(win)
    undo_manager(win)._last_save_time = 0
    rename(win, "box", "knot", monkeypatch)
    with quiet():
        undo_manager(win).undo()
    pump(60)
    assert sorted(panel(win).groups) == ["box"] and sorted(win.canvas.groups) == ["box"]
    with quiet():
        undo_manager(win).redo()
    pump(60)
    assert sorted(panel(win).groups) == ["knot"]


def test_rename_to_an_existing_name_is_refused(make_window, monkeypatch):
    win = make_window(BOX)
    duplicate(win, "box")
    shown = []
    real_exec = group_layers.exec_and_free

    def fake_exec(dialog):
        line = dialog.findChild(QLineEdit)
        if line is None:  # the "group exists" error box
            shown.append(dialog.windowTitle())
            return QDialog.Accepted
        line.setText("box(1)")
        return QDialog.Accepted
    monkeypatch.setattr(group_layers, "exec_and_free", fake_exec)
    with quiet():
        panel(win).rename_group("box")
    assert shown, "no error shown"
    assert sorted(panel(win).groups) == ["box", "box(1)"]
    assert {n[0] for n in panel(win).resolve_group_data("box")["layers"]} == {"1", "2"}
    assert real_exec is not None


def test_deleting_a_group_keeps_its_strands_and_the_file_has_no_group(make_window):
    win = make_window(BOX)
    before = names(win)
    with quiet():
        panel(win).delete_group("box")
    assert names(win) == before
    assert panel(win).groups == {} and win.canvas.groups == {}
    assert panel(win).tree.topLevelItemCount() == 0
    reopened = saved_and_reopened(win, make_window)
    assert panel(reopened).groups == {}
    assert names(reopened) == before


def test_deleting_a_leaf_strand_keeps_the_group_and_drops_its_mask(make_window):
    win = make_window(BOX, show=True)
    lp = win.canvas.layer_panel
    with quiet():
        lp.delete_strand(names(win).index("1_5"))
    pump(50)
    layers = panel(win).resolve_group_data("box")["layers"]
    assert "1_5" not in layers and "2_4_1_5" not in layers and "2_4_1_5" not in names(win)
    reopened = saved_and_reopened(win, make_window)
    assert sorted(panel(reopened).resolve_group_data("box")["layers"]) == sorted(layers)


# ============================================================ create / membership

def test_create_group_refuses_an_empty_list(make_window):
    win = make_window(BOX)
    with quiet():
        panel(win).create_group("empty", [])
    assert "empty" not in panel(win).groups and "empty" not in win.canvas.groups


def test_group_membership_does_not_confuse_set_1_with_set_11(make_window):
    win = make_window(BOX)
    canvas = win.canvas
    extra = Strand(QPointF(50, 50), QPointF(200, 50), 30, QColor("green"), QColor("black"), 3, 11, "11_1")
    canvas.add_strand(extra)
    with quiet():
        panel(win).create_group("one", [layer(win, "1_1")])
        panel(win).create_group("eleven", [extra])
    one = set(panel(win).resolve_group_data("one")["layers"])
    assert "11_1" not in one and {"1_1", "1_5"} <= one
    assert "2_2_1_3" in one  # a mask belongs to both of its sets' groups
    assert panel(win).resolve_group_data("eleven")["layers"] == ["11_1"]


def test_single_strand_group_duplicates_moves_and_rotates(make_window):
    win = make_window(BOX)
    canvas = win.canvas
    lone = Strand(QPointF(100, 600), QPointF(300, 650), 30, QColor("green"), QColor("black"), 3, 7, "7_1")
    lone.control_point1, lone.control_point2 = QPointF(150, 560), QPointF(260, 700)
    canvas.add_strand(lone)
    with quiet():
        panel(win).create_group("lone", [lone])
    duplicate(win, "lone")
    copy = next(s for s in canvas.strands if s.layer_name.endswith("_1") and s is not lone
                and pt(s.start) == pt(lone.start))
    assert copy.set_number not in (1, 2, 7)
    move_with_dialog(win, "lone", [(10, 20)])
    assert pt(lone.start) == (110, 620) and pt(copy.start) == (100, 600)
    rotate(win, "lone", 180)
    assert close_to(pt(lone.start), pt(QPointF(310, 670)), 1e-2)
