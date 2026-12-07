"""Strand Style: bevel shading of strand and mask fills.

Covers the style record, which record a strand or mask paints with, the bands'
colours, that the bevel never leaves the fill (strokes, background and edited
mask areas untouched), that Classic / off is pixel-identical to the plain
rendering, save/load, undo/redo, group duplication, the layer menu item, the
Strand Style dialog, the Settings section and the translations.
"""

import json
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


def test_bevel_follows_a_tight_curve_without_gaps():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand(start=(60, 225), end=(260, 225), cp1=(30, 70), cp2=(290, 70)))
    strand.strand_style = strand_style.preset_style('tube')
    runs = strand_style.band_runs(strand.get_path(), strand.width, QColor(strand.color), strand.strand_style)
    assert len(runs) > 4  # the colour changes along the loop
    # Consecutive runs on one side overlap: each starts on a sample the run
    # before it already covers (two samples back from its end), so no
    # anti-aliased seam shows between them. The only run that does not is
    # the first one on the other side of the strand.
    breaks = sum(1 for first, second in zip(runs, runs[1:]) if second[2][0] not in first[2][:-1])
    assert breaks == 1
    # At the top of the loop (lit from the top left) the outside edge is
    # lighter and the inside edge darker
    image = render([strand])
    plain_image = render([make_strand(start=(60, 225), end=(260, 225), cp1=(30, 70), cp2=(290, 70))])
    apex = strand.get_path().pointAtPercent(0.5)
    assert 30 < apex.y() < SIZE[1] - 30, apex
    x, y = int(round(apex.x())), apex.y()
    outer, inner = (x, int(round(y - strand.width / 2 + 3))), (x, int(round(y + strand.width / 2 - 3)))
    assert lightness(image, *outer) > lightness(plain_image, *outer) + 10
    assert lightness(image, *inner) < lightness(plain_image, *inner) - 10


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


def test_free_ends_are_shaded_to_the_tip_and_joints_are_not_extended():
    strand = make_strand()
    width = strand.width + 2 * strand.stroke_width
    assert strand_style._free_end_extension(strand) == (width, width)
    strand.has_circles = [True, False]
    assert strand_style._free_end_extension(strand) == (strand_style.JOINT_OVERLAP, width)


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


def test_straight_joint_has_no_notch_in_the_bands():
    canvas = StyleCanvas()
    parent, child = _joined(canvas, (300, 120))
    parent.strand_style = child.strand_style = strand_style.preset_style('tube')
    image = render([parent, child])
    canvas.strand_style_enabled = False
    plain = render([parent, child])
    for y in (100, 140):  # the lit and the shaded band
        # (skipping the joint's C-shaped outline, which the classic look has too)
        row = [lightness(image, x, y) for x in range(150, 251)
               if all(lightness(plain, x + dx, y) > 150 for dx in range(-2, 3))]
        assert len(row) > 70
        assert max(row) - min(row) <= 4, (y, min(row), max(row))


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


def _render_off(canvas, layers):
    canvas.strand_style_enabled = False
    try:
        return render(layers)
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


def strand_style_action(menu):
    label = translations['en']['strand_style_menu']
    for action in menu.actions():
        widget = action.defaultWidget() if isinstance(action, QWidgetAction) else None
        if widget is not None and hasattr(widget, 'text') and widget.text() == label:
            return action
    return None


@pytest.mark.parametrize("kind", ['strand', 'attached', 'mask'])
def test_layer_menu_offers_strand_style_for_every_layer_type(kind, monkeypatch):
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
    action = strand_style_action(menu)
    assert action is not None
    opened = []
    monkeypatch.setattr(type(button), 'open_strand_style_dialog', lambda self, s, p: opened.append(s))
    action.trigger()
    assert opened == [layer]


# ----------------------------------------------------------------------------
# Dialog
# ----------------------------------------------------------------------------
class MainWindow(QWidget):
    current_theme = 'default'


def open_dialog(layer, canvas, language='en', theme='default'):
    panel = SimpleNamespace(language_code=language, canvas=canvas)
    window = MainWindow()
    window.current_theme = theme
    host = QWidget(window)
    dialog = StrandStyleDialog(layer, panel, host)
    _KEEP.extend([window, host, dialog, canvas])
    return dialog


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
    assert html.count(translations['en']['ctx_strand_style_desc']) == 3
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
