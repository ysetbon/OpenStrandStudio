"""The materials of Strand Style in every situation a strand can be in.

Each scene of strand_texture_scenes.py (one strand, attached strands, after a
drag, masks, styled ends, hidden and folded strands, what the layer menu
sets, the view, the values of the look) is painted with each material, and
the same things are checked of all of them:

* nothing fails while the look is painted (the app paints it inside a
  try/except, so a failure would only show as a plain strand),
* the pattern shows, or does not where the strand must stay plain,
* only fill is painted on: never the background, never an outline,
* the same scene paints the same picture every time,
* a scene changed after it was painted (a drag, hiding a layer, folding a
  start edge) paints exactly as one that was never painted before: no kept
  pattern is stale.
"""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
TESTS_DIR = Path(__file__).resolve().parent
ROOT = TESTS_DIR.parent
for folder in (SRC_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import numpy
import pytest
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPathStroker

import strand_style
import strand_texture_scenes as scenes
from strand_texture_scenes import BY_KEY, MATERIALS, SCENES

CASES = [pytest.param(one, material, id=f"{one.key}-{material}") for one in SCENES for material in MATERIALS]
CHANGED = [pytest.param(one, material, id=f"{one.key}-{material}") for one in SCENES for material in MATERIALS
           if len(one.build('rope')) > 2]


def pixels(image):
    """The picture as rows of (blue, green, red, alpha) numbers."""
    bits = image.constBits()
    bits.setsize(image.byteCount())
    return numpy.frombuffer(bits, numpy.uint8).reshape(image.height(), image.width(), 4).astype(numpy.int16)


def picture(scene, material, warm=True):
    canvas, layers = scene.make(material, warm=warm)
    return canvas, layers, pixels(scenes.paint(scene, layers))


def without_style(scene, canvas, layers):
    """The same strands with the project switch off."""
    was = canvas.strand_style_enabled
    canvas.strand_style_enabled = False
    try:
        return pixels(scenes.paint(scene, layers))
    finally:
        canvas.strand_style_enabled = was


def grown(mask, by=1):
    """A mask of pixels with every pixel within ``by`` of it added."""
    out = mask.copy()
    for dy in range(-by, by + 1):
        for dx in range(-by, by + 1):
            shifted = numpy.zeros_like(mask)
            ys = slice(max(dy, 0), mask.shape[0] + min(dy, 0))
            xs = slice(max(dx, 0), mask.shape[1] + min(dx, 0))
            src_ys = slice(max(-dy, 0), mask.shape[0] + min(-dy, 0))
            src_xs = slice(max(-dx, 0), mask.shape[1] + min(-dx, 0))
            shifted[ys, xs] = mask[src_ys, src_xs]
            out |= shifted
    return out


def bodies(layers):
    """The pixels inside the body of any of the strands: its centre line as
    wide as the strand, without the outline."""
    image = QImage(scenes.SIZE[0], scenes.SIZE[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 0, 0))
    for layer in layers:
        stroker = QPainterPathStroker()
        stroker.setWidth(float(layer.width))
        painter.drawPath(stroker.createStroke(layer.get_path()))
    painter.end()
    return pixels(image)[:, :, 3] > 0


@pytest.fixture()
def failures(monkeypatch):
    """What fails while a look is painted. The app paints the look inside a
    try/except, so without this a failure would pass unseen."""
    seen = []
    for name in ('paint_strand_bevel', 'paint_joint_caps', 'paint_mask_bevel'):
        real = getattr(strand_style, name)

        def watched(*args, _real=real, _name=name, **kwargs):
            try:
                return _real(*args, **kwargs)
            except Exception as error:  # noqa: BLE001 - whatever it is, the test must see it
                seen.append((_name, repr(error)))
                raise
        monkeypatch.setattr(strand_style, name, watched)
    return seen


# ----------------------------------------------------------------------------
# Every scene with every material
# ----------------------------------------------------------------------------
def test_there_is_a_scene_for_every_situation():
    groups = {one.group for one in SCENES}
    assert groups == {'One strand', 'Attached strands', 'Dragging', 'Masks', 'Ends', 'Hide and fold', 'Layer menu',
                      'View', 'Values'}
    assert len({one.key for one in SCENES}) == len(SCENES) >= 45
    assert set(scenes.OTHER) == set(MATERIALS) and all(other != name for name, other in scenes.OTHER.items())
    assert MATERIALS == tuple(name for name in strand_style.PRESET_ORDER if strand_style.PRESETS[name]['texture'] != 'none')


@pytest.mark.parametrize("scene,material", CASES)
def test_nothing_fails_while_a_scene_is_painted(scene, material, failures):
    picture(scene, material)
    picture(scene, material, warm=False)
    assert not failures


@pytest.mark.parametrize("scene,material", CASES)
def test_the_pattern_shows_or_the_strand_stays_plain(scene, material):
    canvas, layers, styled = picture(scene, material)
    plain = without_style(scene, canvas, layers)
    changed = int((styled != plain).any(axis=2).sum())
    if scene.plain:
        assert changed == 0
        return
    assert changed > 150
    # and it is the pattern that shows, not only the lit and shaded edges
    record = canvas.default_strand_style
    canvas.default_strand_style = strand_style.normalize_style(dict(record, pattern=0))
    own = [(layer, layer.strand_style) for layer in layers if getattr(layer, 'strand_style', None)]
    for layer, style in own:
        layer.strand_style = strand_style.normalize_style(dict(style, pattern=0))
    try:
        bands_only = pixels(scenes.paint(scene, layers))
    finally:
        canvas.default_strand_style = record
        for layer, style in own:
            layer.strand_style = style
    assert int((styled != bands_only).any(axis=2).sum()) > 60


@pytest.mark.parametrize("scene,material", CASES)
def test_only_fill_is_painted_on(scene, material):
    """A look changes fill pixels only: where the plain picture is the white
    background, or the black of an outline, the styled picture is the same."""
    canvas, layers, styled = picture(scene, material)
    plain = without_style(scene, canvas, layers)
    changed = (styled != plain).any(axis=2)
    colour = plain[:, :, :3]
    if scene.tinted:
        # a fill pixel has some colour in it: it is not a grey, as background and outlines are
        fill = (colour.max(axis=2) - colour.min(axis=2)) >= 2
    else:
        fill = bodies(layers)  # a white or black fill cannot be told by its colour: the strands' own bodies
    outside = changed & ~grown(fill, 1)
    assert not outside.any(), list(zip(*numpy.nonzero(outside)))[:5]


@pytest.mark.parametrize("scene,material", CASES)
def test_a_scene_paints_the_same_picture_every_time(scene, material):
    _canvas, layers, first = picture(scene, material)
    assert (pixels(scenes.paint(scene, layers)) == first).all()   # painted again
    assert (picture(scene, material)[2] == first).all()           # built again


@pytest.mark.parametrize("scene,material", CHANGED)
def test_a_changed_scene_paints_as_one_never_painted_before(scene, material):
    _canvas, _layers, after = picture(scene, material, warm=True)
    _fresh_canvas, _fresh_layers, fresh = picture(scene, material, warm=False)
    different = (after != fresh).any(axis=2)
    assert not different.any(), (int(different.sum()), list(zip(*numpy.nonzero(different)))[:5])


@pytest.mark.parametrize("scene", [pytest.param(one, id=one.key) for one in SCENES if len(one.build('rope')) > 2])
def test_the_change_of_a_scene_shows(scene):
    """The scenes about a change do change the picture (else the test above checks nothing)."""
    built = scene.build('rope')
    before = pixels(scenes.paint(scene, built[1]))
    layers = built[2]() or built[1]
    assert (pixels(scenes.paint(scene, layers)) != before).any()


# ----------------------------------------------------------------------------
# What a scene must show, beyond what all of them must
# ----------------------------------------------------------------------------
def frame(strand):
    return strand_style.pattern_frame(strand)


@pytest.mark.parametrize("material", MATERIALS)
def test_a_chain_is_one_cord(material):
    """Each strand of a chain starts in the pattern where the one before ended."""
    _canvas, strands = BY_KEY['chain'].make(material)
    along = 0.0
    for strand in strands:
        phase, direction = frame(strand)
        assert direction == 1 and phase == pytest.approx(along, abs=0.02 * len(strands))
        along += strand_style._path_length(strand)


@pytest.mark.parametrize("material", MATERIALS)
def test_a_strand_attached_at_a_start_runs_the_other_way_in_the_pattern(material):
    _canvas, (parent, child) = BY_KEY['attached_start'].make(material)
    assert frame(parent) == (0.0, 1)
    assert frame(child) == (0.0, -1)


@pytest.mark.parametrize("material", MATERIALS)
def test_dragging_the_far_end_moves_the_pattern_of_the_attached_strand(material):
    canvas, (parent, child) = BY_KEY['drag_far_end'].make(material)
    assert frame(child)[0] == pytest.approx(strand_style._path_length(parent), abs=0.02)
    before = frame(child)[0]
    parent.start = QPointF(10, 250)
    parent.control_point1 = QPointF(10, 250)
    scenes.reshape(parent, child)
    assert frame(child)[0] > before + 20


@pytest.mark.parametrize("material", MATERIALS)
def test_both_branches_of_a_joint_carry_on_from_the_same_place(material):
    _canvas, (parent, first, second) = BY_KEY['three_on_joint'].make(material)
    assert frame(first) == frame(second) == (pytest.approx(strand_style._path_length(parent), abs=0.02), 1)


@pytest.mark.parametrize("material", MATERIALS)
def test_a_hidden_strand_paints_nothing_and_its_neighbours_stand_alone(material):
    scene = BY_KEY['hidden_middle']
    canvas, strands = scene.make(material)
    all_three = pixels(scenes.paint(scene, strands))
    without = pixels(scenes.paint(scene, [strands[0], strands[2]]))
    assert (all_three == without).all()


@pytest.mark.parametrize("material", MATERIALS)
def test_hiding_and_showing_again_gives_the_first_picture_back(material):
    scene = BY_KEY['shown_again']
    canvas, strands = scene.make(material)
    again = pixels(scenes.paint(scene, strands))
    _canvas, chain = BY_KEY['hidden_middle'].build(material)[:2]
    assert (pixels(scenes.paint(scene, chain)) == again).all()


@pytest.mark.parametrize("material", MATERIALS)
def test_folding_and_unfolding_are_each_others_reverse(material):
    fold, unfold = BY_KEY['fold'], BY_KEY['unfold']
    folded = picture(fold, material)[2]
    unfolded = picture(unfold, material)[2]
    assert (folded != unfolded).any()
    assert (folded == pixels(scenes.paint(unfold, unfold.build(material)[1]))).all()   # unfold starts folded
    assert (unfolded == pixels(scenes.paint(fold, fold.build(material)[1]))).all()     # fold starts unfolded


@pytest.mark.parametrize("material", MATERIALS)
def test_inside_a_mask_the_top_strand_looks_as_it_does_alone(material):
    """The pattern in the crossing lines up with the strand on both sides."""
    for key, top in (('mask', 0), ('mask_swapped', 1), ('mask_drag', 0)):
        scene = BY_KEY[key]
        _canvas, layers = scene.make(material)
        mask = layers[2]
        alone = pixels(scenes.paint(scene, [layers[top]]))
        crossing = pixels(scenes.paint(scene, layers))
        from test_strand_style import covered
        inside = covered(mask.get_mask_path(), size=scenes.SIZE, erode=2)
        assert inside
        wrong = [(x, y) for x, y in inside if (alone[y, x] != crossing[y, x]).any()]
        assert len(wrong) <= 0.01 * len(inside), (key, len(wrong), len(inside))


@pytest.mark.parametrize("material", MATERIALS)
def test_the_erased_part_of_a_mask_shows_the_strand_below(material):
    scene = BY_KEY['mask_erased']
    _canvas, (lying, standing, mask) = scene.make(material)
    whole = pixels(scenes.paint(scene, [lying, standing, mask]))
    no_mask = pixels(scenes.paint(scene, [lying, standing]))
    # inside the erased box (x 170..210, y 90..175) the picture is the one without any mask
    assert (whole[92:173, 172:208] == no_mask[92:173, 172:208]).all()
    assert (whole[100:160, 215:250] != no_mask[100:160, 215:250]).any()   # right of it the mask is there


@pytest.mark.parametrize("material", MATERIALS)
def test_a_mask_with_its_own_look_shows_that_look(material):
    scene = BY_KEY['mask_own_style']
    _canvas, (lying, standing, mask) = scene.make(material)
    own = pixels(scenes.paint(scene, [lying, standing, mask]))
    mask.strand_style = None
    following = pixels(scenes.paint(scene, [lying, standing, mask]))
    different = (own != following).any(axis=2)
    assert different.sum() > 60
    from test_strand_style import covered, grow
    inside = grow(covered(mask.get_mask_path(), size=scenes.SIZE), 1)
    assert all((x, y) in inside for y, x in zip(*numpy.nonzero(different)))


@pytest.mark.parametrize("material", MATERIALS)
def test_the_pattern_reaches_the_tip_of_a_styled_end(material):
    scene = BY_KEY['end_offsets']
    canvas, layers, styled = picture(scene, material)
    plain = without_style(scene, canvas, layers)
    changed = (styled != plain).any(axis=2)
    assert changed[70:100, 310:335].any()       # in the pointed end pushed 40 px out
    assert not changed[60:110, 90:118].any()    # nothing where the start was pulled 30 px in


@pytest.mark.parametrize("material", MATERIALS)
def test_zoom_only_scales_the_picture(material):
    """Seen at twice the size, a scene is the same picture drawn larger: the
    pattern does not get more or fewer marks."""
    scene = BY_KEY['attached_unfolded']
    canvas, layers = scene.make(material)
    was = scene.zoom
    try:
        counts = []
        for zoom in (1.0, 2.0):
            scene.zoom = zoom
            styled = pixels(scenes.paint(scene, layers))
            plain = without_style(scene, canvas, layers)
            counts.append(int((styled != plain).any(axis=2).sum()))
    finally:
        scene.zoom = was
    # twice the size is four times the area, less what leaves the picture
    assert counts[1] > 1.6 * counts[0]


@pytest.mark.parametrize("material", MATERIALS)
def test_a_stronger_and_a_larger_pattern_differ_from_the_usual_one(material):
    for key in ('pattern_strength', 'pattern_size', 'light'):
        scene = BY_KEY[key]
        _canvas, layers = scene.make(material)
        rows = [pixels(scenes.paint(scene, [layer])) for layer in layers]
        height = 85
        bands = [rows[i][45 + height * i - 30:45 + height * i + 30] for i in range(3)]
        assert (bands[0] != bands[1]).any() and (bands[1] != bands[2]).any(), key


@pytest.mark.parametrize("material", MATERIALS)
def test_a_strand_set_to_classic_stays_plain_among_materials(material):
    scene = BY_KEY['mixed']
    canvas, layers = scene.make(material)
    styled = pixels(scenes.paint(scene, layers))
    plain = without_style(scene, canvas, layers)
    assert (styled[190:240] == plain[190:240]).all()      # the classic strand
    assert (styled[20:70] != plain[20:70]).any() and (styled[105:155] != plain[105:155]).any()


@pytest.mark.parametrize("material", MATERIALS)
def test_a_recoloured_strand_has_no_trace_of_the_old_colour(material):
    scene = BY_KEY['recoloured']
    _canvas, _layers, after = picture(scene, material)
    old = QColor(scenes.FILL)
    close = ((abs(after[:, :, 2] - old.red()) < 6) & (abs(after[:, :, 1] - old.green()) < 6)
             & (abs(after[:, :, 0] - old.blue()) < 6))
    assert not close.any()


# --------------------------------------------------------------------------
# Long chains: the pattern is followed to the first strand, however far that is
# --------------------------------------------------------------------------
LONG = scenes.LONG


def long_chain(material='rope'):
    return scenes.long_chain(material)


def true_frames(strands):
    """Each strand's place in the pattern, added up from the first strand."""
    frames, phase = [], 0.0
    for index, strand in enumerate(strands):
        if index:
            phase = round(phase + strands[index - 1].get_path().length(), 2)
        frames.append((phase, 1))
    return frames


def test_a_long_chain_is_followed_to_its_first_strand():
    _canvas, strands = long_chain()
    truth = true_frames(strands)
    assert truth[-1][0] > 2000
    # each strand asked on its own
    assert [strand_style.pattern_frame(strand) for strand in strands] == truth
    # in one repaint, from the first strand on, and from the last strand back
    known = {}
    assert [strand_style.pattern_frame(strand, known) for strand in strands] == truth
    known = {}
    assert [strand_style.pattern_frame(strand, known) for strand in reversed(strands)] == truth[::-1]


@pytest.mark.parametrize("material", MATERIALS)
def test_a_long_chain_paints_the_same_strand_by_strand_as_in_one_repaint(material, failures):
    canvas, strands = long_chain(material)
    view = BY_KEY['long_chain']     # at half size: the whole chain is in the picture
    for point in (strands[0].start, strands[200].start, strands[-1].end):
        x = (point.x() - scenes.SIZE[0] / 2.0) * view.zoom + scenes.SIZE[0] / 2.0
        y = (point.y() - scenes.SIZE[1] / 2.0) * view.zoom + scenes.SIZE[1] / 2.0
        assert 0 < x < scenes.SIZE[0] and 0 < y < scenes.SIZE[1], "a part of the chain is outside the picture"
    with strand_style.paint_pass():
        together = pixels(scenes.paint(view, strands))
    alone = pixels(scenes.paint(view, strands))
    assert (together == alone).all(), f"{int((together != alone).any(axis=2).sum())} pixels differ"
    for strand in strands:
        if hasattr(strand, '_strand_style_cache'):
            del strand._strand_style_cache
    fresh = pixels(scenes.paint(view, list(strands)))
    assert (fresh == alone).all()
    assert not failures, failures


@pytest.fixture()
def save_image(monkeypatch, tmp_path):
    """The app's Save Image, run for a canvas: returns the saved picture."""
    cwd = os.getcwd()
    os.chdir(ROOT / "src")
    try:
        import main_window
    finally:
        os.chdir(cwd)
    target = tmp_path / "saved.png"
    monkeypatch.setattr(main_window.QFileDialog, 'getSaveFileName',
                        staticmethod(lambda *args, **kwargs: (str(target), 'PNG Files (*.png)')))

    def save(canvas):
        canvas.resize(*scenes.SIZE)
        for name, value in (('pan_offset_x', 0), ('pan_offset_y', 0), ('zoom_factor', 1.0), ('show_grid', False),
                            ('selected_strand', None), ('current_strand', None), ('should_draw_names', False)):
            setattr(canvas, name, value)
        if target.exists():
            target.unlink()
        main_window.MainWindow.save_canvas_as_image(SimpleNamespace(canvas=canvas))
        saved = QImage(str(target))
        assert not saved.isNull(), "no image was saved"
        return saved
    return save


@pytest.mark.parametrize("order", ("first strand first", "last strand first"))
def test_a_saved_image_of_a_long_chain_has_the_pattern_of_the_canvas(order, save_image, monkeypatch, failures):
    canvas, strands = long_chain('rope')
    truth = dict(zip(map(id, strands), true_frames(strands)))
    if order == "last strand first":
        canvas.strands.reverse()
    used, passes = {}, []
    real = strand_style.pattern_frame

    def watched(strand, known=None):
        frame = real(strand, known)
        used.setdefault(id(strand), set()).add(frame)
        passes.append(strand_style._PASS['depth'])
        return frame
    monkeypatch.setattr(strand_style, 'pattern_frame', watched)
    saved = save_image(canvas)
    assert not failures, failures
    assert set(used) == set(truth)
    wrong = [strand.layer_name for strand in strands if used[id(strand)] != {truth[id(strand)]}]
    assert not wrong, f"saved with another place in the pattern: {wrong[:5]} ({len(wrong)} strands)"
    assert passes and min(passes) >= 1, "the image is painted as one pass, the chain walked once"
    # and the saved image shows the pattern: it is not what is saved with the look off
    canvas.strand_style_enabled = False
    plain = save_image(canvas)
    assert (pixels(saved) != pixels(plain)).any()
    assert (saved.width(), saved.height()) == (scenes.SIZE[0] * 4, scenes.SIZE[1] * 4)


def test_a_paint_handler_run_as_a_pass_shares_what_it_works_out():
    depths = []

    def handler(canvas, event):
        """the handler's own words"""
        depths.append(strand_style._PASS['depth'])
        return 'painted'
    wrapped = strand_style.in_paint_pass(handler)
    assert wrapped('canvas', 'event') == 'painted' and depths == [1]
    assert wrapped.__doc__ == handler.__doc__
    with strand_style.paint_pass():
        wrapped('canvas', 'event')
    assert depths == [1, 2] and strand_style._PASS['depth'] == 0 and strand_style._PASS['frames'] is None


# --------------------------------------------------------------------------
# The page of pictures (tests/strand_texture_gallery.py)
# --------------------------------------------------------------------------

def test_the_gallery_page_shows_every_scene_with_every_material(tmp_path):
    import strand_texture_gallery as gallery
    text = gallery.page('checked', with_app=True)
    for one in SCENES:
        assert f'id="{one.key}"' in text and f'img/{one.key}.png' in text
        for material in MATERIALS:
            assert f'data-id="{one.key}-{material}"' in text
    for key, _title, _look_for in gallery.APP_SHOTS:
        assert f'id="{key}"' in text
    # an id is used once: a scene's key must not be the id of a control of the page
    import re
    ids = re.findall(r'(?<![-\w])id="([^"]+)"', text)
    assert len(ids) == len(set(ids))


def test_the_gallery_saves_one_sheet_of_pictures_for_each_scene(tmp_path):
    import strand_texture_gallery as gallery
    from PyQt5.QtGui import QImage
    count = gallery.paint_scenes(tmp_path, scale=1)
    assert count == len(SCENES) * (len(MATERIALS) + 1)
    assert sorted(path.stem for path in tmp_path.iterdir()) == sorted(one.key for one in SCENES)
    whole = QImage(str(tmp_path / 'single.png'))
    assert (whole.width(), whole.height()) == (scenes.SIZE[0] * gallery.COLUMNS, scenes.SIZE[1] * gallery.COLUMNS)
