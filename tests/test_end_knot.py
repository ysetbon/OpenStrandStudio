"""Stopper knot: the ``knot`` finish of a styled free end (end_knot.py).

The knot is tied past the endpoint (the endpoint never moves), adds its cord
to the strand's footprint (selection, shadow, masks), and paints its three
crossings over the body as single strokes, so no seam shows inside the knot.
"""

import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import pytest
from PyQt5.QtCore import QPointF, QSize, Qt
from PyQt5.QtGui import QColor, QImage, QPainter

import end_knot
import end_style
import shader_utils
import strand_style
from attached_strand import AttachedStrand
from masked_strand import MaskedStrand
from save_load_manager import serialize_project_state, load_strands_from_data
from translations import translations
from test_end_style import (APP, FILL, PersistenceCanvas, fake_canvas, local_x, open_dialog,  # noqa: F401
                            make_strand as _make_strand, rasterize)
from test_strand_style import StyleCanvas

SIZE = (420, 260)
KNOT = {'shape': 'straight', 'finish': 'knot'}


def make_strand(**kw):
    """A thin strand (16 px fill, 2 px strokes) with room for a knot past its end."""
    kw.setdefault('start', (40, 130))
    kw.setdefault('end', (200, 130))
    kw.setdefault('cp1', (90, 110))
    kw.setdefault('cp2', (150, 150))
    kw.setdefault('width', 16)
    kw.setdefault('stroke_width', 2)
    strand = _make_strand(**kw)
    strand.has_circles = [False, False]
    return strand


def render(strands, size=SIZE):
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    for strand in strands:
        strand.draw(painter)
    painter.end()
    return image


def differing(a, b, rect=None, tolerance=60):
    count = 0
    xs = range(a.width()) if rect is None else range(max(0, int(rect.left())), min(a.width(), int(rect.right()) + 1))
    ys = range(a.height()) if rect is None else range(max(0, int(rect.top())), min(a.height(), int(rect.bottom()) + 1))
    for y in ys:
        for x in xs:
            p, q = QColor(a.pixel(x, y)), QColor(b.pixel(x, y))
            if abs(p.red() - q.red()) + abs(p.green() - q.green()) + abs(p.blue() - q.blue()) > tolerance:
                count += 1
    return count


def knot_of(strand, side=1):
    geometry = strand._end_geometry()
    return geometry.knots.get(side) if geometry is not None else None


def contains_all(path, points):
    return all(path.contains(point) for point in points)


# ----------------------------------------------------------------------------
# The record
# ----------------------------------------------------------------------------
def test_record_keeps_a_valid_finish_and_old_records_serialize_unchanged():
    assert end_style.default_style()['finish'] == 'none'
    record = end_style.normalize_style({'shape': 'pointed', 'finish': 'knot'})
    assert record['finish'] == 'knot' and end_style.has_knot(record)
    assert end_style.normalize_style({'shape': 'pointed', 'finish': 'bow'})['finish'] == 'none'
    # A knot on a straight end is not the default look
    assert end_style.normalize_style(KNOT) is not None
    assert not end_style.is_default_style(dict(end_style.default_style(), finish='knot'))

    plain = end_style.normalize_style({'shape': 'pointed'})
    assert 'finish' not in end_style.serialize_style(plain)
    data = json.loads(json.dumps(end_style.serialize_style(record)))
    assert data['finish'] == 'knot'
    assert end_style.styles_equal(end_style.normalize_style(data), record)
    assert not end_style.styles_equal(plain, record)
    assert end_style.style_key(plain) != end_style.style_key(record)


def test_settings_default_end_style_never_carries_a_knot():
    import end_style_settings
    assert 'finish' not in end_style_settings.factory_default()


# ----------------------------------------------------------------------------
# Geometry
# ----------------------------------------------------------------------------
def test_knot_lies_past_the_endpoint_and_joins_the_footprint():
    strand = make_strand()
    end_before = QPointF(strand.end)
    plain_right = strand.get_path().boundingRect().right()
    strand.set_end_style(1, KNOT)
    assert strand.end == end_before and strand.end_has_knot(1) and not strand.end_has_knot(0)

    knot = knot_of(strand)
    total = strand.width + 2 * strand.stroke_width
    assert knot.unit == pytest.approx(end_knot.SIZE * total)
    assert strand.get_end_extent_shift(1) == pytest.approx(knot.tip_x)
    assert local_x(strand, 1, (knot.tip.x(), knot.tip.y())) == pytest.approx(knot.tip_x)

    footprint = strand.get_footprint_path()
    assert footprint.boundingRect().right() > plain_right + knot.knot_length
    assert contains_all(footprint, knot.probes())
    assert contains_all(strand.get_footprint_path(inner=True), knot.probes()[:-1])
    assert contains_all(strand.get_footprint_path(margin=10), knot.probes())
    # The knot is about three strand widths across
    across = knot.bounds(total)
    assert 2.5 * total < across.height() < 3.5 * total


def test_a_circle_puts_the_knot_to_sleep_and_attached_starts_never_knot():
    strand = make_strand()
    strand.set_end_style(1, KNOT)
    strand.has_circles = [False, True]
    strand.invalidate_end_geometry()
    assert not strand.end_has_knot(1) and strand._end_geometry() is None

    parent = make_strand()
    child = AttachedStrand(parent, parent.end, 1)
    child.update(QPointF(320, 60))
    child.has_circles = [True, False]
    child.set_end_style(0, KNOT)
    child.set_end_style(1, KNOT)
    assert not child.end_has_knot(0)
    assert child.end_has_knot(1)


def test_the_start_can_carry_a_knot_too():
    strand = make_strand(start=(220, 130), end=(380, 130), cp1=(270, 110), cp2=(330, 150))
    strand.set_end_style(0, KNOT)
    knot = knot_of(strand, 0)
    assert knot is not None and knot.tip.x() < strand.start.x() - knot.knot_length
    assert contains_all(strand.get_footprint_path(), knot.probes())


def test_the_centre_line_is_one_smooth_line():
    spans = end_knot._unit_spans()['spans']
    for one, two in zip(spans, spans[1:]):
        # The spans meet, and the tangent runs straight on through each place
        assert one[3] == pytest.approx(two[0])
        a = (one[3][0] - one[2][0], one[3][1] - one[2][1])
        b = (two[1][0] - two[0][0], two[1][1] - two[0][1])
        cross = a[0] * b[1] - a[1] * b[0]
        assert abs(cross) < 1e-9 * max(1.0, math.hypot(*a) * math.hypot(*b))
        assert a[0] * b[0] + a[1] * b[1] > 0
    # Both ends leave straight along the strand
    assert spans[0][1][1] == pytest.approx(0.0) and spans[-1][2][1] == pytest.approx(0.0)

    strand = make_strand()
    strand.set_end_style(1, KNOT)
    line = knot_of(strand).whole_line()
    moves = [line.elementAt(i) for i in range(line.elementCount()) if line.elementAt(i).isMoveTo()]
    assert len(moves) == 1


def test_offset_sets_the_tail_and_a_trim_keeps_some_tail():
    strand = make_strand()
    strand.set_end_style(1, KNOT)
    base = knot_of(strand)
    strand.set_end_style(1, dict(KNOT, offset=20))
    longer = knot_of(strand)
    assert longer.tip_x == pytest.approx(base.tip_x + 20)
    assert longer.knot_length == pytest.approx(base.knot_length)
    strand.set_end_style(1, dict(KNOT, offset=-500))
    trimmed = knot_of(strand)
    total = strand.width + 2 * strand.stroke_width
    reach = base.tail - end_knot.TAIL * base.unit   # what the edge at the tip cuts back
    assert reach >= 0
    assert trimmed.tail == pytest.approx(end_knot.MIN_TAIL * total + reach)


@pytest.mark.parametrize('shape,tilt', [('angled', 40), ('angled', -60), ('notched', 0), ('concave', 30),
                                        ('pointed', -20), ('rounded', 50)])
def test_a_shaped_or_tilted_tail_never_cuts_into_the_knot(shape, tilt):
    strand = make_strand()
    strand.set_end_style(1, {'shape': shape, 'tilt': tilt, 'depth': 1.0, 'finish': 'knot'})
    knot = knot_of(strand)
    if shape in ('angled', 'notched', 'concave') or tilt:
        assert knot.tail > end_knot.TAIL * knot.unit
    probes = knot.probes() + [knot.tip_probe()]
    assert contains_all(strand.get_footprint_path(), probes)
    assert contains_all(strand.get_footprint_path(margin=8), probes)


def test_footprint_holds_the_knot_at_every_angle():
    """Qt's path clipper now and then drops part of a boolean result; the
    footprint checks itself and falls back to a boolean-free one."""
    bad = []
    for step in range(0, 360, 6):
        angle = math.radians(step)
        end = (210 + 100 * math.cos(angle), 130 + 100 * math.sin(angle))
        mid = (210 + 50 * math.cos(angle) + 10 * math.sin(angle), 130 + 50 * math.sin(angle) - 10 * math.cos(angle))
        strand = make_strand(start=(210, 130), end=end, cp1=mid, cp2=mid, width=30, stroke_width=1)
        for shape in ('straight', 'angled', 'notched'):
            strand.set_end_style(1, {'shape': shape, 'tilt': 25, 'depth': 0.6, 'finish': 'knot'})
            geometry = strand._end_geometry()
            knot = geometry.knots[1]
            probes = knot.probes() + [knot.tip_probe()]
            for name, path in (('outer', geometry.outer), ('dilated', geometry.dilated(12))):
                if not contains_all(path, probes):
                    bad.append((step, shape, name))
    assert not bad


def test_pieced_footprint_holds_the_knot_without_booleans():
    strand = make_strand()
    strand.set_end_style(0, {'shape': 'pointed'})
    strand.set_end_style(1, dict(KNOT, shape='angled', tilt=30))
    geometry = strand._end_geometry()
    pieced = geometry._pieced_footprint(geometry.total, Qt.MiterJoin, lambda e: e.ahead_pieces(),
                                        lambda e: e.behind_cuts())
    knot = geometry.knots[1]
    assert contains_all(pieced, knot.probes() + [knot.tip_probe()])
    assert geometry._holds_knots(pieced, geometry.total)
    # ... and the plain end keeps its own cut shape
    assert pieced.boundingRect().left() <= strand.start.x() + 1


# ----------------------------------------------------------------------------
# Painting
# ----------------------------------------------------------------------------
def _without_crossings(monkeypatch, strands):
    monkeypatch.setattr(end_knot, 'paint', lambda *a, **k: None)
    image = render(strands)
    monkeypatch.undo()
    return image


def test_crossings_are_painted_over_the_body(monkeypatch):
    strand = make_strand()
    strand.set_end_style(1, KNOT)
    knot = knot_of(strand)
    with_crossings = render([strand])
    silhouette = _without_crossings(monkeypatch, [strand])
    assert differing(with_crossings, silhouette, knot.bounds(strand.width + 4)) > 40
    # Nothing is painted outside the strand's footprint
    near = strand.get_footprint_path(margin=2)
    for y in range(SIZE[1]):
        for x in range(SIZE[0]):
            if with_crossings.pixel(x, y) != silhouette.pixel(x, y):
                assert near.contains(QPointF(x + 0.5, y + 0.5)), (x, y)


def test_a_see_through_strand_keeps_the_silhouette(monkeypatch):
    strand = make_strand()
    strand.color = QColor(200, 170, 230, 120)
    strand.set_end_style(1, KNOT)
    assert differing(render([strand]), _without_crossings(monkeypatch, [strand])) == 0


def test_no_hairline_where_a_run_starts_or_ends():
    """The over run ends, and the second half starts, on plain cord: there
    the pixels along the centre line are the fill colour, with no seam."""
    strand = make_strand()
    strand.set_end_style(1, KNOT)
    knot = knot_of(strand)
    image = render([strand])
    for index in (end_knot.OVER[1], end_knot.SECOND_HALF[0]):
        place, control = knot._spans[index][0], knot._spans[index][1]
        direction = control - place
        length = math.hypot(direction.x(), direction.y()) or 1.0
        for step in range(-4, 5):
            local = QPointF(place.x() + direction.x() / length * step, place.y() + direction.y() / length * step)
            point = knot.transform.map(local)
            color = QColor(image.pixel(int(round(point.x())), int(round(point.y()))))
            distance = sum(abs(c - f) for c, f in zip(color.getRgb()[:3], FILL.getRgb()[:3]))
            assert distance < 45, (index, step, color.getRgb())


def test_a_run_over_the_same_pattern_leaves_no_line():
    """Where a run starts it lies over the same cord and the same pattern
    (its lead, see end_knot.LEAD). Laid on as one layer its antialiased edge
    changes nothing there; painted as a fill and then marks, each blended at
    the edge, it left a faint line of the plain fill colour."""
    from PyQt5.QtGui import QPainterPath
    fill, dark = QColor(200, 170, 230), QColor(60, 30, 90)
    stripes = QPainterPath()
    for x in range(0, 120, 10):
        stripes.addRect(x, 0, 5, 60)
    prepared = [(dark, stripes)]
    edge = QPainterPath(QPointF(40.3, -1))
    for x, y in ((120, -1), (120, 61), (55.7, 61)):
        edge.lineTo(x, y)
    edge.closeSubpath()

    def picture(paint_run):
        image = QImage(120, 60, QImage.Format_ARGB32_Premultiplied)
        image.fill(QColor('white'))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.fillRect(0, 0, 120, 60, fill)
        painter.setBrush(dark)
        painter.drawPath(stripes)
        if paint_run is not None:
            paint_run(painter)
        painter.end()
        return image

    before = picture(None)
    layered = picture(lambda painter: end_knot._paint_layer(painter, edge, fill, prepared))
    straight = picture(lambda painter: end_knot._paint_straight(painter, edge, fill, prepared))
    worst = lambda image: max(sum(abs(c - d) for c, d in zip(QColor(image.pixel(x, y)).getRgb()[:3],
                                                           QColor(before.pixel(x, y)).getRgb()[:3]))
                              for y in range(60) for x in range(120))
    assert worst(layered) <= 6
    assert worst(straight) > 40   # the line this guards against


@pytest.mark.parametrize('ratio,zoom,turn', [(2.0, 1.0, 0.0), (1.0, 1.7, 0.0), (2.0, 0.8, 12.0)])
def test_the_layer_lands_in_place_on_any_device_scale(monkeypatch, ratio, zoom, turn):
    """A high-DPI device scales the painter itself: the layer must still sit
    where the run would have been painted straight on."""
    canvas = StyleCanvas(enabled=True, default='stripes')
    strand = make_strand(width=30, stroke_width=2)
    strand.canvas = canvas
    canvas.strands.append(strand)
    strand.set_end_style(1, KNOT)

    def picture():
        image = QImage(int(500 * ratio), int(300 * ratio), QImage.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(QColor('white'))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(20, 10)
        painter.scale(zoom, zoom)
        painter.rotate(turn)
        strand.draw(painter)
        painter.end()
        image.setDevicePixelRatio(1)
        return image

    layered = picture()
    monkeypatch.setattr(end_knot, '_paint_layer', lambda *args: False)
    straight = picture()
    # Only the runs' antialiased edges may differ (misplaced, the whole knot would)
    assert differing(layered, straight) < 0.004 * layered.width() * layered.height()


@pytest.mark.parametrize('mode', ['editable', 'compatible'])
def test_svg_export_keeps_the_knot_as_paths(tmp_path, mode):
    """The SVG export records the drawing with its own painter, on a small
    image (so the engine says raster): the knot must still give it paths,
    never a bitmap."""
    from test_advanced_export import BRIDGE, build
    data = json.loads(BRIDGE.read_text())
    strands = data['states'][-1]['data']['strands']
    free = next(s for s in strands if s.get('type') != 'MaskedStrand' and not s.get('has_circles', [True, True])[1])
    free['end_styles'] = [None, {'shape': 'straight', 'finish': 'knot'}]
    path = tmp_path / 'knot.json'
    path.write_text(json.dumps(data))
    document, warnings, _image, _geometry = build(path, format='svg', svg_mode=mode)
    assert '<image' not in document and 'data:image' not in document
    assert 'raster_image' not in warnings and 'composition_mode' not in warnings
    plain, _warnings, _image, _geometry = build(BRIDGE, format='svg', svg_mode=mode)
    assert document.count('<path') > plain.count('<path')   # the knot is there, as paths


def test_the_recording_painter_gets_paths():
    from PyQt5.QtGui import QTransform
    from export.recording_painter import RecordingPainter
    canvas = StyleCanvas(enabled=True, default='stripes')
    strand = make_strand()
    strand.canvas = canvas
    canvas.strands.append(strand)
    strand.set_end_style(1, KNOT)
    recorder = RecordingPainter(QTransform())
    try:
        with strand_style.paint_pass():
            strand.draw(recorder, skip_painter_setup=True)
    finally:
        recorder.end()
    assert recorder.ops and not [op for op in recorder.ops if op.image is not None]
    assert not recorder.warnings


def test_a_vector_device_keeps_the_runs_as_paths():
    from PyQt5.QtCore import QBuffer, QByteArray
    from PyQt5.QtSvg import QSvgGenerator
    strand = make_strand()
    strand.set_end_style(1, KNOT)
    data = QByteArray()
    buffer = QBuffer(data)
    generator = QSvgGenerator()
    generator.setOutputDevice(buffer)
    generator.setSize(QSize(*SIZE))
    painter = QPainter(generator)
    assert not end_knot._paint_layer(painter, knot_of(strand).stroke(10), FILL, [])
    strand.draw(painter)
    painter.end()
    assert b'<image' not in bytes(data)


@pytest.mark.parametrize('width,side', [(30, 1), (100, 1), (100, 0)])
def test_the_pattern_runs_on_unbroken_where_runs_join(monkeypatch, width, side):
    """Each run lays its texture out along its own samples; where one run
    starts over another, both must put the same place at the same point of
    the pattern (measured along the curve instead, a 100 px strand's
    pattern jumped 2.5 px at the top of the loop)."""
    canvas = StyleCanvas(enabled=True, default='stripes')
    strand = make_strand(width=width, stroke_width=2, start=(400, 400), end=(660, 400), cp1=(480, 380), cp2=(580, 420))
    strand.canvas = canvas
    canvas.strands.append(strand)
    strand.set_end_style(side, KNOT)
    knot = knot_of(strand, side)
    calls = []
    styled = strand_style._styled

    def spy(points, normals, width, fill, style, frame=(0.0, 1), extend=(0.0, 0.0)):
        calls.append((list(points), frame))
        return styled(points, normals, width, fill, style, frame, extend)

    monkeypatch.setattr(strand_style, '_styled', spy)
    render([strand], size=(1400, 900))
    first, second, over = calls[-3:]

    def place_in_pattern(run, target):
        """The pattern coordinate a run gives the sample nearest ``target``."""
        points, (phase, direction) = run
        along, best = 0.0, None
        for index, point in enumerate(points):
            if index:
                along += math.hypot(point[0] - points[index - 1][0], point[1] - points[index - 1][1])
            gap = math.hypot(point[0] - target.x(), point[1] - target.y())
            if best is None or gap < best[0]:
                best = (gap, phase + direction * along)
        assert best[0] < 0.5   # the run has a sample there
        return best[1]

    for later, span in ((second, end_knot.SECOND_HALF[0]), (over, end_knot.OVER[0]), (over, end_knot.OVER[1])):
        target = knot.transform.map(knot._spans[span][0])
        assert place_in_pattern(later, target) == pytest.approx(place_in_pattern(first, target), abs=0.05)


def test_strand_style_pattern_runs_through_the_knot(monkeypatch):
    canvas = StyleCanvas(enabled=True, default='stripes')
    strand = make_strand()
    strand.canvas = canvas
    canvas.strands.append(strand)
    strand.set_end_style(1, KNOT)
    knot = knot_of(strand)
    styled = render([strand])
    canvas.strand_style_enabled = False
    plain = render([strand])
    assert differing(styled, plain, knot.bounds(strand.width)) > 40
    # The bands of the strand stop at a knotted end: the knot paints its own
    canvas.strand_style_enabled = True
    start_reach, end_reach = strand_style._free_end_extension(strand)
    assert end_reach == pytest.approx(strand_style.JOINT_OVERLAP)
    strand.set_end_style(1, {'shape': 'straight', 'offset': 30})
    assert strand_style._free_end_extension(strand)[1] == pytest.approx(30 + strand_style.JOINT_OVERLAP)


def test_mask_repaints_the_crossings_of_its_top_strand(monkeypatch):
    over = make_strand(layer_name="1_1")
    under = make_strand(start=(235, 20), end=(235, 240), cp1=(235, 90), cp2=(235, 170), layer_name="2_1")
    over.set_end_style(1, KNOT)
    canvas = fake_canvas([under, over])
    for strand in (under, over):
        strand.canvas = canvas
    mask = MaskedStrand(over, under)
    mask.canvas = canvas
    calls = []
    monkeypatch.setattr(end_knot, 'paint', lambda painter, strand, geometry, style=None, **kw: calls.append(
        (strand, geometry, kw)))
    image = QImage(*SIZE, QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    stroke_clip = over.get_footprint_path()
    fill_clip = over.get_footprint_path(inner=True)
    mask._paint_top_end_knots(painter, stroke_clip, fill_clip)
    painter.end()
    assert len(calls) == 1 and calls[0][0] is over
    assert calls[0][2] == {'stroke_clip': stroke_clip, 'fill_clip': fill_clip}
    # The mask's piece takes in the knot where the two strands cross
    assert len(rasterize(mask.get_mask_path(), size=SIZE)) > 0


@pytest.mark.parametrize('zoom,pan', [(1.0, (0, 0)), (1.5, (0, 0)), (1.0, (40, -25))])
def test_a_mask_drawn_zoomed_or_panned_repaints_the_crossings_too(monkeypatch, zoom, pan):
    """A zoomed or panned canvas draws masks the direct way: that way too
    must paint the knot's crossings again over the piece it lays down."""
    over = make_strand(layer_name="1_1")
    under = make_strand(start=(235, 20), end=(235, 240), cp1=(235, 90), cp2=(235, 170), layer_name="2_1")
    over.set_end_style(1, KNOT)
    canvas = fake_canvas([under, over])
    canvas.zoom_factor = zoom
    canvas.pan_offset_x, canvas.pan_offset_y = pan
    canvas.shadow_enabled = False
    for strand in (under, over):
        strand.canvas = canvas
    mask = MaskedStrand(over, under)
    mask.canvas = canvas
    assert not mask.get_mask_path().isEmpty()
    calls = []
    monkeypatch.setattr(MaskedStrand, '_paint_top_end_knots',
                        lambda self, painter, stroke, fill: calls.append((stroke, fill)))
    image = QImage(*SIZE, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor('white'))
    painter = QPainter(image)
    mask.draw(painter)
    painter.end()
    assert len(calls) == 1
    stroke, fill = calls[0]
    assert stroke is not None and not stroke.isEmpty() and not fill.isEmpty()


def test_shadow_follows_the_knot():
    plain = make_strand()
    knotted = make_strand()
    knotted.set_end_style(1, KNOT)
    for strand in (plain, knotted):
        strand.canvas = fake_canvas([strand])
    plain_cast = shader_utils.build_shadow_geometry(plain, 20.0, include_circles=False)
    knot_cast = shader_utils.build_shadow_geometry(knotted, 20.0, include_circles=False)
    assert len(rasterize(knot_cast, size=SIZE)) > len(rasterize(plain_cast, size=SIZE)) * 1.3
    knot = knot_of(knotted)
    assert contains_all(knot_cast, knot.probes())
    assert contains_all(shader_utils.build_rendered_geometry(knotted), knot.probes())


# ----------------------------------------------------------------------------
# Saving, the dialog, words
# ----------------------------------------------------------------------------
def test_save_load_round_trips_the_knot():
    strand = make_strand()
    strand.set_end_style(1, dict(KNOT, shape='pointed', offset=6))
    canvas = PersistenceCanvas([strand])
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    assert state['strands'][0]['end_styles'][1]['finish'] == 'knot'
    loaded = load_strands_from_data(state, PersistenceCanvas())[0][0]
    assert loaded.end_has_knot(1)
    assert loaded.get_footprint_path().boundingRect() == strand.get_footprint_path().boundingRect()


def test_dialog_ties_the_knot_live_and_reset_unties_it():
    strand = make_strand()
    dialog, canvas = open_dialog(strand, 1)
    assert dialog.knot_box.text() == 'Stopper knot' and dialog.knot_hint.text()
    assert not dialog.knot_box.isChecked()
    dialog.knot_box.setChecked(True)
    assert strand.end_has_knot(1)
    # The preview takes in the whole knot, out to the tail's tip
    image = dialog.preview_label.pixmap().toImage()
    assert image.width() > 0
    dialog._reset_to_straight()
    assert not dialog.knot_box.isChecked() and not strand.end_has_knot(1)
    dialog.knot_box.setChecked(True)
    dialog.reject()
    assert strand.get_end_style(1) is None

    strand.set_end_style(1, KNOT)
    dialog, _ = open_dialog(strand, 1, language='fr')
    assert dialog.knot_box.isChecked()
    assert dialog.knot_box.text() == translations['fr']['end_stopper_knot']


def test_every_language_names_the_knot():
    for language, table in translations.items():
        assert table.get('end_stopper_knot') and table.get('end_stopper_knot_hint'), language
    assert len(translations) >= 12


def test_words_and_agent_checks_know_the_knot():
    from openstrand import project
    assert project.end_style_words({'shape': 'angled', 'tilt': 10, 'finish': 'knot'}) == 'angled tilt 10° stopper knot'
    assert 'stopper knot' not in project.end_style_words({'shape': 'angled'})
    from agent_bridge import layers
    assert 'finish' in layers.END_STYLE_KEYS
