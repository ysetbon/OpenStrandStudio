"""The "Strand Style" dialog.

Opened from a layer button's right-click menu (Strand Style…) for a strand or
a mask. It edits the bevel shading and the texture of the fill (see
strand_style.py) and, like
the Stylize End Side dialog it is built to match, previews every change live
on the canvas: Cancel puts everything back as it was when the dialog opened,
OK keeps the result and saves one undo step.

It reuses the End Style dialog's own pieces: its stylesheet, section frames,
slider rows (label / slider / value / text field), the large blue checkbox and
the 88 x 72 tool buttons with a picture over the label.
"""

from PyQt5.QtCore import Qt, QPointF, QSize, QTimer
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap
from PyQt5.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                             QToolButton, QVBoxLayout, QWidget)

import strand_style
from end_style_dialog import EndStyleDialog, ShapeGrid, _dialog_stylesheet
from shrinkable_dialog import fit_to_screen, scroll_area
from translations import translations


PRESET_KEYS = tuple((name, 'strand_style_preset_' + name, name.capitalize()) for name in strand_style.PRESET_ORDER)


def _tr(_, key, fallback):
    return _[key] if key in _ else fallback


def body_paths(centerline, width, stroke_width):
    """Stroke and fill paths of a flat-capped strand along ``centerline``."""
    paths = []
    for w in (width + 2.0 * stroke_width, width):
        stroker = QPainterPathStroker()
        stroker.setWidth(w)
        stroker.setJoinStyle(Qt.MiterJoin)
        stroker.setCapStyle(Qt.FlatCap)
        path = stroker.createStroke(centerline)
        path.setFillRule(Qt.WindingFill)
        paths.append(path)
    return paths


def paint_sample(painter, centerline, width, stroke_width, fill, stroke, style):
    """A strand painted as the canvas paints it: stroke, fill, then the style's
    bevel and texture (``style`` None = classic)."""
    stroke_path, fill_path = body_paths(centerline, width, stroke_width)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(stroke))
    painter.drawPath(stroke_path)
    painter.setBrush(QColor(fill))
    painter.drawPath(fill_path)
    if style is not None and QColor(fill).alpha() == 255:
        strand_style.paint_prepared(painter, strand_style.styled_line(centerline, width, fill, style), (fill_path,))


class PresetGrid(ShapeGrid):
    """The End Style dialog's shape-button grid, for the presets: as many to
    a row as the dialog's width has room for (never fewer than two)."""

    def __init__(self, buttons, parent=None):
        super().__init__(buttons, parent)
        self._reflow(self.columns_for(440))

    def columns_for(self, width):
        return max(2, min(len(self._buttons), int(width) // (self.BUTTON[0] + 6)))

    def resizeEvent(self, event):
        self._reflow(self.columns_for(self.width()))
        QWidget.resizeEvent(self, event)


class StylePreview(QWidget):
    """The preview picture, painted at whatever size the layout gives it.
    ``pixmap()`` renders it at a fixed 380 x 120 (2x) for tests."""

    LOGICAL = (380, 120)

    def __init__(self, dialog):
        super().__init__(dialog)
        self._dialog = dialog
        self.setMinimumHeight(90)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def sizeHint(self):
        return QSize(*self.LOGICAL)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        self._dialog._paint_preview(painter, self.width(), self.height())
        painter.end()

    def pixmap(self):
        w, h = self.LOGICAL
        image = QImage(w * 2, h * 2, QImage.Format_ARGB32_Premultiplied)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(2, 2)
        self._dialog._paint_preview(painter, w, h)
        painter.end()
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(2)
        return pixmap


class StrandStyleDialog(QDialog):
    """Edit the Strand Style of ``strand`` (a strand, attached strand or mask)."""

    # The End Style dialog's own control helpers
    _section = EndStyleDialog._section
    _checkbox = EndStyleDialog._checkbox
    _restyle_checkbox = EndStyleDialog._restyle_checkbox
    _slider_row = EndStyleDialog._slider_row

    def __init__(self, strand, layer_panel, parent=None, scope='layer'):
        super().__init__(parent)
        self.strand = strand
        self.layer_panel = layer_panel
        self.canvas = getattr(layer_panel, 'canvas', None) or getattr(strand, 'canvas', None)
        self.is_mask = strand_style.is_mask(strand)
        # 'set': every layer of the strand's set (its strands and the masks named after
        # them, X_…), as Change Color does; 'layer': this layer only. A mask is one layer.
        name = str(getattr(strand, 'layer_name', '') or '')
        self.scope = 'set' if scope == 'set' and not self.is_mask and '_' in name else 'layer'
        self.set_number = name.split('_')[0] if self.scope == 'set' else None
        self._updating = False
        self._accepted = False
        self._preset = 'custom'
        self._texture = 'none'

        self.language_code = getattr(layer_panel, 'language_code', 'en')
        _ = translations.get(self.language_code, translations['en'])
        self.is_rtl = self.language_code == 'he'
        if self.is_rtl:
            self.setLayoutDirection(Qt.RightToLeft)

        main_window = parent
        while main_window and not hasattr(main_window, 'current_theme'):
            main_window = main_window.parent()
        self.theme = main_window.current_theme if main_window and hasattr(main_window, 'current_theme') else 'default'
        self.is_dark = self.theme == 'dark'

        self.setWindowTitle(_tr(_, 'strand_style_title', 'Strand Style'))
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setStyleSheet(_dialog_stylesheet(self.theme))
        self.setMinimumSize(440, 300)
        self.setSizeGripEnabled(True)

        strand_style.ensure_project_attributes(self.canvas)
        self._snapshot = self._take_snapshot()

        self._build_ui(_)
        self._load_controls(self._shown_record())
        self._sync_enabled_state()
        self._refresh_preview()
        fit_to_screen(self)

        if self.canvas is not None and hasattr(self.canvas, 'language_changed'):
            try:
                self.canvas.language_changed.connect(self.update_translations)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Snapshot (for Cancel)
    # ------------------------------------------------------------------
    def _all_layers(self):
        layers = list(getattr(self.canvas, 'strands', []) or []) if self.canvas is not None else []
        if self.strand not in layers:
            layers.append(self.strand)
        return layers

    def set_layers(self):
        """The layers a set-wide edit styles: the strands of the set and their masks (every
        layer named X_…), the clicked strand first."""
        if self.scope != 'set':
            return [self.strand]
        prefix = f"{self.set_number}_"
        layers = [layer for layer in self._all_layers()
                  if str(getattr(layer, 'layer_name', '') or '').startswith(prefix)]
        return [self.strand] + [layer for layer in layers if layer is not self.strand]

    def _write_own(self, record):
        """Give the edited layers (this one, or the whole set) the record; None makes them follow."""
        for layer in self.set_layers():
            layer.strand_style = strand_style.copy_style(record) if record is not None else None

    def _take_snapshot(self):
        return {
            'enabled': strand_style.project_enabled(self.canvas),
            'default': strand_style.copy_style(strand_style.project_default(self.canvas)),
            'own': [(layer, strand_style.copy_style(getattr(layer, 'strand_style', None))) for layer in self._all_layers()],
        }

    def restore_snapshot(self):
        snapshot = self._snapshot
        if self.canvas is not None:
            self.canvas.strand_style_enabled = snapshot['enabled']
            self.canvas.default_strand_style = strand_style.copy_style(snapshot['default'])
        for layer, own in snapshot['own']:
            layer.strand_style = strand_style.copy_style(own)
        self._refresh_canvas()

    # ------------------------------------------------------------------
    # Which record is shown
    # ------------------------------------------------------------------
    def top_strand(self):
        return getattr(self.strand, 'first_selected_strand', None) if self.is_mask else None

    def _shown_record(self):
        """The record the controls start from: what the layer paints with
        when the project switch is on."""
        return strand_style.style_source(self.strand)

    def current_style(self):
        record = {field: getattr(self, field + '_slider').value() for field in strand_style.FIELDS}
        record['texture'] = self._texture
        return strand_style.normalize_style(record)

    def _load_controls(self, record):
        record = strand_style.normalize_style(record) or strand_style.factory_default()
        self._updating = True
        try:
            self._texture = record['texture']
            for field in strand_style.FIELDS:
                getattr(self, field + '_slider').setValue(record[field])
            for field, label, field_edit, fmt in self._value_widgets:
                value = record[field]
                label.setText(fmt(value))
                field_edit.setText(str(value))
            self._check_preset(record['preset'])
        finally:
            self._updating = False
        self._sync_enabled_state()

    def _check_preset(self, name):
        self._preset = name
        self.preset_group.setExclusive(False)
        for key, button in self.preset_buttons.items():
            button.setChecked(key == name)
        self.preset_group.setExclusive(True)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self, _):
        outer = QVBoxLayout(self)
        outer.setSpacing(10)

        self.header_label = QLabel()
        self.header_label.setObjectName('header')
        outer.addWidget(self.header_label)

        self.scroll_area = scroll_area(horizontal=Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName('strandStyleBody')
        content.setStyleSheet("#strandStyleBody { background: transparent; }")
        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 8, 0)
        root.setSpacing(10)
        self.scroll_area.setWidget(content)
        outer.addWidget(self.scroll_area, 1)

        # Preview
        frame, layout, self.preview_title = self._section(_tr(_, 'strand_style_preview', 'Preview'))
        self.preview_label = StylePreview(self)
        layout.addWidget(self.preview_label)
        self.preview_hint = QLabel()
        self.preview_hint.setObjectName('hint')
        self.preview_hint.setWordWrap(True)
        layout.addWidget(self.preview_hint)
        root.addWidget(frame)

        # Style
        frame, layout, self.style_title = self._section(_tr(_, 'strand_style_section', 'Style'))
        self.use_box = self._checkbox(_tr(_, 'strand_style_use', 'Use strand style in this project'),
                                      strand_style.project_enabled(self.canvas))
        self.use_box.toggled.connect(lambda _c: self._on_use_toggled())
        layout.addWidget(self.use_box)

        self.preset_group = QButtonGroup(self)
        self.preset_group.setExclusive(True)
        self.preset_buttons = {}
        for key, tr_key, fallback in PRESET_KEYS:
            button = QToolButton()
            button.setCheckable(True)
            button.setText(_tr(_, tr_key, fallback))
            button.setIcon(self._preset_icon(key))
            button.setIconSize(QSize(56, 34))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.clicked.connect(lambda checked=False, k=key: self._on_preset(k))
            self.preset_group.addButton(button)
            self.preset_buttons[key] = button
        self.preset_grid = PresetGrid(list(self.preset_buttons.values()))
        layout.addWidget(self.preset_grid)

        self._value_widgets = []
        self._hints = {}
        rows = (
            ('edge', 'strand_style_edge', 'Edge width', 0, 45, lambda v: f"{v} %"),
            ('highlight', 'strand_style_highlight', 'Highlight', 0, 100, lambda v: f"{v} %"),
            ('shade', 'strand_style_shade', 'Shade', 0, 100, lambda v: f"{v} %"),
            ('light', 'strand_style_light', 'Light angle', 0, 359, lambda v: f"{v}°"),
            ('pattern', 'strand_style_pattern', 'Pattern', 0, 100, lambda v: f"{v} %"),
            ('scale', 'strand_style_scale', 'Pattern size', 25, 300, lambda v: f"{v} %"),
        )
        self._row_labels = {}
        for field, tr_key, fallback, lo, hi, fmt in rows:
            row, label, slider, value_label, edit = self._slider_row(_tr(_, tr_key, fallback), lo, hi, lo, fmt)
            setattr(self, field + '_slider', slider)
            self._row_labels[field] = label
            self._value_widgets.append((field, value_label, edit, fmt))
            layout.addLayout(row)
            hint = QLabel()
            hint.setObjectName('hint')
            hint.setWordWrap(True)
            layout.addWidget(hint)
            self._hints[field] = hint
        self.untouched_hint = QLabel()
        self.untouched_hint.setObjectName('hint')
        self.untouched_hint.setWordWrap(True)
        layout.addWidget(self.untouched_hint)
        root.addWidget(frame)

        # Scope (outside the sections, like "Apply to both free ends")
        self.follow_box = None
        if self.is_mask:
            self.follow_box = self._checkbox('', strand_style.mask_follows_top_strand(self.strand))
            self.follow_box.toggled.connect(self._on_follow_toggled)
            root.addWidget(self.follow_box)
        self.apply_all_box = self._checkbox(_tr(_, 'strand_style_apply_all', 'Apply to all strands'), False)
        self.apply_all_box.toggled.connect(self._on_apply_all_toggled)
        root.addWidget(self.apply_all_box)

        own_row = QHBoxLayout()
        self.own_count_label = QLabel()
        self.own_count_label.setObjectName('hint')
        own_row.addWidget(self.own_count_label)
        self.clear_own_button = QPushButton()
        self.clear_own_button.setObjectName('linkButton')
        self.clear_own_button.setFlat(True)
        self.clear_own_button.setCursor(Qt.PointingHandCursor)
        self.clear_own_button.setStyleSheet(
            "QPushButton#linkButton { min-width: 0px; padding: 0px; border: none; background: transparent;"
            " color: %s; text-decoration: underline; font-weight: normal; }" % ('#8AB4F8' if self.is_dark else '#2F5F9E'))
        self.clear_own_button.clicked.connect(self._clear_own_styles)
        own_row.addWidget(self.clear_own_button)
        own_row.addStretch()
        root.addLayout(own_row)
        root.addStretch()

        # Buttons (outside the scroll area: always reachable)
        button_row = QHBoxLayout()
        self.reset_button = QPushButton()
        self.reset_button.clicked.connect(self._reset_to_default)
        button_row.addWidget(self.reset_button)
        button_row.addStretch()
        self.ok_button = QPushButton()
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button = QPushButton()
        self.cancel_button.clicked.connect(self.reject)
        button_row.addWidget(self.ok_button)
        button_row.addWidget(self.cancel_button)
        outer.addLayout(button_row)

        self.update_translations()

    def _sample_colors(self):
        """Fill and stroke of the layer the dialog styles (a mask: its top strand)."""
        source = self.top_strand() if self.is_mask else self.strand
        source = source or self.strand
        return QColor(getattr(source, 'color', QColor(200, 170, 230))), QColor(getattr(source, 'stroke_color', QColor(0, 0, 0)))

    def _preset_icon(self, name):
        fill, stroke = self._sample_colors()
        w, h = 56, 34
        image = QImage(w * 2, h * 2, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(2, 2)
        line = QPainterPath(QPointF(8, h / 2.0))
        line.lineTo(QPointF(w - 8, h / 2.0))
        paint_sample(painter, line, 18.0, 2.0, fill, stroke, strand_style.preset_style(name))
        painter.end()
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(2)
        return QIcon(pixmap)

    # ------------------------------------------------------------------
    # Preview
    # ------------------------------------------------------------------
    def _paint_preview(self, painter, w, h):
        painter.fillRect(0, 0, w, h, QColor('#2C2C2C') if self.is_dark else QColor('#FFFFFF'))
        painter.setPen(QPen(QColor(255, 255, 255, 25) if self.is_dark else QColor(0, 0, 0, 18), 1))
        for gx in range(0, w, 27):
            painter.drawLine(gx, 0, gx, h)
        for gy in range(0, h, 27):
            painter.drawLine(0, gy, w, gy)

        source = (self.top_strand() if self.is_mask else self.strand) or self.strand
        width = float(getattr(source, 'width', 46))
        stroke_width = float(getattr(source, 'stroke_width', 4))
        total = width + 2.0 * stroke_width
        scale = min(1.4, 0.42 * h / max(total, 1.0))
        painter.save()
        painter.scale(scale, scale)
        lw, lh = w / scale, h / scale

        # What it crosses over: a mask's bottom strand, else a plain grey strand
        under = self.strand.second_selected_strand if self.is_mask else None
        if under is not None:
            under_fill, under_stroke = QColor(under.color), QColor(under.stroke_color)
            under_width = float(under.width)
            under_stroke_width = float(under.stroke_width)
            under_style = strand_style.effective_style(under)
        else:
            under_fill = QColor('#808080') if self.is_dark else QColor('#C8C8C8')
            under_stroke = QColor(getattr(source, 'stroke_color', QColor(0, 0, 0)))
            under_width, under_stroke_width, under_style = width, stroke_width, None
        under_line = QPainterPath(QPointF(lw * 0.42, -total))
        under_line.lineTo(QPointF(lw * 0.58, lh + total))
        paint_sample(painter, under_line, under_width, under_stroke_width, under_fill, under_stroke, under_style)

        fill, stroke = self._sample_colors()
        over = QPainterPath(QPointF(total * 0.6, lh * 0.62))
        over.cubicTo(QPointF(lw * 0.35, lh * 0.05), QPointF(lw * 0.65, lh * 0.95), QPointF(lw - total * 0.6, lh * 0.38))
        style = self.current_style() if self.use_box.isChecked() else None
        paint_sample(painter, over, width, stroke_width, fill, stroke, style)
        painter.restore()

    def _refresh_preview(self):
        if hasattr(self, 'preview_label'):
            self.preview_label.update()

    # ------------------------------------------------------------------
    # Changes
    # ------------------------------------------------------------------
    def _controls_locked(self):
        """A mask that follows its top strand shows that style, read-only
        (unless the dialog edits every strand)."""
        return (self.follow_box is not None and self.follow_box.isChecked()
                and not self.apply_all_box.isChecked())

    def _sync_enabled_state(self):
        on = self.use_box.isChecked()
        # Presets and sliders stay usable while the project switch is off:
        # editing them switches it on (see _apply_live)
        editable = not self._controls_locked()
        for button in self.preset_buttons.values():
            button.setEnabled(editable)
        # The pattern's own sliders act only on a look that has a pattern
        usable = {field: editable and (field not in strand_style.TEXTURE_FIELDS or self._texture != 'none')
                  for field in strand_style.FIELDS}
        for field in strand_style.FIELDS:
            getattr(self, field + '_slider').setEnabled(usable[field])
            self._row_labels[field].setEnabled(usable[field])
            self._hints[field].setEnabled(usable[field])
        for field, label, edit, _fmt in self._value_widgets:
            label.setEnabled(usable[field])
            edit.setEnabled(usable[field])
        for box in (self.apply_all_box, self.follow_box):
            if box is not None:
                box.setEnabled(on)
                self._restyle_checkbox(box)
        self._update_own_count()

    def _own_style_layers(self):
        edited = self.set_layers()
        return [layer for layer in self._all_layers()
                if all(layer is not e for e in edited) and strand_style.get_strand_style(layer) is not None]

    def _update_own_count(self):
        _ = translations.get(self.language_code, translations['en'])
        count = len(self._own_style_layers())
        visible = self.apply_all_box.isChecked() and count > 0
        text = _tr(_, 'strand_style_own_count', '{count} layer(s) keep their own style.')
        try:
            text = text.format(count=count)
        except (KeyError, IndexError):
            text = f"{count}"
        self.own_count_label.setText(text)
        self.own_count_label.setVisible(visible)
        self.clear_own_button.setVisible(visible)

    def _apply_live(self):
        """Write the controls to the layer (or the project default) and redraw."""
        if self._updating:
            return
        record = self.current_style()
        self._check_preset(record['preset'])
        if not self.use_box.isChecked():
            self._switch_on_for_this_layer()
        if self.apply_all_box.isChecked():
            if self.canvas is not None:
                self.canvas.default_strand_style = strand_style.copy_style(record)
            self._write_own(None)
        elif not self._controls_locked():
            self._write_own(record)
        self._refresh_canvas()
        self._refresh_preview()

    def _switch_on_for_this_layer(self):
        """Editing the style with the project switch off turns it on. Unless
        the edit is for every strand, the other strands must not change, so
        the project default becomes Classic for them."""
        if self.canvas is not None and not self.apply_all_box.isChecked():
            self.canvas.default_strand_style = strand_style.preset_style('classic')
        self._updating = True
        try:
            self.use_box.setChecked(True)
        finally:
            self._updating = False
        self._on_use_toggled()

    def _on_use_toggled(self):
        self._sync_enabled_state()
        if self.canvas is not None:
            self.canvas.strand_style_enabled = self.use_box.isChecked()
        self._refresh_canvas()
        self._refresh_preview()

    def _on_preset(self, name):
        """A preset sets the bands and the texture; the light and the
        pattern's strength and size stay as the sliders have them."""
        record = strand_style.preset_style(name)
        for field in strand_style.FIELDS:
            if field not in strand_style.PRESET_FIELDS:
                record[field] = getattr(self, field + '_slider').value()
        self._load_controls(record)
        self._apply_live()

    def _on_apply_all_toggled(self, checked):
        if checked:
            # The values shown become every strand's default
            self._apply_live()
        else:
            if self.canvas is not None:
                # Back to what the other strands showed: the old default, or
                # Classic when the project switch was off
                self.canvas.default_strand_style = (strand_style.copy_style(self._snapshot['default'])
                                                    if self._snapshot['enabled'] else strand_style.preset_style('classic'))
            if not self._controls_locked():
                self._write_own(self.current_style())
            else:
                self.strand.strand_style = None
                self._load_controls(self._shown_record())
            self._refresh_canvas()
            self._refresh_preview()
        self._sync_enabled_state()
        self.update_translations()

    def _on_follow_toggled(self, checked):
        if checked:
            self.strand.strand_style = None
            self._load_controls(self._shown_record())
        else:
            self.strand.strand_style = strand_style.copy_style(self.current_style())
        self._sync_enabled_state()
        self._refresh_canvas()
        self._refresh_preview()

    def _clear_own_styles(self):
        for layer in self._own_style_layers():
            layer.strand_style = None
        self._update_own_count()
        self._refresh_canvas()

    def _reset_to_default(self):
        """Classic project default when editing every strand; otherwise the
        layer follows again (a strand the project default, a mask its top
        strand)."""
        if self.apply_all_box.isChecked():
            self._load_controls(strand_style.factory_default())
            self._apply_live()
            return
        if self.follow_box is not None:
            self.follow_box.setChecked(True)  # runs _on_follow_toggled
            return
        self._write_own(None)
        self._load_controls(self._shown_record())
        self._refresh_canvas()
        self._refresh_preview()

    def _refresh_canvas(self):
        canvas = self.canvas
        if canvas is not None and hasattr(canvas, 'update'):
            canvas.update()

    # ------------------------------------------------------------------
    # OK / Cancel
    # ------------------------------------------------------------------
    def accept(self):
        self._accepted = True
        self._refresh_canvas()
        canvas = self.canvas
        if canvas is not None:
            QTimer.singleShot(0, canvas.update)
            manager = getattr(canvas, 'undo_redo_manager', None)
            if manager is not None:
                manager._last_save_time = 0
                if self.apply_all_box.isChecked():
                    detail = 'all strands'
                else:
                    detail = 'whole set' if self.scope == 'set' else 'this layer'
                manager.save_state(
                    action='strand.strand_style', source='dialog',
                    targets=[getattr(layer, 'layer_name', None) for layer in self.set_layers()],
                    detail=detail)
        super().accept()

    def reject(self):
        self.restore_snapshot()
        super().reject()

    def closeEvent(self, event):
        if not self._accepted:
            self.restore_snapshot()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # Translations
    # ------------------------------------------------------------------
    def update_translations(self):
        self.language_code = getattr(self.layer_panel, 'language_code', self.language_code)
        _ = translations.get(self.language_code, translations['en'])
        layer = getattr(self.strand, 'layer_name', '')
        key = 'strand_style_header_mask' if self.is_mask else 'strand_style_header_strand'
        fallback = 'Layer {layer} — strand style'
        if self.scope == 'set':
            key, fallback = 'strand_style_header_set', 'Set {set} — strand style'
        if getattr(self, 'apply_all_box', None) is not None and self.apply_all_box.isChecked():
            key = 'strand_style_header_all'
        header = _tr(_, key, fallback)
        try:
            header = header.format(layer=layer, set=self.set_number or '')
        except (KeyError, IndexError):
            header = f"{layer}"
        self.setWindowTitle(_tr(_, 'strand_style_title', 'Strand Style'))
        self.header_label.setText(header)
        self.preview_title.setText(_tr(_, 'strand_style_preview', 'Preview'))
        self.preview_hint.setText(_tr(_, 'strand_style_live_hint',
                                      'Changes show on the canvas immediately. Cancel puts everything back exactly as it was.'))
        self.style_title.setText(_tr(_, 'strand_style_section', 'Style'))
        self.use_box.setText(_tr(_, 'strand_style_use', 'Use strand style in this project'))
        for key, tr_key, fallback in PRESET_KEYS:
            self.preset_buttons[key].setText(_tr(_, tr_key, fallback))
        for field, fallback, hint_fallback in (
                ('edge', 'Edge width', "Width of the lit and shaded bands, as a share of the strand's width."),
                ('highlight', 'Highlight', 'How much lighter the side facing the light is.'),
                ('shade', 'Shade', 'How much darker the side away from the light is.'),
                ('light', 'Light angle', 'Where the light comes from. 90° is from above, 135° from the top left.'),
                ('pattern', 'Pattern', 'How strongly the pattern of Rope, Braid, Leather, Gloss or Wood is drawn.'),
                ('scale', 'Pattern size', "Size of the pattern. 100 % is its own size for the strand's width.")):
            self._row_labels[field].setText(_tr(_, 'strand_style_' + field, fallback))
            self._hints[field].setText(_tr(_, 'strand_style_' + field + '_hint', hint_fallback))
        self.untouched_hint.setText(_tr(_, 'strand_style_untouched_hint',
                                        'Only the fill is styled: stroke width, stroke colour and shadows stay as they are.'))
        if self.follow_box is not None:
            top = self.top_strand()
            text = _tr(_, 'strand_style_follow_top', 'Follow top strand ({layer})')
            try:
                text = text.format(layer=getattr(top, 'layer_name', ''))
            except (KeyError, IndexError):
                pass
            self.follow_box.setText(text)
        self.apply_all_box.setText(_tr(_, 'strand_style_apply_all', 'Apply to all strands'))
        self.clear_own_button.setText(_tr(_, 'strand_style_clear_own', 'Clear them'))
        self.reset_button.setText(_tr(_, 'strand_style_reset', 'Reset to Default'))
        self.ok_button.setText(_tr(_, 'ok', 'OK'))
        self.cancel_button.setText(_tr(_, 'cancel', 'Cancel'))
        if hasattr(self, 'apply_all_box'):
            self._update_own_count()
