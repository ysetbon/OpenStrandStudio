"""Strand Style: edge cases beyond test_strand_style.py.

The bevel is painted inside a try/except in Strand._paint_style_bevel, so a
failure would silently drop the shading; these tests call
strand_style.paint_strand_bevel directly so an exception shows.
"""

import json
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
from PyQt5.QtGui import QColor, QImage, QPainter, QPainterPathStroker

import strand_style
import strand_style_settings
from save_load_manager import load_strands_from_data, serialize_project_state
from test_strand_style import FILL, StyleCanvas, covered, crossing, make_strand, render

SIZE = (400, 300)


def paint_bevel(strand):
    """Paint only the bevel, over a white image, raising whatever it raises."""
    image = QImage(SIZE[0], SIZE[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor('white'))
    painter = QPainter(image)
    try:
        stroker = QPainterPathStroker()
        stroker.setWidth(max(float(strand.width), 0.01))
        strand_style.paint_strand_bevel(painter, strand, stroker.createStroke(strand.get_path()))
    finally:
        painter.end()
    return image


# ----------------------------------------------------------------------------
# Shapes the bevel must survive
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("width", [0.5, 1, 2, 500])
def test_extreme_widths_paint(width):
    canvas = StyleCanvas()
    strand = canvas.add(make_strand(width=width))
    paint_bevel(strand)
    render([strand], SIZE)


@pytest.mark.parametrize("case", ['zero_length', 'trimmed_away', 'extended_far', 'wild_loop', 'straight_cps'])
def test_degenerate_strands_paint(case):
    canvas = StyleCanvas()
    if case == 'zero_length':
        strand = make_strand(start=(100, 100), end=(100, 100), cp1=(100, 100), cp2=(100, 100))
    elif case == 'wild_loop':
        strand = make_strand(cp1=(400, -200), cp2=(-100, 400))
    elif case == 'straight_cps':
        strand = make_strand(cp1=(30, 120), cp2=(290, 120))  # control points on the ends
    else:
        strand = make_strand()
    canvas.add(strand)
    if case == 'trimmed_away':
        strand.set_end_style(0, {'shape': 'straight', 'offset': -1000})
        strand.set_end_style(1, {'shape': 'straight', 'offset': -1000})
    if case == 'extended_far':
        strand.set_end_style(1, {'shape': 'pointed', 'offset': 900})
    paint_bevel(strand)
    render([strand], SIZE)


def test_a_trimmed_away_strand_paints_no_bands_either():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    strand.set_end_style(0, {'shape': 'straight', 'offset': -1000})
    strand.set_end_style(1, {'shape': 'straight', 'offset': -1000})
    image = render([strand], SIZE)
    tinted = [(x, y) for y in range(SIZE[1]) for x in range(SIZE[0])
              if image.pixelColor(x, y) != QColor('white')]
    assert len(tinted) < 60  # at most an antialiased seam


# ----------------------------------------------------------------------------
# Records from files, settings and the agent
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("record", [
    {'edge': float('nan')}, {'light': float('inf')}, {'edge': True}, {'edge': None},
    {'highlight': 'x'}, [1, 2], 'bevel', 42,
])
def test_unreadable_records_follow_the_default(record):
    assert strand_style.normalize_style(record) is None


def test_numbers_as_text_and_out_of_range_values_are_read_and_clamped():
    record = strand_style.normalize_style({'edge': '12', 'highlight': 400, 'shade': -5, 'light': -30})
    assert (record['edge'], record['highlight'], record['shade'], record['light']) == (12, 100, 0, 330)


def test_light_wraps_round_the_circle():
    assert strand_style.normalize_style({'light': 359.6})['light'] == 0
    assert strand_style.normalize_style({'light': 720 + 45})['light'] == 45


@pytest.mark.parametrize("line", [
    '{"edge": NaN}', '[1, 2]', 'not json', '{"edge": true}', '',
])
def test_damaged_settings_default_keeps_the_current_record(line):
    current = [True, strand_style.preset_style('tube')]
    assert strand_style_settings.parse_settings_line(f"{strand_style_settings.SETTINGS_DEFAULT_KEY} {line}\n", current)
    assert current[1] == strand_style.preset_style('tube')


def test_a_damaged_project_block_loads_as_off_with_the_factory_default():
    canvas = StyleCanvas()
    strand_style.apply_project_style(canvas, {'enabled': True, 'default': {'edge': float('nan')}})
    assert canvas.strand_style_enabled is True
    assert strand_style.styles_equal(canvas.default_strand_style, strand_style.factory_default())
    strand_style.apply_project_style(canvas, 'garbage')
    assert canvas.strand_style_enabled is False


def test_a_strand_with_a_damaged_own_style_loads_following_the_default():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    strand.strand_style = strand_style.preset_style('tube')
    from test_end_style import PersistenceCanvas
    state = json.loads(json.dumps(serialize_project_state([strand], {}, PersistenceCanvas([strand]))))
    state['strands'][0]['strand_style'] = {'edge': 'wide'}
    loaded = load_strands_from_data(state, PersistenceCanvas())[0][0]
    assert loaded.strand_style is None


# ----------------------------------------------------------------------------
# With masks and end styles
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("shape", ['pointed', 'rounded', 'notched', 'concave'])
def test_a_mask_over_a_styled_end_shades_only_inside_the_mask(shape):
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    a.set_end_style(1, {'shape': shape, 'depth': 0.8})
    canvas.strand_style_enabled = False
    plain_image = render([a, b, mask], (320, 240))
    canvas.strand_style_enabled = True
    image = render([a, b, mask], (320, 240))
    changed = {(x, y) for y in range(240) for x in range(320) if image.pixel(x, y) != plain_image.pixel(x, y)}
    assert changed  # the switch is on: something is shaded
    # Anything the bevel changed lies inside a fill: the top strand's, the
    # under strand's or the mask's (never on the white canvas or a stroke)
    fills = (covered(a.get_footprint_path(inner=True) if a.styled_end_sides() else a.get_stroked_path(a.width), (320, 240))
             | covered(b.get_stroked_path(b.width), (320, 240)))
    from test_strand_style import grow
    # concave and notched ends have horns thinner than a pixel at their tips: the fill
    # paints antialiased slivers there that no fully covered pixel marks
    assert len(changed - grow(fills, 1)) <= 16


def test_mask_with_its_own_style_does_not_change_its_top_strand():
    canvas = StyleCanvas()
    a, b, mask = crossing(canvas)
    before = render([a], (320, 240))
    strand_style.set_strand_style(mask, strand_style.preset_style('tube'))
    assert render([a], (320, 240)).pixel(160, 120) == before.pixel(160, 120)
    assert strand_style.get_strand_style(a) is None


def test_switching_the_project_off_restores_the_classic_pixels_exactly():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand(cp1=(110, 60), cp2=(210, 180)))
    classic_canvas = StyleCanvas(enabled=False)
    classic = make_strand(cp1=(110, 60), cp2=(210, 180))
    classic_canvas.add(classic)
    on = render([strand], SIZE)
    canvas.strand_style_enabled = False
    off = render([strand], SIZE)
    reference = render([classic], SIZE)
    assert on != off
    assert off == reference


def test_colour_change_reshades_with_the_new_fill():
    canvas = StyleCanvas()
    strand = canvas.add(make_strand())
    first = render([strand], SIZE)
    strand.set_color(QColor(30, 140, 60)) if hasattr(strand, 'set_color') else setattr(strand, 'color', QColor(30, 140, 60))
    second = render([strand], SIZE)
    # the middle of the strand is the new fill; its bands are tints of it, not of the old one
    mid = second.pixelColor(160, 120)
    assert (mid.red(), mid.green(), mid.blue()) == (30, 140, 60)
    band = second.pixelColor(160, 120 - 18)
    assert band.green() > band.red() and band.green() > band.blue()
    assert first.pixelColor(160, 120 - 18) != band
