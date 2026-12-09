"""Strand Style: bevel shading of strand and mask fills.

Covers the style record, which record a strand or mask paints with, the bands'
colours, that the bevel never leaves the fill (strokes, background and edited
mask areas untouched), that Classic / off is pixel-identical to the plain
rendering, save/load, undo/redo, group duplication, the layer menu item, the
Strand Style dialog, the Settings section and the translations.
"""

import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPath
from PyQt5.QtWidgets import QApplication, QMenu, QWidget, QWidgetAction

import strand_style
import strand_style_settings
from attached_strand import AttachedStrand
from masked_strand import MaskedStrand
from save_load_manager import serialize_project_state, load_strands_from_data
from strand import Strand
from strand_style_dialog import StrandStyleDialog
from translations import translations

APP = QApplication.instance() or QApplication([])

FILL = QColor(200, 170, 230)
FILL2 = QColor(94, 158, 152)
STROKE = QColor(0, 0, 0)
SIZE = (320, 240)


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
class StyleCanvas(QWidget):
    """What the drawing code reads from a canvas, plus the Strand Style
    project attributes and an undo stand-in that records saves."""

    def __init__(self, enabled=True, default='bevel'):
        super().__init__()
        self.strands = []
        self.max_blur_radius = 29.99
        self.num_steps = 3
        self.shadow_selected_only = False
        self.default_shadow_color = QColor(0, 0, 0, 0)
        self.shadow_enabled = False
        self.enable_third_control_point = False
        self.strand_style_enabled = enabled
        self.default_strand_style = strand_style.preset_style(default)
        self.new_project_strand_style_enabled = False
        self.new_project_default_strand_style = strand_style.factory_default()
        self.undo_redo_manager = SimpleNamespace(_last_save_time=1, saves=[])
        self.undo_redo_manager.save_state = lambda **kw: self.undo_redo_manager.saves.append(kw)
        self.updates = 0

    def update(self):
        self.updates += 1

    def add(self, *layers):
        for layer in layers:
            layer.canvas = self
            self.strands.append(layer)
        return layers[0] if len(layers) == 1 else layers


def make_strand(start=(30, 120), end=(290, 120), cp1=(110, 120), cp2=(210, 120), width=46,
                stroke_width=4, layer_name="1_1", color=FILL):
    strand = Strand(QPointF(*start), QPointF(*end), width, QColor(color), QColor(STROKE),
                    stroke_width, int(layer_name.split("_")[0]), layer_name)
    strand.control_point1 = QPointF(*cp1)
    strand.control_point2 = QPointF(*cp2)
    strand.has_circles = [False, False]
    strand.shadow_only = False
    strand.update_shape()
    strand.update_side_line()
    return strand


def crossing(canvas):
    """A horizontal strand 1_1 under a vertical strand 2_1, and the mask that
    puts 1_1 on top where they cross."""
    a = make_strand(cp1=(110, 100), cp2=(210, 140), layer_name="1_1")
    b = make_strand(start=(160, 10), end=(160, 230), cp1=(190, 80), cp2=(130, 160), layer_name="2_1", color=FILL2)
    mask = MaskedStrand(a, b)
    canvas.add(a, b, mask)
    return a, b, mask


def render(layers, size=SIZE, background="white"):
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(background))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    for layer in layers:
        layer.draw(painter)
    painter.end()
    return image


def covered(path, size=SIZE, erode=0):
    """Pixels fully inside ``path`` (shrunk by ``erode`` px)."""
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 0, 0))
    painter.drawPath(path)
    painter.end()
    inside = {(x, y) for y in range(size[1]) for x in range(size[0]) if image.pixelColor(x, y).alpha() == 255}
    if erode:
        inside = {(x, y) for (x, y) in inside
                  if all((x + dx, y + dy) in inside for dx in range(-erode, erode + 1) for dy in range(-erode, erode + 1))}
    return inside


def grow(pixels, radius=1):
    return {(x + dx, y + dy) for (x, y) in pixels for dx in range(-radius, radius + 1) for dy in range(-radius, radius + 1)}


def diff(a, b):
    return {(x, y) for y in range(a.height()) for x in range(a.width()) if a.pixel(x, y) != b.pixel(x, y)}


def lightness(image, x, y):
    return image.pixelColor(x, y).lightness()


# ----------------------------------------------------------------------------
# The record
# ----------------------------------------------------------------------------
def test_records_normalize_clamp_and_name_their_preset():
    assert strand_style.normalize_style(None) is None
    assert strand_style.normalize_style("bevel") is None
    assert strand_style.normalize_style({'edge': 'wide'}) is None
    record = strand_style.normalize_style({'edge': 99, 'highlight': -5, 'shade': 50, 'light': 400})
    assert (record['edge'], record['highlight'], record['light']) == (45, 0, 40)
    assert record['preset'] == 'custom'
    for name in strand_style.PRESET_ORDER:
        assert strand_style.normalize_style(strand_style.preset_style(name))['preset'] == name
    # Missing values come from the named preset
    assert strand_style.normalize_style({'preset': 'tube'}) == strand_style.preset_style('tube')
    assert strand_style.is_flat(strand_style.preset_style('classic'))
    assert not strand_style.is_flat(strand_style.preset_style('soft'))
    assert strand_style.factory_default() == strand_style.preset_style(strand_style.FACTORY_DEFAULT)


def test_records_survive_json_and_copies_are_independent():
    record = strand_style.normalize_style({'edge': 20, 'highlight': 30, 'shade': 40, 'light': 200})
    assert strand_style.deserialize_style(json.loads(json.dumps(strand_style.serialize_style(record)))) == record
    assert strand_style.serialize_style(None) is None
    copy = strand_style.copy_style(record)
    copy['edge'] = 1
    assert record['edge'] == 20
    assert strand_style.styles_equal(None, None)
    assert not strand_style.styles_equal(record, None)


def test_effective_style_follows_switch_default_own_and_top_strand():
    canvas = StyleCanvas(enabled=False)
    a, b, mask = crossing(canvas)
    assert strand_style.effective_style(a) is None  # switch off
    a.strand_style = strand_style.preset_style('tube')
    assert strand_style.effective_style(a) is None  # even with its own record

    canvas.strand_style_enabled = True
    assert strand_style.effective_style(a)['preset'] == 'tube'
    assert strand_style.effective_style(b)['preset'] == 'bevel'  # project default
    assert strand_style.mask_follows_top_strand(mask)
    assert strand_style.effective_style(mask)['preset'] == 'tube'  # top strand's
    mask.strand_style = strand_style.preset_style('soft')
    assert not strand_style.mask_follows_top_strand(mask)
    assert strand_style.effective_style(mask)['preset'] == 'soft'
    mask.strand_style = strand_style.preset_style('classic')
    assert strand_style.effective_style(mask) is None  # flat = classic look

    canvas.default_strand_style = strand_style.preset_style('classic')
    assert strand_style.effective_style(b) is None
    b.canvas = None
    assert strand_style.effective_style(b) is None


def test_project_block_round_trip_and_absent_block_means_off():
    canvas = StyleCanvas(enabled=False, default=strand_style.FACTORY_DEFAULT)
    assert strand_style.serialize_project_style(canvas) is None  # nothing to save
    canvas.strand_style_enabled = True
    canvas.default_strand_style = strand_style.preset_style('soft')
    data = json.loads(json.dumps(strand_style.serialize_project_style(canvas)))
    other = SimpleNamespace()
    strand_style.apply_project_style(other, data)
    assert other.strand_style_enabled is True
    assert other.default_strand_style == strand_style.preset_style('soft')
    strand_style.apply_project_style(other, None)
    assert other.strand_style_enabled is False
    assert other.default_strand_style == strand_style.factory_default()


# ----------------------------------------------------------------------------
# Colours and geometry
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("light, lit_side", [(90, 'top'), (135, 'top'), (270, 'bottom'), (300, 'bottom')])
def test_the_side_facing_the_light_is_lighter(light, lit_side):
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    strand.strand_style = strand_style.normalize_style({'preset': 'tube', 'light': light})
    image = render([strand])
    plain = lightness(render([make_strand()]), 160, 120)
    top, middle, bottom = lightness(image, 160, 102), lightness(image, 160, 120), lightness(image, 160, 138)
    assert abs(middle - plain) <= 1  # the middle keeps the fill colour
    lit, shaded = (top, bottom) if lit_side == 'top' else (bottom, top)
    assert lit > plain + 15
    assert shaded < plain - 15


def test_light_along_the_strand_leaves_both_edges_plain():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    strand.strand_style = strand_style.normalize_style({'preset': 'tube', 'light': 0})
    image = render([strand])
    plain = lightness(render([make_strand()]), 160, 120)
    assert abs(lightness(image, 160, 102) - plain) <= 2
    assert abs(lightness(image, 160, 138) - plain) <= 2


def test_band_colours_mix_toward_white_and_black_and_keep_alpha():
    fill = QColor(100, 150, 200)
    style = strand_style.preset_style('tube')
    lit = strand_style.band_color(fill, style, 1.0)
    shaded = strand_style.band_color(fill, style, -1.0)
    flat = strand_style.band_color(fill, style, 0.0)
    assert lit.red() > fill.red() and lit.blue() > fill.blue()
    assert shaded.red() < fill.red() and shaded.blue() < fill.blue()
    assert flat.rgb() == fill.rgb()
    assert strand_style.mix(QColor(10, 20, 30, 77), QColor('white'), 0.5).alpha() == 77


def test_edge_width_sets_how_far_the_band_reaches():
    canvas = StyleCanvas()
    narrow = canvas.add(make_strand())
    wide = canvas.add(make_strand(layer_name="2_1"))
    narrow.strand_style = strand_style.normalize_style({'edge': 10, 'highlight': 60, 'shade': 60, 'light': 90})
    wide.strand_style = strand_style.normalize_style({'edge': 40, 'highlight': 60, 'shade': 60, 'light': 90})
    plain = render([make_strand()])

    def reach(strand):
        image = render([strand])
        return sum(1 for y in range(97, 143) if image.pixel(160, y) != plain.pixel(160, y))

    assert reach(wide) > reach(narrow) + 10


def test_bevel_stays_inside_the_fill_and_leaves_the_stroke_alone():
    canvas = StyleCanvas()
    styled = canvas.add(make_strand(cp1=(100, 40), cp2=(220, 200)))
    styled.strand_style = strand_style.preset_style('tube')
    classic = make_strand(cp1=(100, 40), cp2=(220, 200))
    changed = diff(render([styled]), render([classic]))
    assert changed, "the bevel paints something"
    fill = covered(styled.get_path_for_fill() if hasattr(styled, 'get_path_for_fill') else _fill_path(styled))
    outside = changed - fill
    # Only anti-aliased fill-edge pixels may differ outside the fully covered fill
    assert len(outside) <= 0.02 * len(changed), len(outside)


def _fill_path(strand):
    from PyQt5.QtGui import QPainterPathStroker
    stroker = QPainterPathStroker()
    stroker.setWidth(strand.width + 1)
    stroker.setCapStyle(Qt.FlatCap)
    stroker.setJoinStyle(Qt.MiterJoin)
    return stroker.createStroke(strand.get_path())


def _breaks(runs):
    """How many runs do not start on the run before them."""
    return sum(1 for first, second in zip(runs, runs[1:]) if second[2][0] not in first[2][:-1])


# A strand's centre line goes through the point between its two control
# points, and turns there: sharply (tighter than the strand's half width)
# when they are pulled far out, as here
PEAK = dict(start=(60, 225), end=(260, 225), cp1=(30, 70), cp2=(290, 70))
# and only gently when they are near the straight line
SWAY = dict(start=(30, 120), end=(290, 120), cp1=(110, 112), cp2=(210, 128))


def test_bevel_follows_a_curve_without_gaps():
    arch = QPainterPath(QPointF(40, 200))
    arch.cubicTo(QPointF(100, 40), QPointF(220, 40), QPointF(280, 200))
    width = 46
    runs = strand_style.band_runs(arch, width, QColor(FILL), strand_style.preset_style('tube'))
    assert len(runs) > 4  # the colour changes along the arch
    # Consecutive runs on one side overlap: each starts on a sample the run
    # before it already covers (two samples back from its end), so no
    # anti-aliased seam shows between them. The only run that does not is
    # the first one on the other side of the strand.
    assert _breaks(runs) == 1
    assert all(len(run) == 3 for run in runs), "no band is cut on a gentle curve"
    # At the top of the arch (lit from the top left) the outside edge is
    # lighter and the inside edge darker
    image = QImage(SIZE[0], SIZE[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(FILL))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    strand_style.paint_runs(painter, runs)
    painter.end()
    apex = arch.pointAtPercent(0.5)
    x, y = int(round(apex.x())), apex.y()
    plain = QColor(FILL).lightness()
    assert lightness(image, x, int(round(y - width / 2 + 3))) > plain + 10
    assert lightness(image, x, int(round(y + width / 2 - 3))) < plain - 10
    assert lightness(image, x, int(round(y))) == plain  # the middle stays plain
    # A strand that only sways is whole too
    strand = make_strand(**SWAY)
    runs = strand_style.band_runs(strand.get_path(), strand.width, QColor(FILL), strand_style.preset_style('tube'))
    assert _breaks(runs) == 1 and all(len(run) == 3 for run in runs)


def test_a_bend_tighter_than_the_strand_breaks_the_inside_band_and_mitres_it():
    """Where the strand turns tighter than its half width, its inside edge
    is a notch, not a curve: the inside band stops on each side of it and
    the two ends are cut on the line that halves the notch."""
    strand = make_strand(**PEAK)
    style = strand_style.preset_style('tube')
    runs = strand_style.band_runs(strand.get_path(), strand.width, QColor(strand.color), style)
    assert _breaks(runs) == 2  # the other side, and the notch
    clipped = [run for run in runs if len(run) > 3]
    assert len(clipped) == 2  # the two ends that meet at the notch
    apex = strand.get_path().pointAtPercent(0.5)
    notch = QPointF(apex.x(), apex.y() + strand.width / 2.0)
    for run in clipped:
        # both are inside-band runs, next to the notch
        assert min((x - notch.x()) ** 2 + (y - notch.y()) ** 2 for x, y in run[2]) < strand.width ** 2
    # The two cuts are the two sides of one line: no point is kept by both
    first, second = clipped[0][3][0], clipped[1][3][0]
    assert first.intersected(second).boundingRect().width() * first.intersected(second).boundingRect().height() < 1.0
    # The outside band is whole: it still goes over the top, lighter than the fill
    canvas = StyleCanvas()
    styled = canvas.add(make_strand(**PEAK))
    styled.strand_style = style
    image, plain_image = render([styled]), render([make_strand(**PEAK)])
    top = (int(round(apex.x())), int(round(apex.y() - strand.width / 2 + 3)))
    assert lightness(image, *top) > lightness(plain_image, *top) + 10


def test_classic_and_switch_off_are_pixel_identical_to_the_plain_rendering():
    reference = render([make_strand(cp1=(100, 40), cp2=(220, 200))])
    canvas = StyleCanvas(enabled=False)
    off = canvas.add(make_strand(cp1=(100, 40), cp2=(220, 200)))
    off.strand_style = strand_style.preset_style('tube')
    assert not diff(render([off]), reference)

    canvas_on = StyleCanvas(enabled=True, default='classic')
    classic = canvas_on.add(make_strand(cp1=(100, 40), cp2=(220, 200)))
    assert not diff(render([classic]), reference)


def test_transparent_fills_are_left_plain():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand(color=QColor(200, 170, 230, 120)))
    strand.strand_style = strand_style.preset_style('tube')
    plain = make_strand(color=QColor(200, 170, 230, 120))
    assert not diff(render([strand]), render([plain]))


def test_bands_run_just_past_each_end_and_to_the_tip_of_a_styled_end():
    import end_style  # noqa: F401  (the Stylize End Side feature)
    overlap = strand_style.JOINT_OVERLAP
    strand = make_strand()
    # A plain end: 2 px past it, under the clip, so the band is solid to the
    # end line. (Further would show as a bar where the end lies over the
    # strand's own body.)
    assert strand_style._free_end_extension(strand) == (overlap, overlap)
    strand.has_circles = [True, False]
    assert strand_style._free_end_extension(strand) == (overlap, overlap)
    # A styled end that reaches past the end point is shaded to its tip
    strand.set_end_style(1, {'shape': 'pointed', 'depth': 0.8})
    reach = strand.get_end_extent_shift(1)
    assert reach > 5
    assert strand_style._free_end_extension(strand) == (overlap, reach + overlap)


def test_band_ends_are_square_to_a_wide_curved_strand():
    """The bands start on the strand's end line: the two band ends are level
    across the strand (they used to miss it on a wide strand, whose
    direction at the end was taken from the flattened curve)."""
    strand = make_strand(start=(40, 200), end=(280, 200), cp1=(40, 60), cp2=(200, 40), width=120)
    points, normals = strand_style._sample_path(strand.get_path(), strand_style._band_step(strand.width))
    # the curve leaves (40, 200) straight up, towards its first control point
    assert points[0] == (40.0, 200.0)
    assert abs(normals[0][0]) == pytest.approx(1.0, abs=1e-6) and abs(normals[0][1]) < 1e-6
    runs = strand_style.band_runs(strand.get_path(), strand.width, QColor(strand.color),
                                  strand_style.preset_style('tube'), (2.0, 2.0))
    starts = sorted(run[2][0] for run in runs if abs(run[2][0][1] - 202.0) < 1e-6)
    assert len(starts) == 2, starts  # one band a side, both 2 px before the end line
    assert starts[1][0] - starts[0][0] == pytest.approx(120 - 120 * 0.30, abs=1e-6)  # Tube: a 30 % band


def test_attached_strand_is_shaded_too():
    canvas = StyleCanvas()
    parent = canvas.add(make_strand(end=(200, 120), cp2=(150, 120)))
    child = AttachedStrand(parent, parent.end, 1)
    child.update(QPointF(280, 40))
    child.layer_name = "1_2"
    child.shadow_only = False
    canvas.add(child)
    assert child.strand_style is None
    plain_canvas = StyleCanvas(enabled=False)
    plain_parent = plain_canvas.add(make_strand(end=(200, 120), cp2=(150, 120)))
    plain_child = AttachedStrand(plain_parent, plain_parent.end, 1)
    plain_child.update(QPointF(280, 40))
    plain_child.layer_name = "1_2"
    plain_child.shadow_only = False
    plain_canvas.add(plain_child)
    changed = diff(render([parent, child]), render([plain_parent, plain_child]))
    # Pixels along the attached strand (upper right) changed as well
    assert any(x > 215 and y < 100 for (x, y) in changed)


def _joined(canvas, child_end):
    """1_1 running right to (200, 120), and 1_2 attached at its end, going
    to ``child_end``: a joint with its rounded disc."""
    parent = canvas.add(make_strand(start=(40, 120), end=(200, 120), cp1=(90, 120), cp2=(150, 120)))
    child = AttachedStrand(parent, parent.end, 1)
    child.update(QPointF(*child_end))
    child.layer_name = "1_2"
    child.shadow_only = False
    parent.has_circles = [False, True]
    child.has_circles = [True, False]
    if child not in parent.attached_strands:
        parent.attached_strands.append(child)
    canvas.add(child)
    for strand in (parent, child):
        strand.update_shape()
    return parent, child


def _hide_joint_outline(child):
    """What the app does for a joint drawn without its rounded outline."""
    child.start_circle_stroke_color = QColor(0, 0, 0, 0)


def _plan(strand):
    path = strand.get_path()
    return strand_style._joint_plan(strand, path, strand_style._path_signature(path), QColor(strand.color),
                                    strand_style.effective_style(strand))


def test_joint_without_its_outline_has_no_notch_in_the_bands():
    canvas = StyleCanvas()
    parent, child = _joined(canvas, (300, 120))
    _hide_joint_outline(child)
    parent.strand_style = child.strand_style = strand_style.preset_style('tube')
    image = render([parent, child])
    for y in (100, 140):  # the lit and the shaded band
        row = [lightness(image, x, y) for x in range(150, 251)]
        assert max(row) - min(row) <= 4, (y, min(row), max(row))
    # nothing is cut away from the strand's own bands at a straight joint
    assert _plan(child)['keep'] is None


def test_joint_with_its_outline_is_a_rounded_cap_with_the_bands_round_it():
    """With the outline drawn the child's end reads as a rounded cap lying
    over its parent: the bands follow that outline, round the rim."""
    canvas = StyleCanvas()
    parent, child = _joined(canvas, (300, 120))
    parent.strand_style = child.strand_style = strand_style.preset_style('tube')
    styled = render([parent, child])
    plain = _render_off(canvas, [parent, child])
    # The cap's tip points back along the parent, at (200 - 23, 120): its rim
    # there faces left, towards the light
    x, y = 200 - 23 + 3, 120
    assert lightness(plain, x, y) == QColor(FILL).lightness()
    assert lightness(styled, x, y) > lightness(plain, x, y) + 5
    # and the middle of the cap is left plain
    assert styled.pixel(192, 120) == plain.pixel(192, 120)
    # The plan is one ring over the whole cap, and nothing borrowed from the parent
    assert len(_plan(child)['ops']) == 1


@pytest.mark.parametrize("child_end, mitred", [((300, 120), False), ((300, 40), True), ((200, 20), True),
                                                ((140, 40), True), ((110, 60), False), ((60, 100), False)])
def test_seamless_bend_meets_its_partner_on_a_mitre_line(child_end, mitred):
    """Without the outline two strands of one width read as one: where the
    joint bends, their inside bands meet on the line that halves the bend
    (the strand's own bands are cut away beyond it). A straight joint, and a
    strand folded back over its partner (under 45° between the two), are cut
    on the strand's own end."""
    canvas = StyleCanvas()
    parent, child = _joined(canvas, child_end)
    _hide_joint_outline(child)
    plan = _plan(child)
    assert (plan['keep'] is not None) == mitred
    # the parent's bands are put back over the child's disc
    assert len(plan['ops']) >= 2
    # and the picture has no stray colours and nothing outside the fills
    _assert_only_shades_the_fill(canvas, [parent, child])


def test_seamless_bend_keeps_the_partner_band_on_its_side_of_the_mitre():
    """A 60° bend to the lower right: the parent's shaded bottom band stops
    on the mitre line. Past it, inside the child, the child's own (lit)
    inside band shows, not a dark bar to the parent's end."""
    canvas = StyleCanvas(default='tube')
    parent, child = _joined(canvas, (255, 215))
    _hide_joint_outline(child)
    styled = render([parent, child])
    plain = QColor(FILL).lightness()
    # the parent's bottom band, well before the joint
    assert lightness(styled, 150, 136) < plain - 10
    # 12 px into the child, on its inside band (which faces the light)
    assert lightness(styled, 197, 136) > plain + 5
    # and the child's own bands start at the mitre, not at the joint's far side
    assert lightness(styled, 214, 128) == plain


def test_joint_of_another_width_keeps_its_own_cap():
    canvas = StyleCanvas()
    parent, child = _joined(canvas, (300, 60))
    child.width = 30
    child.update_shape()
    _hide_joint_outline(child)
    plan = _plan(child)
    # no partner bands inside a cap of another width: only its own ring
    assert len(plan['ops']) == 1 and plan['keep'] is None
    _assert_only_shades_the_fill(canvas, [parent, child])


@pytest.mark.parametrize("flag", ["is_hidden", "shadow_only"])
def test_a_partner_that_is_not_painted_is_not_continued(flag):
    canvas = StyleCanvas()
    parent, child = _joined(canvas, (300, 60))
    _hide_joint_outline(child)
    assert len(_plan(child)['ops']) >= 2
    setattr(parent, flag, True)
    plan = _plan(child)
    assert len(plan['ops']) == 1 and plan['keep'] is None


def test_oval_cap_carries_the_bands_round_the_oval():
    """With elliptical end caps the cap reaches half the partner's width
    past the joint: the ring follows that ellipse."""
    width, depth, band = 46.0, 70.0, 46.0 * 0.30
    runs = strand_style.cap_runs((100.0, 100.0), (1.0, 0.0), width, QColor(FILL), strand_style.preset_style('tube'), depth)
    points = [point for run in runs for point in run[2]]
    assert max(x for x, _y in points) == pytest.approx(100 + depth - band / 2, abs=0.05)
    assert max(y for _x, y in points) == pytest.approx(100 + width / 2 - band / 2, abs=0.05)
    for x, y in points:
        assert ((x - 100) / (depth - band / 2)) ** 2 + ((y - 100) / (width / 2 - band / 2)) ** 2 == pytest.approx(1.0)
    round_cap = strand_style.cap_runs((100.0, 100.0), (1.0, 0.0), width, QColor(FILL), strand_style.preset_style('tube'))
    assert max(x for run in round_cap for x, _y in run[2]) == pytest.approx(100 + width / 2 - band / 2, abs=0.05)


def test_three_strands_on_one_joint_render():
    canvas = StyleCanvas(default='tube')
    parent, child = _joined(canvas, (300, 60))
    other = AttachedStrand(parent, parent.end, 1)
    other.update(QPointF(290, 200))
    other.layer_name = "1_3"
    other.shadow_only = False
    other.has_circles = [True, False]
    parent.attached_strands.append(other)
    canvas.add(other)
    other.update_shape()
    for strand in (child, other):
        _hide_joint_outline(strand)
    _assert_only_shades_the_fill(canvas, [parent, child, other])


def test_u_turn_joint_carries_the_bands_round_the_disc():
    canvas = StyleCanvas()
    parent, child = _joined(canvas, (60, 166))
    styled = render([parent, child])
    canvas.strand_style_enabled = False
    plain = render([parent, child])
    canvas.strand_style_enabled = True
    # Right of the joint, on the rim of the disc: facing away from the
    # light (from the top left), so darker than the plain fill
    x, y = 200 + 23 - 3, 120
    assert lightness(styled, x, y) < lightness(plain, x, y) - 10
    # and above the joint the rim faces the light: lighter
    assert lightness(styled, 200, 120 - 23 + 3) > lightness(plain, 200, 120 - 23 + 3) + 10


def test_styled_end_is_shaded_inside_its_shape():
    import end_style  # noqa: F401  (the Stylize End Side feature)
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    strand.set_end_style(1, {'shape': 'pointed', 'depth': 0.8})
    strand.strand_style = strand_style.preset_style('tube')
    plain_canvas = StyleCanvas(enabled=False)
    plain = plain_canvas.add(make_strand())
    plain.set_end_style(1, {'shape': 'pointed', 'depth': 0.8})
    styled_image, plain_image = render([strand]), render([plain])
    changed = diff(styled_image, plain_image)
    assert any(x > 280 for (x, y) in changed), "bands reach into the pointed tip"
    # And never paint over the background outside the strand
    background = {(x, y) for y in range(SIZE[1]) for x in range(SIZE[0])
                  if plain_image.pixelColor(x, y) == QColor('white')}
    assert len(changed & background) <= 3


# ----------------------------------------------------------------------------
# Extreme shapes
# ----------------------------------------------------------------------------
BIG = (400, 320)
SHAPES = {
    'peak': dict(start=(100, 285), end=(300, 285), cp1=(70, 130), cp2=(330, 130)),
    'hairpin': dict(start=(170, 300), end=(230, 300), cp1=(170, -150), cp2=(230, -150)),
    'loop': dict(start=(60, 280), end=(340, 280), cp1=(480, 20), cp2=(-80, 20)),
    'cusp': dict(start=(100, 260), end=(300, 260), cp1=(300, 80), cp2=(100, 80)),
    'near_cusp': dict(start=(100, 260), end=(300, 260), cp1=(280, 80), cp2=(120, 80)),
    'tiny_loop': dict(start=(100, 200), end=(300, 200), cp1=(330, 120), cp2=(70, 120)),
    's_bend': dict(start=(60, 80), end=(340, 240), cp1=(460, 80), cp2=(-60, 240)),
    'doubled_back': dict(start=(100, 160), end=(300, 160), cp1=(380, 160), cp2=(20, 160)),
    'hook': dict(start=(60, 260), end=(200, 200), cp1=(520, 260), cp2=(220, -120)),
    'point': dict(start=(200, 160), end=(200, 160), cp1=(200, 160), cp2=(200, 160)),
    'stub': dict(start=(200, 160), end=(203, 160), cp1=(201, 160), cp2=(202, 160)),
}
HARSH = {'preset': 'custom', 'edge': 50, 'highlight': 100, 'shade': 100, 'light': 60}


def _assert_only_shades_the_fill(canvas, layers, size=SIZE, fills=(FILL, FILL2)):
    """The bevel only ever tints fill pixels: it leaves the background and
    the strokes alone, and every pixel it changes is a fill colour mixed
    towards white or black, never another colour."""
    styled = render(layers, size)
    plain = _render_off(canvas, layers, size)
    changed = diff(styled, plain)
    def tinted(rgb):  # not a grey: some fill colour is in this pixel
        colour = QColor(rgb)
        return max(colour.red(), colour.green(), colour.blue()) - min(colour.red(), colour.green(), colour.blue()) >= 2
    fill_pixels = {(x, y) for y in range(size[1]) for x in range(size[0]) if tinted(plain.pixel(x, y))}
    assert not (changed - grow(fill_pixels, 1)), sorted(changed - grow(fill_pixels, 1))[:5]
    hues = [QColor(fill).hsvHue() for fill in fills]
    for (x, y) in changed & fill_pixels:
        colour = QColor(styled.pixel(x, y))
        if colour.hsvSaturation() > 40 and colour.value() > 60:  # (near white / black has no hue)
            assert min(min(abs(colour.hsvHue() - hue), 360 - abs(colour.hsvHue() - hue)) for hue in hues) <= 15, (x, y)
    return changed


@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("width", [3, 16, 46, 90])
def test_extreme_shapes_only_shade_their_own_fill(shape, width):
    for style in (strand_style.preset_style('tube'), HARSH):
        canvas = StyleCanvas()
        strand = canvas.add(make_strand(width=width, stroke_width=3, **SHAPES[shape]))
        strand.strand_style = dict(style)
        changed = _assert_only_shades_the_fill(canvas, [strand], BIG)
        if shape not in ('point', 'stub') and width >= 16:
            assert len(changed) > 50, "the strand is shaded"


def test_band_reaches_the_end_line_where_a_wide_strand_hooks_at_its_end():
    """A wide strand whose centre line turns tighter than its half width
    right at its end: the inside band is carried straight on to the end
    line (it used to stop short, leaving a plain wedge in the corner)."""
    canvas = StyleCanvas()
    strand = canvas.add(make_strand(width=90, stroke_width=3, **SHAPES['peak']))
    strand.strand_style = dict(HARSH)
    points, normals = strand_style._sample_path(strand.get_path(), strand_style._band_step(strand.width))
    assert max(abs(c) for c in strand_style._curvature(points, normals)[-4:]) * strand.width / 2 > 1, "hooked end"
    (ex, ey), (nx, ny) = points[-1], normals[-1]
    tx, ty = ny, -nx
    side = 1 if nx < 0 else -1  # the inside of the turn, on the left of the picture
    styled, plain = render([strand], BIG), _render_off(canvas, [strand], BIG)
    for across in (8, 14, 20, 30):
        for back in (2.5, 5.0):
            x = int(round(ex + nx * side * (strand.width / 2 - across) - tx * back))
            y = int(round(ey + ny * side * (strand.width / 2 - across) - ty * back))
            assert lightness(plain, x, y) == QColor(FILL).lightness(), (x, y)
            assert lightness(styled, x, y) < lightness(plain, x, y) - 40, (across, back)


def test_a_strand_lying_over_itself_has_no_band_on_the_covered_edge():
    """A loop: where the strand crosses itself, the edges that end up inside
    its own body are no edges, and get no band."""
    canvas = StyleCanvas()
    strand = canvas.add(make_strand(**SHAPES['loop']))
    strand.strand_style = strand_style.preset_style('tube')
    points, normals = strand_style._sample_path(strand.get_path(), 2.0)
    # where the centre line crosses itself
    crossing_point = None
    for i in range(len(points) - 1):
        for j in range(i + 20, len(points) - 1):
            (ax, ay), (bx, by), (cx, cy), (dx, dy) = points[i], points[i + 1], points[j], points[j + 1]
            det = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
            if abs(det) < 1e-9:
                continue
            t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / det
            u = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / det
            if 0 <= t <= 1 and 0 <= u <= 1:
                crossing_point = (ax + (bx - ax) * t, ay + (by - ay) * t)
    assert crossing_point is not None
    styled, plain = render([strand], BIG), _render_off(canvas, [strand], BIG)
    cx, cy = (int(round(v)) for v in crossing_point)
    # round the crossing both passes cover each other: all plain
    for dx in range(-8, 9):
        for dy in range(-8, 9):
            assert styled.pixel(cx + dx, cy + dy) == plain.pixel(cx + dx, cy + dy), (dx, dy)
    # and no band sample has its edge inside the strand's own body
    body = strand_style._body(points, strand.width - 6.0)
    body.setFillRule(Qt.WindingFill)
    runs = strand_style.band_runs(strand.get_path(), strand.width, QColor(strand.color), strand.strand_style)
    assert runs
    half_band = strand.width * 0.30 / 2.0
    centre = strand_style._path_of(points)
    for run in runs:
        if len(run) > 3:
            continue  # a mitred end is carried past the notch on purpose (and clipped)
        for x, y in run[2]:
            # a band's middle is half a band inside its edge; push it back out
            nearest = centre.pointAtPercent(centre.percentAtLength(_nearest_length(points, (x, y))))
            away = math.hypot(x - nearest.x(), y - nearest.y()) or 1.0
            ex, ey = x + (x - nearest.x()) / away * half_band, y + (y - nearest.y()) / away * half_band
            assert not body.contains(QPointF(ex, ey)), (x, y)


def _nearest_length(points, point):
    best, best_distance, travelled = 0.0, float('inf'), 0.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length = math.hypot(bx - ax, by - ay)
        distance = math.hypot(point[0] - ax, point[1] - ay)
        if distance < best_distance:
            best, best_distance = travelled, distance
        travelled += length
    return best


def test_degenerate_lines_make_no_bands_and_do_not_fail():
    style = strand_style.preset_style('tube')
    fill = QColor(FILL)
    assert strand_style.band_runs(QPainterPath(), 46, fill, style) == []
    dot = QPainterPath(QPointF(10, 10))
    dot.lineTo(QPointF(10, 10))
    assert strand_style.band_runs(dot, 46, fill, style) == []
    line = QPainterPath(QPointF(10, 10))
    line.lineTo(QPointF(200, 10))
    assert strand_style.band_runs(line, 0, fill, style) == []
    assert strand_style.band_runs(line, -5, fill, style) == []
    assert strand_style.band_runs(line, 46, fill, None) == []
    assert strand_style.band_runs(line, 46, fill, {'edge': float('inf')}) == []
    assert strand_style.cap_runs((0, 0), (1, 0), 0, fill, style) == []
    assert len(strand_style.band_runs(line, 0.5, fill, style)) == 2
    assert len(strand_style.band_runs(line, 5000, fill, style)) == 2


@pytest.mark.parametrize("zoom", [0.1, 0.5, 3.0, 12.0])
def test_bevel_scales_with_the_view(zoom):
    """Zoomed in or out the bands keep their share of the strand."""
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    strand.strand_style = strand_style.preset_style('tube')

    def view(enabled):
        canvas.strand_style_enabled = enabled
        image = QImage(SIZE[0], SIZE[1], QImage.Format_ARGB32_Premultiplied)
        image.fill(QColor('white'))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(160, 120)
        painter.scale(zoom, zoom)
        painter.translate(-160, -120)
        strand.draw(painter)
        painter.end()
        return image
    styled, plain = view(True), view(False)
    column = [y for y in range(SIZE[1]) if styled.pixel(160, y) != plain.pixel(160, y)]
    if zoom < 0.2:
        assert 0 < len(column) <= 7  # a 4.6 px strand, shaded edge to edge at most
        return
    top = [y for y in column if y < 120]
    bottom = [y for y in column if y > 120]
    band = strand.width * 0.30 * zoom
    assert top or band > SIZE[1]
    if top and 120 - strand.width / 2 * zoom > 2:
        assert len(top) == pytest.approx(band, abs=2.5)
        assert len(bottom) == pytest.approx(band, abs=2.5)


# ----------------------------------------------------------------------------
# The kept bands (cache)
# ----------------------------------------------------------------------------
def _count_builds(monkeypatch):
    calls = []
    real = strand_style._bands
    monkeypatch.setattr(strand_style, '_bands', lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    return calls


def test_bands_are_made_once_and_kept_between_repaints(monkeypatch):
    calls = _count_builds(monkeypatch)
    canvas = StyleCanvas(default='tube')
    parent, child = _joined(canvas, (300, 60))
    _hide_joint_outline(child)
    a, b, mask = crossing(canvas)
    layers = [parent, child, a, b, mask]
    first = render(layers)
    made = len(calls)
    assert made >= 5
    for _ in range(3):
        assert not diff(render(layers), first)
    assert len(calls) == made, "repainting an unchanged picture makes no bands"


@pytest.mark.parametrize("change", ["move", "bend", "width", "colour", "style", "default", "light"])
def test_kept_bands_are_never_stale(change):
    """After any change the strand paints exactly as a strand that was never
    painted before would."""
    def build():
        canvas = StyleCanvas(default='tube')
        return canvas, canvas.add(make_strand(**SWAY))

    def apply(canvas, strand):
        if change == "move":
            strand.end = QPointF(270, 180)
        elif change == "bend":
            strand.control_point1 = QPointF(60, 20)
        elif change == "width":
            strand.width = 30
        elif change == "colour":
            strand.color = QColor(FILL2)
        elif change == "style":
            strand.strand_style = strand_style.preset_style('soft')
        elif change == "default":
            canvas.default_strand_style = strand_style.preset_style('bevel')
        elif change == "light":
            strand.strand_style = dict(strand_style.preset_style('tube'), light=300)
        strand.update_shape()
        strand.update_side_line()

    canvas, strand = build()
    before = render([strand])  # fills the cache
    apply(canvas, strand)
    after = render([strand])
    fresh_canvas, fresh = build()
    apply(fresh_canvas, fresh)
    assert diff(before, after), "the change shows"
    assert not diff(after, render([fresh]))


@pytest.mark.parametrize("change", ["partner moves", "partner colour", "partner width", "outline shown", "partner hidden"])
def test_kept_joint_bands_follow_the_partner(change):
    def build():
        canvas = StyleCanvas(default='tube')
        parent, child = _joined(canvas, (300, 60))
        _hide_joint_outline(child)
        return canvas, parent, child

    def apply(parent, child):
        if change == "partner moves":
            parent.control_point2 = QPointF(150, 190)
            parent.control_point1 = QPointF(90, 160)
        elif change == "partner colour":
            parent.color = QColor(FILL2)
        elif change == "partner width":
            parent.width = 30
        elif change == "outline shown":
            child.start_circle_stroke_color = QColor(0, 0, 0, 255)
        elif change == "partner hidden":
            parent.is_hidden = True
        for strand in (parent, child):
            strand.update_shape()

    canvas, parent, child = build()
    before = render([parent, child])
    apply(parent, child)
    after = render([parent, child])
    _fresh_canvas, fresh_parent, fresh_child = build()
    apply(fresh_parent, fresh_child)
    assert diff(before, after)
    assert not diff(after, render([fresh_parent, fresh_child]))


def test_kept_bands_do_not_get_into_a_saved_project():
    canvas = StyleCanvas(default='tube')
    a, b, mask = crossing(canvas)
    render([a, b, mask])
    assert a._strand_style_cache
    from save_load_manager import serialize_strand
    text = json.dumps([serialize_strand(layer, canvas, index) for index, layer in enumerate(canvas.strands)])
    assert '_strand_style_cache' not in text


# ----------------------------------------------------------------------------
# Masks and edited masks
# ----------------------------------------------------------------------------
def test_mask_paints_the_top_strand_bevel_only_inside_the_mask():
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    styled = render([mask])
    canvas.strand_style_enabled = False
    plain = render([mask])
    canvas.strand_style_enabled = True
    changed = diff(styled, plain)
    assert changed, "the mask is shaded"
    inside = covered(mask.get_mask_path())
    # Nothing beyond the mask's own anti-aliased edge
    assert not (changed - grow(inside, 1))


def test_mask_bevel_continues_the_top_strand_seamlessly():
    """Where the mask is, it must look exactly like the top strand does on
    its own: the bands line up across the crossing."""
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    a.strand_style = strand_style.preset_style('tube')
    top_alone = render([a])
    over = render([b, mask])
    inside = covered(mask.get_mask_path(), erode=2)
    assert inside
    mismatched = [p for p in inside if top_alone.pixel(*p) != over.pixel(*p)]
    assert len(mismatched) <= 0.01 * len(inside), len(mismatched)


def test_edited_mask_keeps_the_erased_part_clear():
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    a.strand_style = strand_style.preset_style('tube')
    rect = {'top_left': (150, 90), 'top_right': (200, 90), 'bottom_right': (200, 150), 'bottom_left': (150, 150)}
    mask.deletion_rectangles = [rect]
    if hasattr(mask, 'force_shadow_update'):
        mask.force_shadow_update()
    styled = render([b, mask])
    canvas.strand_style_enabled = False
    plain = render([b, mask])
    canvas.strand_style_enabled = True
    erased = QPainterPath()
    erased.addRect(151, 91, 48, 58)
    erased_pixels = covered(erased)
    # In the erased part the bottom strand shows: only its own bevel may
    # differ there, never the top strand's colour
    for (x, y) in erased_pixels:
        if styled.pixel(x, y) != plain.pixel(x, y):
            colour = styled.pixelColor(x, y)
            assert abs(colour.hue() - QColor(FILL).hue()) > 30 or colour.saturation() < 20, (x, y)
    # The mask still paints the top strand's bevel outside the erased part
    mask_changed = diff(render([mask]), _render_off(canvas, [mask]))
    assert mask_changed
    assert not (mask_changed & erased_pixels)


def _render_off(canvas, layers, size=SIZE):
    canvas.strand_style_enabled = False
    try:
        return render(layers, size)
    finally:
        canvas.strand_style_enabled = True


def test_mask_with_its_own_style_and_classic_mask():
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    a.strand_style = strand_style.preset_style('tube')
    follow = render([mask])
    mask.strand_style = strand_style.preset_style('soft')
    own = render([mask])
    assert diff(follow, own)
    mask.strand_style = strand_style.preset_style('classic')
    assert not diff(render([mask]), _render_off(canvas, [mask]))


def test_full_weave_renders_with_the_feature_on():
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    image = render([a, b, mask])
    assert image.pixelColor(160, 120) != QColor('white')


# ----------------------------------------------------------------------------
# Persistence, undo, duplication
# ----------------------------------------------------------------------------
class PersistencePanel:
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


class PersistenceCanvas:
    def __init__(self, strands=None):
        self.strands = strands or []
        self.groups = {}
        self.strand_colors = {}
        self.selected_strand = None
        self.selected_strand_index = None
        self.newest_strand = None
        self.shadow_enabled = True
        self.show_control_points = False
        self.strand_width = 20
        self.stroke_color = QColor("black")
        self.stroke_width = 4
        self.layer_panel = PersistencePanel()
        self.strand_style_enabled = False
        self.default_strand_style = strand_style.factory_default()

    def update(self):
        pass

    def deselect_strand(self):
        pass

    def clear_strands(self):
        self.strands = []


def persisted_crossing():
    a = make_strand(cp1=(110, 100), cp2=(210, 140), layer_name="1_1")
    b = make_strand(start=(160, 10), end=(160, 230), layer_name="2_1", color=FILL2)
    a.closed_connections = [False, False]
    b.closed_connections = [False, False]
    mask = MaskedStrand(a, b)
    canvas = PersistenceCanvas([a, b, mask])
    for layer in (a, b, mask):
        layer.canvas = canvas
    return canvas, a, b, mask


def test_save_load_round_trips_strand_mask_and_project_styles():
    canvas, a, b, mask = persisted_crossing()
    canvas.strand_style_enabled = True
    canvas.default_strand_style = strand_style.preset_style('soft')
    a.strand_style = strand_style.preset_style('tube')
    mask.strand_style = strand_style.normalize_style({'edge': 22, 'highlight': 33, 'shade': 44, 'light': 210})
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    assert state[strand_style.PROJECT_STATE_KEY]['enabled'] is True
    assert 'strand_style' not in state['strands'][1]  # follows the default: nothing written

    target = PersistenceCanvas()
    loaded = load_strands_from_data(state, target)[0]
    assert target.strand_style_enabled is True
    assert target.default_strand_style == strand_style.preset_style('soft')
    assert loaded[0].strand_style == strand_style.preset_style('tube')
    assert loaded[1].strand_style is None
    assert loaded[2].strand_style['light'] == 210


def test_old_files_load_with_the_feature_off():
    canvas, a, b, mask = persisted_crossing()
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    assert strand_style.PROJECT_STATE_KEY not in state
    for strand_data in state['strands']:
        assert 'strand_style' not in strand_data
    target = PersistenceCanvas()
    target.strand_style_enabled = True
    loaded = load_strands_from_data(state, target)[0]
    assert target.strand_style_enabled is False
    assert all(layer.strand_style is None for layer in loaded)


def _manager(canvas, tmp_path):
    from undo_redo_manager import UndoRedoManager
    canvas.layer_panel.canvas = canvas
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))

    def save(action):
        manager._last_save_time = 0
        manager.save_state(action=action, source='test')
    return manager, save


def test_undo_sees_strand_and_project_style_changes(tmp_path):
    # Plain strands only: the comparison already treats every mask as
    # changed (its control_point_center), so a mask cannot show it here;
    # mask steps are covered by the undo/redo test below.
    canvas, a, b, mask = persisted_crossing()
    canvas.strands.remove(mask)
    manager, save = _manager(canvas, tmp_path)
    save('layer.add')
    manager._last_save_time = 0
    assert manager._would_be_identical_save()
    a.strand_style = strand_style.preset_style('tube')
    assert not manager._would_be_identical_save()
    save('strand.strand_style')
    assert manager._would_be_identical_save()
    canvas.strand_style_enabled = True
    assert not manager._would_be_identical_save()
    save('project.strand_style')
    canvas.default_strand_style = strand_style.preset_style('classic')
    assert not manager._would_be_identical_save()


def test_undo_and_redo_step_through_style_only_changes(tmp_path):
    canvas, a, b, mask = persisted_crossing()
    manager, save = _manager(canvas, tmp_path)
    save('layer.add')
    canvas.strand_style_enabled = True
    save('project.strand_style')
    canvas.strands[0].strand_style = strand_style.preset_style('tube')
    save('strand.strand_style')
    canvas.strands[2].strand_style = strand_style.preset_style('soft')
    save('strand.strand_style')
    assert manager.current_step == 4

    manager.undo()
    assert canvas.strands[2].strand_style is None
    assert canvas.strands[0].strand_style['preset'] == 'tube'
    manager.undo()
    assert canvas.strands[0].strand_style is None
    assert canvas.strand_style_enabled is True
    manager.undo()
    assert manager.current_step == 1
    assert canvas.strand_style_enabled is False
    manager.redo()
    assert canvas.strand_style_enabled is True
    manager.redo()
    assert canvas.strands[0].strand_style['preset'] == 'tube'


def test_group_duplication_copies_the_style():
    from group_layers import GroupPanel
    source = make_strand()
    source.strand_style = strand_style.preset_style('tube')
    target = make_strand(layer_name="1_2")
    GroupPanel.copy_strand_properties(SimpleNamespace(canvas=None), source, target)
    assert target.strand_style == source.strand_style
    assert target.strand_style is not source.strand_style


# ----------------------------------------------------------------------------
# Layer menu
# ----------------------------------------------------------------------------
class _MenuCanvas:
    def __init__(self):
        self.strands = []

    def __getattr__(self, name):
        return lambda *a, **k: None


class LayerPanel(QWidget):
    """Named LayerPanel: show_context_menu finds its panel by class name."""

    def __init__(self):
        super().__init__()
        self.multi_select_mode = False
        self.layer_buttons = []
        self.language_code = 'en'
        self.canvas = _MenuCanvas()

    def __getattr__(self, name):
        return lambda *a, **k: None


_KEEP = []


def menu_for(layer, monkeypatch):
    from numbered_layer_button import NumberedLayerButton
    panel = LayerPanel()
    button = NumberedLayerButton(layer.layer_name, 1, QColor('purple'), parent=panel)
    panel.layer_buttons.append(button)
    panel.canvas.strands.append(layer)
    captured = []
    monkeypatch.setattr(QMenu, 'exec_', lambda self, *a, **k: captured.append(self))
    button.show_context_menu(QPoint(5, 5))
    _KEEP.extend([panel, button])
    return captured[0], button


def menu_labels(menu):
    labels = []
    for action in menu.actions():
        widget = action.defaultWidget() if isinstance(action, QWidgetAction) else None
        labels.append('---' if action.isSeparator() else
                      widget.text() if widget is not None and hasattr(widget, 'text') else action.text())
    return labels


def strand_style_action(menu, key='strand_style_menu'):
    label = translations['en'][key]
    for action in menu.actions():
        widget = action.defaultWidget() if isinstance(action, QWidgetAction) else None
        if widget is not None and hasattr(widget, 'text') and widget.text() == label:
            return action
    return None


@pytest.mark.parametrize("kind", ['strand', 'attached', 'mask'])
def test_layer_menu_offers_strand_style_for_every_layer_type(kind, monkeypatch):
    """A strand has the pair Change Color, Stroke Color and Width have: Strand Style… for its
    whole set and Strand Style (This Layer Only)…, right after them. A mask has one entry."""
    a = make_strand()
    a.closed_connections = [False, False]
    layer = a
    if kind == 'attached':
        layer = AttachedStrand(a, a.end, 1)
        layer.update(QPointF(300, 40))
        layer.layer_name = "1_2"
    elif kind == 'mask':
        b = make_strand(start=(160, 10), end=(160, 230), layer_name="2_1")
        layer = MaskedStrand(a, b)
    menu, button = menu_for(layer, monkeypatch)
    opened = []
    monkeypatch.setattr(type(button), 'open_strand_style_dialog',
                        lambda self, s, p, scope='layer': opened.append((s, scope)))
    _ = translations['en']
    labels = menu_labels(menu)
    if kind == 'mask':
        assert strand_style_action(menu, 'strand_style_layer_menu') is None
        strand_style_action(menu).trigger()
        assert opened == [(layer, 'layer')]
        return
    width_at = labels.index(_['change_layer_width'])
    assert labels[width_at + 1:width_at + 3] == [_['strand_style_menu'], _['strand_style_layer_menu']]
    assert labels.count(_['strand_style_menu']) == 1
    strand_style_action(menu).trigger()
    strand_style_action(menu, 'strand_style_layer_menu').trigger()
    assert opened == [(layer, 'set'), (layer, 'layer')]


# ----------------------------------------------------------------------------
# Dialog
# ----------------------------------------------------------------------------
class MainWindow(QWidget):
    current_theme = 'default'


def open_dialog(layer, canvas, language='en', theme='default', scope='layer'):
    panel = SimpleNamespace(language_code=language, canvas=canvas)
    window = MainWindow()
    window.current_theme = theme
    host = QWidget(window)
    dialog = StrandStyleDialog(layer, panel, host, scope=scope)
    _KEEP.extend([window, host, dialog, canvas])
    return dialog


def two_sets(canvas):
    """Set 1 (1_1, 1_2) and set 2 (2_1); mask 1_1_2_1 (set 1 on top) and 2_1_1_2 (set 2 on top)."""
    a = make_strand(cp1=(110, 100), cp2=(210, 140), layer_name="1_1")
    a2 = make_strand(start=(30, 60), end=(290, 60), cp1=(110, 60), cp2=(210, 60), layer_name="1_2")
    b = make_strand(start=(160, 10), end=(160, 230), cp1=(190, 80), cp2=(130, 160), layer_name="2_1", color=FILL2)
    over = MaskedStrand(a, b)
    under = MaskedStrand(b, a2)
    canvas.add(a, a2, b, over, under)
    return a, a2, b, over, under


def test_set_dialog_styles_the_whole_set_and_its_masks_only():
    canvas = StyleCanvas(enabled=False)
    a, a2, b, over, under = two_sets(canvas)
    assert (over.layer_name, under.layer_name) == ("1_1_2_1", "2_1_1_2")
    dialog = open_dialog(a, canvas, scope='set')
    assert dialog.header_label.text() == 'Set 1 — strand style'
    assert dialog.set_layers() == [a, a2, over]
    dialog.preset_buttons['tube'].click()
    assert canvas.strand_style_enabled is True
    for layer in (a, a2, over):   # every X_ layer: the strands and the mask named after them
        assert layer.strand_style['preset'] == 'tube'
    assert b.strand_style is None and under.strand_style is None   # set 2 untouched ...
    assert strand_style.effective_style(b) is None                  # ... and still plain
    dialog.light_slider.setValue(60)
    assert {layer.strand_style['light'] for layer in (a, a2, over)} == {60}
    dialog.accept()
    save = canvas.undo_redo_manager.saves[-1]
    assert save['detail'] == 'whole set' and save['targets'] == ['1_1', '1_2', '1_1_2_1']
    assert len(canvas.undo_redo_manager.saves) == 1


def test_set_dialog_cancel_reset_and_apply_all():
    canvas = StyleCanvas(enabled=True, default='bevel')
    a, a2, b, over, under = two_sets(canvas)
    b.strand_style = strand_style.preset_style('soft')
    dialog = open_dialog(a2, canvas, scope='set')
    assert dialog.header_label.text() == 'Set 1 — strand style'
    dialog.preset_buttons['tube'].click()
    assert a.strand_style['preset'] == 'tube' and over.strand_style['preset'] == 'tube'
    # Reset: the whole set follows the project default again
    dialog.reset_button.click()
    assert a.strand_style is None and a2.strand_style is None and over.strand_style is None
    # Apply to all strands: the project default, the set following it; set 2 keeps its own
    dialog.preset_buttons['tube'].click()
    dialog.apply_all_box.setChecked(True)
    assert canvas.default_strand_style['preset'] == 'tube'
    assert a.strand_style is None and over.strand_style is None and b.strand_style['preset'] == 'soft'
    assert dialog._own_style_layers() == [b]
    dialog.apply_all_box.setChecked(False)
    assert a.strand_style['preset'] == 'tube' and canvas.default_strand_style['preset'] == 'bevel'
    # Cancel: everything as it was
    dialog.reject()
    assert canvas.default_strand_style['preset'] == 'bevel'
    assert [layer.strand_style for layer in (a, a2, over, under)] == [None] * 4
    assert b.strand_style['preset'] == 'soft' and not canvas.undo_redo_manager.saves


def test_layer_dialog_still_styles_one_layer_and_a_mask_ignores_set_scope():
    canvas = StyleCanvas(enabled=True, default='classic')
    a, a2, b, over, under = two_sets(canvas)
    dialog = open_dialog(a, canvas)
    dialog.preset_buttons['tube'].click()
    assert a.strand_style['preset'] == 'tube' and a2.strand_style is None and over.strand_style is None
    dialog.accept()
    assert canvas.undo_redo_manager.saves[-1]['detail'] == 'this layer'
    mask_dialog = open_dialog(over, canvas, scope='set')
    assert mask_dialog.scope == 'layer' and mask_dialog.set_layers() == [over]


def test_set_header_in_every_language():
    canvas = StyleCanvas()
    a, a2, b, over, under = two_sets(canvas)
    for language in translations:
        if 'strand_style_header_set' not in translations[language]:
            continue
        dialog = open_dialog(a, canvas, language=language, scope='set')
        assert '1' in dialog.header_label.text() and '{' not in dialog.header_label.text(), language


def test_dialog_previews_live_and_cancel_restores_everything():
    canvas = StyleCanvas(enabled=False)
    a, b, mask = crossing(canvas)
    b.strand_style = strand_style.preset_style('soft')
    dialog = open_dialog(a, canvas)
    assert dialog.header_label.text() == 'Layer 1_1 — strand style'
    assert not dialog.use_box.isChecked()

    dialog.preset_buttons['tube'].click()
    assert canvas.strand_style_enabled is True  # editing switches the project on
    assert a.strand_style['preset'] == 'tube'
    # ... without changing the strands that follow the default
    assert strand_style.effective_style(make_strand()) is None
    assert strand_style.is_flat(canvas.default_strand_style)
    dialog.light_slider.setValue(45)
    assert a.strand_style['light'] == 45
    assert canvas.updates > 0

    dialog.apply_all_box.setChecked(True)
    dialog.clear_own_button.click()
    assert b.strand_style is None
    dialog.reject()
    assert canvas.strand_style_enabled is False
    assert canvas.default_strand_style == strand_style.preset_style('bevel')
    assert a.strand_style is None
    assert b.strand_style == strand_style.preset_style('soft')
    assert canvas.undo_redo_manager.saves == []


def test_dialog_ok_saves_one_undo_step():
    canvas = StyleCanvas(enabled=True)
    a, b, mask = crossing(canvas)
    dialog = open_dialog(a, canvas, language='he', theme='dark')
    assert dialog.layoutDirection() == Qt.RightToLeft
    assert dialog.preset_buttons['bevel'].isChecked()  # shows the default it follows
    dialog.shade_slider.setValue(80)
    dialog.accept()
    assert a.strand_style['shade'] == 80 and a.strand_style['preset'] == 'custom'
    saves = canvas.undo_redo_manager.saves
    assert len(saves) == 1 and saves[0]['action'] == 'strand.strand_style'


def test_dialog_apply_to_all_strands_edits_the_project_default():
    canvas = StyleCanvas(enabled=True)
    a, b, mask = crossing(canvas)
    b.strand_style = strand_style.preset_style('soft')
    dialog = open_dialog(a, canvas)
    dialog.apply_all_box.setChecked(True)
    assert dialog.header_label.text() == translations['en']['strand_style_header_all']
    dialog.preset_buttons['tube'].click()
    assert canvas.default_strand_style['preset'] == 'tube'
    assert a.strand_style is None
    assert dialog.own_count_label.isVisibleTo(dialog)
    assert '1' in dialog.own_count_label.text()
    dialog.clear_own_button.click()
    assert b.strand_style is None
    assert not dialog.own_count_label.isVisibleTo(dialog)
    dialog.accept()
    assert canvas.undo_redo_manager.saves[0]['detail'] == 'all strands'


def test_mask_dialog_follows_the_top_strand_until_unticked():
    canvas = StyleCanvas(enabled=True)
    a, b, mask = crossing(canvas)
    a.strand_style = strand_style.preset_style('tube')
    dialog = open_dialog(mask, canvas)
    assert dialog.header_label.text() == 'Mask 1_1_2_1 — strand style'
    assert dialog.follow_box.text() == 'Follow top strand (1_1)'
    assert dialog.follow_box.isChecked()
    assert dialog.preset_buttons['tube'].isChecked()
    assert not dialog.edge_slider.isEnabled()

    dialog.follow_box.setChecked(False)
    assert dialog.edge_slider.isEnabled()
    dialog.preset_buttons['soft'].click()
    assert mask.strand_style['preset'] == 'soft'
    assert a.strand_style['preset'] == 'tube'  # the top strand is untouched
    dialog.reset_button.click()  # back to following
    assert dialog.follow_box.isChecked()
    assert mask.strand_style is None
    dialog.reject()


def test_strand_dialog_reset_follows_the_default_again():
    canvas = StyleCanvas(enabled=True)
    a, b, mask = crossing(canvas)
    a.strand_style = strand_style.preset_style('tube')
    dialog = open_dialog(a, canvas)
    dialog.reset_button.click()
    assert a.strand_style is None
    assert dialog.preset_buttons['bevel'].isChecked()
    dialog.accept()
    assert a.strand_style is None


def test_dialog_preview_shows_the_style():
    canvas = StyleCanvas(enabled=True)
    a, b, mask = crossing(canvas)
    dialog = open_dialog(a, canvas)
    dialog.preset_buttons['classic'].click()
    classic = dialog.preview_label.pixmap().toImage()
    dialog.preset_buttons['tube'].click()
    tube = dialog.preview_label.pixmap().toImage()
    assert classic.size() == tube.size()
    assert diff(classic, tube)
    dialog.reject()


def test_dialog_closing_with_the_window_button_restores():
    canvas = StyleCanvas(enabled=True)
    a, b, mask = crossing(canvas)
    dialog = open_dialog(a, canvas)
    dialog.preset_buttons['tube'].click()
    dialog.close()
    assert a.strand_style is None


# ----------------------------------------------------------------------------
# Settings section
# ----------------------------------------------------------------------------
def test_settings_lines_round_trip():
    record = strand_style.normalize_style({'edge': 12, 'highlight': 34, 'shade': 56, 'light': 78})
    values = [False, strand_style.factory_default()]
    for line in strand_style_settings.settings_lines(True, record):
        assert strand_style_settings.parse_settings_line(line.strip(), values)
    assert values == [True, record]
    assert not strand_style_settings.parse_settings_line('ShadowSelectedOnly: true', values)
    strand_style_settings.parse_settings_line('StrandStyleDefault: {broken', values)
    assert values[1] == record


def test_apply_to_canvas_and_clear_own_styles():
    canvas = StyleCanvas(enabled=False)
    a, b, mask = crossing(canvas)
    a.strand_style = strand_style.preset_style('tube')
    assert strand_style_settings.apply_to_canvas(canvas, True, strand_style.preset_style('soft'))
    assert canvas.strand_style_enabled and canvas.default_strand_style['preset'] == 'soft'
    assert canvas.new_project_strand_style_enabled
    assert not strand_style_settings.apply_to_canvas(canvas, True, strand_style.preset_style('soft'))
    assert not strand_style_settings.apply_to_canvas(canvas, False, strand_style.preset_style('tube'), project=False)
    assert canvas.strand_style_enabled  # project untouched
    assert canvas.new_project_default_strand_style['preset'] == 'tube'
    assert strand_style_settings.clear_own_styles(canvas) == 1
    assert a.strand_style is None


def _settings_section(canvas):
    host = SimpleNamespace(canvas=canvas, current_language='en', current_theme='default',
                           undo_redo_manager=canvas.undo_redo_manager,
                           strand_style_enabled=False, default_strand_style=strand_style.factory_default())
    section = strand_style_settings.StrandStyleSettingsSection(host)
    _KEEP.append(section)
    return section


def test_settings_section_applies_to_the_project_with_one_undo_step():
    canvas = StyleCanvas(enabled=False)
    a, b, mask = crossing(canvas)
    section = _settings_section(canvas)
    section.load_from_canvas()
    assert not section.use_box.isChecked()
    assert not section.sliders['edge'].isEnabled()
    section.use_box.setChecked(True)
    index = section.preset_combo.findData('tube')
    section.preset_combo.setCurrentIndex(index)
    section._on_preset(index)
    assert section.current_style()['preset'] == 'tube'
    section.sliders['light'].setValue(10)
    assert section.preset_combo.currentData() == 'tube'  # the light angle is not part of a preset
    section.sliders['edge'].setValue(31)
    assert section.preset_combo.currentData() == 'custom'
    section.apply()
    assert canvas.strand_style_enabled
    assert canvas.default_strand_style['light'] == 10
    assert canvas.new_project_default_strand_style['light'] == 10
    assert [s['action'] for s in canvas.undo_redo_manager.saves] == ['project.strand_style']
    section.apply()  # nothing changed: no second step
    assert len(canvas.undo_redo_manager.saves) == 1


def test_settings_section_apply_to_all_clears_own_styles_now():
    canvas = StyleCanvas(enabled=False)
    a, b, mask = crossing(canvas)
    mask.strand_style = strand_style.preset_style('soft')
    section = _settings_section(canvas)
    section.load_from_canvas()
    section.apply_all_button.click()
    assert canvas.strand_style_enabled  # switched on with it
    assert mask.strand_style is None
    assert section.status_label.isVisibleTo(section)
    section.reset_button.click()
    assert section.current_style() == strand_style.factory_default()


def test_settings_dialog_page_is_strands_and_style():
    from settings_dialog import SettingsDialog
    dialog = SettingsDialog(None)
    _KEEP.append(dialog)
    assert dialog.categories_list.item(2).text() == translations['en']['strands_style_settings']
    assert dialog.strand_style_section.parent() is not None
    html = dialog.button_explanations_text_browser.toHtml()
    _ = translations['en']
    # The mask menu's one entry; the main and attached strand menus' pair
    assert html.count(_['ctx_strand_style_desc']) == 1
    assert html.count(_['ctx_strand_style_set_desc']) == 2 and html.count(_['ctx_strand_style_layer_desc']) == 2
    assert html.count(_['strand_style_layer_menu']) == 2
    dialog.hide()


def test_new_tab_starts_with_the_new_project_values():
    from strand_drawing_canvas import StrandDrawingCanvas
    canvas = StrandDrawingCanvas()
    _KEEP.append(canvas)
    assert canvas.strand_style_enabled is False
    canvas.new_project_strand_style_enabled = True
    canvas.new_project_default_strand_style = strand_style.preset_style('tube')
    canvas.reset_for_new_tab()
    assert canvas.strand_style_enabled is True
    assert canvas.default_strand_style == strand_style.preset_style('tube')
    assert canvas.default_strand_style is not canvas.new_project_default_strand_style


# ----------------------------------------------------------------------------
# Translations
# ----------------------------------------------------------------------------
def test_every_language_has_every_strand_style_string():
    from strand_style_translations import STRAND_STYLE_TRANSLATIONS
    keys = set(STRAND_STYLE_TRANSLATIONS['en'])
    assert len(keys) >= 35
    for language, table in translations.items():
        missing = sorted(key for key in keys if key not in table)
        assert not missing, (language, missing)
        for key in ('strand_style_header_strand', 'strand_style_header_mask', 'strand_style_follow_top'):
            assert '{layer}' in table[key], (language, key)
        assert '{count}' in table['strand_style_own_count'], language
