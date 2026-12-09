"""The default end style: the End Style section of Settings, Strands & Style.

Covers the default record (clamping, user_settings.txt round trip), which ends
are free, the section's widgets and buttons, the Stylize End Side dialog
starting from the default, and every way an end-style change has to survive:
undo, redo, a new step after an undo, save / load (the project file and the
undo history file), group duplication, masks built on a styled end, the agent's
setting, and the real app end to end (Settings OK, the buttons, Ctrl+Z, a new
tab, the settings file).
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_end_style_settings_"))

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import pytest
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QApplication, QWidget

import end_style
import end_style_settings
from attached_strand import AttachedStrand
from end_style_dialog import EndStyleDialog
from masked_strand import MaskedStrand
from save_load_manager import load_strands_from_data, serialize_project_state
from strand import Strand
from translations import translations

APP = QApplication.instance() or QApplication([])

FILL = QColor(200, 170, 230)
FILL2 = QColor(94, 158, 152)
STROKE = QColor(0, 0, 0)
POINTED = {'shape': 'pointed', 'tilt': 0.0, 'depth': 0.7, 'offset': 6.0, 'line_width': None}
LANGUAGES = ('en', 'fr', 'de', 'it', 'es', 'pt', 'he', 'ru', 'fi', 'sv', 'ja', 'zh')
NEW_KEYS = ('end_style_settings_section', 'end_style_line_thickness', 'end_style_follow_stroke_width',
            'end_style_settings_hint', 'end_style_apply_styled', 'end_style_apply_free', 'end_style_applied_count')

_KEEP = []  # widgets must outlive the test body: a collected parent deletes its children


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def make_strand(start=(40, 100), end=(260, 100), cp1=(100, 70), cp2=(200, 130), width=46, stroke_width=4,
                layer_name="1_1", color=FILL):
    strand = Strand(QPointF(*start), QPointF(*end), width, QColor(color), QColor(STROKE), stroke_width,
                    int(layer_name.split("_")[0]), layer_name)
    strand.control_point1 = QPointF(*cp1)
    strand.control_point2 = QPointF(*cp2)
    strand.has_circles = [False, False]
    strand.closed_connections = [False, False]
    strand.update_shape()
    strand.update_side_line()
    return strand


def attach(parent, end, layer_name):
    child = AttachedStrand(parent, parent.end, 1)
    child.layer_name = layer_name
    child.set_number = parent.set_number
    child.update(QPointF(*end))
    child.has_circles = [True, False]
    child.closed_connections = [False, False]
    parent.has_circles = [parent.has_circles[0], True]
    return child


def render(strands, size=(420, 260)):
    image = QImage(size[0], size[1], QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    for strand in strands:
        strand.draw(painter)
    painter.end()
    return image


def differing(a, b):
    a = a.convertToFormat(QImage.Format_ARGB32)
    b = b.convertToFormat(QImage.Format_ARGB32)
    assert a.size() == b.size()
    return sum(1 for y in range(0, a.height(), 2) for x in range(0, a.width(), 2) if a.pixel(x, y) != b.pixel(x, y))


def styles(canvas):
    """Every layer's two end styles, JSON-comparable."""
    return {s.layer_name: end_style.serialize_end_styles(s) for s in canvas.strands
            if not isinstance(s, MaskedStrand)}


class Recorder(QWidget):
    """A canvas stand-in: strands, an undo manager that records its saves."""

    def __init__(self, strands=()):
        super().__init__()
        self.strands = list(strands)
        self.undo_redo_manager = SimpleNamespace(_last_save_time=1, saves=[])
        self.undo_redo_manager.save_state = lambda **kw: self.undo_redo_manager.saves.append(kw)
        self.updates = 0
        for strand in self.strands:
            strand.canvas = self

    def update(self):
        self.updates += 1


def scene():
    """A strand with two free ends, an attached strand (free end only), a
    strand with circles on both ends and a mask of two of them."""
    a = make_strand(layer_name="1_1")
    a.has_circles = [False, False]
    b = make_strand(start=(150, 10), end=(150, 240), cp1=(130, 80), cp2=(170, 160), layer_name="2_1",
                    color=FILL2)
    c = make_strand(start=(300, 40), end=(400, 200), cp1=(320, 90), cp2=(380, 150), layer_name="3_1")
    c.has_circles = [True, True]
    child = attach(b, (240, 230), "2_2")
    mask = MaskedStrand(a, b)
    mask.layer_name = "1_1_2_1"
    canvas = Recorder([a, b, child, c, mask])
    return canvas, a, b, child, c, mask


class Host:
    """What the section reads from the Settings dialog."""

    def __init__(self, canvas, language='en', theme='default'):
        self.canvas = canvas
        self.current_language = language
        self.current_theme = theme
        self.undo_redo_manager = getattr(canvas, 'undo_redo_manager', None)
        self.default_end_style = end_style_settings.factory_default()


def section_for(canvas, language='en', theme='default'):
    host = Host(canvas, language, theme)
    section = end_style_settings.EndStyleSettingsSection(host)
    _KEEP.append(section)
    return section


class Window(QWidget):
    current_theme = 'default'


def open_dialog(strand, side, canvas, language='en'):
    panel = SimpleNamespace(language_code=language, canvas=canvas)
    window = Window()
    button = QWidget(window)
    dialog = EndStyleDialog(strand, side, panel, button)
    _KEEP.extend([window, button, dialog, canvas])
    return dialog


# ----------------------------------------------------------------------------
# The default record and user_settings.txt
# ----------------------------------------------------------------------------
def test_factory_default_is_the_classic_straight_end():
    record = end_style_settings.factory_default()
    assert record == {'shape': 'straight', 'tilt': 0.0, 'depth': 0.5, 'offset': 0.0, 'line_width': None}
    assert end_style_settings.styled_for(record, None) is None  # styles nothing: the classic flat cap


@pytest.mark.parametrize("given, expected", [
    ({'shape': 'pointed', 'tilt': 99, 'depth': 3, 'offset': 500, 'line_width': 0.1},
     {'shape': 'pointed', 'tilt': 60.0, 'depth': 1.0, 'offset': 100.0, 'line_width': 1.0}),
    ({'shape': 'angled', 'tilt': -99, 'offset': -500, 'line_width': 99},
     {'shape': 'angled', 'tilt': -60.0, 'depth': 0.5, 'offset': -20.0, 'line_width': 40.0}),
    ({'shape': 'straight', 'tilt': 30, 'offset': 4}, {'shape': 'straight', 'tilt': 0.0, 'depth': 0.5,
                                                      'offset': 4.0, 'line_width': None}),
    ({'shape': 'star', 'tilt': 'x', 'depth': None}, end_style_settings.factory_default()),
    ({'shape': 'straight', 'depth': 0.9}, dict(end_style_settings.factory_default(), depth=0.9)),
    (None, end_style_settings.factory_default()),
    ({}, end_style_settings.factory_default()),
])
def test_default_record_is_clamped_and_complete(given, expected):
    assert end_style_settings.clean_default(given) == expected


def test_colour_is_never_part_of_the_default():
    record = end_style_settings.clean_default(dict(POINTED, line_color=QColor(255, 0, 0)))
    assert 'line_color' not in record and record['shape'] == 'pointed'


@pytest.mark.parametrize("shape", end_style.SHAPES)
def test_settings_line_round_trips_every_shape(shape):
    record = end_style_settings.clean_default({'shape': shape, 'tilt': -25, 'depth': 0.35, 'offset': 7,
                                               'line_width': 5})
    line = end_style_settings.settings_line(record)
    assert line.startswith('EndStyleDefault: ') and line.endswith('\n')
    assert end_style_settings.parse_settings_line(line.strip()) == record
    assert end_style_settings.records_equal(end_style_settings.parse_settings_line(line), record)


@pytest.mark.parametrize("line", ['EndStyleDefault: {broken', 'EndStyleDefault: [1, 2]', 'EndStyleDefault:',
                                  'StrandStyleDefault: {"shape": "pointed"}', ''])
def test_broken_or_foreign_lines_are_ignored(line):
    assert end_style_settings.parse_settings_line(line) is None


def test_records_equal_compares_what_matters():
    assert end_style_settings.records_equal(POINTED, dict(POINTED))
    assert not end_style_settings.records_equal(POINTED, dict(POINTED, depth=0.2))
    assert not end_style_settings.records_equal(POINTED, dict(POINTED, line_width=4))
    assert end_style_settings.records_equal({'shape': 'straight', 'tilt': 40}, None)


# ----------------------------------------------------------------------------
# Which ends take the default
# ----------------------------------------------------------------------------
def test_free_sides():
    canvas, a, b, child, c, mask = scene()
    assert end_style_settings.free_sides(a) == [0, 1]
    assert end_style_settings.free_sides(b) == [0]  # its end carries the attached strand's circle
    assert end_style_settings.free_sides(child) == [1]  # an attached start is never free
    assert end_style_settings.free_sides(c) == []
    assert end_style_settings.free_sides(mask) == []
    child.has_circles = [True, True]
    assert end_style_settings.free_sides(child) == []


def test_apply_to_free_ends_styles_every_free_end_and_nothing_else():
    canvas, a, b, child, c, mask = scene()
    count, changed = end_style_settings.apply_default_to_ends(canvas, POINTED, 'free')
    assert count == 4 and changed == [a, b, child]
    for strand, side in ((a, 0), (a, 1), (b, 0), (child, 1)):
        style = strand.get_end_style(side)
        assert style['shape'] == 'pointed' and style['depth'] == 0.7 and style['offset'] == 6.0
        assert style['line_width'] is None and style['line_color'] is None
    assert b.get_end_style(1) is None and child.get_end_style(0) is None
    assert c.end_styles == [None, None] and mask.get_end_style(0) is None
    assert canvas.updates >= 1
    # Twice is a no-op
    assert end_style_settings.apply_default_to_ends(canvas, POINTED, 'free') == (0, [])


def test_apply_to_styled_ends_reshapes_only_styled_ends_and_keeps_their_colour():
    canvas, a, b, child, c, mask = scene()
    a.set_end_style(1, {'shape': 'rounded', 'depth': 0.2, 'line_color': QColor(10, 20, 30, 200), 'line_width': 9})
    count, changed = end_style_settings.apply_default_to_ends(canvas, POINTED, 'styled')
    assert count == 1 and changed == [a]
    style = a.get_end_style(1)
    assert style['shape'] == 'pointed' and style['depth'] == 0.7
    assert style['line_width'] is None  # the default's thickness: follow the stroke
    assert style['line_color'].rgba() == QColor(10, 20, 30, 200).rgba()
    assert a.get_end_style(0) is None and b.get_end_style(0) is None and child.get_end_style(1) is None


def test_a_style_under_a_circle_stays_dormant_and_untouched():
    canvas, a, b, child, c, mask = scene()
    c.set_end_style(0, {'shape': 'notched'})  # dormant: the circle wins
    assert c.styled_end_sides() == []
    end_style_settings.apply_default_to_ends(canvas, POINTED, 'styled')
    assert c.get_end_style(0)['shape'] == 'notched'


def test_applying_the_straight_default_to_free_ends_clears_them():
    canvas, a, b, child, c, mask = scene()
    end_style_settings.apply_default_to_ends(canvas, POINTED, 'free')
    count, _changed = end_style_settings.apply_default_to_ends(canvas, end_style_settings.factory_default(), 'free')
    assert count == 4
    assert all(s.end_styles == [None, None] for s in (a, b, child))


def test_the_ends_look_changes_and_the_mask_follows():
    canvas, a, b, child, c, mask = scene()
    before = render(canvas.strands)
    mask_before = mask.get_mask_path().boundingRect()
    calls = []
    mask.force_shadow_update = lambda: calls.append(1)
    end_style_settings.apply_default_to_ends(canvas, dict(POINTED, offset=40), 'free')
    assert calls, 'the mask built on the restyled strands is told to rebuild'
    assert differing(before, render(canvas.strands)) > 50
    # a's start is pointed and extended by 40 px: its footprint reaches past the old flat end
    assert a.get_footprint_path().boundingRect().left() < 40 - 20
    assert mask.get_mask_path().boundingRect() == mask_before  # the crossing is in the middle, away from the ends


# ----------------------------------------------------------------------------
# The Settings section
# ----------------------------------------------------------------------------
def test_section_round_trips_a_record_and_greys_out_what_the_shape_ignores():
    section = section_for(Recorder())
    section.load(dict(POINTED, line_width=7))
    assert section.current_record() == dict(POINTED, line_width=7.0)
    assert section.tilt_slider.isEnabled() and section.depth_slider.isEnabled()
    assert section.thickness_spin.isEnabled() and not section.follow_stroke_box.isChecked()
    section.load(end_style_settings.factory_default())
    assert not section.tilt_slider.isEnabled() and not section.depth_slider.isEnabled()
    assert section.follow_stroke_box.isChecked() and not section.thickness_spin.isEnabled()
    section.shape_combo.setCurrentIndex(section.shape_combo.findData('angled'))
    assert section.tilt_slider.value() == 30  # Angled starts slanted, as in the dialog
    assert section.tilt_slider.isEnabled() and not section.depth_slider.isEnabled()
    section.shape_combo.setCurrentIndex(section.shape_combo.findData('straight'))
    assert section.tilt_slider.value() == 0


def test_section_ok_remembers_the_default_without_touching_the_project():
    canvas, a, b, child, c, mask = scene()
    section = section_for(canvas)
    section.load(POINTED)
    section.apply()
    assert canvas.default_end_style == POINTED
    assert section.settings_dialog.default_end_style == POINTED
    assert all(s.end_styles == [None, None] for s in (a, b, child, c))
    assert canvas.undo_redo_manager.saves == []


def test_section_buttons_make_one_undo_step_each_and_none_when_nothing_changes():
    canvas, a, b, child, c, mask = scene()
    section = section_for(canvas)
    section.load(POINTED)
    section.apply_styled_button.click()  # nothing is styled yet
    assert canvas.undo_redo_manager.saves == []
    assert section.status_label.text() == '✓ 0 end(s) changed.'
    section.apply_free_button.click()
    assert [s['action'] for s in canvas.undo_redo_manager.saves] == ['project.end_style']
    assert canvas.undo_redo_manager.saves[0]['detail'] == 'all free ends'
    assert section.status_label.text() == '✓ 4 end(s) changed.' and section.status_label.isVisibleTo(section)
    assert getattr(canvas, 'default_end_style', None) is None  # the default is kept by OK only
    section.depth_slider.setValue(20)
    assert not section.status_label.isVisibleTo(section)  # a change hides the old message
    section.apply_styled_button.click()
    assert [s['detail'] for s in canvas.undo_redo_manager.saves] == ['all free ends', 'styled ends']
    assert a.get_end_style(0)['depth'] == 0.2
    section.apply_free_button.click()  # already so
    assert len(canvas.undo_redo_manager.saves) == 2
    section.reset_button.click()
    assert section.current_record() == end_style_settings.factory_default()


def test_section_preview_shows_the_default():
    section = section_for(Recorder())

    def picture():
        image = QImage(240, 110, QImage.Format_ARGB32_Premultiplied)
        painter = QPainter(image)
        section.preview.paint(painter, 240, 110)
        painter.end()
        return image
    plain = picture()
    sample = section.preview.sample_strand(240, 110)
    assert sample.end_styles == [None, None]
    section.load(POINTED)
    sample = section.preview.sample_strand(240, 110)
    assert [s['shape'] for s in sample.end_styles] == ['pointed', 'pointed']
    assert differing(plain, picture()) > 20


@pytest.mark.parametrize("language", LANGUAGES)
def test_section_speaks_every_language(language):
    section = section_for(Recorder(), language=language)
    _ = translations[language]
    assert section.title_label.text() == _['end_style_settings_section']
    assert section.apply_free_button.text() == _['end_style_apply_free']
    assert section.shape_combo.itemText(3) == _['end_shape_pointed']
    assert section.layoutDirection() == (Qt.RightToLeft if language == 'he' else Qt.LeftToRight)
    for key in NEW_KEYS:
        assert key in _ and _[key].strip()
    assert '{count}' in _['end_style_applied_count']
    if language != 'en':
        assert _['end_style_apply_free'] != translations['en']['end_style_apply_free']


def test_undo_history_names_the_step_in_every_language():
    import undo_redo_metadata
    from undo_redo_translations import ACTION_TRANSLATIONS
    meta = {'action': 'project.end_style'}
    assert undo_redo_metadata.short_label(meta, 'en') == 'Applied the default end style'
    for language in ('fr', 'de', 'it', 'es', 'pt', 'he'):
        assert 'project.end_style' in ACTION_TRANSLATIONS[language]
        assert undo_redo_metadata.short_label(meta, language) != 'Applied the default end style'


def test_every_language_names_every_undo_action_in_its_own_row():
    # Five languages list their labels by position: a missing one would give
    # every later action its neighbour's name.
    from undo_redo_translations import ACTION_TRANSLATIONS
    actions = list(ACTION_TRANSLATIONS['fr'])
    for language, labels in ACTION_TRANSLATIONS.items():
        assert list(labels) == actions, language
    expected = {
        'ru': ('Применён стиль конца по умолчанию', 'Изменена тень пряди', 'Группа натянута', 'Группа изменена'),
        'ja': ('既定の端のスタイルを適用', 'ストランドの影を編集', 'グループを伸長', 'グループを編集'),
        'zh': ('应用了默认端部样式', '编辑了绳股阴影', '拉伸了组', '编辑了组'),
        'sv': ('Tillämpade standardändstil', 'Redigerade trådskugga', 'Sträckte en grupp', 'Redigerade en grupp'),
        'fi': ('Käytettiin oletuspäätytyyliä', 'Muokattiin säikeen varjoa', 'Venytettiin ryhmää', 'Muokattiin ryhmää'),
    }
    keys = ('project.end_style', 'strand.shadow', 'group.stretch', 'group.edit')
    for language, labels in expected.items():
        assert tuple(ACTION_TRANSLATIONS[language][k] for k in keys) == labels, language


# ----------------------------------------------------------------------------
# Stylize End Side starts from the default
# ----------------------------------------------------------------------------
def test_an_unstyled_end_opens_with_the_default_shown_live_and_cancel_puts_it_back():
    strand = make_strand()
    canvas = Recorder([strand])
    canvas.default_end_style = dict(POINTED, line_width=7)
    dialog = open_dialog(strand, 1, canvas)
    assert dialog.shape_buttons['pointed'].isChecked()
    assert dialog.depth_slider.value() == 70 and dialog.offset_spin.value() == 6
    assert dialog.thickness_spin.value() == 7
    assert strand.get_end_style(1)['shape'] == 'pointed'  # on the canvas at once
    dialog.reject()
    assert strand.get_end_style(1) is None
    assert canvas.undo_redo_manager.saves == []


def test_ok_keeps_the_default_with_one_undo_step():
    strand = make_strand()
    canvas = Recorder([strand])
    canvas.default_end_style = POINTED
    dialog = open_dialog(strand, 0, canvas)
    dialog.accept()
    assert strand.get_end_style(0)['shape'] == 'pointed' and strand.get_end_style(1) is None
    assert [s['action'] for s in canvas.undo_redo_manager.saves] == ['strand.end_style']


def test_an_end_with_its_own_style_ignores_the_default():
    strand = make_strand()
    strand.set_end_style(1, {'shape': 'concave', 'depth': 0.4})
    canvas = Recorder([strand])
    canvas.default_end_style = POINTED
    dialog = open_dialog(strand, 1, canvas)
    assert dialog.shape_buttons['concave'].isChecked() and dialog.depth_slider.value() == 40
    dialog.reject()
    assert strand.get_end_style(1)['shape'] == 'concave'


def test_a_fixed_side_line_equal_to_the_stroke_width_stays_fixed():
    # Default with a fixed 4 px side line on a strand whose stroke is 4 px:
    # opening the dialog and pressing OK keeps it fixed, so a later stroke
    # width change does not move it.
    strand = make_strand(stroke_width=4)
    canvas = Recorder([strand])
    canvas.default_end_style = dict(POINTED, line_width=4)
    dialog = open_dialog(strand, 1, canvas)
    assert strand.get_end_style(1)['line_width'] == 4.0  # on the canvas at once
    dialog.accept()
    assert strand.get_end_style(1)['line_width'] == 4.0
    # The end's own fixed width is kept the same way on a second visit
    dialog = open_dialog(strand, 1, canvas)
    dialog.depth_slider.setValue(40)
    assert strand.get_end_style(1)['line_width'] == 4.0
    dialog.accept()
    assert strand.get_end_style(1)['line_width'] == 4.0


@pytest.mark.parametrize("width", [4.4, 4.5, 3.6, 7.25])
def test_a_fractional_fixed_side_line_is_kept_exactly(width):
    # The thickness spin shows whole pixels; an untouched fractional width
    # neither follows the stroke nor gets rounded.
    strand = make_strand(stroke_width=4)
    strand.set_end_style(1, dict(POINTED, line_width=width))
    canvas = Recorder([strand])
    dialog = open_dialog(strand, 1, canvas)
    dialog.offset_spin.setValue(3)
    dialog.accept()
    assert strand.get_end_style(1)['line_width'] == width


@pytest.mark.parametrize("stroke", [4.5, 50, 0.4])
def test_an_untouched_follow_stroke_side_line_keeps_following(stroke):
    # A stroke width the whole-pixel 1-40 spin cannot show must not turn a
    # follow-stroke side line into a fixed width.
    strand = make_strand(stroke_width=stroke)
    canvas = Recorder([strand])
    canvas.default_end_style = POINTED  # line_width None: follow the stroke
    dialog = open_dialog(strand, 1, canvas)
    assert strand.get_end_style(1)['line_width'] is None
    dialog.depth_slider.setValue(40)
    dialog.accept()
    assert strand.get_end_style(1)['line_width'] is None
    strand.set_end_style(0, dict(POINTED, offset=2))
    dialog = open_dialog(strand, 0, canvas)
    dialog.offset_spin.setValue(5)
    dialog.accept()
    assert strand.get_end_style(0)['line_width'] is None


@pytest.mark.parametrize("stroke", [4.5, 50])
def test_reset_to_straight_follows_a_stroke_the_spin_cannot_show(stroke):
    strand = make_strand(stroke_width=stroke)
    canvas = Recorder([strand])
    canvas.default_end_style = POINTED
    dialog = open_dialog(strand, 1, canvas)
    dialog.thickness_spin.setValue(9)  # an edit, then Reset moves the spin back
    assert strand.get_end_style(1)['line_width'] == 9.0
    dialog._reset_to_straight()
    assert strand.get_end_style(1) is None
    dialog.shape_buttons['pointed'].click()
    assert strand.get_end_style(1)['line_width'] is None
    dialog.accept()
    assert strand.get_end_style(1)['line_width'] is None


def test_choosing_the_stroke_width_in_the_dialog_still_means_follow_the_stroke():
    strand = make_strand(stroke_width=4)
    canvas = Recorder([strand])
    canvas.default_end_style = dict(POINTED, line_width=4)
    dialog = open_dialog(strand, 1, canvas)
    dialog.thickness_spin.setValue(6)
    assert strand.get_end_style(1)['line_width'] == 6.0
    dialog.thickness_spin.setValue(4)
    assert strand.get_end_style(1)['line_width'] is None
    dialog.accept()
    assert strand.get_end_style(1)['line_width'] is None
    # Reset to Straight follows the stroke too
    strand.set_end_style(0, dict(POINTED, line_width=4))
    dialog = open_dialog(strand, 0, canvas)
    dialog._reset_to_straight()
    assert strand.get_end_style(0) is None


def test_the_straight_default_changes_nothing_on_open():
    strand = make_strand()
    canvas = Recorder([strand])
    dialog = open_dialog(strand, 1, canvas)  # no default set: factory Straight
    assert dialog.shape_buttons['straight'].isChecked()
    assert strand.get_end_style(1) is None and canvas.updates == 0
    dialog.accept()
    assert strand.get_end_style(1) is None


def test_an_offset_beyond_a_thin_strand_is_clamped_by_the_dialog():
    strand = make_strand(width=6, stroke_width=2)  # total 10 px: the dialog allows -5..20
    canvas = Recorder([strand])
    canvas.default_end_style = dict(POINTED, offset=100)
    dialog = open_dialog(strand, 1, canvas)
    assert dialog.offset_spin.value() == 20
    assert strand.get_end_style(1)['offset'] == 20


# ----------------------------------------------------------------------------
# Undo / redo with the real undo manager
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
        for strand in self.strands:
            strand.canvas = self

    def update(self):
        pass

    def deselect_strand(self):
        pass

    def clear_strands(self):
        self.strands = []


def managed(tmp_path):
    """Two plain strands with free ends, the real UndoRedoManager, a section on it."""
    from undo_redo_manager import UndoRedoManager
    a = make_strand(layer_name="1_1")
    b = make_strand(start=(150, 10), end=(150, 240), cp1=(130, 80), cp2=(170, 160), layer_name="2_1", color=FILL2)
    canvas = PersistenceCanvas([a, b])
    canvas.layer_panel.canvas = canvas
    manager = UndoRedoManager(canvas, canvas.layer_panel, str(tmp_path))
    canvas.undo_redo_manager = manager
    manager._last_save_time = 0
    manager.save_state(action='layer.add', source='test')
    host = Host(canvas)
    host.undo_redo_manager = manager
    section = end_style_settings.EndStyleSettingsSection(host)
    _KEEP.append(section)
    return canvas, manager, section


def test_undo_and_redo_step_through_the_settings_buttons(tmp_path):
    canvas, manager, section = managed(tmp_path)
    plain = styles(canvas)
    section.load(POINTED)
    section.apply_free_button.click()
    pointed = styles(canvas)
    assert manager.current_step == 2 and pointed != plain
    section.load(dict(POINTED, shape='rounded', depth=0.3))
    section.apply_styled_button.click()
    rounded = styles(canvas)
    assert manager.current_step == 3

    manager.undo()
    assert styles(canvas) == pointed
    manager.undo()
    assert styles(canvas) == plain
    assert manager.current_step == 1
    manager.redo()
    assert styles(canvas) == pointed
    manager.redo()
    assert styles(canvas) == rounded


def test_undone_end_styles_draw_exactly_as_before(tmp_path):
    canvas, manager, section = managed(tmp_path)
    before = render(canvas.strands)
    section.load(POINTED)
    section.apply_free_button.click()
    styled = render(canvas.strands)
    assert differing(before, styled) > 50
    manager.undo()
    assert differing(before, render(canvas.strands)) == 0
    manager.redo()
    assert differing(styled, render(canvas.strands)) == 0


def test_a_new_change_after_undo_drops_the_redo_branch(tmp_path):
    canvas, manager, section = managed(tmp_path)
    section.load(POINTED)
    section.apply_free_button.click()
    manager.undo()
    section.load(dict(POINTED, shape='notched'))
    section.apply_free_button.click()
    assert manager.current_step == 2
    assert {s['shape'] for strand in canvas.strands for s in strand.end_styles} == {'notched'}
    manager.redo()  # nothing to redo: the pointed branch is gone
    assert {s['shape'] for strand in canvas.strands for s in strand.end_styles} == {'notched'}


def test_the_dialog_and_the_buttons_share_one_history(tmp_path):
    canvas, manager, section = managed(tmp_path)
    a = canvas.strands[0]
    canvas.default_end_style = POINTED
    dialog = open_dialog(a, 0, canvas)
    dialog.shape_buttons['rounded'].click()
    dialog.accept()
    assert manager.current_step == 2
    section.load(dict(POINTED, shape='concave'))
    section.apply_styled_button.click()
    assert manager.current_step == 3 and a.get_end_style(0)['shape'] == 'concave'
    manager.undo()  # undo rebuilds the strands: read the live ones
    assert canvas.strands[0].get_end_style(0)['shape'] == 'rounded'
    manager.undo()
    assert canvas.strands[0].get_end_style(0) is None


def test_undo_restores_end_styles_after_the_history_is_reloaded(tmp_path):
    """The undo steps live in files: a fresh manager on the same folder (the
    app reopened with its history) still steps through the end styles."""
    canvas, manager, section = managed(tmp_path)
    section.load(POINTED)
    section.apply_free_button.click()
    path = tmp_path / "history.json"
    manager.export_history(str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data['type'] == 'OpenStrandStudioHistory' and data['current_step'] == 2
    last = data['states'][-1]['data']['strands']
    assert all(s['end_styles'][0]['shape'] == 'pointed' for s in last)
    first = data['states'][0]['data']['strands']
    assert all(s['end_styles'] == [None, None] for s in first)


# ----------------------------------------------------------------------------
# Save / load
# ----------------------------------------------------------------------------
def test_save_and_load_keep_the_applied_styles_but_not_the_default(tmp_path):
    canvas, a, b, child, c, mask = scene()
    canvas.groups, canvas.strand_colors, canvas.selected_strand = {}, {}, None
    canvas.default_end_style = POINTED
    section = section_for(canvas)
    section.load(POINTED)
    section.apply_free_button.click()
    a.set_end_style(1, dict(POINTED, shape='angled', tilt=-20, line_color=QColor(1, 2, 3, 200), line_width=8))
    state = json.loads(json.dumps(serialize_project_state(canvas.strands, {}, canvas)))
    assert 'default_end_style' not in json.dumps(state)  # an app setting, not the project's
    assert 'EndStyleDefault' not in json.dumps(state)

    target = PersistenceCanvas()
    loaded = {s.layer_name: s for s in load_strands_from_data(state, target)[0]}
    for original in (a, b, child, c):
        twin = loaded[original.layer_name]
        for side in (0, 1):
            assert end_style.styles_equal(twin.get_end_style(side), original.get_end_style(side))
        assert twin.get_footprint_path().boundingRect() == original.get_footprint_path().boundingRect()
    assert loaded['1_1'].get_end_style(1)['line_color'].rgba() == QColor(1, 2, 3, 200).rgba()
    assert not hasattr(target, 'default_end_style')


def test_a_saved_file_draws_the_same_after_loading(tmp_path):
    from save_load_manager import save_strands, load_strands
    a = make_strand(layer_name="1_1")
    b = make_strand(start=(150, 10), end=(150, 240), cp1=(130, 80), cp2=(170, 160), layer_name="2_1", color=FILL2)
    host = PersistenceCanvas([a, b])
    unstyled = render(host.strands)
    end_style_settings.apply_default_to_ends(host, dict(POINTED, shape='notched', offset=12), 'free')
    styled = render(host.strands)
    path = tmp_path / "design.json"
    save_strands(host.strands, {}, str(path), host)
    loaded = load_strands(str(path), PersistenceCanvas())[0]
    assert differing(styled, render(loaded)) == 0
    assert differing(unstyled, render(loaded)) > 50


# ----------------------------------------------------------------------------
# Other places an end style travels
# ----------------------------------------------------------------------------
def test_group_duplication_copies_the_applied_styles():
    from group_layers import GroupPanel
    canvas, a, b, child, c, mask = scene()
    end_style_settings.apply_default_to_ends(canvas, dict(POINTED, line_width=6), 'free')
    twin = make_strand(layer_name="4_1")
    GroupPanel.copy_strand_properties(SimpleNamespace(canvas=None), a, twin)
    for side in (0, 1):
        assert end_style.styles_equal(twin.get_end_style(side), a.get_end_style(side))
        assert twin.end_styles[side] is not a.end_styles[side]  # a copy is independent of its source
    a.end_styles[0]['depth'] = 0.1
    assert twin.get_end_style(0)['depth'] == 0.7


@pytest.mark.parametrize("shape", end_style.SHAPES)
def test_every_shape_as_default_renders_without_stray_pixels(shape):
    canvas, a, b, child, c, mask = scene()
    record = end_style_settings.clean_default({'shape': shape, 'tilt': 20, 'depth': 0.8, 'offset': 10})
    end_style_settings.apply_default_to_ends(canvas, record, 'free')
    image = render(canvas.strands)
    # Far corners stay white: nothing leaks off the strands
    for x, y in ((0, 0), (419, 0), (0, 259), (419, 259)):
        assert image.pixelColor(x, y) == QColor('white')
    if shape != 'straight':
        assert a.styled_end_sides() == [0, 1]


# ----------------------------------------------------------------------------
# The agent's setting
# ----------------------------------------------------------------------------
class AgentSection:
    def __init__(self, section):
        self.end_style_section = section


def bridge_for(section):
    from agent_bridge.settings import SettingsActions
    actions = SettingsActions.__new__(SettingsActions)
    actions.window = SimpleNamespace(settings_dialog=AgentSection(section))
    return actions


def test_agent_setting_merges_values_and_refuses_bad_ones():
    from agent_bridge.base import BridgeError
    section = section_for(Recorder())
    bridge = bridge_for(section)
    assert bridge.setting_value('end_style_default') == end_style_settings.factory_default()
    assert 'pointed' in bridge.takes(__import__('agent_bridge.settings', fromlist=['SPEC']).SPEC['end_style_default'])
    record = bridge.setting_input('end_style_default', {'shape': 'pointed', 'depth': 0.6})
    assert record == dict(end_style_settings.factory_default(), shape='pointed', depth=0.6)
    section.load(record)
    record = bridge.setting_input('end_style_default', {'offset': 5, 'line_width': None})
    assert record['shape'] == 'pointed' and record['offset'] == 5.0 and record['depth'] == 0.6
    assert bridge.setting_input('end_style_default', {'shape': 'straight'})['tilt'] == 0.0
    for bad in ({'shape': 'star'}, {'tilt': 99}, {'depth': 2}, {'offset': 1000}, {'line_width': 0},
                {'color': 'red'}, 'pointed', {}, {'tilt': True}):
        with pytest.raises(BridgeError, match='end_style_default'):
            bridge.setting_input('end_style_default', bad)


# ----------------------------------------------------------------------------
# The real app, end to end
# ----------------------------------------------------------------------------
BRAID = ROOT / "src" / "samples" / "three_strand_braid.json"


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    # The app keeps user_settings.txt under APPDATA, or on macOS under
    # ~/Library/Application Support: point both at temporary folders so the
    # tests never touch the developer's own settings.
    old_env = {name: os.environ.get(name) for name in ("APPDATA", "HOME")}
    os.environ["APPDATA"] = str(tmp_path_factory.mktemp("appdata"))
    if sys.platform.startswith("darwin"):
        os.environ["HOME"] = str(tmp_path_factory.mktemp("home"))
    local_settings = ROOT / "user_settings.txt"
    kept = local_settings.read_bytes() if local_settings.exists() else None
    cwd = os.getcwd()
    os.chdir(ROOT / "src")
    try:
        from main_window import MainWindow
        w = MainWindow()
    finally:
        os.chdir(cwd)
    w.resize(1400, 900)
    w.show()
    APP.processEvents()
    yield w
    w._confirm_close_with_dirty_tabs = lambda *a, **k: True
    w.close()
    if kept is not None:
        local_settings.write_bytes(kept)
    for name, value in old_env.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def open_design(window, tmp_path, source=BRAID, title="End styles"):
    panel = window.agent_panel
    run = tmp_path / "run"
    run.mkdir(exist_ok=True)
    panel.out_dir = str(run)
    design = run / source.name
    design.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    reply = panel.bridge.handle({"id": 1, "name": "open_in_new_tab", "args": {"path": str(design), "title": title}})
    assert reply["ok"], reply
    APP.processEvents()
    return window.canvas


def canvas_picture(canvas):
    """The drawing as the canvas paints it (no selection, no control points)."""
    canvas.selected_strand = None
    old = getattr(canvas, 'show_control_points', False)
    canvas.show_control_points = False
    image = QImage(canvas.size(), QImage.Format_ARGB32)
    image.fill(Qt.white)
    painter = QPainter(image)
    canvas.render(painter)
    painter.end()
    canvas.show_control_points = old
    return image


def test_app_settings_page_holds_the_section_and_ok_writes_the_settings_file(window):
    dialog = window.settings_dialog
    section = dialog.end_style_section
    assert section.parent() is not None and dialog.strand_style_section.parent() is section.parent()
    assert dialog.categories_list.item(2).text() == translations['en']['strands_style_settings']
    section.load(POINTED)
    dialog._perform_apply_settings()
    assert window.canvas.default_end_style == POINTED
    path = Path(dialog.get_settings_directory()) / 'user_settings.txt'
    lines = [l for l in path.read_text(encoding='utf-8').splitlines() if l.startswith('EndStyleDefault:')]
    assert len(lines) == 1 and end_style_settings.parse_settings_line(lines[0]) == POINTED
    # A new Settings dialog (the app started again) reads it back
    from settings_dialog import SettingsDialog
    again = SettingsDialog(None)
    _KEEP.append(again)
    assert again.default_end_style == POINTED and again.end_style_section.current_record() == POINTED
    # Saved twice: still one line
    dialog._perform_apply_settings()
    lines = [l for l in path.read_text(encoding='utf-8').splitlines() if l.startswith('EndStyleDefault:')]
    assert len(lines) == 1


def test_app_apply_undo_redo_save_and_reopen(window, tmp_path):
    canvas = open_design(window, tmp_path)
    manager = canvas.undo_redo_manager
    section = window.settings_dialog.end_style_section
    plain_styles, plain = styles(canvas), canvas_picture(canvas)
    free = sum(len(end_style_settings.free_sides(s)) for s in canvas.strands)
    assert free >= 4
    steps = manager.current_step

    section.load(POINTED)
    section.apply_free_button.click()
    APP.processEvents()
    assert manager.current_step == steps + 1
    assert section.status_label.text() == f'✓ {free} end(s) changed.'
    styled_styles, styled = styles(canvas), canvas_picture(canvas)
    assert differing(plain, styled) > 50

    manager.undo()
    APP.processEvents()
    assert styles(canvas) == plain_styles and differing(plain, canvas_picture(canvas)) == 0
    manager.redo()
    APP.processEvents()
    assert styles(canvas) == styled_styles and differing(styled, canvas_picture(canvas)) == 0

    # Saved as a file and opened in a new tab: the same ends
    path = tmp_path / "run" / "styled.json"
    tab_id = window.tab_manager.get_active().id
    reply = window.agent_panel.bridge.handle({"id": 2, "name": "window_file", "args": {
        "op": "save", "path": str(path), "tab_id": tab_id}})
    assert reply["ok"], reply
    saved_tab = window.tab_manager.get_active()
    reopened = open_design(window, tmp_path, source=path, title="Reopened")
    assert window.tab_manager.get_active() is not saved_tab
    assert styles(reopened) == styled_styles
    assert differing(styled, canvas_picture(reopened)) == 0
    # The reopened tab has the whole history: undo goes back to the plain ends
    reopened.undo_redo_manager.undo()
    APP.processEvents()
    assert styles(reopened) == plain_styles


def test_app_stylize_end_side_starts_from_the_default(window, tmp_path):
    canvas = open_design(window, tmp_path, title="Dialog")
    window.canvas.default_end_style = dict(POINTED, shape='rounded', depth=0.9)
    strand = next(s for s in canvas.strands if end_style_settings.free_sides(s))
    side = end_style_settings.free_sides(strand)[-1]
    panel = window.layer_panel
    dialog = EndStyleDialog(strand, side, panel, panel)
    _KEEP.append(dialog)
    assert dialog.shape_buttons['rounded'].isChecked() and dialog.depth_slider.value() == 90
    assert strand.get_end_style(side)['shape'] == 'rounded'
    steps = canvas.undo_redo_manager.current_step
    dialog.accept()
    assert canvas.undo_redo_manager.current_step == steps + 1
    canvas.undo_redo_manager.undo()
    APP.processEvents()
    live = next(s for s in canvas.strands if s.layer_name == strand.layer_name)
    assert live.get_end_style(side) is None


def test_app_new_tab_keeps_the_default(window, tmp_path):
    window.canvas.default_end_style = POINTED
    window.canvas.reset_for_new_tab()
    assert window.canvas.default_end_style == POINTED


def look(canvas):
    """Everything a style change touches: the project's strand style, every
    layer's own strand style and both end styles."""
    import strand_style
    layers = {}
    for s in canvas.strands:
        own = strand_style.get_strand_style(s)
        layers[s.layer_name] = (None if own is None else dict(own), end_style.serialize_end_styles(s))
    return json.dumps({'project': strand_style.serialize_project_style(canvas), 'layers': layers},
                      sort_keys=True, default=str)


def test_app_strand_and_end_style_changes_undo_redo_save_and_reopen_together(window, tmp_path):
    """Strand Style on for the project (Settings), a set's own style (the
    layer menu's Strand Style…), the default end style on every free end:
    three steps that undo and redo one by one, survive a save and come back in
    a new tab with their history."""
    from strand_style_dialog import StrandStyleDialog
    canvas = open_design(window, tmp_path, title="Both styles")
    manager = canvas.undo_redo_manager
    dialog = window.settings_dialog
    looks, pictures = [look(canvas)], [canvas_picture(canvas)]

    strand_section = dialog.strand_style_section
    strand_section.load_from_canvas()
    strand_section.use_box.setChecked(True)
    strand_section._on_preset(strand_section.preset_combo.findData('bevel'))
    strand_section.apply()
    looks.append(look(canvas)); pictures.append(canvas_picture(canvas))

    first = next(s for s in canvas.strands if s.layer_name.startswith('1_') and not isinstance(s, MaskedStrand))
    set_dialog = StrandStyleDialog(first, window.layer_panel, window.layer_panel, scope='set')
    _KEEP.append(set_dialog)
    set_dialog.preset_buttons['tube'].click()
    set_dialog.accept()
    looks.append(look(canvas)); pictures.append(canvas_picture(canvas))

    end_section = dialog.end_style_section
    end_section.load(POINTED)
    end_section.apply_free_button.click()
    looks.append(look(canvas)); pictures.append(canvas_picture(canvas))
    APP.processEvents()

    assert len(set(looks)) == 4, 'each change is a different look'
    for a, b in zip(pictures, pictures[1:]):
        assert differing(a, b) > 50
    top = manager.current_step
    for back in (3, 2, 1, 0):  # undo one by one
        assert look(canvas) == looks[back] and differing(canvas_picture(canvas), pictures[back]) == 0
        if back:
            manager.undo()
            APP.processEvents()
    assert manager.current_step == top - 3
    for forward in (1, 2, 3):  # and redo
        manager.redo()
        APP.processEvents()
        assert look(canvas) == looks[forward] and differing(canvas_picture(canvas), pictures[forward]) == 0

    path = tmp_path / "run" / "both.json"
    reply = window.agent_panel.bridge.handle({"id": 3, "name": "window_file", "args": {
        "op": "save", "path": str(path), "tab_id": window.tab_manager.get_active().id}})
    assert reply["ok"], reply
    reopened = open_design(window, tmp_path, source=path, title="Both reopened")
    assert look(reopened) == looks[3] and differing(canvas_picture(reopened), pictures[3]) == 0
    for back in (2, 1, 0):
        reopened.undo_redo_manager.undo()
        APP.processEvents()
        assert look(reopened) == looks[back]
    assert differing(canvas_picture(reopened), pictures[0]) == 0


def test_section_follows_a_theme_change_while_open():
    canvas = Recorder()
    section = section_for(canvas)

    def corner():
        image = QImage(240, 110, QImage.Format_ARGB32_Premultiplied)
        painter = QPainter(image)
        section.preview.paint(painter, 240, 110)
        painter.end()
        return image.pixelColor(2, 2)
    assert corner().lightness() > 200
    section.settings_dialog.current_theme = 'dark'
    section.apply_theme_colors()
    assert corner().lightness() < 80
    assert '#BBBBBB' in section.hint_label.styleSheet()


def test_app_agent_sets_the_default_without_touching_the_project(window, tmp_path):
    canvas = open_design(window, tmp_path, title="Agent")
    bridge = window.agent_panel.bridge
    before, steps = styles(canvas), canvas.undo_redo_manager.current_step
    old = bridge.setting_value('end_style_default')
    rows = bridge.handle({"id": 4, "name": "settings_read", "args": {}})["result"]["settings"]
    row = next(r for r in rows if r['key'] == 'end_style_default')
    assert row['page'] == 'selected_strand' and 'pointed' in row['takes']
    reply = bridge.handle({"id": 5, "name": "settings", "args": {"values": {
        "end_style_default": {"shape": "concave", "depth": 0.4, "line_width": 5}}}})
    assert reply["ok"], reply
    try:
        assert window.canvas.default_end_style == {'shape': 'concave', 'tilt': old['tilt'], 'depth': 0.4,
                                                   'offset': old['offset'], 'line_width': 5.0}
        assert window.settings_dialog.end_style_section.current_record() == window.canvas.default_end_style
        assert styles(canvas) == before and canvas.undo_redo_manager.current_step == steps
        bad = bridge.handle({"id": 6, "name": "settings", "args": {"values": {"end_style_default": {"shape": "x"}}}})
        assert not bad["ok"] and 'end_style_default' in bad["error"]
    finally:
        assert bridge.handle({"id": 7, "name": "settings", "args": {"values": {"end_style_default": old}}})["ok"]
    assert window.canvas.default_end_style == old
