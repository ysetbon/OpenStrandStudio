"""Strand Style textures: Rope, Braid, Leather, Gloss and Wood.

Covers the record (texture, pattern, scale), that a texture paints inside the
fill only, that the classic looks are unchanged, that the pattern carries on
across attached strands, masks, save/load, the dialog, the Settings section,
the agent's value and the translations.
"""

import json
import os
import sys
from types import SimpleNamespace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
TESTS_DIR = Path(__file__).resolve().parent
for folder in (ROOT, SRC_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import pytest
from PyQt5.QtCore import QPointF
from PyQt5.QtGui import QColor, QPainterPath

import strand_style
import strand_style_settings
import strand_texture
from attached_strand import AttachedStrand
from save_load_manager import load_strands_from_data, serialize_project_state
from strand_style_translations import STRAND_STYLE_TRANSLATIONS
from test_strand_style import (FILL, PersistenceCanvas, StyleCanvas, _settings_section, covered, crossing, diff, grow,
                               make_strand, open_dialog, persisted_crossing, render)

MATERIALS = ('rope', 'braid', 'leather', 'gloss', 'wood', 'stripes', 'yarn', 'strap')


def straight_line(length=200.0, y=50.0):
    """A sampled horizontal centre line: points and normals."""
    count = int(length / 2) + 1
    return [(i * 2.0, y) for i in range(count)], [(0.0, 1.0)] * count


def mark_points(marks):
    return [point for _color, _width, lines in marks for line in lines for point in line]


# ----------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------
def test_materials_are_presets_with_a_texture():
    assert strand_style.PRESET_ORDER == ('classic', 'bevel', 'tube', 'soft') + MATERIALS
    assert strand_style.TEXTURES == ('none',) + MATERIALS
    for name in MATERIALS:
        record = strand_style.preset_style(name)
        assert record['texture'] == name and record['preset'] == name
        assert record['pattern'] == 60 and record['scale'] == 100
        assert not strand_style.is_flat(record)
    for name in ('classic', 'bevel', 'tube', 'soft'):
        assert strand_style.preset_style(name)['texture'] == 'none'


def test_a_record_from_before_textures_has_none():
    record = strand_style.normalize_style({'preset': 'tube', 'edge': 30, 'highlight': 55, 'shade': 50, 'light': 135})
    assert record['texture'] == 'none' and record['preset'] == 'tube'
    assert record['pattern'] == 60 and record['scale'] == 100
    assert strand_style.styles_equal(record, strand_style.preset_style('tube'))


def test_a_textured_record_is_named_after_its_texture_whatever_its_bands():
    record = strand_style.normalize_style({'texture': 'rope', 'edge': 5, 'highlight': 1, 'shade': 2})
    assert record['preset'] == 'rope'
    # ... and the same bands without the texture are a custom look
    assert strand_style.normalize_style({'edge': 5, 'highlight': 1, 'shade': 2})['preset'] == 'custom'
    # only the preset named: its texture comes with it
    assert strand_style.normalize_style({'preset': 'wood'})['texture'] == 'wood'


def test_texture_values_are_cleaned():
    assert strand_style.normalize_style({'texture': 'velvet'})['texture'] == 'none'
    assert strand_style.normalize_style({'texture': 7})['texture'] == 'none'
    record = strand_style.normalize_style({'texture': 'rope', 'pattern': 500, 'scale': 1})
    assert record['pattern'] == 100 and record['scale'] == 25


def test_a_texture_makes_two_records_differ():
    rope = strand_style.preset_style('rope')
    plain = dict(rope, texture='none')
    assert not strand_style.styles_equal(rope, plain)
    assert not strand_style.styles_equal(rope, dict(rope, scale=150))
    assert strand_style.styles_equal(rope, dict(rope))


def test_a_texture_alone_is_not_flat_and_no_pattern_is():
    only_texture = strand_style.normalize_style({'texture': 'wood', 'edge': 0, 'highlight': 0, 'shade': 0})
    assert not strand_style.is_flat(only_texture)
    assert strand_style.is_flat(dict(only_texture, pattern=0))
    assert strand_style.band_runs(QPainterPath(), 40, QColor(FILL), only_texture) == []


# ----------------------------------------------------------------------------
# Marks
# ----------------------------------------------------------------------------
@pytest.mark.parametrize('texture', MATERIALS)
def test_every_texture_makes_marks(texture):
    points, normals = straight_line()
    under, over = strand_texture.marks(texture, points, normals, 40.0, QColor(FILL), 0.6, 1.0)
    assert under or over
    for _color, thickness, lines in under + over:
        assert thickness > 0 and lines and all(len(line) >= 2 for line in lines)


def test_no_marks_for_nothing_to_draw():
    points, normals = straight_line()
    assert strand_texture.marks('none', points, normals, 40.0, QColor(FILL), 0.6, 1.0) == ([], [])
    assert strand_texture.marks('rope', points, normals, 40.0, QColor(FILL), 0.0, 1.0) == ([], [])
    assert strand_texture.marks('rope', points, normals, 0.0, QColor(FILL), 0.6, 1.0) == ([], [])
    assert strand_texture.marks('rope', points[:1], normals[:1], 40.0, QColor(FILL), 0.6, 1.0) == ([], [])


def test_rope_marks_are_a_pitch_apart_and_scale_spreads_them():
    points, normals = straight_line(400.0)

    def count(scale):
        _under, over = strand_texture.marks('rope', points, normals, 40.0, QColor(FILL), 0.6, scale)
        return len(over[0][2])

    assert count(1.0) > count(2.0) > count(3.0)
    assert count(0.5) > count(1.0)


def test_a_stronger_pattern_is_drawn_darker():
    points, normals = straight_line()

    def lightness(strength):
        _under, over = strand_texture.marks('rope', points, normals, 40.0, QColor(FILL), strength, 1.0)
        return over[0][0].lightness()

    assert lightness(1.0) < lightness(0.5) < lightness(0.1) < QColor(FILL).lightness()


def test_marks_show_on_a_black_strand_too():
    points, normals = straight_line()
    for texture in ('rope', 'braid', 'wood'):
        under, over = strand_texture.marks(texture, points, normals, 40.0, QColor(0, 0, 0), 0.6, 1.0)
        assert all(color.lightness() > 0 for color, _w, _lines in under + over)


def test_the_pattern_frame_moves_the_marks():
    """Half a pitch on in the pattern, a rope's marks sit halfway between
    where they were."""
    points, normals = straight_line(400.0)
    pitch = 40.0 * strand_texture.ROPE_PITCH

    def middles(frame):
        _under, over = strand_texture.marks('rope', points, normals, 40.0, QColor(FILL), 0.6, 1.0, frame)
        return [line[len(line) // 2][0] for line in over[0][2]]

    base, moved, whole = middles((0.0, 1)), middles((pitch / 2.0, 1)), middles((pitch, 1))
    assert all(min(abs(x - other) for other in base) == pytest.approx(pitch / 2.0, abs=0.01) for x in moved[2:-2])
    assert all(min(abs(x - other) for other in base) == pytest.approx(0.0, abs=0.01) for x in whole[2:-2])


def test_a_line_seen_the_other_way_shows_the_same_rope():
    """A rope's lay has no direction: the same line sampled backwards, placed
    in the pattern the other way round, gets marks at the same places."""
    points, normals = straight_line(200.0)
    back_points = points[::-1]
    back_normals = [(-nx, -ny) for nx, ny in normals[::-1]]
    _u, forward = strand_texture.marks('rope', points, normals, 40.0, QColor(FILL), 0.6, 1.0, (0.0, 1))
    _u, backward = strand_texture.marks('rope', back_points, back_normals, 40.0, QColor(FILL), 0.6, 1.0, (200.0, -1))
    a = sorted((round(x, 3), round(y, 3)) for x, y in mark_points(forward) if 0 <= x <= 200)
    b = sorted((round(x, 3), round(y, 3)) for x, y in mark_points(backward) if 0 <= x <= 200)
    assert a and a == b


def test_gloss_lies_towards_the_light():
    points, normals = straight_line()  # the normal points down (y grows down)
    _under, over = strand_texture.marks('gloss', points, normals, 40.0, QColor(FILL), 0.6, 1.0, light=(0.0, -1.0))
    assert all(y < 50.0 for _x, y in mark_points(over))  # light from above: the streak is above the middle
    _under, over = strand_texture.marks('gloss', points, normals, 40.0, QColor(FILL), 0.6, 1.0, light=(0.0, 1.0))
    assert all(y > 50.0 for _x, y in mark_points(over))


def test_leather_stitches_run_along_both_edges():
    points, normals = straight_line()
    _under, over = strand_texture.marks('leather', points, normals, 40.0, QColor(FILL), 0.6, 1.0)
    ys = {round(y, 2) for _x, y in mark_points(over)}
    inset = 40.0 * strand_texture.STITCH_INSET
    assert ys == {round(50.0 - 20.0 + inset, 2), round(50.0 + 20.0 - inset, 2)}


def test_stripes_are_a_lighter_band_and_a_darker_one_on_a_white_strand():
    points, normals = straight_line()
    under, over = strand_texture.marks('stripes', points, normals, 40.0, QColor(FILL), 0.6, 1.0)
    assert not over and len(under) == 1
    color, thickness, _lines = under[0]
    assert color.lightness() > QColor(FILL).lightness()
    assert thickness == pytest.approx(40.0 * strand_texture.STRIPE_PITCH * strand_texture.STRIPE_SHARE)
    under, _over = strand_texture.marks('stripes', points, normals, 40.0, QColor(255, 255, 255), 0.6, 1.0)
    assert under[0][0].lightness() < 255


def test_yarn_fibres_stray_the_same_way_every_time_and_wherever_the_line_starts():
    points, normals = straight_line(200.0)
    first = strand_texture.marks('yarn', points, normals, 40.0, QColor(FILL), 0.6, 1.0)
    again = strand_texture.marks('yarn', points, normals, 40.0, QColor(FILL), 0.6, 1.0)
    assert [mark_points(part) for part in first] == [mark_points(part) for part in again]
    under, over = first
    assert len(under) == 2 and len(over) == 1  # darker fibres, lighter fibres, the lines between plies
    assert under[0][0].lightness() < QColor(FILL).lightness() < under[1][0].lightness()

    # the second half of the line alone, placed 100 px on in the pattern, shows the same fibres there
    half_points = [(x - 100.0, y) for x, y in points if x >= 100.0]
    half = strand_texture.marks('yarn', half_points, normals[:len(half_points)], 40.0, QColor(FILL), 0.6, 1.0,
                                (100.0, 1))
    whole = {(round(x - 100.0, 2), round(y, 2)) for x, y in mark_points(under + over) if 110.0 <= x <= 190.0}
    part = {(round(x, 2), round(y, 2)) for x, y in mark_points(half[0] + half[1]) if 10.0 <= x <= 90.0}
    assert whole and whole == part


def test_strap_ribs_of_neighbouring_columns_lie_half_a_pitch_apart():
    points, normals = straight_line(400.0)
    _under, over = strand_texture.marks('strap', points, normals, 40.0, QColor(FILL), 0.6, 1.0)
    (_c, _w, ribs), (_c2, _w2, edges) = over
    inner = 20.0 * strand_texture.STRAP_EDGE
    assert {round(y, 2) for line in edges for _x, y in line} == {round(50.0 - inner, 2), round(50.0 + inner, 2)}
    pitch = 40.0 * strand_texture.STRAP_PITCH
    columns = {}
    for (x0, y0), (x1, y1) in ribs:
        assert x0 == pytest.approx(x1)  # a rib runs straight across
        columns.setdefault(round(min(y0, y1), 2), []).append(x0)
    assert len(columns) == strand_texture.STRAP_COLUMNS
    rows = [sorted(xs) for _y, xs in sorted(columns.items())]
    for xs in rows:
        assert all(b - a == pytest.approx(pitch) for a, b in zip(xs, xs[1:]))
    for near, far in zip(rows, rows[1:]):
        assert min(abs(x - near[5]) for x in far) == pytest.approx(pitch / 2.0)


# ----------------------------------------------------------------------------
# Painting
# ----------------------------------------------------------------------------
def _plain_and(texture, **changes):
    """The same strand rendered plain and with a material look."""
    images = []
    for default in ('classic', texture):
        canvas = StyleCanvas(default=default)
        strand = canvas.add(make_strand(cp1=(110, 90), cp2=(210, 150)))
        if default != 'classic' and changes:
            strand.strand_style = strand_style.normalize_style(dict(strand_style.preset_style(texture), **changes))
        images.append((render([strand]), strand))
    return images


@pytest.mark.parametrize('texture', MATERIALS)
def test_a_texture_only_paints_inside_the_fill(texture):
    (plain, strand), (styled, _styled_strand) = _plain_and(texture)
    changed = diff(plain, styled)
    assert len(changed) > 200
    fill = strand.get_fill_path() if hasattr(strand, 'get_fill_path') else None
    if fill is None:
        from strand_style_dialog import body_paths
        _stroke, fill = body_paths(strand.get_path(), strand.width, strand.stroke_width)
    assert changed <= grow(covered(fill), 1)


@pytest.mark.parametrize('texture', MATERIALS)
def test_the_texture_itself_shows_not_only_the_bands(texture):
    (_plain, _s), (styled, _t) = _plain_and(texture)
    (_plain2, _s2), (bands_only, _t2) = _plain_and(texture, pattern=0)
    assert len(diff(styled, bands_only)) > 100


def test_a_texture_does_not_paint_on_a_see_through_strand():
    images = []
    for default in ('classic', 'rope'):
        canvas = StyleCanvas(default=default)
        strand = canvas.add(make_strand(color=QColor(200, 170, 230, 120)))
        images.append(render([strand]))
    assert not diff(*images)


def test_the_looks_from_before_paint_as_they_did():
    """Bevel with a pattern strength and size set (and no texture) is the
    same picture: those values only act on a texture."""
    images = []
    for extra in ({}, {'pattern': 100, 'scale': 300}):
        canvas = StyleCanvas(default='bevel')
        strand = canvas.add(make_strand(cp1=(110, 90), cp2=(210, 150)))
        strand.strand_style = strand_style.normalize_style(dict(strand_style.preset_style('bevel'), **extra))
        images.append(render([strand]))
    assert not diff(*images)


def test_a_mask_shows_its_top_strands_texture():
    plain_canvas, rope_canvas = StyleCanvas(default='classic'), StyleCanvas(default='rope')
    plain = render(list(crossing(plain_canvas)))
    a, b, mask = crossing(rope_canvas)
    b.strand_style = strand_style.preset_style('classic')  # only the top strand (and so the mask) is rope
    with_mask = render([a, b, mask])
    without_mask = render([a, b])
    # the mask puts the rope of 1_1 back over 2_1 where they cross
    assert len(diff(with_mask, without_mask)) > 200
    assert len(diff(with_mask, plain)) > 500


# ----------------------------------------------------------------------------
# The pattern carries on across attached strands
# ----------------------------------------------------------------------------
def _attached(canvas, parent, side, end, name):
    child = AttachedStrand(parent, parent.end if side == 1 else parent.start, side)
    child.update(QPointF(*end))
    child.layer_name = name
    child.shadow_only = False
    canvas.add(child)
    return child


def test_a_strand_of_its_own_starts_the_pattern():
    canvas = StyleCanvas(default='rope')
    strand = canvas.add(make_strand())
    assert strand_style.pattern_frame(strand) == (0.0, 1)


def test_a_strand_attached_at_the_end_carries_the_pattern_on():
    canvas = StyleCanvas(default='rope')
    parent = canvas.add(make_strand(start=(40, 120), end=(200, 120), cp1=(90, 120), cp2=(150, 120)))
    child = _attached(canvas, parent, 1, (300, 120), "1_2")
    grandchild = _attached(canvas, child, 1, (300, 200), "1_3")
    length = parent.get_path().length()
    assert strand_style.pattern_frame(child) == (round(length, 2), 1)
    phase, direction = strand_style.pattern_frame(grandchild)
    assert direction == 1 and phase == pytest.approx(length + child.get_path().length(), abs=0.02)


def test_a_strand_attached_at_the_start_runs_the_other_way():
    canvas = StyleCanvas(default='rope')
    parent = canvas.add(make_strand(start=(120, 120), end=(280, 120), cp1=(170, 120), cp2=(230, 120)))
    child = _attached(canvas, parent, 0, (30, 120), "1_2")
    assert strand_style.pattern_frame(child) == (0.0, -1)
    onward = _attached(canvas, child, 1, (30, 200), "1_3")
    phase, direction = strand_style.pattern_frame(onward)
    assert direction == -1 and phase == pytest.approx(-child.get_path().length(), abs=0.02)


def test_moving_the_parent_moves_the_pattern_of_its_child():
    canvas = StyleCanvas(default='rope')
    parent = canvas.add(make_strand(start=(40, 120), end=(200, 120), cp1=(90, 120), cp2=(150, 120)))
    child = _attached(canvas, parent, 1, (300, 120), "1_2")
    before = strand_style.pattern_frame(child)
    parent.start = QPointF(10, 120)
    parent.control_point1 = QPointF(70, 120)
    parent.update_shape()
    after = strand_style.pattern_frame(child)
    assert after[0] == pytest.approx(before[0] + 30.0, abs=0.5)


def test_the_pattern_frame_is_not_worked_out_without_a_texture(monkeypatch):
    canvas = StyleCanvas(default='tube')
    parent = canvas.add(make_strand(start=(40, 120), end=(200, 120), cp1=(90, 120), cp2=(150, 120)))
    child = _attached(canvas, parent, 1, (300, 120), "1_2")
    asked = []
    # (the real signature: a call must reach the list, not fail on its arguments
    # where the paint path would swallow the error)
    monkeypatch.setattr(strand_style, 'pattern_frame',
                        lambda strand, known=None: asked.append(strand) or (0.0, 1))
    render([parent, child])
    assert not asked, 'not needed for bands'


def test_a_loop_of_parents_does_not_hang():
    canvas = StyleCanvas(default='rope')
    a = canvas.add(make_strand())
    b = canvas.add(make_strand(layer_name="1_2"))
    a.parent, b.parent = b, a
    a.attachment_side = b.attachment_side = 1
    phase, direction = strand_style.pattern_frame(a)
    assert direction in (1, -1) and phase == phase  # a number, and it returned


# ----------------------------------------------------------------------------
# Save / load
# ----------------------------------------------------------------------------
def test_a_texture_survives_save_and_load():
    canvas, a, b, mask = persisted_crossing()
    canvas.strand_style_enabled = True
    canvas.default_strand_style = strand_style.preset_style('braid')
    a.strand_style = strand_style.normalize_style(dict(strand_style.preset_style('rope'), pattern=80, scale=150))
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    assert state[strand_style.PROJECT_STATE_KEY]['default']['texture'] == 'braid'
    saved = next(s for s in state['strands'] if s['layer_name'] == '1_1')
    assert saved['strand_style']['texture'] == 'rope' and saved['strand_style']['scale'] == 150

    fresh = PersistenceCanvas()
    strands = load_strands_from_data(state, fresh)[0]
    loaded = next(s for s in strands if s.layer_name == '1_1')
    assert strand_style.styles_equal(loaded.strand_style, a.strand_style)
    assert strand_style.project_default(fresh)['texture'] == 'braid'


def test_settings_lines_keep_the_texture():
    record = strand_style.normalize_style(dict(strand_style.preset_style('wood'), pattern=35, scale=220))
    values = [False, strand_style.factory_default()]
    for line in strand_style_settings.settings_lines(True, record):
        assert strand_style_settings.parse_settings_line(line.strip(), values)
    assert values == [True, record]


# ----------------------------------------------------------------------------
# Dialog and Settings
# ----------------------------------------------------------------------------
def test_the_dialog_offers_the_materials():
    canvas = StyleCanvas(default='bevel')
    strand = canvas.add(make_strand())
    dialog = open_dialog(strand, canvas)
    assert tuple(dialog.preset_buttons) == strand_style.PRESET_ORDER
    assert not dialog.pattern_slider.isEnabled() and not dialog.scale_slider.isEnabled()

    dialog.preset_buttons['rope'].click()
    assert strand.strand_style['texture'] == 'rope' and strand.strand_style['preset'] == 'rope'
    assert dialog.preset_buttons['rope'].isChecked()
    assert dialog.pattern_slider.isEnabled() and dialog.scale_slider.isEnabled()

    # its own sliders: the look stays Rope, and they stay when another material is picked
    dialog.scale_slider.setValue(180)
    dialog.edge_slider.setValue(12)
    assert strand.strand_style['scale'] == 180 and strand.strand_style['edge'] == 12
    assert dialog.preset_buttons['rope'].isChecked()
    dialog.preset_buttons['wood'].click()
    assert strand.strand_style['texture'] == 'wood' and strand.strand_style['scale'] == 180
    assert strand.strand_style['edge'] == strand_style.PRESETS['wood']['edge']

    # a look without a texture takes it off again
    dialog.preset_buttons['tube'].click()
    assert strand.strand_style['texture'] == 'none' and strand.strand_style['preset'] == 'tube'
    assert not dialog.pattern_slider.isEnabled()
    dialog.reject()


def test_the_dialog_opens_on_a_textured_strand_and_cancel_puts_it_back():
    canvas = StyleCanvas(default='bevel')
    strand = canvas.add(make_strand())
    own = strand_style.normalize_style(dict(strand_style.preset_style('leather'), pattern=90))
    strand.strand_style = dict(own)
    dialog = open_dialog(strand, canvas)
    assert dialog.current_style() == own and dialog.preset_buttons['leather'].isChecked()
    dialog.preset_buttons['gloss'].click()
    assert strand.strand_style['texture'] == 'gloss'
    dialog.reject()
    assert strand.strand_style == own


def test_the_dialogs_presets_fit_a_narrow_dialog():
    canvas = StyleCanvas(default='bevel')
    strand = canvas.add(make_strand())
    dialog = open_dialog(strand, canvas)
    grid = dialog.preset_grid
    assert grid.columns_for(190) == 2
    assert grid.columns_for(480) == 5
    assert grid.columns_for(5000) == len(strand_style.PRESET_ORDER)
    dialog.reject()


def test_the_settings_section_offers_the_materials():
    canvas = StyleCanvas(enabled=True, default='bevel')
    canvas.add(make_strand())
    section = _settings_section(canvas)
    section.load_from_canvas()
    names = [section.preset_combo.itemData(i) for i in range(section.preset_combo.count())]
    assert names == list(strand_style.PRESET_ORDER) + ['custom']
    assert not section.sliders['pattern'].isEnabled()

    section.sliders['light'].setValue(45)
    section._on_preset(names.index('braid'))
    record = section.current_style()
    assert record['texture'] == 'braid' and record['preset'] == 'braid' and record['light'] == 45
    assert section.sliders['pattern'].isEnabled()
    assert section.preset_combo.currentData() == 'braid'

    section.apply()
    assert canvas.default_strand_style['texture'] == 'braid'
    section.load(True, strand_style.preset_style('soft'))
    assert section.current_style()['texture'] == 'none' and not section.sliders['scale'].isEnabled()



# ----------------------------------------------------------------------------
# The agent's value and words
# ----------------------------------------------------------------------------
def test_the_agents_value_takes_a_material():
    from agent_bridge.layers import BridgeError, strand_style_record, strand_style_words
    base = strand_style.preset_style('bevel')
    rope = strand_style_record('Rope', base)
    assert rope['texture'] == 'rope' and strand_style_words(rope) == 'rope'
    tuned = strand_style_record({'preset': 'rope', 'scale': 150}, base)
    assert tuned['scale'] == 150 and 'scale 150 %' in strand_style_words(tuned) and strand_style_words(tuned).startswith('rope (')
    # a texture on what the layer has now, and off again
    grained = strand_style_record({'texture': 'wood'}, base)
    assert grained['texture'] == 'wood' and grained['edge'] == base['edge']
    assert strand_style_record({'texture': 'none'}, grained)['texture'] == 'none'
    with pytest.raises(BridgeError):
        strand_style_record({'texture': 'velvet'}, base)
    with pytest.raises(BridgeError):
        strand_style_record({'scale': 1000}, base)
    # the pattern values of a look without a texture are not worth words
    assert strand_style_words(strand_style.normalize_style(dict(strand_style.preset_style('tube'), scale=200))) == 'tube'


def _records_to_read_back():
    records = [strand_style.preset_style(name) for name in strand_style.PRESET_ORDER]
    records.append(dict(strand_style.preset_style('rope'), pattern=20, scale=150))            # a tuned material
    records.append(dict(strand_style.preset_style('wood'), edge=3, highlight=7, light=40))     # with bands of its own
    records.append(dict(strand_style.preset_style('tube'), edge=21, shade=9))                  # custom, no texture
    records.append(dict(strand_style.preset_style('tube'), edge=21, texture='yarn', pattern=95, scale=60))
    return [strand_style.normalize_style(record) for record in records]


@pytest.mark.parametrize("record", _records_to_read_back(), ids=lambda record: "-".join(
    str(record[key]) for key in ('preset', 'edge', 'pattern', 'scale')))
def test_the_agent_reads_a_style_setting_it_can_give_back_unchanged(record):
    """What Settings says the project's style is, given back as the new value, is the same
    style: a material keeps its pattern strength and size."""
    from agent_bridge.layers import strand_style_record
    from agent_bridge.settings import SettingsActions
    canvas = StyleCanvas()
    section = _settings_section(canvas)
    section.load(True, record)
    assert section.current_style() == record
    bridge = SimpleNamespace(settings_dialog=SimpleNamespace(strand_style_section=section))
    bridge.takes = lambda spec: SettingsActions.takes(bridge, spec)
    read = SettingsActions.setting_value(bridge, 'strand_style_default')
    assert set(read) == {'preset', 'texture'} | set(strand_style.FIELDS)
    assert {key: read[key] for key in strand_style.FIELDS + ('texture',)} == \
        {key: record[key] for key in strand_style.FIELDS + ('texture',)}
    # given back over any other style, it is the record that was read
    for base in (strand_style.preset_style('classic'), strand_style.preset_style('strap'), record):
        assert strand_style_record(read, base) == record
    # and through the setting itself, whatever the section holds meanwhile
    section.load(True, strand_style.preset_style('bevel'))
    assert SettingsActions.setting_input(bridge, 'strand_style_default', read) == record


def test_the_cli_words_for_a_material():
    from openstrand.project import style_words
    assert style_words(strand_style.preset_style('braid')) == 'braid'
    assert style_words(strand_style.preset_style('tube')) == 'tube'
    tuned = strand_style.normalize_style(dict(strand_style.preset_style('wood'), pattern=30))
    assert style_words(tuned).startswith('wood (') and 'pattern 30 %' in style_words(tuned)
    # a record saved before textures
    assert style_words({'preset': 'tube', 'edge': 30, 'highlight': 55, 'shade': 50, 'light': 135}) == 'tube'
    from openstrand.project import TEXTURE_PRESETS
    for name, values in TEXTURE_PRESETS.items():
        assert values == tuple(strand_style.PRESETS[name][f] for f in strand_style.PRESET_FIELDS)


# ----------------------------------------------------------------------------
# Translations
# ----------------------------------------------------------------------------
def test_every_language_names_the_materials_and_their_sliders():
    keys = ['strand_style_preset_' + name for name in MATERIALS] + [
        'strand_style_pattern', 'strand_style_pattern_hint', 'strand_style_scale', 'strand_style_scale_hint']
    for code, table in STRAND_STYLE_TRANSLATIONS.items():
        for key in keys:
            assert table.get(key), (code, key)
