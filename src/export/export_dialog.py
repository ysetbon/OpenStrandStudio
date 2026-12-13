"""The Advanced Export dialog.

Left: preset, format, source (with a list to tick, untick and reorder the
designs), area and background, content, the options of the chosen format,
and the output folder and file names - all in a scroll area, so the dialog
fits small screens. Right: the live preview with its zoom, the output size
and the number of files or pages. Bottom: Export / Cancel, the progress bar
and the status line.

Nothing here draws on or changes the app's canvas or tabs: the designs are
copies (export_scene) and the preview has an export canvas of its own.
"""

import os

from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtGui import QColor, QDesktopServices, QFont
from PyQt5.QtWidgets import (QAbstractItemView, QColorDialog, QComboBox, QDialog, QDoubleSpinBox,
                             QFileDialog, QFontComboBox, QFormLayout, QFrame, QGridLayout,
                             QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton,
                             QSizePolicy, QSpinBox, QSplitter, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from export_translations import export_text

from .batch_exporter import ExportJob, pdf_groups, shared_bounds_of
from .export_bounds import (ExportGeometry, artwork_bounds, image_size_problem, pixel_geometry,
                            world_rect_for)
from .export_preview import PreviewView
from .export_scene import (ExportContext, ProjectError, items_from_files, items_from_tabs,
                           json_files_in, viewport_world_rect)
from .export_settings import (AREA_CUSTOM, AREA_SHARED, AREA_VIEWPORT, BACKGROUND_CUSTOM, FORMAT_PDF,
                              FORMAT_PNG, FORMAT_SVG, LAYOUTS, PDF_DPIS, PDF_RASTER, PDF_VECTOR, SIZE_CUSTOM,
                              SIZE_SCALE, SOURCE_ACTIVE_TAB, SOURCE_ALL_TABS, SOURCE_FILES, SOURCE_FOLDER,
                              SOURCE_SELECTED_TABS, SVG_COMPATIBLE, SVG_EDITABLE, ExportSettings, SettingsStore,
                              apply_preset, builtin_presets)

PREVIEW_MAX_SIDE = 1400   # pixels of a preview picture at most
PREVIEW_DELAY_MS = 250
MAX_CAPTION_WARNINGS = 5  # steps named after an export whose descriptions were cut

_EXTRA = {
    'dark': dict(field='#2B2B2B', ink='white', line='#555555', list='#3D3D3D', alt='#383838', head='#2C2C2C',
                 pick='#4A6FA5', error='#FF8A80', warning='#FFD180', hover='#4d4d4d', chunk='#4A6FA5'),
    'light': dict(field='#FFFFFF', ink='#000000', line='#CCCCCC', list='#FFFFFF', alt='#FAFAFA', head='#E8E8E8',
                  pick='#A0C0E0', error='#B71C1C', warning='#8D6E00', hover='#e0e0e0', chunk='#7090C0'),
}


def dialog_stylesheet(theme, rtl=False):
    """The look of the app's dialogs: the Stylize End Side / Strand Style
    stylesheet (dialog ground, bold buttons, section frames, hints, colour
    swatches) with, in the same colours, the controls only this dialog has:
    drop-downs with the Settings dialog's arrow picture, the list and the
    table (Create Mask Grid's), the progress bar and the message colours."""
    from end_style_dialog import _dialog_stylesheet
    c = _EXTRA[theme]
    arrow = _image_url('menu_arrow_on_dark.png' if theme == 'dark' else 'menu_arrow_on_light.png')
    side = 'left' if rtl else 'right'
    return _dialog_stylesheet(theme) + f"""
        QWidget#exportLeft, QWidget#exportRight {{ background: transparent; }}
        QCheckBox {{ color: {c['ink']}; background: transparent; }}
        QLabel {{ background: transparent; }}
        QLabel#exportError {{ color: {c['error']}; }}
        QLabel#exportWarning {{ color: {c['warning']}; }}
        QComboBox, QFontComboBox {{ background-color: {c['field']}; color: {c['ink']}; border: 1px solid {c['line']};
            border-radius: 4px; padding: 4px 8px; min-height: 18px; }}
        QComboBox:disabled {{ color: #808080; }}
        QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: {side} center; width: 24px;
            border: none; }}
        QComboBox::drop-down:hover {{ background-color: {c['hover']}; border-radius: 4px; }}
        QComboBox::down-arrow {{ image: url({arrow}); width: 10px; height: 6px; }}
        QComboBox QAbstractItemView {{ background-color: {c['field']}; color: {c['ink']};
            selection-background-color: {c['pick']}; }}
        QListWidget, QTableWidget {{ background-color: {c['list']}; color: {c['ink']}; border: 1px solid {c['line']};
            gridline-color: {c['line']}; alternate-background-color: {c['alt']}; }}
        QHeaderView::section {{ background-color: {c['head']}; color: {c['ink']}; border: 1px solid {c['line']};
            padding: 2px; }}
        QProgressBar {{ border: 1px solid {c['line']}; border-radius: 4px; background: {c['list']}; color: {c['ink']};
            text-align: center; }}
        QProgressBar::chunk {{ background-color: {c['chunk']}; border-radius: 3px; }}
        QPushButton#rowButton {{ min-width: 0px; padding: 6px 12px; }}
        QPushButton#exportSmallButton {{ min-width: 0px; padding: 3px 9px; }}
    """


def _image_url(name):
    """A picture of the app's images folder, as a style sheet url() wants it
    (agent_panel.icon_path, without importing the agent)."""
    import sys
    base = getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'images', name).replace('\\', '/')


SCALES = (1.0, 2.0, 4.0, 8.0)


def _checkbox(text, theme):
    from save_tabs_dialog import TickCheckBox
    return TickCheckBox(text, theme)


class ExportDialog(QDialog):
    """See the module docstring."""

    def __init__(self, main_window=None, language='en', theme='default', store=None, parent=None):
        super().__init__(parent if parent is not None else main_window)
        self.main_window = main_window
        self.language = language or 'en'
        self.theme_name = theme if theme in ('dark', 'light', 'default') else 'default'
        self.theme = 'dark' if theme == 'dark' else 'light'
        self.is_dark = self.theme == 'dark'
        self.store = store if store is not None else SettingsStore()
        self.options = self.store.last.copy()
        self.items = []
        self._file_paths = []
        self._folder = ''
        self._bounds = {}             # (item key, content key) -> QRectF
        self._measure_queue = []
        self._preview_index = 0
        self._preview_scene = None
        self._preview_scene_key = None
        self._job = None
        self._loading_ui = False
        self.last_summary = None

        canvas = getattr(main_window, 'canvas', None)
        base = None
        if canvas is not None:
            try:
                from project_settings import capture_project_settings
                base = capture_project_settings(canvas, getattr(main_window, 'settings_dialog', None))
            except Exception:
                base = None
        self.base_settings = base
        self.app_canvas = canvas
        self.viewport_rect = viewport_world_rect(canvas) if canvas is not None else None
        self.preview_context = ExportContext(base, canvas)

        self.setWindowTitle(self.t('advanced_export'))
        self.setObjectName('advancedExportDialog')
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.is_rtl = self.language == 'he'
        self.setStyleSheet(dialog_stylesheet(self.theme, self.is_rtl))
        if self.is_rtl:
            self.setLayoutDirection(Qt.RightToLeft)
        self.setSizeGripEnabled(True)
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._update_preview)
        self._measure_timer = QTimer(self)
        self._measure_timer.setSingleShot(True)
        self._measure_timer.timeout.connect(self._measure_next)

        self._loading_ui = True
        self._build()
        # the Settings dialog's segmented [ - | value | + ] steppers, for every number
        from segmented_spin_box import upgrade_and_style_all
        upgrade_and_style_all(self, self.theme_name, self.is_rtl)
        for spin in self.rect_spins + [self.width_spin, self.height_spin]:
            spin.setFixedWidth(132)  # room for six digits
        self._loading_ui = False
        self._load_options(self.options)
        self._refresh_items()
        self._resize_to_screen()

    # ------------------------------------------------------------ texts
    def t(self, key, **values):
        return export_text(self.language, key, **values)

    # ---------------------------------------------------------- building
    def _build(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        self.header_label = QLabel(self.t('advanced_export'))
        self.header_label.setObjectName('header')
        root.addWidget(self.header_label)
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)

        left = QWidget()
        left.setObjectName('exportLeft')
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(10)
        self._build_preset_row(left_layout)
        self._build_format_source(left_layout)
        self._build_shared(left_layout)
        self._build_png(left_layout)
        self._build_svg(left_layout)
        self._build_pdf(left_layout)
        self._build_output(left_layout)
        left_layout.addStretch(1)
        from shrinkable_dialog import scroll_area
        scroll = scroll_area()  # the frameless, see-through one of the app's dialogs
        scroll.setWidget(left)
        scroll.setMinimumWidth(min(left.sizeHint().width() + 24, 470))
        splitter.addWidget(scroll)

        right = QWidget()
        right.setObjectName('exportRight')
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.prev_button = QPushButton(self.t('previous'))
        self.next_button = QPushButton(self.t('next'))
        self.position_label = QLabel()
        self.zoom_out_button = QPushButton('−')
        self.zoom_in_button = QPushButton('+')
        self.zoom_label = QLabel()
        self.fit_button = QPushButton(self.t('fit'))
        for button in (self.prev_button, self.next_button, self.zoom_out_button, self.zoom_in_button,
                       self.fit_button):
            button.setObjectName('exportSmallButton')
        for button in (self.prev_button, self.next_button, self.zoom_out_button, self.zoom_in_button):
            button.setMinimumWidth(30)
        bar.addWidget(self.prev_button)
        bar.addWidget(self.position_label)
        bar.addWidget(self.next_button)
        bar.addStretch(1)
        bar.addWidget(QLabel(self.t('zoom')))
        bar.addWidget(self.zoom_out_button)
        bar.addWidget(self.zoom_label)
        bar.addWidget(self.zoom_in_button)
        bar.addWidget(self.fit_button)
        right_layout.addLayout(bar)
        self.preview = PreviewView()
        right_layout.addWidget(self.preview, 1)
        self.info_label = QLabel()
        self.info_label.setObjectName('hint')
        self.info_label.setWordWrap(True)
        right_layout.addWidget(self.info_label)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([430, 640])

        self.prev_button.clicked.connect(lambda: self._step_preview(-1))
        self.next_button.clicked.connect(lambda: self._step_preview(1))
        self.zoom_in_button.clicked.connect(lambda: self.preview.zoom_by(1.25))
        self.zoom_out_button.clicked.connect(lambda: self.preview.zoom_by(0.8))
        self.fit_button.clicked.connect(self.preview.set_fit)
        self.preview.zoom_changed.connect(lambda z: self.zoom_label.setText('%d %%' % round(z * 100)))

        # Messages, progress and the buttons
        self.message_label = QLabel()
        self.message_label.setWordWrap(True)
        self.message_label.setObjectName('exportWarning')
        self.message_label.hide()
        root.addWidget(self.message_label)
        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFixedHeight(18)
        self.status_label = QLabel(self.t('status_ready'))
        self.status_label.setObjectName('hint')
        self.status_label.setWordWrap(True)
        progress_row.addWidget(self.status_label, 1)
        progress_row.addWidget(self.progress, 1)
        root.addLayout(progress_row)
        # The button row of the app's dialogs: the extra action first, then
        # a gap, then the two that end the dialog.
        bottom = QHBoxLayout()
        self.open_folder_button = QPushButton(self.t('open_folder'))
        self.open_folder_button.setEnabled(False)
        self.export_button = QPushButton(self.t('export'))
        self.export_button.setDefault(True)
        self.cancel_button = QPushButton(self.t('close'))
        bottom.addWidget(self.open_folder_button)
        bottom.addStretch()
        bottom.addWidget(self.export_button)
        bottom.addWidget(self.cancel_button)
        root.addLayout(bottom)
        self.export_button.clicked.connect(self.start_export)
        self.cancel_button.clicked.connect(self._cancel_or_close)
        self.open_folder_button.clicked.connect(self._open_folder)

    def _group(self, layout, key):
        """A section as the Stylize End Side dialog makes them: a rounded
        frame with its bold title, here over a form."""
        box = QFrame()
        box.setObjectName('section')
        inner = QVBoxLayout(box)
        inner.setContentsMargins(12, 10, 12, 12)
        inner.setSpacing(8)
        title = QLabel(self.t(key))
        title.setObjectName('sectionTitle')
        inner.addWidget(title)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        inner.addLayout(form)
        layout.addWidget(box)
        return box, form

    def _combo(self, entries):
        combo = QComboBox()
        for value, key in entries:
            combo.addItem(self.t(key), value)
        combo.currentIndexChanged.connect(self._changed)
        return combo

    def _spin(self, low, high, step=1, decimals=None, suffix=''):
        spin = QDoubleSpinBox() if decimals is not None else QSpinBox()
        if decimals is not None:
            spin.setDecimals(decimals)
        spin.setRange(low, high)
        spin.setSingleStep(step)
        if suffix:
            spin.setSuffix(suffix)
        spin.valueChanged.connect(self._changed)
        return spin

    def _swatch(self, pick, tooltip):
        """The colour swatch button of the Stylize End Side dialog."""
        button = QPushButton()
        button.setObjectName('colorSwatch')
        button.setFixedSize(44, 28)
        button.setToolTip(tooltip)
        button.clicked.connect(pick)
        return button

    def _paint_swatch(self, button, color):
        border = '#888888' if self.is_dark else '#666666'
        if color is None:  # transparent: an empty swatch
            fill = 'transparent'
        else:
            c = QColor(color)
            fill = 'rgba(%d, %d, %d, %d)' % (c.red(), c.green(), c.blue(), c.alpha())
        button.setStyleSheet('QPushButton#colorSwatch { background-color: %s; min-width: 0px; padding: 0px; '
                             'border: 1px solid %s; border-radius: 3px; }' % (fill, border))

    def _stack(self, widget):
        """A holder for a control and the extra rows that show under it for
        some of its choices: hidden rows then leave no gap in the form."""
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        column.addWidget(widget)
        return holder

    def _row_button(self, key):
        """A button inside the settings column: the app's button, less padded."""
        button = QPushButton(self.t(key))
        button.setObjectName('rowButton')
        return button

    def _check(self, key):
        box = _checkbox(self.t(key), self.theme)
        box.toggled.connect(self._changed)
        return box

    def _line(self):
        edit = QLineEdit()
        edit.textChanged.connect(self._changed)
        return edit

    def _build_preset_row(self, layout):
        row = QHBoxLayout()
        row.addWidget(QLabel(self.t('preset')))
        self.preset_combo = QComboBox()
        self.preset_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row.addWidget(self.preset_combo, 1)
        self.save_preset_button = self._row_button('save_preset')
        self.rename_preset_button = self._row_button('rename_preset')
        self.delete_preset_button = self._row_button('delete_preset')
        layout.addLayout(row)
        buttons = QHBoxLayout()
        buttons.addWidget(self.save_preset_button)
        buttons.addWidget(self.rename_preset_button)
        buttons.addWidget(self.delete_preset_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self._fill_presets()
        self.preset_combo.activated.connect(self._preset_chosen)
        self.save_preset_button.clicked.connect(self._save_preset)
        self.rename_preset_button.clicked.connect(self._rename_preset)
        self.delete_preset_button.clicked.connect(self._delete_preset)

    def _fill_presets(self, select=None):
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()
        self.preset_combo.addItem(self.t('preset_custom'), None)
        for key, _changes in builtin_presets():
            self.preset_combo.addItem(self.t(key), ('builtin', key))
        for name in sorted(self.store.presets, key=str.casefold):
            self.preset_combo.addItem(name, ('user', name))
        if select is not None:
            index = self.preset_combo.findData(select)
            if index >= 0:
                self.preset_combo.setCurrentIndex(index)
        self.preset_combo.blockSignals(False)
        self._update_preset_buttons()

    def _update_preset_buttons(self):
        data = self.preset_combo.currentData()
        user = isinstance(data, tuple) and data[0] == 'user'
        self.rename_preset_button.setEnabled(user)
        self.delete_preset_button.setEnabled(user)

    def _build_format_source(self, layout):
        _box, form = self._group(layout, 'format')
        self.format_combo = self._combo([(FORMAT_PNG, 'format_png'), (FORMAT_SVG, 'format_svg'),
                                         (FORMAT_PDF, 'format_pdf')])
        form.addRow(self.format_combo)

        box, form = self._group(layout, 'source')
        self.source_combo = self._combo([(SOURCE_ACTIVE_TAB, 'source_active_tab'), (SOURCE_ALL_TABS, 'source_all_tabs'),
                                         (SOURCE_SELECTED_TABS, 'source_selected_tabs'),
                                         (SOURCE_FILES, 'source_files'), (SOURCE_FOLDER, 'source_folder')])
        self.source_combo.currentIndexChanged.connect(self._refresh_items)
        form.addRow(self.source_combo)
        self.item_list = QListWidget()
        self.item_list.setAlternatingRowColors(True)
        self.item_list.setDragDropMode(QAbstractItemView.InternalMove)
        self.item_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.item_list.setMinimumHeight(110)
        self.item_list.itemChanged.connect(self._list_changed)
        self.item_list.model().rowsMoved.connect(self._list_reordered)
        self.item_list.currentRowChanged.connect(self._list_row_selected)
        form.addRow(self.item_list)
        buttons = QHBoxLayout()
        self.add_files_button = self._row_button('add_files')
        self.choose_folder_button = self._row_button('choose_folder')
        self.remove_button = self._row_button('remove')
        self.up_button = self._row_button('move_up')
        self.down_button = self._row_button('move_down')
        self.all_button = self._row_button('select_all')
        self.none_button = self._row_button('select_none')
        for b in (self.add_files_button, self.choose_folder_button, self.remove_button):
            buttons.addWidget(b)
        buttons.addStretch(1)
        form.addRow(buttons)
        buttons2 = QHBoxLayout()
        for b in (self.up_button, self.down_button, self.all_button, self.none_button):
            buttons2.addWidget(b)
        buttons2.addStretch(1)
        form.addRow(buttons2)
        self.add_files_button.clicked.connect(self._add_files)
        self.choose_folder_button.clicked.connect(self._choose_folder)
        self.remove_button.clicked.connect(self._remove_items)
        self.up_button.clicked.connect(lambda: self._move_item(-1))
        self.down_button.clicked.connect(lambda: self._move_item(1))
        self.all_button.clicked.connect(lambda: self._tick_all(True))
        self.none_button.clicked.connect(lambda: self._tick_all(False))

    def _build_shared(self, layout):
        _box, form = self._group(layout, 'area')
        self.area_combo = self._combo([('artwork', 'area_artwork'), (AREA_SHARED, 'area_shared'),
                                       (AREA_VIEWPORT, 'area_viewport'), (AREA_CUSTOM, 'area_custom')])
        area_box = self._stack(self.area_combo)
        form.addRow(area_box)
        self.custom_rect_widget = QWidget()
        grid = QGridLayout(self.custom_rect_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        self.rect_spins = []
        for n, key in enumerate(('rect_x', 'rect_y', 'rect_w', 'rect_h')):
            spin = self._spin(-1e6 if n < 2 else 1, 1e6, 10, decimals=1)
            grid.addWidget(QLabel(self.t(key)), n // 2, (n % 2) * 2)
            grid.addWidget(spin, n // 2, (n % 2) * 2 + 1)
            self.rect_spins.append(spin)
        area_box.layout().addWidget(self.custom_rect_widget)
        self.padding_spin = self._spin(0, 10000, 5, decimals=1)
        form.addRow(self.t('padding'), self.padding_spin)
        background_row = QHBoxLayout()
        self.background_combo = self._combo([('transparent', 'bg_transparent'), ('white', 'bg_white'),
                                             (BACKGROUND_CUSTOM, 'bg_custom')])
        self.color_button = self._swatch(self._choose_background, self.t('choose_color'))
        background_row.addWidget(self.background_combo, 1)
        background_row.addWidget(self.color_button)
        form.addRow(self.t('background'), background_row)

        _box, form = self._group(layout, 'content')
        self.shadows_check = self._check('include_shadows')
        self.grid_check = self._check('include_grid')
        self.names_check = self._check('include_names')
        self.arrows_check = self._check('include_arrows')
        self.hidden_check = self._check('include_hidden')
        for box in (self.shadows_check, self.grid_check, self.names_check, self.arrows_check, self.hidden_check):
            form.addRow(box)

    def _build_png(self, layout):
        self.png_box, form = self._group(layout, 'png_options')
        self.scale_combo = QComboBox()
        for scale in SCALES:
            self.scale_combo.addItem('%gx' % scale, scale)
        self.scale_combo.addItem(self.t('scale_custom'), None)
        self.scale_combo.currentIndexChanged.connect(self._changed)
        size_box = self._stack(self.scale_combo)
        form.addRow(self.t('size'), size_box)
        size_row = QHBoxLayout()
        self.width_spin = self._spin(1, 60000, 10)
        self.height_spin = self._spin(1, 60000, 10)
        self.width_spin.valueChanged.connect(lambda v: self._aspect_follow('w'))
        self.height_spin.valueChanged.connect(lambda v: self._aspect_follow('h'))
        size_row.addWidget(QLabel(self.t('width')))
        size_row.addWidget(self.width_spin, 1)
        size_row.addWidget(QLabel(self.t('height')))
        size_row.addWidget(self.height_spin, 1)
        self.size_widget = QWidget()
        self.size_widget.setLayout(size_row)
        size_row.setContentsMargins(0, 0, 0, 0)
        size_box.layout().addWidget(self.size_widget)
        self.aspect_check = self._check('keep_aspect')
        size_box.layout().addWidget(self.aspect_check)
        dpi_row = QHBoxLayout()
        self.dpi_check = self._check('write_dpi')
        self.dpi_spin = self._spin(1, 4800, 50)
        dpi_row.addWidget(self.dpi_check)
        dpi_row.addWidget(self.dpi_spin)
        form.addRow(dpi_row)

    def _build_svg(self, layout):
        self.svg_box, form = self._group(layout, 'svg_options')
        self.svg_mode_combo = self._combo([(SVG_EDITABLE, 'svg_editable'), (SVG_COMPATIBLE, 'svg_compatible')])
        form.addRow(self.t('svg_mode'), self.svg_mode_combo)
        self.centerline_check = self._check('svg_centerlines')
        form.addRow(self.centerline_check)
        note = QLabel(self.t('svg_note'))
        note.setObjectName('hint')
        note.setWordWrap(True)
        form.addRow(note)

    def _build_pdf(self, layout):
        self.pdf_box, form = self._group(layout, 'pdf_options')
        self.paper_combo = self._combo([('a4', 'paper_a4'), ('a3', 'paper_a3'), ('letter', 'paper_letter'),
                                        ('custom', 'paper_custom'), ('artwork', 'paper_artwork')])
        paper_box = self._stack(self.paper_combo)
        form.addRow(self.t('paper'), paper_box)
        custom = QHBoxLayout()
        self.paper_w_spin = self._spin(10, 5000, 1, decimals=1)
        self.paper_h_spin = self._spin(10, 5000, 1, decimals=1)
        self.paper_unit_combo = self._combo([('mm', 'unit_mm'), ('in', 'unit_in')])
        custom.addWidget(self.paper_w_spin)
        custom.addWidget(QLabel('×'))
        custom.addWidget(self.paper_h_spin)
        custom.addWidget(self.paper_unit_combo)
        self.paper_custom_widget = QWidget()
        custom.setContentsMargins(0, 0, 0, 0)
        self.paper_custom_widget.setLayout(custom)
        paper_box.layout().addWidget(self.paper_custom_widget)
        self.orientation_combo = self._combo([('portrait', 'portrait'), ('landscape', 'landscape')])
        form.addRow(self.t('orientation'), self.orientation_combo)
        self.layout_combo = QComboBox()
        for rows, cols in LAYOUTS:
            self.layout_combo.addItem('%d × %d' % (cols, rows), '%dx%d' % (rows, cols))
        self.layout_combo.addItem(self.t('layout_custom'), None)
        self.layout_combo.currentIndexChanged.connect(self._changed)
        layout_box = self._stack(self.layout_combo)
        form.addRow(self.t('layout'), layout_box)
        grid_row = QHBoxLayout()
        self.rows_spin = self._spin(1, 12)
        self.cols_spin = self._spin(1, 12)
        grid_row.addWidget(QLabel(self.t('rows')))
        grid_row.addWidget(self.rows_spin)
        grid_row.addWidget(QLabel(self.t('columns')))
        grid_row.addWidget(self.cols_spin)
        self.grid_widget = QWidget()
        grid_row.setContentsMargins(0, 0, 0, 0)
        self.grid_widget.setLayout(grid_row)
        layout_box.layout().addWidget(self.grid_widget)
        self.margin_spin = self._spin(0, 100, 1, decimals=1)
        self.spacing_h_spin = self._spin(0, 100, 1, decimals=1)
        self.spacing_v_spin = self._spin(0, 100, 1, decimals=1)
        form.addRow(self.t('margins'), self.margin_spin)
        form.addRow(self.t('spacing_h'), self.spacing_h_spin)
        form.addRow(self.t('spacing_v'), self.spacing_v_spin)
        self.borders_check = self._check('cell_borders')
        self.page_numbers_check = self._check('page_numbers')
        self.step_numbers_check = self._check('step_numbers')
        for box in (self.borders_check, self.page_numbers_check, self.step_numbers_check):
            form.addRow(box)
        self.title_edit = self._line()
        self.subtitle_edit = self._line()
        self.author_edit = self._line()
        self.header_edit = self._line()
        self.footer_edit = self._line()
        form.addRow(self.t('title'), self.title_edit)
        form.addRow(self.t('subtitle'), self.subtitle_edit)
        form.addRow(self.t('author'), self.author_edit)
        form.addRow(self.t('header'), self.header_edit)
        form.addRow(self.t('footer'), self.footer_edit)
        logo_row = QHBoxLayout()
        self.logo_edit = self._line()
        logo_browse = self._row_button('browse')
        logo_clear = self._row_button('clear')
        logo_browse.clicked.connect(self._choose_logo)
        logo_clear.clicked.connect(lambda: self.logo_edit.setText(''))
        logo_row.addWidget(self.logo_edit, 1)
        logo_row.addWidget(logo_browse)
        logo_row.addWidget(logo_clear)
        form.addRow(self.t('logo'), logo_row)
        self.captions_check = self._check('captions_from_tabs')
        form.addRow(self.captions_check)
        self.caption_table = QTableWidget(0, 2)
        self.caption_table.setHorizontalHeaderLabels([self.t('caption_step'), self.t('caption_text')])
        self.caption_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.caption_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.caption_table.verticalHeader().setVisible(False)
        self.caption_table.setMinimumHeight(110)
        self.caption_table.itemChanged.connect(self._caption_edited)
        form.addRow(QLabel(self.t('captions')))
        form.addRow(self.caption_table)
        font_row = QHBoxLayout()
        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(self._changed)
        self.font_size_spin = self._spin(4, 72, 0.5, decimals=1)
        self.text_color_button = self._swatch(self._choose_text_color, self.t('text_color'))
        font_row.addWidget(self.font_combo, 1)
        form.addRow(self.t('font'), font_row)
        form.addRow(self.t('font_size'), self.font_size_spin)
        color_row = QHBoxLayout()
        color_row.addWidget(self.text_color_button)
        color_row.addStretch()
        form.addRow(self.t('text_color'), color_row)
        self.pdf_mode_combo = self._combo([(PDF_VECTOR, 'pdf_vector'), (PDF_RASTER, 'pdf_raster')])
        form.addRow(self.t('pdf_mode'), self.pdf_mode_combo)
        self.raster_dpi_combo = QComboBox()
        for dpi in PDF_DPIS:
            self.raster_dpi_combo.addItem(str(dpi), dpi)
        self.raster_dpi_combo.currentIndexChanged.connect(self._changed)
        form.addRow(self.t('raster_dpi'), self.raster_dpi_combo)
        self.separate_check = self._check('separate_pdfs')
        form.addRow(self.separate_check)

    def _build_output(self, layout):
        _box, form = self._group(layout, 'output')
        folder_row = QHBoxLayout()
        self.folder_edit = self._line()
        browse = self._row_button('browse')
        browse.clicked.connect(self._choose_output)
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(browse)
        form.addRow(self.t('folder'), folder_row)
        self.template_edit = self._line()
        form.addRow(self.t('filename'), self.template_edit)
        help_label = QLabel(self.t('filename_help'))
        help_label.setObjectName('hint')
        help_label.setWordWrap(True)
        form.addRow(help_label)
        self.start_spin = self._spin(0, 10 ** 7)
        form.addRow(self.t('start_index'), self.start_spin)
        self.overwrite_combo = self._combo([('ask', 'overwrite_ask'), ('skip', 'overwrite_skip'),
                                            ('rename', 'overwrite_rename'), ('replace', 'overwrite_replace')])
        form.addRow(self.t('overwrite'), self.overwrite_combo)

    def _resize_to_screen(self):
        from shrinkable_dialog import cap_to_screen
        self.setMinimumSize(560, 420)
        cap_to_screen(self, 1180, 820)

    # ------------------------------------------------- options <-> UI
    def _set_combo(self, combo, value):
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _load_options(self, o):
        self._loading_ui = True
        try:
            self._set_combo(self.format_combo, o.format)
            self._set_combo(self.source_combo, o.source)
            self._set_combo(self.area_combo, o.area)
            for spin, value in zip(self.rect_spins, o.custom_rect):
                spin.setValue(value)
            self.padding_spin.setValue(o.padding)
            self._set_combo(self.background_combo, o.background)
            self.shadows_check.setChecked(o.include_shadows)
            self.grid_check.setChecked(o.include_grid)
            self.names_check.setChecked(o.include_names)
            self.arrows_check.setChecked(o.include_arrows)
            self.hidden_check.setChecked(o.include_hidden)
            if o.size_mode == SIZE_CUSTOM:
                self.scale_combo.setCurrentIndex(self.scale_combo.count() - 1)
            else:
                index = self.scale_combo.findData(o.scale)
                if index < 0:
                    self.scale_combo.insertItem(self.scale_combo.count() - 1, '%gx' % o.scale, o.scale)
                    index = self.scale_combo.findData(o.scale)
                self.scale_combo.setCurrentIndex(index)
            self.width_spin.setValue(o.custom_width)
            self.height_spin.setValue(o.custom_height)
            self.aspect_check.setChecked(o.keep_aspect)
            self.dpi_check.setChecked(o.write_dpi)
            self.dpi_spin.setValue(o.dpi)
            self._set_combo(self.svg_mode_combo, o.svg_mode)
            self.centerline_check.setChecked(o.svg_include_centerlines)
            self._set_combo(self.paper_combo, o.paper)
            low, high = (10.0, 5000.0) if o.custom_paper_unit == 'mm' else (0.4, 196.0)
            self.paper_w_spin.setRange(low, high)
            self.paper_h_spin.setRange(low, high)
            self.paper_w_spin.setValue(o.custom_paper_width)
            self.paper_h_spin.setValue(o.custom_paper_height)
            self._set_combo(self.paper_unit_combo, o.custom_paper_unit)
            self._set_combo(self.orientation_combo, 'landscape' if o.landscape else 'portrait')
            index = self.layout_combo.findData('%dx%d' % (o.rows, o.columns))
            self.layout_combo.setCurrentIndex(index if index >= 0 else self.layout_combo.count() - 1)
            self.rows_spin.setValue(o.rows)
            self.cols_spin.setValue(o.columns)
            self.margin_spin.setValue(o.margin_mm)
            self.spacing_h_spin.setValue(o.spacing_h_mm)
            self.spacing_v_spin.setValue(o.spacing_v_mm)
            self.borders_check.setChecked(o.cell_borders)
            self.page_numbers_check.setChecked(o.page_numbers)
            self.step_numbers_check.setChecked(o.step_numbers)
            self.title_edit.setText(o.title)
            self.subtitle_edit.setText(o.subtitle)
            self.author_edit.setText(o.author)
            self.header_edit.setText(o.header_text)
            self.footer_edit.setText(o.footer_text)
            self.logo_edit.setText(o.logo_path)
            self.captions_check.setChecked(o.captions_from_tabs)
            if o.font_family:
                self.font_combo.setCurrentFont(QFont(o.font_family))
            self.font_size_spin.setValue(o.font_size)
            self._set_combo(self.pdf_mode_combo, o.pdf_mode)
            self._set_combo(self.raster_dpi_combo, o.raster_dpi)
            self.separate_check.setChecked(o.separate_pdfs)
            folder = o.output_folder or self._default_folder()
            self.folder_edit.setText(folder)
            self.template_edit.setText(o.filename_template)
            self.start_spin.setValue(o.start_index)
            self._set_combo(self.overwrite_combo, o.overwrite)
        finally:
            self._loading_ui = False
        self._read_options()
        self._sync_visibility()

    def _default_folder(self):
        from PyQt5.QtCore import QStandardPaths
        folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) \
            or QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or os.path.expanduser('~')
        return os.path.join(folder, 'OpenStrand Exports')

    def _read_options(self):
        """The options as the widgets show them."""
        o = self.options
        o.format = self.format_combo.currentData()
        o.source = self.source_combo.currentData()
        o.area = self.area_combo.currentData()
        o.custom_rect = tuple(s.value() for s in self.rect_spins)
        o.padding = self.padding_spin.value()
        o.background = self.background_combo.currentData()
        o.include_shadows = self.shadows_check.isChecked()
        o.include_grid = self.grid_check.isChecked()
        o.include_names = self.names_check.isChecked()
        o.include_arrows = self.arrows_check.isChecked()
        o.include_hidden = self.hidden_check.isChecked()
        scale = self.scale_combo.currentData()
        if scale is None:
            o.size_mode = SIZE_CUSTOM
        else:
            o.size_mode = SIZE_SCALE
            o.scale = float(scale)
        o.custom_width = self.width_spin.value()
        o.custom_height = self.height_spin.value()
        o.keep_aspect = self.aspect_check.isChecked()
        o.write_dpi = self.dpi_check.isChecked()
        o.dpi = self.dpi_spin.value()
        o.svg_mode = self.svg_mode_combo.currentData()
        o.svg_include_centerlines = self.centerline_check.isChecked()
        o.paper = self.paper_combo.currentData()
        o.custom_paper_width = self.paper_w_spin.value()
        o.custom_paper_height = self.paper_h_spin.value()
        o.custom_paper_unit = self.paper_unit_combo.currentData()
        o.landscape = self.orientation_combo.currentData() == 'landscape'
        layout = self.layout_combo.currentData()
        if layout is not None:
            o.rows, o.columns = (int(v) for v in layout.split('x'))
        else:
            o.rows, o.columns = self.rows_spin.value(), self.cols_spin.value()
        o.margin_mm = self.margin_spin.value()
        o.spacing_h_mm = self.spacing_h_spin.value()
        o.spacing_v_mm = self.spacing_v_spin.value()
        o.cell_borders = self.borders_check.isChecked()
        o.page_numbers = self.page_numbers_check.isChecked()
        o.step_numbers = self.step_numbers_check.isChecked()
        o.title = self.title_edit.text()
        o.subtitle = self.subtitle_edit.text()
        o.author = self.author_edit.text()
        o.header_text = self.header_edit.text()
        o.footer_text = self.footer_edit.text()
        o.logo_path = self.logo_edit.text().strip()
        o.captions_from_tabs = self.captions_check.isChecked()
        o.font_family = self.font_combo.currentFont().family()
        o.font_size = self.font_size_spin.value()
        o.pdf_mode = self.pdf_mode_combo.currentData()
        o.raster_dpi = self.raster_dpi_combo.currentData() or 300
        o.separate_pdfs = self.separate_check.isChecked()
        o.output_folder = self.folder_edit.text().strip()
        o.filename_template = self.template_edit.text()
        o.start_index = self.start_spin.value()
        o.overwrite = self.overwrite_combo.currentData()
        o.clamp()
        return o

    def _sync_visibility(self):
        o = self.options
        self.png_box.setVisible(o.format == FORMAT_PNG)
        self.svg_box.setVisible(o.format == FORMAT_SVG)
        self.pdf_box.setVisible(o.format == FORMAT_PDF)
        self.custom_rect_widget.setVisible(o.area == AREA_CUSTOM)
        self.padding_spin.setEnabled(o.area in ('artwork', AREA_SHARED))
        self.color_button.setEnabled(o.background == BACKGROUND_CUSTOM)
        self.size_widget.setVisible(o.size_mode == SIZE_CUSTOM)
        self.aspect_check.setVisible(o.size_mode == SIZE_CUSTOM)
        self.dpi_spin.setEnabled(o.write_dpi)
        self.paper_custom_widget.setVisible(o.paper == 'custom')
        # 10 mm to 5 m, in the unit shown (so 4 x 6 in can be typed)
        low, high = (10.0, 5000.0) if o.custom_paper_unit == 'mm' else (0.4, 196.0)
        for spin in (self.paper_w_spin, self.paper_h_spin):
            if spin.minimum() != low:
                spin.blockSignals(True)
                spin.setRange(low, high)
                spin.blockSignals(False)
        self.orientation_combo.setEnabled(o.paper != 'artwork')
        self.grid_widget.setVisible(self.layout_combo.currentData() is None)
        self.raster_dpi_combo.setEnabled(o.pdf_mode == PDF_RASTER)
        files = o.source in (SOURCE_FILES,)
        self.add_files_button.setVisible(files)
        self.remove_button.setVisible(files)
        self.choose_folder_button.setVisible(o.source == SOURCE_FOLDER)
        self._paint_swatch(self.color_button, o.background_color if o.background == BACKGROUND_CUSTOM
                           else ('#ffffff' if o.background == 'white' else None))
        self._paint_swatch(self.text_color_button, o.text_color)

    # ---------------------------------------------------------- changes
    def _changed(self, *args):
        if self._loading_ui:
            return
        before = self.options.copy()
        self._read_options()
        self._sync_visibility()
        # a change of any option leaves the preset the settings came from
        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentIndex(0)
        self.preset_combo.blockSignals(False)
        self._update_preset_buttons()
        content = ('include_shadows', 'include_hidden', 'include_arrows', 'include_names')
        if any(getattr(before, k) != getattr(self.options, k) for k in content):
            self._preview_scene_key = None
        if before.captions_from_tabs != self.options.captions_from_tabs:
            self._fill_captions()
        self._schedule_preview()

    def _aspect_follow(self, which):
        if self._loading_ui or not self.aspect_check.isChecked():
            return
        world = self._current_world_rect()
        if world is None or world.isEmpty():
            return
        ratio = world.height() / world.width()
        self._loading_ui = True
        try:
            if which == 'w':
                self.height_spin.setValue(max(int(round(self.width_spin.value() * ratio)), 1))
            else:
                self.width_spin.setValue(max(int(round(self.height_spin.value() / ratio)), 1))
        finally:
            self._loading_ui = False
        self._changed()

    def _choose_background(self):
        color = QColorDialog.getColor(QColor(self.options.background_color), self, self.t('choose_color'),
                                      QColorDialog.ShowAlphaChannel)
        if color.isValid():
            self.options.background_color = color.name(QColor.HexArgb) if color.alpha() < 255 else color.name()
            self._sync_visibility()
            self._schedule_preview()

    def _choose_text_color(self):
        color = QColorDialog.getColor(QColor(self.options.text_color), self, self.t('text_color'))
        if color.isValid():
            self.options.text_color = color.name()
            self._sync_visibility()
            self._schedule_preview()

    def _choose_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, self.t('choose_logo'), '', self.t('images'))
        if path:
            self.logo_edit.setText(path)

    def _choose_output(self):
        folder = QFileDialog.getExistingDirectory(self, self.t('choose_output'), self.folder_edit.text())
        if folder:
            self.folder_edit.setText(folder)

    # ---------------------------------------------------------- presets
    def _preset_chosen(self, index):
        data = self.preset_combo.itemData(index)
        self._update_preset_buttons()
        if data is None:
            return
        kind, name = data
        captions = dict(self.options.captions)
        source, folder = self.options.source, self.options.output_folder
        if kind == 'builtin':
            changes = dict(builtin_presets())[name]
            new = apply_preset(self.options, changes)
        else:
            new = self.store.presets[name].copy()
        new.source, new.output_folder, new.captions = source, folder, captions
        self.options = new
        self._load_options(new)
        self._fill_presets(select=data)
        self._preview_scene_key = None
        self._schedule_preview()

    def _save_preset(self):
        name, ok = self._ask_name(self.t('save_preset'))
        if ok and name.strip():
            self.store.add_preset(name.strip(), self._read_options())
            self._fill_presets(select=('user', name.strip()))

    def _rename_preset(self):
        data = self.preset_combo.currentData()
        if not (isinstance(data, tuple) and data[0] == 'user'):
            return
        name, ok = self._ask_name(self.t('rename_preset'), data[1])
        if ok and name.strip() and self.store.rename_preset(data[1], name.strip()):
            self._fill_presets(select=('user', name.strip()))

    def _delete_preset(self):
        data = self.preset_combo.currentData()
        if not (isinstance(data, tuple) and data[0] == 'user'):
            return
        if self._ask_yes_no(self.t('delete_preset'), self.t('delete_preset_confirm', name=data[1])):
            self.store.delete_preset(data[1])
            self._fill_presets()

    def _app_text(self, key, fallback):
        from translations import translations
        return translations.get(self.language, translations['en']).get(key, fallback)

    def _ask_name(self, title, text=''):
        """The app's own name prompt (the one Rename Group opens): a small
        themed dialog with translated OK / Cancel, rather than QInputDialog,
        whose buttons ignore the theme on Windows. Returns (name, accepted)."""
        from dialog_lifetime import exec_and_free
        dialog = QDialog(self)
        dialog.setWindowTitle(title.rstrip('…. '))
        dialog.setModal(True)
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(self.t('preset_name')))
        field = QLineEdit(text)
        field.setMinimumWidth(260)
        field.selectAll()
        layout.addWidget(field)
        buttons = QHBoxLayout()
        ok_button = QPushButton(self._app_text('ok', 'OK'))
        cancel_button = QPushButton(self._app_text('cancel', 'Cancel'))
        buttons.addStretch()
        buttons.addWidget(ok_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)
        ok_button.setDefault(True)
        ok_button.clicked.connect(dialog.accept)
        cancel_button.clicked.connect(dialog.reject)
        field.returnPressed.connect(dialog.accept)
        accepted = exec_and_free(dialog) == QDialog.Accepted
        return field.text(), accepted

    def _message_box(self, title, text, icon):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(icon)
        return box

    @staticmethod
    def _add_button(box, text, role):
        """A button of a message box that shows its whole text: the theme's
        bold, padded buttons are otherwise cut ("Overwrite Al")."""
        button = box.addButton(text, role)
        button.setMinimumWidth(button.fontMetrics().horizontalAdvance(text) + 44)
        return button

    def _ask_yes_no(self, title, text):
        """A translated Yes / No question (as LayerPanel._ask_yes_no)."""
        from dialog_lifetime import exec_and_free
        box = self._message_box(title.rstrip('…. '), text, QMessageBox.Question)
        yes = self._add_button(box, self._app_text('yes', 'Yes'), QMessageBox.YesRole)
        no = self._add_button(box, self._app_text('no', 'No'), QMessageBox.NoRole)
        box.setDefaultButton(no)
        exec_and_free(box)
        return box.clickedButton() == yes

    # ------------------------------------------------------------ items
    def _tab_manager(self):
        return getattr(self.main_window, 'tab_manager', None)

    def _refresh_items(self, *args):
        if self._loading_ui:
            return
        self._read_options()
        self._sync_visibility()
        source = self.options.source
        items = []
        try:
            if source in (SOURCE_ACTIVE_TAB, SOURCE_ALL_TABS, SOURCE_SELECTED_TABS):
                manager = self._tab_manager()
                if manager is not None:
                    ids = [manager.active_tab_id] if source == SOURCE_ACTIVE_TAB else None
                    items = items_from_tabs(manager, ids)
                    if source == SOURCE_SELECTED_TABS:
                        for item in items:
                            item.included = item.tab_id == manager.active_tab_id
            elif source == SOURCE_FILES:
                items = items_from_files(self._file_paths)
            elif source == SOURCE_FOLDER:
                items = items_from_files(json_files_in(self._folder)) if self._folder else []
        except ProjectError as error:
            self._show_messages([str(error)], [])
        self.items = items
        # the designs were read again: what was measured of the old ones is void
        self._bounds = {}
        self._fill_list()
        self._fill_captions()
        self._bounds_invalidate()
        self._preview_index = 0
        self._preview_scene_key = None
        self._schedule_preview()

    def _fill_list(self):
        self.item_list.blockSignals(True)
        self.item_list.clear()
        for item in self.items:
            row = QListWidgetItem(item.title if item.ok else '%s — %s' % (item.title, self.t('item_error',
                                                                                                error=item.error)))
            row.setData(Qt.UserRole, item.key)
            flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled
            if item.ok:
                flags |= Qt.ItemIsUserCheckable
            row.setFlags(flags)
            row.setCheckState(Qt.Checked if item.included and item.ok else Qt.Unchecked)
            if not item.ok:
                row.setForeground(QColor('#C62828'))
            if item.source_path:
                row.setToolTip(item.source_path)
            self.item_list.addItem(row)
        self.item_list.blockSignals(False)

    def _items_from_list(self):
        by_key = {item.key: item for item in self.items}
        ordered = []
        for row in range(self.item_list.count()):
            entry = self.item_list.item(row)
            item = by_key.get(entry.data(Qt.UserRole))
            if item is not None:
                item.included = entry.checkState() == Qt.Checked and item.ok
                ordered.append(item)
        self.items = ordered

    def _list_changed(self, entry):
        self._items_from_list()
        self._fill_captions()
        self._bounds_invalidate()
        self._schedule_preview()

    def _list_reordered(self, *args):
        QTimer.singleShot(0, lambda: (self._items_from_list(), self._fill_captions(), self._schedule_preview()))

    def _list_row_selected(self, row):
        included = self.included_items()
        if 0 <= row < self.item_list.count():
            key = self.item_list.item(row).data(Qt.UserRole)
            for n, item in enumerate(included):
                if item.key == key:
                    if self.options.format == FORMAT_PDF:
                        self._preview_index = n // max(self.options.per_page(), 1)
                    else:
                        self._preview_index = n
                    self._schedule_preview()
                    break

    def _move_item(self, step):
        row = self.item_list.currentRow()
        target = row + step
        if row < 0 or not (0 <= target < self.item_list.count()):
            return
        entry = self.item_list.takeItem(row)
        self.item_list.insertItem(target, entry)
        self.item_list.setCurrentRow(target)
        self._items_from_list()
        self._fill_captions()
        self._schedule_preview()

    def _tick_all(self, on):
        self.item_list.blockSignals(True)
        for row in range(self.item_list.count()):
            entry = self.item_list.item(row)
            if entry.flags() & Qt.ItemIsUserCheckable:
                entry.setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.item_list.blockSignals(False)
        self._list_changed(None)

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, self.t('choose_files'), '', self.t('json_files'))
        if paths:
            known = set(self._file_paths)
            self._file_paths += [p for p in paths if p not in known]
            self._refresh_items()

    def _remove_items(self):
        rows = sorted({i.row() for i in self.item_list.selectedIndexes()}, reverse=True)
        keys = {self.item_list.item(r).data(Qt.UserRole) for r in rows}
        # by the item's own path (a file name may hold any character, '#' too)
        paths = {item.source_path for item in self.items if item.key in keys and item.source_path}
        self._file_paths = [p for p in self._file_paths if p not in paths]
        self._refresh_items()

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.t('choose_folder'), self._folder)
        if folder:
            self._folder = folder
            self._refresh_items()

    def set_files(self, paths):
        """Use these project files as the source (scripts and tests)."""
        self._file_paths = list(paths)
        self._set_combo(self.source_combo, SOURCE_FILES)
        self._refresh_items()

    def set_folder(self, folder):
        self._folder = folder
        self._set_combo(self.source_combo, SOURCE_FOLDER)
        self._refresh_items()

    def included_items(self):
        return [item for item in self.items if item.included and item.ok]

    # --------------------------------------------------------- captions
    def _fill_captions(self):
        self.caption_table.blockSignals(True)
        included = self.included_items()
        self.caption_table.setRowCount(len(included))
        for row, item in enumerate(included):
            step = QTableWidgetItem('%d  %s' % (row + 1, item.title))
            step.setFlags(Qt.ItemIsEnabled)
            text = self.options.captions.get(item.key)
            if text is None:
                text = item.title if self.options.captions_from_tabs else ''
            caption = QTableWidgetItem(text)
            caption.setData(Qt.UserRole, item.key)
            self.caption_table.setItem(row, 0, step)
            self.caption_table.setItem(row, 1, caption)
        self.caption_table.blockSignals(False)

    def _caption_edited(self, cell):
        if cell.column() != 1:
            return
        key = cell.data(Qt.UserRole)
        if key:
            self.options.captions[key] = cell.text()
            self._schedule_preview()

    # ----------------------------------------------------------- bounds
    def _content_key(self):
        o = self.options
        return (o.include_shadows, o.include_hidden, o.include_arrows, o.include_names)

    def _bounds_invalidate(self):
        self._measure_queue = []

    def _bounds_of(self, item):
        return self._bounds.get((item.key, self._content_key()))

    def _missing_bounds(self):
        return [i for i in self.included_items() if self._bounds_of(i) is None]

    def _measure_next(self):
        """Measure one design's bounds per turn of the event loop (shared
        bounds need them all), then draw the preview."""
        missing = self._missing_bounds()
        if not missing:
            self._schedule_preview()
            return
        item = missing[0]
        try:
            scene = self.preview_context.load(item, self.options)
            self._bounds[(item.key, self._content_key())] = artwork_bounds(scene, self.options)
        except ProjectError as error:
            item.error = str(error)
            item.included = False
        self._preview_scene_key = None
        done = len(self.included_items()) - len(self._missing_bounds())
        self.info_label.setText('%d / %d' % (done, len(self.included_items())))
        self._measure_timer.start(0)

    def _shared_bounds(self):
        return shared_bounds_of([self._bounds_of(i) for i in self.included_items()])

    def world_rect_for_item(self, item):
        own = self._bounds_of(item)
        shared = self._shared_bounds() if self.options.area == AREA_SHARED else None
        return world_rect_for(self.options, own_bounds=own, shared_bounds=shared, viewport_rect=self.viewport_rect)

    def _current_world_rect(self):
        included = self.included_items()
        if not included:
            return None
        item = included[min(self._preview_index, len(included) - 1)]
        if self._bounds_of(item) is None and self.options.area in ('artwork', AREA_SHARED):
            return None
        return self.world_rect_for_item(item)

    # ---------------------------------------------------------- preview
    def _schedule_preview(self):
        self._preview_timer.start(PREVIEW_DELAY_MS)

    def _step_preview(self, step):
        self._preview_index = max(0, min(self._preview_index + step, self._preview_count() - 1))
        self._schedule_preview()

    def _preview_count(self):
        n = len(self.included_items())
        if self.options.format == FORMAT_PDF:
            groups = pdf_groups(self.included_items(), self.options)
            per_page = max(self.options.per_page(), 1)
            return sum(max((len(g) + per_page - 1) // per_page, 1) for g in groups) if n else 0
        return n

    def _scene(self, item):
        key = (item.key, self._content_key())
        if self._preview_scene_key != key:
            self._preview_scene = self.preview_context.load(item, self.options)
            self._preview_scene_key = key
        return self._preview_scene

    def _update_preview(self):
        if self._job is not None:
            return
        included = self.included_items()
        count = self._preview_count()
        self.prev_button.setEnabled(self._preview_index > 0)
        self.next_button.setEnabled(self._preview_index < count - 1)
        self.position_label.setText(self.t('preview_of', n=min(self._preview_index + 1, count), total=count)
                                    if count else '')
        if not included:
            self.preview.set_image(None, message=self.t('preview_none'))
            self.info_label.setText('')
            self._show_messages(*self.validate())
            return
        if self.options.area in ('artwork', AREA_SHARED):
            needed = self._missing_bounds() if self.options.area == AREA_SHARED else \
                [i for i in [included[min(self._preview_index, len(included) - 1)]] if self._bounds_of(i) is None]
            if needed:
                if self.options.area == AREA_SHARED:
                    self._measure_timer.start(0)
                    return
                self._measure_one(needed[0])
        try:
            if self.options.format == FORMAT_PDF:
                self._preview_pdf(included)
            else:
                self._preview_picture(included)
        except ProjectError as error:
            self.preview.set_image(None, message=str(error))
        # after the drawing: the page just laid out says what does not fit
        self._show_messages(*self.validate())

    def _measure_one(self, item):
        try:
            scene = self._scene(item)
            self._bounds[(item.key, self._content_key())] = artwork_bounds(scene, self.options)
        except ProjectError as error:
            item.error = str(error)

    def _preview_picture(self, included):
        o = self.options
        self._preview_index = min(self._preview_index, len(included) - 1)
        item = included[self._preview_index]
        world = self.world_rect_for_item(item)
        if o.format == FORMAT_PNG:
            geometry = pixel_geometry(o, world)
        else:
            geometry = pixel_geometry(ExportSettings.from_dict(dict(o.to_dict(), size_mode='scale', scale=1.0)),
                                      world)
        factor = min(1.0, PREVIEW_MAX_SIDE / max(geometry.width, geometry.height))
        small = ExportGeometry(geometry.world_rect, max(int(round(geometry.width * factor)), 1),
                               max(int(round(geometry.height * factor)), 1))
        from .png_exporter import render_image
        scene = self._scene(item)
        image = render_image(scene, ExportSettings.from_dict(dict(o.to_dict(), write_dpi=False)), small)
        self.preview.set_image(image, image_scale=small.width / geometry.width)
        if o.format == FORMAT_PNG:
            size = self.t('dimensions_px', w=geometry.width, h=geometry.height)
        else:
            size = self.t('dimensions_px', w=geometry.width, h=geometry.height) + ' (viewBox)'
        self.info_label.setText('%s — %s — %s' % (item.title, size, self.t('files_count', n=len(included))))

    def _preview_pdf(self, included):
        from .pdf_exporter import Logo, art_aspect, layout_page, page_groups, preview_page_image
        o = self.options
        groups = pdf_groups(included, o)
        pages = []
        for group in groups:
            items = [included[i] for i in group]
            for n, indices in enumerate(page_groups(len(items), o)):
                pages.append((items, n, indices, len(page_groups(len(items), o))))
        self._preview_index = min(self._preview_index, len(pages) - 1)
        items, page_number, indices, total = pages[self._preview_index]
        # Measure before laying out: the page's own designs, and the first
        # one of the PDF (an artwork-sized page takes its shape from it).
        for i in sorted(set(indices) | {0}):
            if self._bounds_of(items[i]) is None and o.area == 'artwork':
                self._measure_one(items[i])
        rects = [self.world_rect_for_item(i) for i in items]
        step_offset = page_number * o.per_page()
        page = layout_page(o, page_number + 1, total, indices, items, step_offset, art_aspect(rects))

        def scene_for(i):
            try:
                return self._scene(items[i])
            except ProjectError:
                return None
        logo = Logo(o.logo_path) if o.logo_path and os.path.isfile(o.logo_path) else None
        width_px = min(PREVIEW_MAX_SIDE, 1000)
        image = preview_page_image(page, o, items, rects, scene_for, width_px, logo)
        self.preview.set_image(image, image_scale=1.0)
        self.info_label.setText('%s — %s' % (
            self.t('dimensions_mm', w='%.0f' % page.size_mm.width(), h='%.0f' % page.size_mm.height()),
            self.t('pages_count', n=len(pages), files=len(groups))))
        for warning in page.warnings:
            if isinstance(warning, tuple) and warning[0] == 'caption_too_long':
                self._caption_warnings = getattr(self, '_caption_warnings', set()) | {warning[1]}
            elif warning in ('cells_too_small', 'margins_too_large'):
                self._layout_tight = True
            elif warning == 'text_too_long':
                self._text_cut = True

    # -------------------------------------------------------- validation
    def validate(self):
        """(errors that stop the export, warnings)."""
        o = self.options
        errors, warnings = [], []
        if not self.included_items():
            errors.append(self.t('error_no_items'))
        if not o.output_folder:
            errors.append(self.t('error_no_folder'))
        if not o.filename_template.strip():
            errors.append(self.t('error_template'))
        if o.format == FORMAT_PNG:
            world = self._current_world_rect()
            if world is not None:
                geometry = pixel_geometry(o, world)
                if image_size_problem(geometry.width, geometry.height):
                    errors.append(self.t('error_too_large', w=geometry.width, h=geometry.height))
        if o.format == FORMAT_PDF and o.pdf_mode == PDF_RASTER:
            warnings.append(self.t('warn_pdf_raster'))
        for n in sorted(getattr(self, '_caption_warnings', ())):
            warnings.append(self.t('error_caption_long', n=n))
        self._caption_warnings = set()
        if o.format == FORMAT_PDF and getattr(self, '_layout_tight', False):
            warnings.append(self.t('warn_layout_tight'))
        self._layout_tight = False
        if o.format == FORMAT_PDF and getattr(self, '_text_cut', False):
            warnings.append(self.t('warn_text_cut'))
        self._text_cut = False
        return errors, warnings

    def _show_messages(self, errors, warnings):
        lines = errors + warnings
        self.message_label.setObjectName('exportError' if errors else 'exportWarning')
        self.message_label.setStyleSheet(self.message_label.styleSheet())
        self.message_label.style().unpolish(self.message_label)
        self.message_label.style().polish(self.message_label)
        self.message_label.setText('\n'.join(lines))
        self.message_label.setVisible(bool(lines))
        self.export_button.setEnabled(not errors and self._job is None)

    # ----------------------------------------------------------- export
    def start_export(self):
        self._read_options()
        errors, _warnings = self.validate()
        if errors:
            self._show_messages(errors, [])
            return None
        self.store.last = self.options.copy()
        self.store.save()
        context = ExportContext(self.base_settings, self.app_canvas)
        job = ExportJob(self.items, self.options, context, viewport_rect=self.viewport_rect,
                        ask_overwrite=self._ask_overwrite, parent=self)
        job.progress.connect(self._job_progress)
        job.finished.connect(self._job_finished)
        self._job = job
        self._set_running(True)
        job.start()
        self.progress.setRange(0, max(job.total, 1))
        self.progress.setValue(0)
        return job

    def _summary_warnings(self, summary):
        """What the finished export had to change in the files it wrote, said
        from the job's own record: the preview may not have shown that page,
        or may not have been drawn since the last change."""
        found = summary.warnings
        warnings = []
        if 'raster_image' in found or 'texture_kept' in found:
            warnings.append(self.t('warn_raster'))
        if 'text_too_long' in found:
            warnings.append(self.t('warn_text_cut'))
        if 'cells_too_small' in found or 'margins_too_large' in found:
            warnings.append(self.t('warn_layout_tight'))
        steps = sorted({w[1] for w in found if isinstance(w, tuple) and w[0] == 'caption_too_long'})
        for n in steps[:MAX_CAPTION_WARNINGS]:
            warnings.append(self.t('error_caption_long', n=n))
        return warnings

    def _set_running(self, running):
        self.export_button.setEnabled(not running)
        self.cancel_button.setText(self.t('cancel') if running else self.t('close'))
        for widget in (self.preset_combo, self.save_preset_button, self.format_combo, self.source_combo,
                       self.item_list):
            widget.setEnabled(not running)
        self.open_folder_button.setEnabled(False if running else bool(self.last_summary and
                                                                      self.last_summary.written))

    def _job_progress(self, done, total, title):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)
        self.status_label.setText(self.t('status_working', item=title, n=done, total=total))

    def _job_finished(self, summary):
        self._job = None
        self.last_summary = summary
        self._set_running(False)
        if summary.cancelled:
            text = self.t('status_cancelled', written=len(summary.written))
        else:
            text = self.t('status_done', written=len(summary.written), seconds='%.1f' % summary.seconds)
        extra = []
        if summary.skipped:
            extra.append(self.t('status_skipped', n=len(summary.skipped)))
        if summary.errors:
            extra.append(self.t('status_errors', n=len(summary.errors)))
        if extra:
            text += ' (' + ', '.join(extra) + ')'
        self.status_label.setText(text)
        self._show_messages([], self._summary_warnings(summary))
        if summary.errors and self.isVisible():
            from dialog_lifetime import exec_and_free
            box = self._message_box(self.t('errors_title'), '\n'.join('%s: %s' % e for e in summary.errors[:30]),
                                    QMessageBox.Warning)
            self._add_button(box, self._app_text('ok', 'OK'), QMessageBox.AcceptRole)
            exec_and_free(box)

    def _ask_overwrite(self, path):
        box = self._message_box(self.t('overwrite_title'),
                                self.t('overwrite_question', name=os.path.basename(path)), QMessageBox.Question)
        buttons = {}
        for key, answer, role in (('overwrite_yes', 'replace', QMessageBox.AcceptRole),
                                  ('overwrite_yes_all', 'replace_all', QMessageBox.AcceptRole),
                                  ('overwrite_rename_one', 'rename', QMessageBox.AcceptRole),
                                  ('overwrite_no', 'skip', QMessageBox.RejectRole),
                                  ('overwrite_no_all', 'skip_all', QMessageBox.RejectRole),
                                  ('cancel', 'cancel', QMessageBox.DestructiveRole)):
            buttons[self._add_button(box, self.t(key), role)] = answer
        box.exec_()
        answer = buttons.get(box.clickedButton(), 'skip')
        box.deleteLater()
        return answer

    def _cancel_or_close(self):
        if self._job is not None:
            self._job.cancel()
            return
        self.reject()

    def _open_folder(self):
        folder = self.options.output_folder
        if folder and os.path.isdir(folder):
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def closeEvent(self, event):
        if self._job is not None:
            self._job.cancel()
            event.ignore()
            return
        self._save_last()
        super().closeEvent(event)

    def reject(self):
        if self._job is not None:
            self._job.cancel()
            return
        self._save_last()
        super().reject()

    def _save_last(self):
        self._read_options()
        self.store.last = self.options.copy()
        self.store.save()

    def done(self, result):
        self.preview_context.close()
        super().done(result)
