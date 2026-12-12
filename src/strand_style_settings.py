"""The Strand Style section of the Settings dialog's "Strands & Style" page.

It edits the project-level Strand Style: the on/off switch and the default
record every strand (and every mask that follows its top strand) paints
with. The values apply to the open project and are remembered for new
projects (``canvas.new_project_*`` and user_settings.txt).

Layers with a style of their own (set from the layer's right-click menu,
Strand Style…) keep it; "Apply to all strands in this project" clears those.
"""

import json

from PyQt5.QtCore import QEvent, Qt, QPointF, QSize
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                             QSizePolicy, QSlider, QVBoxLayout, QWidget)

import strand_style


FIELD_ROWS = (
    ('edge', 'strand_style_edge', 'Edge width', '{} %'),
    ('highlight', 'strand_style_highlight', 'Highlight', '{} %'),
    ('shade', 'strand_style_shade', 'Shade', '{} %'),
    ('light', 'strand_style_light', 'Light angle', '{}°'),
    ('pattern', 'strand_style_pattern', 'Pattern', '{} %'),
    ('scale', 'strand_style_scale', 'Pattern size', '{} %'),
)

SETTINGS_ENABLED_KEY = 'StrandStyleEnabled:'
SETTINGS_DEFAULT_KEY = 'StrandStyleDefault:'


def _tr(_, key, fallback):
    return _[key] if key in _ else fallback


# ----------------------------------------------------------------------
# user_settings.txt
# ----------------------------------------------------------------------
def settings_lines(enabled, record):
    record = strand_style.normalize_style(record) or strand_style.factory_default()
    data = {field: record[field] for field in strand_style.FIELDS + ('texture',)}
    return [f"{SETTINGS_ENABLED_KEY} {str(bool(enabled)).lower()}\n",
            f"{SETTINGS_DEFAULT_KEY} {json.dumps(data, sort_keys=True)}\n"]


def parse_settings_line(line, current):
    """Read one user_settings.txt line into ``current`` = [enabled, record].
    Returns True when the line was a Strand Style line."""
    if line.startswith(SETTINGS_ENABLED_KEY):
        current[0] = line.split(':', 1)[1].strip().lower() == 'true'
        return True
    if line.startswith(SETTINGS_DEFAULT_KEY):
        try:
            record = strand_style.normalize_style(json.loads(line.split(':', 1)[1].strip()))
        except (ValueError, TypeError):
            record = None
        if record is not None:
            current[1] = record
        return True
    return False


def apply_to_canvas(canvas, enabled, record, project=True):
    """Remember the values for new projects and (``project``) apply them to
    the open one. Returns True when the open project changed."""
    if canvas is None:
        return False
    strand_style.ensure_project_attributes(canvas)
    record = strand_style.normalize_style(record) or strand_style.factory_default()
    canvas.new_project_strand_style_enabled = bool(enabled)
    canvas.new_project_default_strand_style = strand_style.copy_style(record)
    if not project:
        return False
    changed = (bool(canvas.strand_style_enabled) != bool(enabled)
               or not strand_style.styles_equal(canvas.default_strand_style, record))
    canvas.strand_style_enabled = bool(enabled)
    canvas.default_strand_style = strand_style.copy_style(record)
    return changed


def clear_own_styles(canvas):
    """Every strand and mask follows the project default again. Returns how
    many layers had a style of their own."""
    count = 0
    for layer in getattr(canvas, 'strands', []) or []:
        if strand_style.get_strand_style(layer) is not None:
            layer.strand_style = None
            count += 1
    return count


# ----------------------------------------------------------------------
# Widgets
# ----------------------------------------------------------------------
class SettingsPreview(QWidget):
    """Two crossing strands in the default colours, styled as the controls say."""

    def __init__(self, section):
        super().__init__(section)
        self._section = section
        self.setFixedSize(QSize(240, 130))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        self.paint(painter, self.width(), self.height())
        painter.end()

    def paint(self, painter, w, h):
        from strand_style_dialog import paint_sample
        dark = self._section.is_dark
        painter.fillRect(0, 0, w, h, QColor('#2C2C2C') if dark else QColor('#FFFFFF'))
        painter.setPen(QPen(QColor(255, 255, 255, 25) if dark else QColor(0, 0, 0, 18), 1))
        for gx in range(0, w, 27):
            painter.drawLine(gx, 0, gx, h)
        for gy in range(0, h, 27):
            painter.drawLine(0, gy, w, gy)
        style = self._section.current_style() if self._section.use_box.isChecked() else None
        stroke = QColor(0, 0, 0)
        under = QPainterPath(QPointF(10, h * 0.5))
        under.lineTo(QPointF(w - 10, h * 0.5))
        paint_sample(painter, under, 30.0, 3.0, QColor('#D9A35B'), stroke, style)
        over = QPainterPath(QPointF(w * 0.36, h + 6))
        over.cubicTo(QPointF(w * 0.45, h * 0.6), QPointF(w * 0.55, h * 0.4), QPointF(w * 0.64, -6))
        paint_sample(painter, over, 30.0, 3.0, QColor('#5E9E98'), stroke, style)


class StrandStyleSettingsSection(QFrame):
    """Strand Style controls for the Settings dialog. ``settings_dialog``
    gives the canvas, the undo manager, the language and the theme."""

    def __init__(self, settings_dialog, parent=None):
        super().__init__(parent)
        self.settings_dialog = settings_dialog
        self.setObjectName('strandStyleSettings')
        self._updating = False
        self._texture = 'none'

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

        use_row = QHBoxLayout()
        self.use_label = QLabel()
        self.use_box = QCheckBox()
        self.use_box.toggled.connect(lambda _c: self._changed())
        use_row.addWidget(self.use_label)
        use_row.addWidget(self.use_box)
        use_row.addStretch()
        controls.addLayout(use_row)

        preset_row = QHBoxLayout()
        self.preset_label = QLabel()
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(140)
        for name in strand_style.PRESET_ORDER:
            self.preset_combo.addItem(name.capitalize(), name)
        self.preset_combo.addItem('Custom', 'custom')
        self.preset_combo.activated.connect(self._on_preset)
        preset_row.addWidget(self.preset_label)
        preset_row.addWidget(self.preset_combo)
        preset_row.addStretch()
        controls.addLayout(preset_row)

        self.sliders = {}
        self.value_labels = {}
        self.row_labels = {}
        for field, _key, fallback, fmt in FIELD_ROWS:
            lo, hi = strand_style.LIMITS[field]
            row = QHBoxLayout()
            label = QLabel(fallback)
            label.setMinimumWidth(110)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(lo, hi)
            slider.setMinimumWidth(160)
            value = QLabel(fmt.format(lo))
            value.setMinimumWidth(44)
            slider.valueChanged.connect(lambda v, lab=value, f=fmt: (lab.setText(f.format(v)), self._changed()))
            row.addWidget(label)
            row.addWidget(slider, 1)
            row.addWidget(value)
            controls.addLayout(row)
            self.sliders[field] = slider
            self.value_labels[field] = value
            self.row_labels[field] = label
        body.addLayout(controls, 1)

        preview_col = QVBoxLayout()
        self.preview = SettingsPreview(self)
        preview_col.addWidget(self.preview)
        preview_col.addStretch()
        body.addLayout(preview_col)
        layout.addLayout(body)

        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        buttons = QHBoxLayout()
        self.apply_all_button = QPushButton()
        self.apply_all_button.clicked.connect(self.apply_to_all_strands)
        self.reset_button = QPushButton()
        self.reset_button.clicked.connect(self.reset_to_factory)
        buttons.addWidget(self.apply_all_button)
        buttons.addWidget(self.reset_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.status_label = QLabel()
        self.status_label.hide()
        layout.addWidget(self.status_label)

        self.update_translations()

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

    def current_style(self):
        record = {field: slider.value() for field, slider in self.sliders.items()}
        record['texture'] = self._texture
        return strand_style.normalize_style(record)

    def values(self):
        return self.use_box.isChecked(), self.current_style()

    def load(self, enabled, record):
        record = strand_style.normalize_style(record) or strand_style.factory_default()
        self._updating = True
        try:
            self.use_box.setChecked(bool(enabled))
            self._texture = record['texture']
            for field, slider in self.sliders.items():
                slider.setValue(record[field])
        finally:
            self._updating = False
        self._changed()

    def load_from_canvas(self):
        canvas = self.canvas
        if canvas is None:
            self.load(getattr(self.settings_dialog, 'strand_style_enabled', False),
                      getattr(self.settings_dialog, 'default_strand_style', None))
            return
        strand_style.ensure_project_attributes(canvas)
        self.load(canvas.strand_style_enabled, canvas.default_strand_style)

    def _sync_preset(self):
        name = self.current_style()['preset']
        index = self.preset_combo.findData(name)
        self.preset_combo.setCurrentIndex(index)

    def _sync_enabled_state(self):
        on = self.use_box.isChecked()
        for widget in (self.preset_combo, self.preset_label):
            widget.setEnabled(on)
        for field in self.sliders:
            # The pattern's own sliders act only on a look that has a pattern
            usable = on and (field not in strand_style.TEXTURE_FIELDS or self._texture != 'none')
            for widget in (self.sliders[field], self.value_labels[field], self.row_labels[field]):
                widget.setEnabled(usable)

    def _changed(self):
        if self._updating:
            return
        self._sync_preset()
        self._sync_enabled_state()
        self.status_label.hide()
        self.preview.update()

    def _on_preset(self, index):
        name = self.preset_combo.itemData(index)
        if name not in strand_style.PRESETS:
            self._sync_preset()
            return
        # A preset sets the bands and the texture: the light and the pattern's
        # strength and size stay as the sliders have them
        record = strand_style.preset_style(name)
        self._updating = True
        try:
            self._texture = record['texture']
            for field in strand_style.PRESET_FIELDS:
                self.sliders[field].setValue(record[field])
        finally:
            self._updating = False
        self._changed()

    def reset_to_factory(self):
        self.load(self.use_box.isChecked(), strand_style.factory_default())

    # ------------------------------------------------------------------
    def apply(self):
        """Called from the Settings dialog's OK: apply to the open project
        (one undo step when it changed) and remember for new projects."""
        enabled, record = self.values()
        self.settings_dialog.strand_style_enabled = enabled
        self.settings_dialog.default_strand_style = strand_style.copy_style(record)
        if apply_to_canvas(self.canvas, enabled, record):
            self._save_undo('settings')
            self.canvas.update()

    def apply_to_all_strands(self):
        """Use the shown values in the open project now, and make every
        strand and mask follow them (clearing styles of their own)."""
        enabled, record = self.values()
        if not enabled:
            self.use_box.setChecked(True)
            enabled = True
        canvas = self.canvas
        if canvas is None:
            return
        self.settings_dialog.strand_style_enabled = enabled
        self.settings_dialog.default_strand_style = strand_style.copy_style(record)
        changed = apply_to_canvas(canvas, enabled, record)
        cleared = clear_own_styles(canvas)
        if changed or cleared:
            self._save_undo('apply to all strands')
        canvas.update()
        _ = self._language()
        text = _tr(_, 'strand_style_apply_default_all', 'Apply to all strands in this project')
        self.status_label.setText('✓ ' + text)
        self.status_label.show()

    def _save_undo(self, detail):
        manager = getattr(self.settings_dialog, 'undo_redo_manager', None) or getattr(self.canvas, 'undo_redo_manager', None)
        if manager is None:
            return
        try:
            manager._last_save_time = 0
            manager.save_state(action='project.strand_style', source='settings', detail=detail)
        except Exception:
            pass

    # ------------------------------------------------------------------
    def set_rtl(self, is_rtl):
        self.setLayoutDirection(Qt.RightToLeft if is_rtl else Qt.LeftToRight)

    def update_translations(self):
        _ = self._language()
        self.title_label.setText(_tr(_, 'strand_style_settings_section', 'Strand Style'))
        self.use_label.setText(_tr(_, 'strand_style_use', 'Use strand style in this project'))
        self.preset_label.setText(_tr(_, 'strand_style_default_preset', 'Default preset'))
        for index, name in enumerate(strand_style.PRESET_ORDER):
            self.preset_combo.setItemText(index, _tr(_, 'strand_style_preset_' + name, name.capitalize()))
        self.preset_combo.setItemText(len(strand_style.PRESET_ORDER), _tr(_, 'strand_style_custom', 'Custom'))
        for field, key, fallback, _fmt in FIELD_ROWS:
            self.row_labels[field].setText(_tr(_, key, fallback))
        self.hint_label.setText(
            _tr(_, 'strand_style_settings_hint', 'Used by this project and by new projects.') + ' '
            + _tr(_, 'strand_style_untouched_hint', ''))
        self.apply_all_button.setText(_tr(_, 'strand_style_apply_default_all', 'Apply to all strands in this project'))
        self.reset_button.setText(_tr(_, 'strand_style_reset_factory', 'Reset to factory default'))
        self.set_rtl(getattr(self.settings_dialog, 'current_language', 'en') == 'he')
        self.apply_theme_colors()
