"""Stylize End Side: edge cases and properties beyond test_end_style.py.

Covers the records a damaged file or the agent can hand in (NaN, infinity,
no width), the dialog keeping values it cannot show exactly, and geometric
properties every shape must keep (symmetry, mirroring, monotonic depth and
extend, rotation, cache invalidation, dormant styles under a circle).
"""

import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
TESTS_DIR = Path(__file__).resolve().parent
for folder in (SRC_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import pytest
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPath, QTransform
from PyQt5.QtWidgets import QApplication, QWidget

import end_style
import end_style_settings
from attached_strand import AttachedStrand
from end_style_dialog import EndStyleDialog
from save_load_manager import load_strands_from_data, serialize_project_state
from test_end_style import (DialogCanvas, MainWindow, PersistenceCanvas, make_strand, rasterize,
                            render)

APP = QApplication.instance() or QApplication([])

SHAPES = end_style.SHAPES
CURVED = ('rounded', 'pointed', 'notched', 'concave')


def area(path, size=(420, 260)):
    return len(rasterize(path, size))


def straight_strand(width=40, stroke_width=4, y=110, x0=40, x1=300):
    """A dead straight horizontal strand: its footprint is symmetric about y."""
    return make_strand(start=(x0, y), end=(x1, y), cp1=(x0 + 60, y), cp2=(x1 - 60, y),
                       width=width, stroke_width=stroke_width)


_KEEP = []


def open_dialog(strand, side, default=None):
    canvas = DialogCanvas()
    canvas.strands.append(strand)
    if default is not None:
        canvas.default_end_style = default
    panel = SimpleNamespace(language_code='en', canvas=canvas)
    window = MainWindow()
    button = QWidget(window)
    dialog = EndStyleDialog(strand, side, panel, button)
    _KEEP.extend([window, button, dialog, canvas])
    return dialog


# ----------------------------------------------------------------------------
# Records a damaged file or a hand edit can hold
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("field", ['offset', 'tilt', 'depth', 'line_width'])
@pytest.mark.parametrize("bad", [float('nan'), float('inf'), float('-inf'), 'nan', 'inf', '1e999'])
def test_non_finite_numbers_never_reach_the_record(field, bad):
    style = end_style.normalize_style({'shape': 'pointed', field: bad})
    assert style is not None
    for key in ('tilt', 'depth', 'offset'):
        assert math.isfinite(style[key]), (field, bad, style)
    assert style['line_width'] is None or math.isfinite(style['line_width'])
    if field == 'line_width':
        assert style['line_width'] is None  # unreadable width follows the stroke


@pytest.mark.parametrize("field", ['offset', 'line_width', 'tilt'])
def test_a_strand_with_a_non_finite_style_still_paints(field):
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'pointed', field: float('nan')})
    image = render([strand])
    rect = strand.boundingRect()
    assert all(math.isfinite(v) for v in (rect.left(), rect.top(), rect.width(), rect.height()))
    assert image.pixelColor(150, 100) != QColor('white')


def test_a_saved_file_with_nan_and_infinity_loads_and_paints():
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'rounded', 'depth': 0.8})
    canvas = PersistenceCanvas([strand])
    text = json.dumps(serialize_project_state(canvas.strands, {}, canvas))
    data = json.loads(text)
    data['strands'][0]['end_styles'][1].update(offset=float('nan'), line_width=float('inf'))
    data['strands'][0]['end_styles'][0] = {'shape': 'notched', 'tilt': float('-inf'), 'depth': 'x'}
    damaged = json.loads(json.dumps(data))  # json writes and reads NaN / Infinity
    loaded = load_strands_from_data(damaged, PersistenceCanvas())[0][0]
    assert loaded.get_end_style(1)['offset'] == 0.0
    assert loaded.get_end_style(1)['line_width'] is None
    assert loaded.get_end_style(0)['tilt'] == 0.0
    assert loaded.get_end_style(0)['depth'] == 0.5
    render([loaded])
    assert not loaded.get_footprint_path().isEmpty()


def test_bool_and_junk_values_fall_back_instead_of_becoming_numbers():
    style = end_style.normalize_style({'shape': 'rounded', 'tilt': True, 'depth': [1], 'offset': {}})
    assert style['tilt'] == 0.0 and style['depth'] == 0.5 and style['offset'] == 0.0


def test_settings_default_with_nan_offset_is_zero_not_the_maximum():
    line = 'EndStyleDefault: {"shape": "pointed", "offset": NaN, "tilt": 0, "depth": 0.6, "line_width": null}'
    record = end_style_settings.parse_settings_line(line)
    if record is None:
        pytest.skip('the settings line is rejected outright, which is also safe')
    assert end_style_settings.clean_default(record)['offset'] == 0.0


def test_unknown_shape_and_missing_fields_are_the_classic_end():
    assert end_style.normalize_style({'shape': 'spiral'}) is None
    assert end_style.normalize_style({}) is None
    assert end_style.normalize_style({'shape': 'pointed'})['depth'] == 0.5


@pytest.mark.parametrize("shape", SHAPES)
def test_a_strand_with_no_width_paints_every_shape(shape):
    strand = make_strand(width=0, stroke_width=0)
    strand.set_end_style(1, {'shape': shape, 'depth': 0.5, 'tilt': 10, 'offset': 3})
    render([strand])  # must not divide by the zero half-width


@pytest.mark.parametrize("shape", SHAPES)
def test_a_zero_length_strand_paints_every_shape(shape):
    strand = make_strand(start=(100, 100), end=(100, 100), cp1=(100, 100), cp2=(100, 100))
    strand.set_end_style(1, {'shape': shape, 'depth': 0.6})
    strand.set_end_style(0, {'shape': shape, 'depth': 0.6, 'tilt': -20})
    render([strand])


@pytest.mark.parametrize("shape", SHAPES)
def test_trimming_past_the_whole_length_leaves_nothing_behind_either_end(shape):
    """Trim both ends by more than the strand is long: the straight body is
    cut away entirely (nothing ahead of an endpoint plane ever is, but a
    straight strand has nothing there)."""
    strand = straight_strand()
    full = area(strand.get_body_selection_path())
    for side in (0, 1):
        strand.set_end_style(side, {'shape': shape, 'offset': -1000, 'depth': 0.5})
    render([strand])
    assert area(strand.get_footprint_path()) < 0.02 * full


@pytest.mark.parametrize("shape", SHAPES)
def test_a_side_line_wider_than_the_strand_stays_inside_the_footprint(shape):
    strand = make_strand(width=10, stroke_width=2)
    strand.set_end_style(1, {'shape': shape, 'line_width': 100, 'depth': 0.7})
    geometry = strand._end_geometry()
    outer = rasterize(geometry.outer)
    band = rasterize(geometry.band(1), clip=geometry.outer)
    assert band and band <= outer
    render([strand])


# ----------------------------------------------------------------------------
# Geometric properties
# ----------------------------------------------------------------------------
def _mirror_y(pixels, y):
    return {(x, 2 * y - 1 - py) for (x, py) in pixels}  # pixel centres: row r mirrors to 2y-1-r


@pytest.mark.parametrize("shape", SHAPES)
def test_untilted_shapes_are_symmetric_across_a_straight_strand(shape):
    strand = straight_strand(y=110)
    strand.set_end_style(1, {'shape': shape, 'depth': 0.7, 'offset': 6})
    outer = rasterize(strand.get_footprint_path(), (420, 260))
    mirrored = _mirror_y(outer, 110)
    # Pixel centres at y and 2*110-y: allow the one antialias row at the edge
    assert len(outer ^ mirrored) <= 0.02 * len(outer)


@pytest.mark.parametrize("shape", ['angled', 'rounded', 'pointed', 'notched', 'concave'])
def test_opposite_tilts_are_mirror_images(shape):
    plus, minus = straight_strand(), straight_strand()
    plus.set_end_style(1, {'shape': shape, 'tilt': 30, 'depth': 0.6})
    minus.set_end_style(1, {'shape': shape, 'tilt': -30, 'depth': 0.6})
    a = rasterize(plus.get_footprint_path(), (420, 260))
    b = rasterize(minus.get_footprint_path(), (420, 260))
    assert len(_mirror_y(a, 110) ^ b) <= 0.02 * len(a)


@pytest.mark.parametrize("shape,grows", [('rounded', True), ('pointed', True), ('notched', False), ('concave', False)])
def test_depth_grows_or_shrinks_the_end_monotonically(shape, grows):
    areas = []
    for depth in (0.1, 0.4, 0.7, 1.0):
        strand = straight_strand()
        strand.set_end_style(1, {'shape': shape, 'depth': depth})
        areas.append(area(strand.get_footprint_path()))
    ordered = sorted(areas) if grows else sorted(areas, reverse=True)
    assert areas == ordered and areas[0] != areas[-1], areas


@pytest.mark.parametrize("shape", SHAPES)
def test_extend_adds_about_offset_times_width(shape):
    base, longer = straight_strand(), straight_strand()
    base.set_end_style(1, {'shape': shape, 'depth': 0.5, 'offset': 1})
    longer.set_end_style(1, {'shape': shape, 'depth': 0.5, 'offset': 31})
    added = area(longer.get_footprint_path()) - area(base.get_footprint_path())
    total = base.width + 2 * base.stroke_width
    assert added == pytest.approx(30 * total, rel=0.06)


@pytest.mark.parametrize("shape", SHAPES)
def test_footprint_area_does_not_depend_on_the_strand_direction(shape):
    """The same strand drawn rotated by 90 degrees covers the same area."""
    across = make_strand(start=(60, 130), end=(260, 130), cp1=(120, 90), cp2=(200, 170))
    down = make_strand(start=(210, 20), end=(210, 220), cp1=(250, 80), cp2=(170, 160))
    for strand in (across, down):
        strand.set_end_style(1, {'shape': shape, 'tilt': 20, 'depth': 0.6, 'offset': 5})
    a = area(across.get_footprint_path())
    b = area(down.get_footprint_path())
    assert a == pytest.approx(b, rel=0.02)


@pytest.mark.parametrize("shape", SHAPES)
def test_both_ends_styled_alike_are_point_symmetric_on_a_straight_strand(shape):
    strand = straight_strand(x0=40, x1=300, y=110)
    for side in (0, 1):
        strand.set_end_style(side, {'shape': shape, 'tilt': 25, 'depth': 0.6, 'offset': 8})
    outer = rasterize(strand.get_footprint_path(), (420, 260))
    rotated = {(340 - x - 1, 220 - y - 1) for (x, y) in outer}
    assert len(outer ^ rotated) <= 0.03 * len(outer)


@pytest.mark.parametrize("shape", CURVED)
def test_the_whole_shaped_edge_is_part_of_the_selection(shape):
    """Just inside the profile (2 px toward the body) is selectable all along
    the edge, just outside it is not."""
    strand = straight_strand()
    strand.set_end_style(1, {'shape': shape, 'depth': 0.8, 'offset': 10})
    end = strand._end_geometry().ends[1]
    selection = strand.get_selection_path()
    for p in end.profile[1:-1]:
        if abs(p.y()) > end.half - 4:
            continue  # the corners: thin horns, antialias territory
        inside = end.transform.map(QPointF(p.x() - 2.0, p.y()))
        outside = end.transform.map(QPointF(p.x() + 2.0, p.y()))
        assert selection.contains(inside), (shape, p)
        assert not selection.contains(outside), (shape, p)


def test_a_trimmed_end_cannot_be_selected_where_it_was_cut_away():
    strand = straight_strand()
    strand.set_end_style(1, {'shape': 'straight', 'offset': -30})
    assert not strand.get_selection_path().contains(QPointF(strand.end.x() - 10, strand.end.y()))
    assert strand.get_selection_path().contains(QPointF(strand.end.x() - 40, strand.end.y()))


# ----------------------------------------------------------------------------
# Cache invalidation: every input of the geometry rebuilds it
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("change", ['width', 'stroke_width', 'line_visible', 'pin_color', 'move_end', 'move_cp'])
def test_the_geometry_follows_every_change_it_depends_on(change):
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'pointed', 'depth': 0.6})
    before = strand._end_geometry()
    before_outer = QPainterPath(before.outer)
    if change == 'width':
        strand.width = 30
    elif change == 'stroke_width':
        strand.stroke_width = 8
    elif change == 'line_visible':
        strand.end_line_visible = False
    elif change == 'pin_color':
        strand.set_end_style(1, {'shape': 'pointed', 'depth': 0.6, 'line_color': QColor(1, 2, 3)})
    elif change == 'move_end':
        strand.end = QPointF(270, 140)
    elif change == 'move_cp':
        strand.control_point2 = QPointF(220, 40)
    strand.update_shape()
    strand.update_side_line()
    after = strand._end_geometry()
    assert after is not before
    if change != 'pin_color':
        assert after.outer != before_outer


def test_the_geometry_is_reused_while_nothing_changes():
    strand = make_strand()
    strand.set_end_style(0, {'shape': 'rounded'})
    first = strand._end_geometry()
    render([strand])
    render([strand])
    assert strand._end_geometry() is first


# ----------------------------------------------------------------------------
# Dormant styles: a circle wins, the style comes back when the end is free
# ----------------------------------------------------------------------------
def test_attaching_a_child_puts_the_style_to_sleep_and_detaching_wakes_it():
    parent = make_strand()
    parent.set_end_style(1, {'shape': 'pointed', 'depth': 0.6})
    styled_area = area(parent.get_footprint_path())
    child = AttachedStrand(parent, parent.end, 1)
    child.update(QPointF(300, 40))
    parent.attached_strands.append(child)
    parent.has_circles = [False, True]
    assert parent.styled_end_sides() == []
    assert parent.get_footprint_path().isEmpty()  # classic path, circle cap
    render([parent, child])
    # the style itself is kept (and saved) while it sleeps
    assert parent.get_end_style(1)['shape'] == 'pointed'
    data = json.loads(json.dumps(serialize_project_state([parent], {}, PersistenceCanvas([parent]))))
    assert data['strands'][0]['end_styles'][1]['shape'] == 'pointed'

    parent.attached_strands.remove(child)
    parent.has_circles = [False, False]
    assert parent.styled_end_sides() == [1]
    assert area(parent.get_footprint_path()) == styled_area


def test_an_attached_strand_styles_only_its_free_end():
    parent = make_strand()
    child = AttachedStrand(parent, parent.end, 1)
    child.update(QPointF(300, 40))
    child.has_circles = [False, False]
    child.set_end_style(0, {'shape': 'rounded'})
    child.set_end_style(1, {'shape': 'rounded'})
    assert child.styled_end_sides() == [1]


# ----------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------
def test_copy_style_is_independent_of_the_original():
    style = end_style.normalize_style({'shape': 'pointed', 'line_color': QColor(1, 2, 3)})
    copy = end_style.copy_style(style)
    copy['line_color'].setRed(200)
    copy['depth'] = 0.9
    assert style['line_color'].red() == 1 and style['depth'] == 0.5


def test_styles_equal_ignores_float_noise_but_not_real_changes():
    a = {'shape': 'rounded', 'tilt': 10.0, 'depth': 0.5}
    assert end_style.styles_equal(a, dict(a, tilt=10.0 + 1e-9))
    assert not end_style.styles_equal(a, dict(a, tilt=10.01))
    assert not end_style.styles_equal(a, dict(a, line_width=4))
    assert not end_style.styles_equal(a, dict(a, line_color=QColor(0, 0, 0, 254)))
    assert end_style.styles_equal(None, {'shape': 'straight'})


def test_style_key_matches_styles_equal_for_cached_geometry():
    a = end_style.normalize_style({'shape': 'rounded', 'tilt': 10, 'line_color': QColor(1, 2, 3)})
    b = end_style.normalize_style({'shape': 'rounded', 'tilt': 10, 'line_color': QColor(1, 2, 4)})
    assert end_style.style_key(a) != end_style.style_key(b)
    assert end_style.style_key(a) == end_style.style_key(end_style.copy_style(a))


def test_straight_never_keeps_a_tilt():
    assert end_style.normalize_style({'shape': 'straight', 'tilt': 40}) is None
    style = end_style.normalize_style({'shape': 'straight', 'tilt': 40, 'offset': 5})
    assert style['tilt'] == 0.0


# ----------------------------------------------------------------------------
# The dialog keeps what it cannot show exactly
# ----------------------------------------------------------------------------
def test_changing_only_the_colour_keeps_an_extend_beyond_the_spin_range():
    strand = make_strand(width=10, stroke_width=2)  # total 14: the spin suits -7..28
    strand.set_end_style(1, {'shape': 'pointed', 'offset': 300})  # e.g. from the agent
    dialog = open_dialog(strand, 1)
    assert dialog.offset_spin.value() == 300
    dialog.use_stroke_color_box.setChecked(False)
    assert strand.get_end_style(1)['offset'] == 300
    dialog.accept()
    assert strand.get_end_style(1)['offset'] == 300


def test_changing_only_the_colour_keeps_fractional_tilt_and_depth():
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'rounded', 'tilt': 12.5, 'depth': 0.555, 'offset': 4.25})
    dialog = open_dialog(strand, 1)
    dialog.use_stroke_color_box.setChecked(False)
    style = strand.get_end_style(1)
    assert (style['tilt'], style['depth'], style['offset']) == (12.5, 0.555, 4.25)
    assert style['line_color'] is not None


def test_moving_one_control_changes_only_that_value():
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'rounded', 'tilt': 12.5, 'depth': 0.555, 'offset': 4.25})
    dialog = open_dialog(strand, 1)
    dialog.tilt_slider.setValue(-20)
    style = strand.get_end_style(1)
    assert (style['tilt'], style['depth'], style['offset']) == (-20, 0.555, 4.25)
    dialog.depth_slider.setValue(30)
    dialog.offset_spin.setValue(9)
    style = strand.get_end_style(1)
    assert (style['tilt'], style['depth'], style['offset']) == (-20, 0.3, 9)


def test_moving_a_control_away_and_back_lands_on_the_shown_value():
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'rounded', 'tilt': 12.5})
    dialog = open_dialog(strand, 1)
    shown = dialog.tilt_slider.value()
    dialog.tilt_slider.setValue(shown + 5)
    dialog.tilt_slider.setValue(shown)
    assert strand.get_end_style(1)['tilt'] == shown


def test_reset_to_straight_forgets_the_exact_values():
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'rounded', 'tilt': 0.4, 'depth': 0.501, 'offset': 0.3,
                             'line_width': 2.5})
    dialog = open_dialog(strand, 1)
    dialog.reset_button.click()
    assert strand.get_end_style(1) is None


def test_switching_shape_keeps_an_untouched_extend():
    strand = make_strand(width=10, stroke_width=2)
    strand.set_end_style(1, {'shape': 'pointed', 'offset': 150.5})
    dialog = open_dialog(strand, 1)
    dialog.shape_buttons['rounded'].click()
    assert strand.get_end_style(1)['offset'] == 150.5
    dialog.shape_buttons['straight'].click()
    assert strand.get_end_style(1)['offset'] == 150.5
    assert strand.get_end_style(1)['tilt'] == 0.0


def test_the_default_end_style_is_still_fitted_to_a_thin_strand():
    strand = make_strand(width=10, stroke_width=2)
    dialog = open_dialog(strand, 1, default={'shape': 'pointed', 'offset': 60, 'tilt': 0, 'depth': 0.6,
                                             'line_width': None})
    assert dialog.offset_spin.value() == 28
    assert strand.get_end_style(1)['offset'] == 28
    dialog.use_stroke_color_box.setChecked(False)
    assert strand.get_end_style(1)['offset'] == 28


def test_cancel_after_editing_restores_the_exact_original():
    strand = make_strand(width=10, stroke_width=2)
    original = {'shape': 'notched', 'offset': 300, 'tilt': -7.25, 'depth': 0.333}
    strand.set_end_style(1, original)
    dialog = open_dialog(strand, 1)
    dialog.offset_spin.setValue(3)
    dialog.tilt_slider.setValue(40)
    dialog.reject()
    assert end_style.styles_equal(strand.get_end_style(1), original)


# ----------------------------------------------------------------------------
# Regressions: corners thrown along the strand, footprints the clipper dropped
# ----------------------------------------------------------------------------
S_CURVE = ((60, 130), (260, 130), (120, 90), (200, 170))


def _rotated(points, degrees, centre=(160, 130)):
    r = math.radians(degrees)
    out = []
    for x, y in points:
        dx, dy = x - centre[0], y - centre[1]
        out.append((centre[0] + dx * math.cos(r) - dy * math.sin(r),
                    centre[1] + dx * math.sin(r) + dy * math.cos(r)))
    return out


def test_a_tilted_concave_end_paints_no_slash_through_the_body():
    """Concave, 60 % deep, tilted 20 degrees on an S curve used to cut a white
    slash right through the middle of the strand: the end segment of the arc,
    nearly parallel to the band edge once tilted, was continued ~100 px."""
    strand = make_strand(*S_CURVE)
    strand.set_end_style(1, {'shape': 'concave', 'tilt': 20, 'depth': 0.6, 'offset': 5})
    image = render([strand])
    body = rasterize(make_strand(*S_CURVE).get_body_selection_path())
    holes = [px for px in body if px[0] < 230 and image.pixelColor(*px).lightness() > 245]
    assert holes == []


@pytest.mark.parametrize("shape", CURVED)
def test_no_shape_throws_a_corner_far_along_the_strand(shape):
    """Every tilt and depth: the profile stays near the end (a steep tilt may
    run a flank along the strand, but never as a runaway corner)."""
    half = 27.0
    for tilt in range(-60, 61, 5):
        for depth in (0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 1.0):
            prof = end_style.profile_points(shape, half, depth, tilt, 4.0)
            reach = max(math.hypot(p.x(), p.y()) for p in prof)
            assert reach < 4.5 * half, (shape, tilt, depth, reach)


DEPTHS = (0.1, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 0.9, 1.0)


@pytest.mark.parametrize("shape", ["pointed", "rounded"])
def test_a_shape_that_sticks_out_never_keeps_strand_past_itself(shape):
    """A steep tilt turns the lower flank of a point (or the tail of a rounded
    end) away from the band edge it must reach. Its line still crosses that
    edge, but out past the shape: taking that crossing as the corner kept a
    spur of strand under the tip (a barb under a rounded end)."""
    for tilt in range(-60, 61, 2):
        for depth in DEPTHS:
            prof = end_style.profile_points(shape, 27.0, depth, tilt, 4.0)
            corner, neighbour = (prof[-1], prof[-2]) if tilt >= 0 else (prof[0], prof[1])
            assert corner.x() <= neighbour.x() + 1e-6, (tilt, depth, corner.x(), neighbour.x())


def test_a_notch_whose_flank_has_turned_away_is_cut_square_not_into_a_horn():
    """Once the tilt passes the flank's own angle the flank no longer reaches
    its band edge. The end is then cut straight from the edge to the notch
    (no horn running on past the end), at every such tilt."""
    for depth in DEPTHS:
        turned = math.degrees(math.atan2(1.0, 2.0 * depth))
        for tilt in range(int(turned) + 1, 61):
            for sign in (1, -1):
                prof = end_style.profile_points("notched", 27.0, depth, sign * tilt, 4.0)
                corner, apex = (prof[0], prof[1]) if sign > 0 else (prof[-1], prof[-2])
                assert corner.x() <= apex.x() + 1e-6, (sign * tilt, depth)
                assert apex.x() - corner.x() < 4.5 * 27.0, (sign * tilt, depth)


def _right_edge_by_row(image):
    """Row -> x of the rightmost painted pixel."""
    edge = {}
    for y in range(image.height()):
        for x in range(image.width() - 1, -1, -1):
            if image.pixelColor(x, y).lightness() < 245:
                edge[y] = x
                break
    return edge


@pytest.mark.parametrize("shape,depth", [("pointed", 0.5), ("pointed", 0.3), ("rounded", 0.3),
                                         ("rounded", 0.5), ("rounded", 1.0)])
@pytest.mark.parametrize("tilt", [40, 46, 54, 57, 60])
def test_a_tilted_end_is_painted_without_a_spur_along_the_band_edge(shape, depth, tilt):
    """Painted: below the furthest point of the end, the outline only runs back
    towards the body. A spur made it run out again along the bottom edge."""
    strand = make_strand(start=(-60, 60), end=(170, 60), cp1=(20, 60), cp2=(100, 60))
    strand.set_end_style(1, {'shape': shape, 'depth': depth, 'tilt': tilt})
    edge = _right_edge_by_row(render([strand], size=(250, 110)))
    rows = sorted(y for y in edge if y >= 60)
    furthest = max(rows, key=lambda y: edge[y])
    below = [edge[y] for y in rows if y >= furthest]
    assert all(b <= a + 1 for a, b in zip(below, below[1:])), (shape, depth, tilt, below)


@pytest.mark.parametrize("shape", CURVED)
@pytest.mark.parametrize("tilt", [-40, -20, 20, 40])
def test_painting_never_cuts_the_body_far_behind_the_end(shape, tilt):
    for depth in (0.25, 0.6, 1.0):
        strand = make_strand(*S_CURVE)
        strand.set_end_style(1, {'shape': shape, 'tilt': tilt, 'depth': depth, 'offset': 5})
        image = render([strand])
        body = rasterize(make_strand(*S_CURVE).get_body_selection_path())
        far = [px for px in body if px[0] < 260 - 2.5 * 54 and image.pixelColor(*px).lightness() > 245]
        assert far == [], (shape, tilt, depth, len(far))


COLLAPSED = [  # (base curve, rotation, shape, tilt, depth): each lost most of a footprint
    (S_CURVE, 0, 'concave', 20, 0.6),
    (((60, 130), (260, 130), (110, 130), (210, 130)), 137, 'angled', -45, 0.6),
    (((60, 130), (260, 130), (110, 130), (210, 130)), 271, 'notched', 0, 0.3),
    (((60, 150), (260, 110), (150, 30), (170, 210)), 0, 'pointed', -45, 0.3),
    (((60, 130), (260, 130), (110, 130), (210, 130)), 90, 'angled', 20, 0.6),
]


@pytest.mark.parametrize("base,angle,shape,tilt,depth", COLLAPSED)
def test_the_footprints_qt_used_to_drop_are_whole(base, angle, shape, tilt, depth):
    points = _rotated(base, angle)
    strand = make_strand(*points)
    strand.set_end_style(1, {'shape': shape, 'tilt': tilt, 'depth': depth, 'offset': 5})
    geometry = strand._end_geometry()
    size = (330, 270)
    outer, inner = area(geometry.outer, size), area(geometry.inner(), size)
    classic = area(make_strand(*points).get_body_selection_path(), size)
    assert outer > 0.85 * classic
    assert 0.7 * outer < inner < outer
    # and a strand that can be selected keeps its shadow and its masks
    assert strand.get_selection_path().contains(strand.get_path().pointAtPercent(0.5))


LOST_AT_THE_UNION = [  # (points, width, stroke, style): found by sweeping random strands
    # the union with the cap piece dropped the body, with every nudge (3 % left)
    (((60, 150), (300, 150), (120, 60), (240, 240)), 46, 4, {'shape': 'angled', 'tilt': -36}),
    # ... and here it returned nothing at all, until the piece was nudged on its own
    (((380, 228), (291, 150), (248, 163), (153, 117)), 70, 4, {'shape': 'notched', 'tilt': -11, 'depth': 0.2}),
    # the union returned the body without the cap piece
    (((83, 189), (237, 121), (134 + 1 / 3, 166 + 1 / 3), (185 + 2 / 3, 143 + 2 / 3)), 46, 6,
     {'shape': 'pointed', 'tilt': -32, 'depth': 1.0, 'offset': 12}),
    (((250, 280), (392, 107), (297 + 1 / 3, 222 + 1 / 3), (344 + 2 / 3, 164 + 2 / 3)), 46, 4,
     {'shape': 'pointed', 'tilt': -13, 'depth': 1.0}),
    (((158, 282), (116, 211), (144, 258 + 1 / 3), (130, 234 + 2 / 3)), 46, 4,
     {'shape': 'angled', 'tilt': 53, 'depth': 0.8, 'offset': 12}),
]


@pytest.mark.parametrize("points,width,stroke,style", LOST_AT_THE_UNION,
                         ids=["body-dropped", "nothing-left", "cap-dropped-1", "cap-dropped-2", "cap-dropped-3"])
def test_the_footprint_covers_what_is_painted(points, width, stroke, style):
    """The footprint (selection, shadow, masks) is the painted strand: the
    body and the cap beyond it."""
    strand = make_strand(*points, width=width, stroke_width=stroke)
    strand.set_end_style(1, style)
    size = (460, 360)
    image = render([strand], size=size)
    painted = {(x, y) for y in range(size[1]) for x in range(size[0])
               if image.pixelColor(x, y).lightness() < 245}
    footprint = set(rasterize(strand._end_geometry().outer, size))
    assert len(painted) > 2000
    assert len(painted - footprint) < 0.1 * len(painted)
    assert strand.get_selection_path().contains(strand.get_path().pointAtPercent(0.5))


@pytest.mark.parametrize("angle", [0, 23, 90, 137, 200, 271])
def test_footprints_hold_on_a_dead_straight_strand_at_any_angle(angle):
    points = _rotated(((60, 130), (260, 130), (110, 130), (210, 130)), angle)
    classic = area(make_strand(*points).get_body_selection_path(), (330, 270))
    for shape in SHAPES:
        for tilt in ((0,) if shape == 'straight' else (-45, -20, 0, 20, 45)):
            for depth in ((0.6,) if shape in ('straight', 'angled') else (0.3, 0.6, 1.0)):
                strand = make_strand(*points)
                strand.set_end_style(1, {'shape': shape, 'tilt': tilt, 'depth': depth, 'offset': 5})
                geometry = strand._end_geometry()
                outer = area(geometry.outer, (330, 270))
                inner = area(geometry.inner(), (330, 270))
                assert outer > 0.7 * classic and inner > 0.6 * outer, (shape, tilt, depth, outer, inner)


@pytest.mark.parametrize("offset", [-120, -200, -1000])
def test_trimming_both_ends_past_each_other_paints_less_not_more(offset):
    """Where the two ends' cuts overlapped, a single winding clip counted the
    overlap as inside (+1 for the frame, -1 per cut): the further both ends
    were trimmed, the more of the strand was painted again."""
    painted = []
    for trim in (-60, offset):
        strand = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
        strand.set_end_style(0, {'shape': 'straight', 'offset': trim})
        strand.set_end_style(1, {'shape': 'straight', 'offset': trim})
        image = render([strand])
        count = sum(1 for y in range(220) for x in range(320) if image.pixelColor(x, y) != QColor('white'))
        footprint = len(rasterize(strand.get_footprint_path()))
        assert count <= footprint + 700, (trim, count, footprint)  # the footprint, plus the bands' edges
        painted.append(count)
    assert painted[1] < painted[0]


def _non_white(image, w=320, h=220):
    return sum(1 for y in range(h) for x in range(w) if image.pixelColor(x, y) != QColor('white'))


@pytest.mark.parametrize('trim', [-200, -215])
def test_ends_trimmed_past_each_other_leave_no_side_lines(trim):
    """With both ends trimmed past each other the footprint is empty, but each
    end's side-line band was clipped only to the uncut body: two stray bars
    were left standing where the strand had been."""
    strand = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    strand.set_end_style(0, {'shape': 'straight', 'offset': trim})
    strand.set_end_style(1, {'shape': 'straight', 'offset': trim})
    assert strand.get_footprint_path().isEmpty() or len(rasterize(strand.get_footprint_path())) == 0
    assert _non_white(render([strand])) == 0


def test_classic_end_gives_way_to_the_other_end_trimmed_past_it():
    """Only one end styled, trimmed back past the whole strand: the classic
    side line at the other end used to keep painting on its own."""
    strand = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    strand.set_end_style(1, {'shape': 'straight', 'offset': -400})
    assert strand._end_side_line_visible(0)
    assert _non_white(render([strand])) == 0


def test_side_lines_unchanged_when_the_cuts_are_far_apart():
    """The new clip must not touch side lines on an ordinary styled strand:
    styling the far end leaves the start end, side line and all, pixel-exact."""
    def start_region(strand):
        image = render([strand])
        return [image.pixel(x, y) for y in range(220) for x in range(120)]

    classic = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    styled = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    styled.set_end_style(1, {'shape': 'pointed', 'depth': 0.5})
    assert styled._end_side_line_visible(0)
    assert start_region(styled) == start_region(classic)


class CountingPainter(QPainter):
    """Counts save() against restore(), which QPainter itself does not show."""
    depth = 0

    def save(self):
        self.depth += 1
        super().save()

    def restore(self):
        self.depth -= 1
        super().restore()


@pytest.mark.parametrize('styles', [
    {},
    {1: {'shape': 'pointed', 'depth': 0.5}},                                      # classic start, styled end
    {0: {'shape': 'notched', 'depth': 0.5}, 1: {'shape': 'pointed', 'depth': 0.5}},
    {1: {'shape': 'straight', 'offset': -400}},                                   # classic start, end trimmed past it
    {0: {'shape': 'straight', 'offset': -200}, 1: {'shape': 'straight', 'offset': -200}},
], ids=['classic', 'one-styled', 'both-styled', 'trimmed-past-classic', 'both-trimmed-past'])
def test_drawing_a_strand_leaves_the_painter_as_it_found_it(styles):
    """Every save() in draw() has its restore(): a clip left on the painter
    would cut whatever is drawn next."""
    strand = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    for side, style in styles.items():
        strand.set_end_style(side, style)
    image = QImage(320, 220, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor('white'))
    painter = CountingPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    strand.draw(painter)
    assert painter.depth == 0
    assert not painter.hasClipping()
    painter.end()


def test_a_strand_drawn_after_a_trimmed_one_is_not_clipped_by_it():
    """The trimmed strand's keep clip must be gone before the next strand:
    a second strand lying where the first was cut away paints whole."""
    first = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    first.set_end_style(1, {'shape': 'straight', 'offset': -400})
    second = make_strand(start=(40, 100), end=(260, 100), cp1=(100, 100), cp2=(200, 100))
    alone = render([second])
    together = render([first, second])
    assert [together.pixel(x, y) for y in range(220) for x in range(320)] == \
           [alone.pixel(x, y) for y in range(220) for x in range(320)]
