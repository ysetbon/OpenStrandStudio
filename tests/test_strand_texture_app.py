"""The materials of Strand Style in the real window, worked as a person works.

Strands are drawn, attached and dragged with the mouse on the real canvas;
masks, hiding, folding, end styles and the rest of the layer menu run the
app's own handlers (through the agent's bridge, which calls them as a click
does). After every step the picture on the canvas is checked:

* nothing failed while a look was painted (the app paints it inside a
  try/except, so a failure would only show as a plain strand),
* the canvas shows what it would show if no pattern had been kept from
  before the step: a kept pattern is never stale,
* the pattern shows, and only where a strand is.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_texture_app_"))

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src", ROOT / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import numpy
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QMouseEvent, QPainter, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import strand_style

MATERIALS = tuple(name for name in strand_style.PRESET_ORDER if strand_style.PRESETS[name]['texture'] != 'none')
OTHER = dict(zip(MATERIALS, MATERIALS[1:] + MATERIALS[:1]))


def pump(ms=40):
    QTest.qWait(ms)


def pixels(pixmap):
    image = pixmap.toImage().convertToFormat(pixmap.toImage().Format_ARGB32)
    bits = image.constBits()
    bits.setsize(image.byteCount())
    return numpy.frombuffer(bits, numpy.uint8).reshape(image.height(), image.width(), 4).astype(numpy.int16)


def grown(mask, by=1):
    out = mask.copy()
    for dy in range(-by, by + 1):
        for dx in range(-by, by + 1):
            shifted = numpy.zeros_like(mask)
            shifted[max(dy, 0):mask.shape[0] + min(dy, 0), max(dx, 0):mask.shape[1] + min(dx, 0)] = \
                mask[max(-dy, 0):mask.shape[0] + min(-dy, 0), max(-dx, 0):mask.shape[1] + min(-dx, 0)]
            out |= shifted
    return out


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    app = QApplication.instance() or QApplication([])
    old_appdata = os.environ.get("APPDATA")
    os.environ["APPDATA"] = str(tmp_path_factory.mktemp("appdata"))
    cwd = os.getcwd()
    os.chdir(ROOT / "src")
    try:
        from main_window import MainWindow
        w = MainWindow()
    finally:
        os.chdir(cwd)
    w.resize(1400, 900)
    w.show()
    app.processEvents()
    panel = w.agent_panel
    panel.answer = lambda reply: None
    panel.run_mode = "auto"
    yield w
    w._confirm_close_with_dirty_tabs = lambda *a, **k: True
    w.close()
    if old_appdata is None:
        os.environ.pop("APPDATA", None)
    else:
        os.environ["APPDATA"] = old_appdata


class Live:
    """A new tab of the real window, and what a person does in it."""

    def __init__(self, window, failures, folder):
        self.window = window
        self.failures = failures
        self.folder = folder
        window.tab_manager.new_tab()
        pump(60)
        self.canvas = window.canvas
        self.canvas.skip_close_tab_warning = True
        self.canvas.snap_to_grid_enabled = False
        # A new tab starts with what the last project set for new projects: here every test
        # starts with the look off, and switches it on itself
        self.canvas.strand_style_enabled = False
        self.canvas.new_project_strand_style_enabled = False
        self.tab = window.tab_manager.get_active().id
        window.agent_panel.out_dir = str(folder)

    # ---- the mouse
    def stroke(self, start, end, during=None):
        """Press at ``start``, move to ``end`` in steps, release. ``during``
        runs once midway, with the button still down."""
        canvas = self.canvas
        (x0, y0), (x1, y1) = start, end
        QTest.mousePress(canvas, Qt.LeftButton, Qt.NoModifier, QPoint(int(x0), int(y0)))
        for i in range(1, 7):
            point = QPointF(x0 + (x1 - x0) * i / 6, y0 + (y1 - y0) * i / 6)
            QApplication.sendEvent(canvas, QMouseEvent(QEvent.MouseMove, point, Qt.LeftButton, Qt.LeftButton,
                                                       Qt.NoModifier))
            pump(15)
            if during is not None and i == 3:
                during()
        QTest.mouseRelease(canvas, Qt.LeftButton, Qt.NoModifier, QPoint(int(x1), int(y1)))
        pump(160)

    def screen(self, point):
        spot = self.canvas.canvas_to_screen(point)
        return spot.x(), spot.y()

    def new_strand(self, start, end):
        """New Strand, then drawn with the mouse."""
        self.window.layer_panel.add_new_strand_button.click()
        pump(60)
        count = len(self.canvas.strands)
        self.stroke(start, end)
        assert len(self.canvas.strands) == count + 1
        return self.canvas.strands[-1]

    def attach(self, name, side, to):
        """Attach mode: press on the strand's end (side 1) or start (0), drag to ``to``."""
        self.window.attach_button.click()
        pump(60)
        parent = self.strand(name)
        count = len(self.canvas.strands)
        self.stroke(self.screen(parent.end if side == 1 else parent.start), to)
        assert len(self.canvas.strands) == count + 1, f"nothing was attached to {name}"
        return self.canvas.strands[-1]

    def drag(self, name, point, to, during=None):
        """Move mode: press on a point of the strand ('start', 'end'), drag to ``to``."""
        self.call('window_view', op='select', layer=name)
        self.window.move_button.click()
        pump(60)
        strand = self.strand(name)
        before = QPointF(getattr(strand, point))
        self.stroke(self.screen(before), to, during)
        after = getattr(self.strand(name), point)
        assert (after.x(), after.y()) != (before.x(), before.y()), f"the {point} of {name} did not move"

    # ---- the app's own handlers
    def call(self, name, **args):
        reply = self.window.agent_panel.bridge.handle({"id": 9, "name": name, "args": dict(args, tab_id=self.tab)})
        assert reply["ok"], reply.get("error")
        pump(30)
        return reply["result"]

    def layers(self, op, names, **more):
        return self.call('edit_layers', layers=list(names), op=op, **more)

    def material(self, material, **more):
        """The material as the project's look (Strand Style, every strand)."""
        self.layers('strand_style', [self.plain_strands()[0].layer_name], value=material, scope='all', **more)

    # ---- what is there
    def strand(self, name):
        return next(s for s in self.canvas.strands if s.layer_name == name)

    def plain_strands(self):
        return [s for s in self.canvas.strands if not hasattr(s, 'get_mask_path')]

    def names(self):
        return [s.layer_name for s in self.canvas.strands]

    # ---- pictures
    def picture(self, quiet=True):
        """What the canvas shows (nothing selected, when ``quiet``)."""
        if quiet:
            self.call('window_view', op='deselect')
        self.canvas.update()
        pump(20)
        return pixels(self.canvas.grab())

    def strands_alone(self):
        """The layers painted on white in their own coordinates: the picture
        without the view (where the tab is scrolled to), the grid and the handles."""
        image = QImage(700, 700, QImage.Format_ARGB32)
        image.fill(QColor('white'))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        with strand_style.paint_pass():
            for layer in self.canvas.strands:
                layer.draw(painter)
        painter.end()
        return pixels(QPixmap.fromImage(image))

    def forget(self):
        """Drop every pattern kept from an earlier repaint."""
        for strand in self.canvas.strands:
            if hasattr(strand, '_strand_style_cache'):
                del strand._strand_style_cache

    def without_style(self):
        canvas = self.canvas
        was = canvas.strand_style_enabled
        canvas.strand_style_enabled = False
        try:
            return self.picture()
        finally:
            canvas.strand_style_enabled = was
            canvas.update()

    def without_strands(self):
        canvas = self.canvas
        strands = canvas.strands
        canvas.strands = []
        try:
            return self.picture(quiet=False)
        finally:
            canvas.strands = strands
            canvas.update()

    def check(self, shows=True, quiet=True):
        """The picture on the canvas is right, as far as a test can tell."""
        assert not self.failures, self.failures
        kept = self.picture(quiet)
        self.forget()
        fresh = self.picture(quiet)
        stale = (kept != fresh).any(axis=2)
        assert not stale.any(), f"{int(stale.sum())} pixels of a kept pattern are stale"
        if not quiet:
            return kept
        plain = self.without_style()
        changed = (kept != plain).any(axis=2)
        if not shows:
            assert not changed.any()
            return kept
        assert changed.sum() > 150, "the pattern does not show"
        drawn = (plain != self.without_strands()).any(axis=2)
        outside = changed & ~grown(drawn, 1)
        assert not outside.any(), f"{int(outside.sum())} pixels painted where no strand is"
        assert not self.failures, self.failures
        return kept


@pytest.fixture()
def live(window, monkeypatch, tmp_path):
    failures = []
    for name in ('paint_strand_bevel', 'paint_joint_caps', 'paint_mask_bevel'):
        real = getattr(strand_style, name)

        def watched(*args, _real=real, _name=name, **kwargs):
            try:
                return _real(*args, **kwargs)
            except Exception as error:  # noqa: BLE001 - whatever it is, the test must see it
                failures.append((_name, repr(error)))
                raise
        monkeypatch.setattr(strand_style, name, watched)
    one = Live(window, failures, tmp_path)
    yield one
    window.tab_manager.close_tab(one.tab)
    pump(30)


def weave(live, material):
    """Drawn with the mouse: strand 1_1, strand 1_2 attached at its end, strand
    2_1 across 1_1, and the mask that puts 1_1 on top. Each strand is bent a
    little (a new strand's handles lie on its ends, where a press would take
    the handle, not the end). The material is the project's look."""
    live.new_strand((150, 350), (450, 350))
    live.attach('1_1', 1, (590, 210))
    live.new_strand((300, 150), (300, 560))
    live.call('edit_strand', strand='1_1', points={'control_point1': [230, 290], 'control_point2': [370, 390]})
    live.call('edit_strand', strand='1_2', points={'control_point1': [505, 335], 'control_point2': [545, 270]})
    live.call('edit_strand', strand='2_1', points={'control_point1': [335, 260], 'control_point2': [275, 450]})
    live.call('edit_mask', op='create', first='1_1', second='2_1')
    live.material(material)
    assert live.names() == ['1_1', '1_2', '2_1', '1_1_2_1']
    return live


# ----------------------------------------------------------------------------
# Drawing and attaching
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_strands_drawn_and_attached_with_the_mouse_carry_the_pattern_on(live, material):
    canvas = live.canvas
    first = live.new_strand((150, 380), (420, 380))
    live.material(material)
    assert canvas.strand_style_enabled and canvas.default_strand_style['texture'] == material
    live.check()

    # at its end
    second = live.attach('1_1', 1, (560, 250))
    live.check()
    assert strand_style.pattern_frame(second) == (pytest.approx(strand_style._path_length(first), abs=0.02), 1)
    # at the end of that one
    third = live.attach('1_2', 1, (610, 120))
    live.check()
    assert strand_style.pattern_frame(third)[0] == pytest.approx(
        strand_style._path_length(first) + strand_style._path_length(second), abs=0.03)
    # and at the start of the first: it runs the other way in the pattern
    fourth = live.attach('1_1', 0, (90, 220))
    live.check()
    assert strand_style.pattern_frame(fourth) == (0.0, -1)
    assert [s.layer_name for s in canvas.strands] == ['1_1', '1_2', '1_3', '1_4']


@pytest.mark.parametrize("material", MATERIALS)
def test_a_strand_drawn_while_the_material_is_on_gets_it_at_once(live, material):
    live.new_strand((120, 200), (560, 200))
    live.material(material)
    live.new_strand((120, 420), (560, 480))
    picture = live.check()
    plain = live.without_style()
    changed = (picture != plain).any(axis=2)
    assert changed[380:520].sum() > 100, "the strand drawn after has no pattern"


# ----------------------------------------------------------------------------
# Dragging
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_dragging_an_end_with_the_mouse_lays_the_pattern_out_again(live, material):
    weave(live, material)
    before = live.check()
    midway = []

    def during():
        # with the button still down: the strand is painted by the drag's own paint path
        assert not live.failures, live.failures
        midway.append(live.picture(quiet=False))
    live.drag('2_1', 'end', (420, 600), during)
    assert midway and (midway[0] != live.without_strands()).any()
    after = live.check()
    assert (before != after).any()


@pytest.mark.parametrize("material", MATERIALS)
def test_dragging_a_joint_keeps_one_cord_through_it(live, material):
    weave(live, material)
    first, second = live.strand('1_1'), live.strand('1_2')
    length = strand_style._path_length(first)
    live.drag('1_1', 'end', (500, 470))
    assert (first.end.x(), first.end.y()) == (second.start.x(), second.start.y())
    live.check()
    longer = strand_style._path_length(first)
    assert longer != pytest.approx(length, abs=1.0)
    assert strand_style.pattern_frame(second) == (pytest.approx(longer, abs=0.02), 1)


@pytest.mark.parametrize("material", MATERIALS)
def test_dragging_the_far_end_moves_the_pattern_of_the_attached_strand(live, material):
    weave(live, material)
    second = live.strand('1_2')
    was = strand_style.pattern_frame(second)[0]
    live.drag('1_1', 'start', (60, 520))
    live.check()
    assert strand_style.pattern_frame(second)[0] > was + 30


@pytest.mark.parametrize("material", MATERIALS)
def test_moving_the_control_points_bends_the_pattern(live, material):
    weave(live, material)
    before = live.check()
    live.call('edit_strand', strand='1_1', points={'control_point1': [200, 200], 'control_point2': [400, 500]})
    after = live.check()
    assert (before != after).any()
    # the mask follows its strand: inside the crossing the pattern is the strand's own
    live.call('edit_strand', strand='2_1', points={'control_point1': [220, 300], 'control_point2': [380, 420]})
    live.check()


# ----------------------------------------------------------------------------
# Masks
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_masks_made_swapped_erased_reset_and_deleted(live, material):
    weave(live, material)
    made = live.check()
    # the upper half of the mask erased: there strand 2_1 is on top again
    bounds = live.strand('1_1_2_1').get_mask_path().boundingRect()
    middle = bounds.center().y()
    box = {'top_left': [bounds.left() - 2, bounds.top() - 2], 'top_right': [bounds.right() + 2, bounds.top() - 2],
           'bottom_right': [bounds.right() + 2, middle], 'bottom_left': [bounds.left() - 2, middle]}
    live.call('edit_mask', op='erase', mask='1_1_2_1', boxes=[box])
    erased = live.check()
    assert (erased != made).any()
    live.call('edit_mask', op='reset', mask='1_1_2_1')
    assert (live.check() == made).all()

    live.call('edit_mask', op='swap', mask='1_1_2_1')
    assert '2_1_1_1' in live.names()
    swapped = live.check()
    assert (made != swapped).any()
    live.call('edit_mask', op='delete', mask='2_1_1_1')
    assert live.names() == ['1_1', '1_2', '2_1']
    live.check()


@pytest.mark.parametrize("material", MATERIALS)
def test_a_mask_can_have_a_material_of_its_own(live, material):
    weave(live, material)
    following = live.check()
    live.layers('strand_style', ['1_1_2_1'], value=OTHER[material])
    assert live.strand('1_1_2_1').strand_style['texture'] == OTHER[material]
    own = live.check()
    different = (own != following).any(axis=2)
    assert different.sum() > 40
    # only inside the crossing
    bounds = live.strand('1_1_2_1').get_mask_path().boundingRect().adjusted(-3, -3, 3, 3)
    rows, columns = numpy.nonzero(different)
    assert columns.min() >= bounds.left() and columns.max() <= bounds.right()
    assert rows.min() >= bounds.top() and rows.max() <= bounds.bottom()
    live.layers('strand_style', ['1_1_2_1'], value=None)
    assert (live.check() == following).all()


# ----------------------------------------------------------------------------
# Hiding, Shadow Only, folding
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_hiding_a_layer_and_showing_it_again(live, material):
    weave(live, material)
    shown = live.check()
    for name in ('1_2', '1_1', '2_1'):
        live.layers('visible', [name], value=False)
        hidden = live.check()
        assert (hidden != shown).any()
        live.layers('visible', [name], value=True)
        assert (live.check() == shown).all(), f"{name} shown again is not as it was"
    # every layer hidden: nothing is left to paint a pattern on
    live.layers('visible', ['1_1', '1_2', '2_1', '1_1_2_1'], value=False)
    live.check(shows=False)


@pytest.mark.parametrize("material", MATERIALS)
def test_shadow_only_takes_the_pattern_off_with_the_strand(live, material):
    weave(live, material)
    shown = live.check()
    live.layers('shadow_only', ['1_1'], value=True)
    assert (live.check() != shown).any()
    live.layers('shadow_only', ['1_1'], value=False)
    assert (live.check() == shown).all()
    live.layers('hide_shadow', ['2_1'], value=True)
    live.check()


@pytest.mark.parametrize("material", MATERIALS)
def test_folding_and_unfolding_the_start_edge(live, material):
    weave(live, material)
    second = live.strand('1_2')
    was_folded = second.circle_stroke_color.alpha() != 0
    first = live.check()
    live.layers('start_edge', ['1_2'], value='unfold' if was_folded else 'fold')
    other = live.check()
    assert (first != other).any()
    live.layers('start_edge', ['1_2'], value='fold' if was_folded else 'unfold')
    assert (live.check() == first).all()


# ----------------------------------------------------------------------------
# Ends and the rest of the layer menu
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_every_end_shape_at_both_ends(live, material):
    weave(live, material)
    plain_ends = live.check()
    for shape in ('angled', 'rounded', 'pointed', 'notched', 'concave'):
        value = {'shape': shape, 'depth': 0.7, 'tilt': 25}
        live.layers('end_style', ['2_1'], side='end', value=value)
        live.layers('end_style', ['2_1'], side='start', value=dict(value, offset=20))
        live.layers('end_style', ['1_1'], side='start', value=dict(value, offset=-15))
        assert (live.check() != plain_ends).any(), shape
    for name, side in (('2_1', 'end'), ('2_1', 'start'), ('1_1', 'start')):
        live.layers('end_style', [name], side=side, value={'shape': 'straight'})
    assert (live.check() == plain_ends).all()


@pytest.mark.parametrize("material", MATERIALS)
def test_lines_arrows_dashes_and_circles(live, material):
    weave(live, material)
    for name, op, side in (('2_1', 'line', 'start'), ('2_1', 'line', 'end'), ('2_1', 'arrow', 'end'),
                           ('2_1', 'dash', 'start'), ('1_1', 'circle', 'end')):
        strand = live.strand(name)
        now = {'line': (strand.start_line_visible, strand.end_line_visible),
               'arrow': (strand.start_arrow_visible, strand.end_arrow_visible),
               'dash': (strand.start_extension_visible, strand.end_extension_visible),
               'circle': tuple(strand.has_circles)}[op][0 if side == 'start' else 1]
        live.layers(op, [name], side=side, value=not now)
        live.check()
    live.layers('full_arrow', ['2_1'], value=True)
    live.check()


@pytest.mark.parametrize("material", MATERIALS)
def test_colour_and_width_changes_repaint_the_pattern(live, material):
    weave(live, material)
    first = live.check()
    live.layers('color', ['1_1'], value='#e0763a')
    recoloured = live.check()
    assert (first != recoloured).any()
    live.layers('color', ['2_1'], value='#101010', scope='layer')   # nearly black: lighter marks
    live.layers('stroke_color', ['2_1'], value='#804000', scope='layer')
    live.check()
    live.layers('width', ['1_1'], value={'width': 26, 'stroke_width': 2})
    assert live.strand('1_2').width == 26
    live.check()
    live.layers('width', ['2_1'], value={'width': 70, 'stroke_width': 6}, scope='layer')
    live.check()
    # a see-through colour: that strand goes plain, the others keep the pattern
    live.layers('color', ['2_1'], value='#10101080', scope='layer')
    live.check()


# ----------------------------------------------------------------------------
# The look itself
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_one_layer_a_set_and_the_whole_project(live, material):
    weave(live, material)
    project = live.check()
    other = OTHER[material]
    live.layers('strand_style', ['2_1'], value=other)                    # this layer only
    assert live.strand('2_1').strand_style['texture'] == other and live.strand('1_1').strand_style is None
    assert (live.check() != project).any()
    live.layers('strand_style', ['1_2'], value=other, scope='set')       # the set and its masks
    assert {live.strand(name).strand_style['texture'] for name in ('1_1', '1_2', '1_1_2_1')} == {other}
    live.check()
    live.layers('strand_style', ['1_1'], value={'preset': material, 'pattern': 100, 'scale': 180, 'light': 300},
                scope='layer')
    assert live.strand('1_1').strand_style['scale'] == 180
    live.check()
    for name in ('1_1', '1_2', '2_1', '1_1_2_1'):
        live.layers('strand_style', [name], value=None)
    assert (live.check() == project).all()


@pytest.mark.parametrize("material", MATERIALS)
def test_switching_to_every_other_look_and_back(live, material):
    weave(live, material)
    first = live.check()
    for other in strand_style.PRESET_ORDER:
        if other == material:
            continue
        live.material(other)
        picture = live.check(shows=other != 'classic')
        assert (picture != first).any(), other
    live.material(material)
    assert (live.check() == first).all()
    # the project switch off and on again
    import strand_style_settings
    record = dict(live.canvas.default_strand_style)
    strand_style_settings.apply_to_canvas(live.canvas, False, record)   # what Settings' OK runs
    live.check(shows=False)
    strand_style_settings.apply_to_canvas(live.canvas, True, record)
    assert (live.check() == first).all()


# ----------------------------------------------------------------------------
# The view
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_zooming_in_and_out(live, material):
    weave(live, material)
    for percent in (50, 200, 35, 100):
        live.call('window_view', op='zoom', value=percent)
        assert round(live.canvas.zoom_factor * 100) == percent
        live.check()
    live.call('window_view', op='zoom', value='fit')
    live.check()


# ----------------------------------------------------------------------------
# Undo, redo, files
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_undo_and_redo_step_through_everything_done(live, material):
    weave(live, material)
    manager = live.canvas.undo_redo_manager
    live.call('edit_strand', strand='1_1', points={'control_point1': [200, 220]})
    live.layers('start_edge', ['1_2'], value='fold' if live.strand('1_2').circle_stroke_color.alpha() == 0 else 'unfold')
    live.layers('end_style', ['2_1'], side='end', value={'shape': 'pointed', 'depth': 0.8})
    live.layers('visible', ['1_2'], value=False)
    done = live.check()
    last = manager.current_step
    assert last >= 8
    steps = 0
    while manager.current_step > 1:
        was = manager.current_step
        live.call('window', op='undo')
        assert manager.current_step < was
        steps += 1
        live.check(shows=live.canvas.strand_style_enabled and bool(live.canvas.strands))
    assert steps >= 6 and not live.canvas.strand_style_enabled      # back before the material was set
    while manager.current_step < last:
        was = manager.current_step
        live.call('window', op='redo')
        assert manager.current_step > was
        live.check(shows=live.canvas.strand_style_enabled)
    assert live.canvas.default_strand_style['texture'] == material
    assert (live.check() == done).all()


@pytest.mark.parametrize("material", MATERIALS)
def test_a_saved_file_opens_with_the_same_picture(live, material):
    weave(live, material)
    live.layers('strand_style', ['2_1'], value={'preset': OTHER[material], 'pattern': 85, 'scale': 140})
    live.layers('strand_style', ['1_1_2_1'], value=OTHER[material])
    live.check()
    saved = live.strands_alone()
    path = str(live.folder / f"{material}.json")
    live.call('window_file', op='save', path=path)
    window = live.window
    reply = window.agent_panel.bridge.handle({"id": 3, "name": "open_in_new_tab", "args": {"path": path, "title": f"{material} again"}})
    assert reply["ok"], reply.get("error")
    pump(120)
    opened = window.tab_manager.get_active().id
    try:
        assert opened != live.tab
        canvas = window.canvas
        assert canvas.strand_style_enabled and canvas.default_strand_style['texture'] == material
        records = {s.layer_name: s.strand_style for s in canvas.strands}
        assert records['2_1']['texture'] == OTHER[material] and records['2_1']['scale'] == 140
        assert records['1_1_2_1']['texture'] == OTHER[material] and records['1_1'] is None
        there = Live.__new__(Live)
        vars(there).update(vars(live), tab=opened, canvas=canvas)
        there.check()
        assert (there.strands_alone() == saved).all()
    finally:
        window.tab_manager.close_tab(opened)
        pump(60)


# ----------------------------------------------------------------------------
# Groups, deleting, closing a knot
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("material", MATERIALS)
def test_moving_and_rotating_a_group(live, material):
    weave(live, material)
    first = live.check()
    live.call('edit_groups', op='create', group='cord', sets=['1'])
    live.call('edit_groups', op='move', group='cord', dx=40, dy=-30)
    moved = live.check()
    assert (first != moved).any()
    live.call('edit_groups', op='rotate', group='cord', angle=35)
    live.check()
    second = live.strand('1_2')
    assert strand_style.pattern_frame(second) == (pytest.approx(strand_style._path_length(live.strand('1_1')),
                                                                abs=0.02), 1)


@pytest.mark.parametrize("material", MATERIALS)
def test_deleting_the_attached_strand_and_closing_the_knot(live, material):
    weave(live, material)
    live.attach('1_2', 1, (500, 120))
    live.check()
    live.call('window', op='delete', layers=['1_3'])
    assert '1_3' not in live.names()
    live.check()
    live.layers('close_knot', ['1_2'])
    live.check()
