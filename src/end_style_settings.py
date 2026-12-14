"""The End Style section of the Settings dialog's "Strands & Style" page.

It edits the *default end style*: the shape, tilt, depth, extend / trim and
side-line thickness that "Stylize End Side" starts from on an end that has no
style yet. It is an app preference (user_settings.txt, ``canvas.default_end_style``),
not part of a project: nothing in the open project changes until one of the
section's buttons is pressed:

* **Apply to styled ends** gives every end that already has a style the
  default's shape and size (each end keeps its own side-line colour);
* **Apply to all free ends** styles every free end in the project (an end with
  no circle; an attached strand's start is never free).

Each button is one undo step ("project.end_style").
"""

import json

from PyQt5.QtCore import QEvent, Qt, QPointF, QSize
from PyQt5.QtGui import QColor, QPainter, QPen
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                             QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget)

import end_style


SETTINGS_KEY = 'EndStyleDefault:'
OFFSET_RANGE = (-20, 100)
LINE_WIDTH_RANGE = (1, 40)
FIELDS = ('shape', 'tilt', 'depth', 'offset', 'line_width')

SHAPE_KEYS = (
    ('straight', 'end_shape_straight', 'Straight'),
    ('angled', 'end_shape_angled', 'Angled'),
    ('rounded', 'end_shape_rounded', 'Rounded'),
    ('pointed', 'end_shape_pointed', 'Pointed'),
    ('notched', 'end_shape_notched', 'Notched'),
    ('concave', 'end_shape_concave', 'Concave'),
)


def _tr(_, key, fallback):
    return _[key] if key in _ else fallback


# ----------------------------------------------------------------------
# The default record
# ----------------------------------------------------------------------
def factory_default():
    """Straight, square, no extend: the classic flat end."""
    record = end_style.default_style()
    record.pop('line_color', None)
    record.pop('finish', None)  # a stopper knot is tied in one end, it is not a default
    return record


def clean_default(record):
    """A full, clamped default record (never None: Straight is a valid default).
    The side-line colour is not part of it: a styled end follows its strand's
    stroke colour unless the end pins its own."""
    record = dict(record or {})
    record.pop('line_color', None)
    style = end_style.normalize_style(record)
    if style is None:
        style = factory_default()
        # keep a depth that was set while the shape had no use for it
        if record.get('depth') is not None:
            style['depth'] = max(0.0, min(1.0, end_style._as_float(record.get('depth'), 0.5)))
    style.pop('line_color', None)
    lo, hi = OFFSET_RANGE
    style['offset'] = float(max(lo, min(hi, style['offset'])))
    if style['line_width'] is not None:
        lo, hi = LINE_WIDTH_RANGE
        style['line_width'] = float(max(lo, min(hi, style['line_width'])))
    return {field: style[field] for field in FIELDS}


def records_equal(a, b):
    a, b = clean_default(a), clean_default(b)
    if a['shape'] != b['shape'] or (a['line_width'] is None) != (b['line_width'] is None):
        return False
    for field in ('tilt', 'depth', 'offset') + (('line_width',) if a['line_width'] is not None else ()):
        if abs(a[field] - b[field]) > 1e-6:
            return False
    return True


def default_for(canvas):
    """The default end style the app uses now (canvas.default_end_style)."""
    return clean_default(getattr(canvas, 'default_end_style', None))


def start_style(strand, side, canvas):
    """What Stylize End Side starts from: the end's own style, or the default
    end style when the end has none yet."""
    own = end_style.normalize_style(strand.get_end_style(side))
    if own is not None:
        return own, False
    record = default_for(canvas)
    style = end_style.default_style()
    style.update(record)
    return style, end_style.normalize_style(style) is not None


# ----------------------------------------------------------------------
# user_settings.txt
# ----------------------------------------------------------------------
def settings_line(record):
    return f"{SETTINGS_KEY} {json.dumps(clean_default(record), sort_keys=True)}\n"


def parse_settings_line(line):
    """The record of an EndStyleDefault line, or None when it is not one (or broken)."""
    if not line.startswith(SETTINGS_KEY):
        return None
    try:
        data = json.loads(line.split(':', 1)[1].strip())
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    return clean_default(data)


def apply_to_canvas(canvas, record):
    if canvas is not None:
        canvas.default_end_style = clean_default(record)


# ----------------------------------------------------------------------
# Applying the default to the open project
# ----------------------------------------------------------------------
def free_sides(strand):
    """The ends of ``strand`` that can take a style now: no circle, and not an
    attached strand's start (it is glued to its parent). Masks have none."""
    if type(strand).__name__ == 'MaskedStrand' or not hasattr(strand, 'set_end_style'):
        return []
    circles = list(getattr(strand, 'has_circles', None) or [False, False]) + [False, False]
    sides = []
    if not hasattr(strand, 'parent') and not circles[0]:
        sides.append(0)
    if not circles[1]:
        sides.append(1)
    return sides


def styled_for(record, own):
    """``own`` (an end's record or None) with the default's shape and size,
    keeping the end's pinned side-line colour."""
    style = end_style.default_style()
    style.update(clean_default(record))
    if own is not None and own.get('line_color') is not None:
        style['line_color'] = QColor(own['line_color'])
    return end_style.normalize_style(style)


def apply_default_to_ends(canvas, record, which='styled'):
    """Give ends the default end style. ``which`` 'styled': ends that have a
    style already; 'free': every free end. Returns (ends changed, strands changed)."""
    changed_ends, changed_strands = 0, []
    for strand in list(getattr(canvas, 'strands', []) or []):
        touched = False
        for side in free_sides(strand):
            own = end_style.normalize_style(strand.get_end_style(side))
            if which == 'styled' and own is None:
                continue
            new = styled_for(record, own)
            if end_style.styles_equal(own, new):
                continue
            strand.set_end_style(side, new)
            changed_ends += 1
            touched = True
        if touched:
            changed_strands.append(strand)
    if changed_strands:
        refresh_strands(canvas, changed_strands)
    return changed_ends, changed_strands


def refresh_strands(canvas, strands):
    """Rebuild the changed strands and the masks built on them (their
    intersection follows the end), as the Stylize End Side dialog does."""
    strands = list(strands)
    for strand in strands:
        if hasattr(strand, 'update_shape'):
            try:
                strand.update_shape()
            except Exception:
                pass
    for other in getattr(canvas, 'strands', []) or []:
        if (getattr(other, 'first_selected_strand', None) in strands
                or getattr(other, 'second_selected_strand', None) in strands):
            if hasattr(other, 'force_shadow_update'):
                try:
                    other.force_shadow_update()
                except Exception:
                    pass
            if hasattr(other, '_shadow_blocker_cache'):
                try:
                    delattr(other, '_shadow_blocker_cache')
                except Exception:
                    pass
    if hasattr(canvas, 'update'):
        canvas.update()


# ----------------------------------------------------------------------
# Widgets
# ----------------------------------------------------------------------
class EndSettingsPreview(QWidget):
    """A strand in the default colours with both free ends in the default end style."""

    def __init__(self, section):
        super().__init__(section)
        self._section = section
        self.setFixedSize(QSize(240, 110))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        self.paint(painter, self.width(), self.height())
        painter.end()

    def sample_strand(self, w, h):
        from strand import Strand
        canvas = self._section.canvas
        color = QColor(getattr(canvas, 'default_strand_color', None) or QColor('#D9A35B'))
        stroke = QColor(getattr(canvas, 'default_stroke_color', None) or QColor(0, 0, 0))
        width, stroke_width = 26.0, 3.0
        # A gentle arc, nearly level at both ends so the end shapes read
        # square-on; paint() scales it to fit the longest tip and extend
        strand = Strand(QPointF(w * 0.2, h * 0.58), QPointF(w * 0.8, h * 0.58), width, color, stroke, stroke_width)
        strand.control_point1 = QPointF(w * 0.4, h * 0.42)
        strand.control_point2 = QPointF(w * 0.6, h * 0.42)
        strand.update_shape()
        strand.update_side_line()
        record = self._section.current_record()
        for side in (0, 1):
            strand.set_end_style(side, styled_for(record, None))
        strand.update_shape()
        return strand

    def paint(self, painter, w, h):
        from end_style_dialog import EndStyleDialog
        dark = self._section.is_dark
        painter.fillRect(0, 0, w, h, QColor('#2C2C2C') if dark else QColor('#FFFFFF'))
        painter.setPen(QPen(QColor(255, 255, 255, 25) if dark else QColor(0, 0, 0, 18), 1))
        for gx in range(0, w, 27):
            painter.drawLine(gx, 0, gx, h)
        for gy in range(0, h, 27):
            painter.drawLine(0, gy, w, gy)
        strand = self.sample_strand(w, h)
        # Fit the whole footprint (a long extend reaches far past the endpoints)
        geometry = strand._end_geometry()
        if geometry is not None:
            box = geometry.body.boundingRect()
        else:
            half = float(strand.width) / 2.0 + float(strand.stroke_width)
            box = strand.get_path().boundingRect().adjusted(-half, -half, half, half)
        margin = 8.0
        scale = min(1.0, (w - 2 * margin) / max(box.width(), 1.0), (h - 2 * margin) / max(box.height(), 1.0))
        painter.save()
        painter.translate(w / 2.0, h / 2.0)
        painter.scale(scale, scale)
        painter.translate(-box.center().x(), -box.center().y())
        EndStyleDialog._paint_strand_body(painter, strand)
        painter.restore()


class EndStyleSettingsSection(QFrame):
    """End Style controls for the Settings dialog. ``settings_dialog`` gives
    the canvas, the undo manager, the language and the theme."""

    def __init__(self, settings_dialog, parent=None):
        super().__init__(parent)
        self.settings_dialog = settings_dialog
        self.setObjectName('endStyleSettings')
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        self.title_label = QLabel()
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)
        layout.addWidget(self.title_label)

        body = QHBoxLayout()
        body.setSpacing(16)
        controls = QVBoxLayout()
        controls.setSpacing(8)

        shape_row = QHBoxLayout()
        self.shape_label = QLabel()
        self.shape_label.setMinimumWidth(110)
        self.shape_combo = QComboBox()
        self.shape_combo.setMinimumWidth(140)
        for key, _tr_key, fallback in SHAPE_KEYS:
            self.shape_combo.addItem(fallback, key)
        self.shape_combo.currentIndexChanged.connect(lambda _i: self._on_shape())
        shape_row.addWidget(self.shape_label)
        shape_row.addWidget(self.shape_combo)
        shape_row.addStretch()
        controls.addLayout(shape_row)

        self.tilt_label, self.tilt_slider, self.tilt_value = self._slider_row(
            controls, -int(end_style.TILT_MAX), int(end_style.TILT_MAX), lambda v: f'{v:+d}°')
        self.depth_label, self.depth_slider, self.depth_value = self._slider_row(
            controls, 0, 100, lambda v: f'{v} %')

        offset_row = QHBoxLayout()
        self.offset_label = QLabel()
        self.offset_label.setMinimumWidth(110)
        self.offset_spin = QSpinBox()
        self.offset_spin.setRange(*OFFSET_RANGE)
        self.offset_spin.valueChanged.connect(lambda _v: self._changed())
        self.offset_px = QLabel('px')
        offset_row.addWidget(self.offset_label)
        offset_row.addWidget(self.offset_spin)
        offset_row.addWidget(self.offset_px)
        offset_row.addStretch()
        controls.addLayout(offset_row)

        thickness_row = QHBoxLayout()
        self.thickness_label = QLabel()
        self.thickness_label.setMinimumWidth(110)
        self.thickness_spin = QSpinBox()
        self.thickness_spin.setRange(*LINE_WIDTH_RANGE)
        self.thickness_spin.setValue(4)
        self.thickness_spin.valueChanged.connect(lambda _v: self._changed())
        self.thickness_px = QLabel('px')
        self.follow_stroke_box = QCheckBox()
        self.follow_stroke_box.setChecked(True)
        self.follow_stroke_box.toggled.connect(lambda _c: self._changed())
        thickness_row.addWidget(self.thickness_label)
        thickness_row.addWidget(self.thickness_spin)
        thickness_row.addWidget(self.thickness_px)
        thickness_row.addSpacing(8)
        thickness_row.addWidget(self.follow_stroke_box)
        thickness_row.addStretch()
        controls.addLayout(thickness_row)
        body.addLayout(controls, 1)

        preview_col = QVBoxLayout()
        self.preview = EndSettingsPreview(self)
        preview_col.addWidget(self.preview)
        preview_col.addStretch()
        body.addLayout(preview_col)
        layout.addLayout(body)

        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        buttons = QHBoxLayout()
        self.apply_styled_button = QPushButton()
        self.apply_styled_button.clicked.connect(lambda: self.apply_to_ends('styled'))
        self.apply_free_button = QPushButton()
        self.apply_free_button.clicked.connect(lambda: self.apply_to_ends('free'))
        self.reset_button = QPushButton()
        self.reset_button.clicked.connect(self.reset_to_factory)
        for button in (self.apply_styled_button, self.apply_free_button, self.reset_button):
            button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.status_label = QLabel()
        self.status_label.hide()
        layout.addWidget(self.status_label)

        self.load(factory_default())
        self.update_translations()

    def _slider_row(self, layout, lo, hi, fmt):
        row = QHBoxLayout()
        label = QLabel()
        label.setMinimumWidth(110)
        slider = QSlider(Qt.Horizontal)
        slider.setRange(lo, hi)
        slider.setMinimumWidth(160)
        value = QLabel(fmt(slider.value()))
        value.setMinimumWidth(44)
        slider.valueChanged.connect(lambda v: (value.setText(fmt(v)), self._changed()))
        row.addWidget(label)
        row.addWidget(slider, 1)
        row.addWidget(value)
        layout.addLayout(row)
        return label, slider, value

    # ------------------------------------------------------------------
    @property
    def canvas(self):
        return getattr(self.settings_dialog, 'canvas', None)

    @property
    def is_dark(self):
        """Read when painting: the Settings dialog's theme can change while it is open."""
        return getattr(self.settings_dialog, 'current_theme', 'default') == 'dark'

    def apply_theme_colors(self):
        self.hint_label.setStyleSheet('color: %s;' % ('#BBBBBB' if self.is_dark else '#5E5850'))
        self.status_label.setStyleSheet('color: %s;' % ('#8AB4F8' if self.is_dark else '#2F5F9E'))
        self.preview.update()

    def changeEvent(self, event):
        # The dialog restyles itself on a theme change: follow it
        if event.type() == QEvent.StyleChange and hasattr(self, 'status_label'):
            self.apply_theme_colors()
        super().changeEvent(event)

    def _language(self):
        from translations import translations
        code = getattr(self.settings_dialog, 'current_language', 'en')
        return translations.get(code, translations['en'])

    def current_record(self):
        return clean_default({
            'shape': self.shape_combo.currentData(),
            'tilt': float(self.tilt_slider.value()),
            'depth': self.depth_slider.value() / 100.0,
            'offset': float(self.offset_spin.value()),
            'line_width': None if self.follow_stroke_box.isChecked() else float(self.thickness_spin.value()),
        })

    def load(self, record):
        record = clean_default(record)
        self._updating = True
        try:
            self.shape_combo.setCurrentIndex(max(0, self.shape_combo.findData(record['shape'])))
            self.tilt_slider.setValue(int(round(record['tilt'])))
            self.depth_slider.setValue(int(round(record['depth'] * 100)))
            self.offset_spin.setValue(int(round(record['offset'])))
            self.follow_stroke_box.setChecked(record['line_width'] is None)
            if record['line_width'] is not None:
                self.thickness_spin.setValue(int(round(record['line_width'])))
        finally:
            self._updating = False
        self._changed()

    def load_from_canvas(self):
        canvas = self.canvas
        if canvas is None:
            self.load(getattr(self.settings_dialog, 'default_end_style', None))
        else:
            self.load(default_for(canvas))

    def _on_shape(self):
        if self._updating:
            return
        shape = self.shape_combo.currentData()
        self._updating = True
        try:
            if shape == 'straight':
                self.tilt_slider.setValue(0)
            elif shape == 'angled' and self.tilt_slider.value() == 0:
                from end_style_dialog import ANGLED_DEFAULT_TILT
                self.tilt_slider.setValue(ANGLED_DEFAULT_TILT)
        finally:
            self._updating = False
        self._changed()

    def _sync_enabled_state(self):
        shape = self.shape_combo.currentData()
        for widget in (self.tilt_label, self.tilt_slider, self.tilt_value):
            widget.setEnabled(shape != 'straight')
        for widget in (self.depth_label, self.depth_slider, self.depth_value):
            widget.setEnabled(shape in end_style.DEPTH_SHAPES)
        self.thickness_spin.setEnabled(not self.follow_stroke_box.isChecked())
        self.thickness_px.setEnabled(not self.follow_stroke_box.isChecked())

    def _changed(self):
        if self._updating:
            return
        self._sync_enabled_state()
        self.status_label.hide()
        self.preview.update()

    def reset_to_factory(self):
        self.load(factory_default())

    # ------------------------------------------------------------------
    def apply(self):
        """Called from the Settings dialog's OK: remember the default (no
        project change, so no undo step)."""
        record = self.current_record()
        self.settings_dialog.default_end_style = dict(record)
        apply_to_canvas(self.canvas, record)

    def apply_to_ends(self, which):
        """Give the open project's styled ends ('styled') or every free end
        ('free') the shown values: one undo step when anything changed. The
        default itself is kept only by the dialog's OK, so Cancel leaves it."""
        record = self.current_record()
        canvas = self.canvas
        if canvas is None:
            return 0
        count, _strands = apply_default_to_ends(canvas, record, which)
        if count:
            self._save_undo('styled ends' if which == 'styled' else 'all free ends')
        _ = self._language()
        text = _tr(_, 'end_style_applied_count', '{count} end(s) changed.')
        try:
            text = text.format(count=count)
        except (KeyError, IndexError):
            text = f'{count} end(s) changed.'
        self.status_label.setText('✓ ' + text)
        self.status_label.show()
        return count

    def _save_undo(self, detail):
        manager = getattr(self.settings_dialog, 'undo_redo_manager', None) or getattr(self.canvas, 'undo_redo_manager', None)
        if manager is None:
            return
        try:
            manager._last_save_time = 0
            manager.save_state(action='project.end_style', source='settings', detail=detail)
        except Exception:
            pass

    # ------------------------------------------------------------------
    def set_rtl(self, is_rtl):
        self.setLayoutDirection(Qt.RightToLeft if is_rtl else Qt.LeftToRight)

    def update_translations(self):
        _ = self._language()
        self.title_label.setText(_tr(_, 'end_style_settings_section', 'End Style'))
        self.shape_label.setText(_tr(_, 'end_shape', 'End Shape'))
        for index, (_key, tr_key, fallback) in enumerate(SHAPE_KEYS):
            self.shape_combo.setItemText(index, _tr(_, tr_key, fallback))
        self.tilt_label.setText(_tr(_, 'end_tilt', 'Tilt'))
        self.depth_label.setText(_tr(_, 'end_depth', 'Depth'))
        self.offset_label.setText(_tr(_, 'end_extend_trim', 'Extend / Trim'))
        self.thickness_label.setText(_tr(_, 'end_style_line_thickness', 'Side line'))
        self.offset_px.setText(_tr(_, 'px', 'px'))
        self.thickness_px.setText(_tr(_, 'px', 'px'))
        self.follow_stroke_box.setText(_tr(_, 'end_style_follow_stroke_width', 'Stroke width'))
        self.hint_label.setText(_tr(_, 'end_style_settings_hint',
                                    'Stylize End Side starts from these values on an end that has no style yet.'))
        self.apply_styled_button.setText(_tr(_, 'end_style_apply_styled', 'Apply to styled ends'))
        self.apply_free_button.setText(_tr(_, 'end_style_apply_free', 'Apply to all free ends'))
        self.reset_button.setText(_tr(_, 'reset_to_straight', 'Reset to Straight'))
        self.set_rtl(getattr(self.settings_dialog, 'current_language', 'en') == 'he')
        self.apply_theme_colors()
