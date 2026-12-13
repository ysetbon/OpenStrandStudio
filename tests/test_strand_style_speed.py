"""Strand Style paints fast and still paints the same picture.

A long chain of attached strands was slow to drag: at every joint all the
marks of a stretch of the strand were drawn although only a few can show
there, and a drag far up the chain made every strand's bands and joints
again although only its place in the pattern had changed. strand_style now
keeps what still holds and leaves out what cannot be seen (the short way).

It also still has the long way (strand_style.REFERENCE): everything made
anew at every repaint, all of it drawn. That is what a picture is defined by,
and these tests hold the short way to it, pixel for pixel:

* every scene of strand_texture_scenes.py, with every material and with a
  look that has only bands, at several sizes and zooms, painted the short way
  after the scene was painted and changed (so that kept shapes are in play),
  against the long way on strands that were never painted,
* what the short way leaves out at a joint lies clear of the place the joint
  is painted in,
* dragging one strand of a chain makes again only what the drag changes, and
  a repaint with nothing changed makes nothing.
"""

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
TESTS_DIR = Path(__file__).resolve().parent
for folder in (SRC_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import pytest
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPath, QPainterPathStroker, QTransform

import strand_style
import strand_texture_scenes as scenes
from strand_texture_scenes import BY_KEY, MATERIALS, SCENES, long_chain
from test_strand_texture_scenes import failures, pixels  # noqa: F401 - failures is a fixture

# The materials, and a look with bands only (it has joints and caps like them, and no pattern)
LOOKS = MATERIALS + ('tube',)
CASES = [pytest.param(one, look, id=f"{one.key}-{look}") for one in SCENES for look in LOOKS]

# (name, device pixels to the pixel, zoom on top of the scene's own): the app's
# zoom goes from 10 % to 500 %. What is left out at a joint depends on the
# zoom, so the views come one after the other on the same strands.
VIEWS = (('as it is', 1, 1.0), ('2 pixels to the pixel', 2, 1.0), ('zoomed out to 30 %', 1, 0.3),
         ('zoomed in to 250 %', 1, 2.5), ('zoomed out to 12 %', 1, 0.12), ('as it is, again', 1, 1.0))


@pytest.fixture()
def looks(monkeypatch):
    """A scene that gives one strand another look than the rest needs one for 'tube' too."""
    monkeypatch.setitem(scenes.OTHER, 'tube', 'yarn')


def views(scene, layers):
    """The scene's layers painted in every view, one after the other."""
    pictures = []
    for _name, scale, zoom in VIEWS:
        view = copy.copy(scene)
        view.zoom = scene.zoom * zoom
        pictures.append(pixels(scenes.paint(view, layers, scale=scale)))
    return pictures


@pytest.mark.parametrize("scene, look", CASES)
def test_the_short_way_paints_the_picture_of_the_long_way(scene, look, looks, failures, monkeypatch):
    _canvas, layers = scene.make(look, warm=True)     # painted once, changed, with what it kept
    short = views(scene, layers)
    monkeypatch.setattr(strand_style, 'REFERENCE', True)
    _canvas, layers = scene.make(look, warm=False)    # never painted, nothing kept
    long = views(scene, layers)
    for (name, _scale, _zoom), ours, theirs in zip(VIEWS, short, long):
        differing = int((ours != theirs).any(axis=2).sum())
        assert differing == 0, f"{name}: {differing} pixels differ from the long way"
    assert not failures, failures


# ----------------------------------------------------------------------------
# How near a shape may come
# ----------------------------------------------------------------------------
def painter_on(scale=1.0, ratio=1.0, turn=0.0, shear=0.0):
    image = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(ratio)
    painter = QPainter(image)
    painter.scale(scale, scale)
    painter.rotate(turn)
    painter.shear(shear, 0.0)
    return image, painter


@pytest.mark.parametrize("scale, ratio, turn, expected", [
    (1.0, 1.0, 0.0, 2.0),      # 2 px are 2 units
    (5.0, 1.0, 0.0, 2.0),      # zoomed in: never less than 2 units
    (2.0, 2.0, 30.0, 2.0),
    (0.99, 1.0, 0.0, 4.0),     # a little smaller: 2 units would be less than 2 px
    (0.5, 1.0, 0.0, 4.0),
    (0.3, 1.0, 45.0, 8.0),
    (0.1, 1.0, 0.0, 32.0),     # the app's smallest zoom
    (0.25, 2.0, 0.0, 4.0),     # zoomed out on a screen with 2 pixels to the pixel
])
def test_what_is_left_out_stays_two_pixels_clear_at_every_zoom(scale, ratio, turn, expected):
    image, painter = painter_on(scale, ratio, turn)
    try:
        clearance = strand_style._clearance(painter)
        assert clearance == expected
        assert clearance * scale * ratio >= 2.0
    finally:
        painter.end()


def test_a_sheared_painter_counts_by_its_smallest_scale():
    image, painter = painter_on(1.0, shear=3.0)
    try:
        # a length of 1 across the shear is painted about 0.3 px long
        assert strand_style._clearance(painter) == 8.0
    finally:
        painter.end()


def test_nothing_is_left_out_when_the_scale_cannot_be_told(monkeypatch):
    image, painter = painter_on(1e-6)
    try:
        assert strand_style._clearance(painter) is None
    finally:
        painter.end()
    assert strand_style._clearance(object()) is None
    image, painter = painter_on()
    try:
        monkeypatch.setattr(strand_style, 'REFERENCE', True)
        assert strand_style._clearance(painter) is None
    finally:
        painter.end()


# ----------------------------------------------------------------------------
# What a joint draws
# ----------------------------------------------------------------------------
def plan(strand, clearance):
    path = strand.get_path()
    style = strand_style.effective_style(strand)
    frames = {}
    return strand_style._joint_plan(strand, path, strand_style._path_signature(path), QColor(strand.color), style,
                                    strand_style._frame_of(strand, style, frames), frames, clearance)


def outlines(plan_):
    """The shapes a joint plan draws, in order."""
    return [outline for _side, prepared, _region, _soft in plan_['ops'] for _color, outline in prepared]


def drawn(plan_):
    """How much a joint plan draws: (shapes, points of their outlines)."""
    shapes = outlines(plan_)
    return len(shapes), sum(outline.elementCount() for outline in shapes)


@pytest.mark.parametrize("look", LOOKS)
def test_a_joint_draws_only_what_can_reach_it(look):
    _canvas, strands = long_chain(look, count=40)
    whole = short = 0
    for strand in strands:
        everything, near = plan(strand, None), plan(strand, 2.0)
        assert [op[0] for op in near['ops']] == [op[0] for op in everything['ops']]
        assert [op[2] for op in near['ops']] == [op[2] for op in everything['ops']]
        assert [op[3] for op in near['ops']] == [op[3] for op in everything['ops']]
        assert drawn(near)[0] <= drawn(everything)[0]
        whole += drawn(everything)[1]
        short += drawn(near)[1]
    # Gloss has one streak the length of the strand, which reaches every joint
    assert short < whole * (0.80 if look in ('gloss', 'tube') else 0.62), (short, whole)


def pieces(line):
    """A line as its pieces from one point to the next."""
    return list(zip(line, line[1:]))


@pytest.fixture()
def left_out(monkeypatch):
    """Every piece of a line or band run (from one point to the next) the
    short way leaves out while painting, as (the piece, half its thickness,
    the region it was left out of, clearance)."""
    seen = []
    real_marks, real_runs = strand_style._marks_near, strand_style._runs_near

    def marks_near(marks, region, bounds, clearance):
        kept = real_marks(marks, region, bounds, clearance)
        still = {(color.rgba(), thickness): {piece for line in lines for piece in pieces(line)}
                 for color, thickness, lines in kept}
        for color, thickness, lines in marks:
            drawn_ = still.get((color.rgba(), thickness), ())
            seen.extend((piece, thickness / 2.0, region, clearance)
                        for line in lines for piece in pieces(line) if piece not in drawn_)
        return kept

    def runs_near(runs, region, bounds, clearance):
        kept = real_runs(runs, region, bounds, clearance)
        still = {}
        for run in kept:
            still.setdefault((run[0].rgba(), run[1]), set()).update(pieces(run[2]))
        for run in runs:
            drawn_ = still.get((run[0].rgba(), run[1]), ())
            seen.extend((piece, run[1] / 2.0, region, clearance) for piece in pieces(run[2]) if piece not in drawn_)
        return kept

    monkeypatch.setattr(strand_style, '_marks_near', marks_near)
    monkeypatch.setattr(strand_style, '_runs_near', runs_near)
    return seen


JOINTS = [pytest.param(BY_KEY[key], look, id=f"{key}-{look}")
          for key in ('chain', 'attached_unfolded', 'attached_folded', 'three_on_joint', 'u_turn', 'joint_widths',
                      'mask_on_attached', 'zoomed_out')
          for look in ('rope', 'yarn', 'wood', 'strap', 'tube')]


@pytest.mark.parametrize("scene, look", JOINTS)
def test_what_a_joint_leaves_out_lies_clear_of_it(scene, look, looks, left_out):
    _canvas, layers = scene.make(look)
    scenes.paint(scene, layers)
    if look != 'tube':    # (bands round a cap all reach it; a pattern always has marks further up the strand)
        assert left_out, "nothing was left out: the scene has no joint, or the short way is not in use"
    for line, half, region, clearance in left_out:
        # the line as wide as it is painted and the clearance wider all round, with round ends:
        # more than its stroke can cover
        stroker = QPainterPathStroker()
        stroker.setWidth(2.0 * (half + clearance) - 0.5)
        stroker.setCapStyle(Qt.RoundCap)
        stroker.setJoinStyle(Qt.RoundJoin)
        path = QPainterPath(QPointF(*line[0]))
        for point in line[1:]:
            path.lineTo(QPointF(*point))
        assert not stroker.createStroke(path).intersects(region), "a line that reaches the joint was left out"


# ----------------------------------------------------------------------------
# What a repaint makes
# ----------------------------------------------------------------------------
@pytest.fixture()
def made(monkeypatch):
    """How often each of the costly things was made, by name."""
    counts = {}
    for name in ('_sample_path', '_bands', 'cap_runs', '_joint_shapes', '_texture_marks', '_prepare'):
        real = getattr(strand_style, name)

        def counted(*args, _real=real, _name=name, **kwargs):
            counts[_name] = counts.get(_name, 0) + 1
            return _real(*args, **kwargs)

        monkeypatch.setattr(strand_style, name, counted)
    return counts


def repaint(strands):
    with strand_style.paint_pass():
        return pixels(scenes.paint(BY_KEY['long_chain'], strands))


@pytest.mark.parametrize("look", LOOKS)
def test_a_repaint_with_nothing_changed_makes_nothing(look, made, failures):
    _canvas, strands = long_chain(look, count=30)
    first = repaint(strands)
    made.clear()
    again = repaint(strands)
    assert not made, made
    assert (again == first).all()
    assert not failures, failures


@pytest.mark.parametrize("look", LOOKS)
def test_dragging_one_strand_of_a_chain_only_lays_the_pattern_again(look, made, failures, monkeypatch):
    count = 30
    _canvas, strands = long_chain(look, count=count)
    repaint(strands)
    made.clear()
    # the first strand is bent: it gets longer, and every strand after it moves along the pattern
    first = strands[0]
    before = strand_style.pattern_frame(strands[-1])
    first.control_point1 = QPointF(first.start.x() + 10, first.start.y() - 30)
    first.control_point2 = QPointF(first.end.x() - 10, first.end.y() - 30)
    scenes.reshape(first)
    after = strand_style.pattern_frame(strands[-1])
    short = repaint(strands)
    # shapes: only of the strand that was bent and of the strand joined to it
    assert made.get('_joint_shapes', 0) == 2, made
    assert made.get('_bands', 0) <= 4, made
    assert made.get('cap_runs', 0) <= 3, made      # the bent strand's end, both ends of the strand joined to it
    assert made.get('_sample_path', 0) <= 8, made
    if strand_style.has_texture(strand_style.effective_style(first)):
        assert after != before
        # the pattern: laid again on every strand
        assert made.get('_texture_marks', 0) >= count, made
    else:
        assert made.get('_texture_marks', 0) <= 8, made
    monkeypatch.setattr(strand_style, 'REFERENCE', True)
    assert (short == repaint(strands)).all(), "the repaint after the drag is not the picture of the long way"
    assert not failures, failures


def test_the_long_way_keeps_nothing(monkeypatch, made):
    monkeypatch.setattr(strand_style, 'REFERENCE', True)
    _canvas, strands = long_chain('rope', count=6)
    repaint(strands)
    for strand in strands:
        kept = getattr(strand, '_strand_style_cache', {})
        assert not kept.get('body') and not kept.get('joints')
    first = dict(made)
    made.clear()
    repaint(strands)
    assert made == first    # all of it made again


def test_what_was_kept_for_one_zoom_is_not_used_for_another(failures, monkeypatch):
    """The lines left out at a joint depend on the zoom (2 px are more units
    when zoomed out): a plan kept for a close view must not paint a far one."""
    _canvas, strands = long_chain('rope', count=40)
    scene = BY_KEY['long_chain']
    far = copy.copy(scene)
    far.zoom = 0.15
    near_first = [pixels(scenes.paint(view, strands)) for view in (scene, far, scene, far)]
    monkeypatch.setattr(strand_style, 'REFERENCE', True)
    long = [pixels(scenes.paint(view, strands)) for view in (scene, far)]
    for index, picture in enumerate(near_first):
        assert (picture == long[index % 2]).all()
    assert not failures, failures


@pytest.mark.parametrize("look", MATERIALS)
def test_a_closed_knot_follows_the_other_cord_along_its_pattern(look, failures, monkeypatch):
    """Two cords closed into a knot end to end: the last strand of one paints
    the pattern of the other inside the joint. When the other cord gets
    longer further up, its last strand keeps its shape and only moves along
    the pattern: the joint must be laid again."""
    canvas = scenes.canvas_for(look)
    one = scenes.chain(canvas, [(30, 60), (120, 60), (210, 130)], name="1", width=34)
    other = scenes.chain(canvas, [(390, 60), (300, 60), (210, 130)], name="2", width=34)
    last, met = one[-1], other[-1]
    for strand, partner in ((last, met), (met, last)):
        strand.closed_connections = [False, True]
        strand.has_circles = [strand.has_circles[0], True]
        strand.end_circle_stroke_color = QColor(scenes.CLEAR)
        strand.knot_connections = {'end': {'connected_strand': partner, 'connected_end': 'end'}}
    layers = one + other
    scenes.reshape(*layers)
    view = BY_KEY['chain']
    before = pixels(scenes.paint(view, layers))
    place, own = strand_style.pattern_frame(met), strand_style.pattern_frame(last)
    shape = strand_style._path_signature(met.get_path())
    # the first strand of the other cord is bent: its end stays where it is
    first = other[0]
    first.control_point1 = QPointF(360, 20)
    first.control_point2 = QPointF(330, 20)
    scenes.reshape(first)
    assert strand_style._path_signature(met.get_path()) == shape
    assert strand_style.pattern_frame(last) == own
    assert strand_style.pattern_frame(met) != place
    short = pixels(scenes.paint(view, layers))
    # what the strand has kept for its joints is what it would make now
    kept = outlines(plan(last, 2.0))
    del last._strand_style_cache
    assert kept == outlines(plan(last, 2.0)), "the joint was not laid again"
    monkeypatch.setattr(strand_style, 'REFERENCE', True)
    long = pixels(scenes.paint(view, layers))
    differing = int((short != long).any(axis=2).sum())
    assert differing == 0, f"{differing} pixels differ from the long way"
    if look != 'gloss':     # (a sheen is the same wherever the strand lies in the pattern)
        assert (short != before).any()
    assert not failures, failures


# ----------------------------------------------------------------------------
# Export: the drawing is recorded, not painted
# ----------------------------------------------------------------------------
def recorded(layers, scale):
    """What the export's recording painter keeps of the layers' drawing."""
    from export.recording_painter import RecordingPainter
    painter = RecordingPainter(QTransform.fromScale(scale, scale))
    try:
        with strand_style.paint_pass():
            for layer in layers:
                painter.save()
                layer.draw(painter, skip_painter_setup=True)
                painter.restore()
        return list(painter.ops)
    finally:
        painter.end()


def replayed(ops, scale):
    """Recorded drawing painted as it was recorded: every shape inside its clips."""
    image = QImage(int(scenes.SIZE[0] * scale), int(scenes.SIZE[1] * scale), QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor('white'))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    for op in ops:
        assert op.image is None
        painter.save()
        for clip in op.clips:               # (in the picture's own pixels)
            painter.setClipPath(clip.path, Qt.IntersectClip)
        painter.setWorldTransform(op.transform)
        painter.setOpacity(op.opacity)
        painter.setPen(op.pen if op.pen is not None else Qt.NoPen)
        painter.setBrush(op.brush if op.brush is not None else Qt.NoBrush)
        painter.drawPath(op.path)
        painter.restore()
    painter.end()
    return pixels(image)


EXPORTED = [pytest.param(BY_KEY[key], look, scale, id=f"{key}-{look}-{scale}")
            for key in ('chain', 'attached_unfolded', 'u_turn', 'mask', 'end_shapes')
            for look in ('rope', 'wood', 'strap', 'tube')
            for scale in (1.0, 0.4, 3.0)]


@pytest.mark.parametrize("scene, look, scale", EXPORTED)
def test_an_export_records_the_same_picture_the_short_way(scene, look, scale, looks, failures, monkeypatch):
    """An SVG or PDF export records the shapes and their clips and paints
    them later, at any size: what the short way leaves out must be clear of
    its clip there too."""
    _canvas, layers = scene.make(look)
    short = recorded(layers, scale)
    monkeypatch.setattr(strand_style, 'REFERENCE', True)
    long = recorded(layers, scale)
    assert len(short) <= len(long)
    assert sum(op.path.elementCount() for op in short) <= sum(op.path.elementCount() for op in long)
    differing = int((replayed(short, scale) != replayed(long, scale)).any(axis=2).sum())
    assert differing == 0, f"{differing} pixels differ from the long way"
    # and looked at closer than it was recorded for, as a vector file can be
    closer = [copy.copy(op) for op in short], [copy.copy(op) for op in long]
    zoom = QTransform.fromScale(4.0, 4.0)
    for ops in closer:
        for op in ops:
            op.transform = op.transform * zoom
            op.clips = tuple(type(clip)(zoom.map(clip.path)) for clip in op.clips)
    differing = int((replayed(closer[0], scale * 4.0) != replayed(closer[1], scale * 4.0)).any(axis=2).sum())
    assert differing == 0, f"4 times closer: {differing} pixels differ from the long way"
    assert not failures, failures
