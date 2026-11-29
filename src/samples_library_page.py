"""The Samples page of the settings dialog: the whole sample library.

Crafts down the left, the designs of the chosen craft as pictures in the
middle, the selected design on the right with its Open buttons. A search
across every name of every design replaces the craft while it has text.

The library is src/samples/library/ (built by scripts/build_samples_library.py):
index.json lists the shelves and the designs; each design is a gzipped project
with a thumbnail, and a tutorial has one project per step. The app's own
samples (src/samples/*.json) are the first shelf.

The page only picks; SettingsDialog opens what was picked (see
SettingsDialog.open_samples): always in a new tab, so the work on the canvas
stays as it is.
"""
import atexit
import gzip
import json
import os
import re
import shutil
import tempfile
import unicodedata

from PyQt5.QtCore import Qt, QSize, pyqtSignal, QRectF
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPixmap
from PyQt5.QtWidgets import (QAbstractItemView, QButtonGroup, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QListView, QListWidget, QListWidgetItem, QPushButton,
                             QSizePolicy, QSlider, QVBoxLayout, QWidget)

from shrinkable_dialog import scroll_area

ICON = 96            # the picture on a card
DETAIL = 160         # the picture in the detail panel
MXN_PREVIEW = 92
TILE = QColor('#fbfbf9')        # the light canvas every design is drawn on, in both themes
TILE_LINE = QColor('#d8d8d4')

ENGLISH = {
    'samples_search_placeholder': 'Search all {count} designs, e.g. “mystic knot”',
    'samples_found': '{count} found',
    'samples_no_match': 'No design is called “{text}”. Try another name, or clear the search.',
    'samples_also': 'Also called: {names}',
    'samples_steps_count': '{count} steps',
    'samples_open': 'Open',
    'samples_open_steps': 'Open the {count} steps',
    'samples_open_hint': 'Opens in a new tab. Your current work stays as it is.',
    'samples_steps_hint': 'Each step opens in its own tab, starting at step 1.',
    'samples_select_hint': 'Select a design to see it here.',
    'samples_in_app': 'Ships with the app',
    'samples_mxn_title': 'MxN stitch builder',
    'samples_mxn_left': 'Left hand',
    'samples_mxn_right': 'Right hand',
    'samples_mxn_loose': 'Loose',
    'samples_mxn_stretched': 'Stretched',
    'samples_mxn_open': 'Open {m}×{n}',
    'samples_mxn_tab': 'Stitch {m}×{n}',
    'samples_step_tab': '{title} · step {number}/{count}',
    'samples_missing': 'The sample library is missing. Reinstall the app to get it back.',
    'samples_shelf_starters': 'App samples',
    'samples_shelf_chinese': 'Chinese knotting',
    'samples_shelf_macrame': 'Macramé',
    'samples_shelf_knots': 'Knots',
    'samples_shelf_boondoggle': 'Boondoggle',
    'samples_shelf_yarn': 'Knitting & crochet',
    'samples_shelf_theory': 'Knot table',
    'samples_shelf_links': 'Links',
    'samples_shelf_turks': "Turk's heads",
}

ID_ROLE = Qt.UserRole
SHELF_ROLE = Qt.UserRole + 1


def words(text):
    """Lower-case words without accents or apostrophes: "Turk's Macramé" -> turks, macrame."""
    plain = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode()
    return re.findall(r'[a-z0-9]+', plain.lower().replace("'", ''))


def samples_folder():
    """src/samples, or where the installers put it."""
    import sys
    if getattr(sys, 'frozen', False):
        if sys.platform.startswith('darwin'):
            base = os.path.join(os.path.dirname(sys.executable), '..', 'Resources')
        else:
            base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, 'samples')


class Library:
    """index.json, with every path made absolute."""

    def __init__(self, folder=None):
        self.samples = folder or samples_folder()
        self.root = os.path.join(self.samples, 'library')
        self.shelves, self.items, self.mxn = [], [], None
        try:
            with open(os.path.join(self.root, 'index.json'), encoding='utf-8') as f:
                index = json.load(f)
        except (OSError, ValueError):
            return
        self.shelves = [s['key'] for s in index.get('shelves', [])]
        for item in index.get('items', []):
            item = dict(item)
            if item['shelf'] == 'starters':
                item['path'] = os.path.join(self.samples, item['file'])
            else:
                item['path'] = os.path.join(self.root, item['file'])
            item['steps'] = [dict(step, path=os.path.join(self.root, step['file'])) for step in item.get('steps', [])]
            item['thumb_path'] = os.path.join(self.root, item['thumb'])
            self.items.append(item)
        self.mxn = index.get('mxn')
        self.by_id = {item['id']: item for item in self.items}

    def shelf(self, key):
        return [item for item in self.items if item['shelf'] == key]

    def mxn_paths(self, m, n, hand, stretched):
        if not self.mxn:
            return None, None
        names = dict(hand=hand, kind='stretched' if stretched else 'starting', m=m, n=n)
        return (os.path.join(self.root, self.mxn['file'].format(**names)),
                os.path.join(self.root, self.mxn['thumb'].format(**names)))

    def search(self, text, title_of):
        """Designs whose names hold every word asked, best first: the title, then the
        other names, then the description and craft."""
        asked = words(text)
        if not asked:
            return []
        found = []
        for position, item in enumerate(self.items):
            groups = (words(title_of(item)) + words(item['title']),
                      [w for name in item.get('also', []) for w in words(name)],
                      words(item.get('about', '')) + words(item['shelf']))
            score = 0
            for word in asked:
                weight = next((w for w, group in zip((4, 3, 1), groups)
                               if any(x.startswith(word) or (len(word) > 3 and word in x) for x in group)), 0)
                if not weight:
                    break
                score += weight
            else:
                # The whole of a name, as asked, comes first: "clove hitch" is the double
                # half hitch before the diagonal clove hitch.
                names = [words(title_of(item)), words(item['title'])] + [words(a) for a in item.get('also', [])]
                score += 20 * (asked in names)
                found.append((-score, position, item))
        return [item for _, _, item in sorted(found, key=lambda f: f[:2])]


_UNPACKED = []


def local_copy(path):
    """A project file the app's loader can open: the file itself, or for a gzipped
    library file (.json.gz) an unpacked copy in a temporary folder that goes when the
    app closes. None when it cannot be read."""
    if not path or not os.path.isfile(path):
        return None
    if not path.endswith('.gz'):
        return path
    if not _UNPACKED:
        _UNPACKED.append(tempfile.mkdtemp(prefix='openstrand_samples_'))
        atexit.register(shutil.rmtree, _UNPACKED[0], True)
    try:
        with gzip.open(path, 'rb') as source:
            data = source.read()
        handle, target = tempfile.mkstemp(suffix='.json', dir=_UNPACKED[0])
        with os.fdopen(handle, 'wb') as out:
            out.write(data)
        return target
    except (OSError, EOFError):
        return None


def tile_pixmap(path, size, ratio=1.0):
    """The design's picture on a light rounded tile: the same in light and dark themes."""
    side = int(size * ratio)
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    outline = QPainterPath()
    outline.addRoundedRect(QRectF(0.5, 0.5, side - 1, side - 1), 5 * ratio, 5 * ratio)
    painter.fillPath(outline, TILE)
    painter.setPen(TILE_LINE)
    painter.drawPath(outline)
    picture = QPixmap(path) if path and os.path.exists(path) else QPixmap()
    if not picture.isNull():
        inner = int(side * 0.9)
        picture = picture.scaled(inner, inner, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap((side - picture.width()) // 2, (side - picture.height()) // 2, picture)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


class MxnBuilder(QFrame):
    """M and N from 1 to 8, the hand and loose or stretched: one of the 256 stitches."""
    open_requested = pyqtSignal(str, str)  # path, tab title

    def __init__(self, library, tr, parent=None):
        super().__init__(parent)
        self.library, self.tr = library, tr
        self.setObjectName('samplesMxn')
        self.hand, self.stretched = 'lh', False

        self.preview = QLabel()
        self.preview.setFixedSize(MXN_PREVIEW, MXN_PREVIEW)
        self.title = QLabel()
        bold = QFont(self.title.font())
        bold.setBold(True)
        self.title.setFont(bold)

        self.sliders = {}
        sizes = QHBoxLayout()
        for key in ('m', 'n'):
            label = QLabel(key.upper())
            slider = QSlider(Qt.Horizontal)
            slider.setRange(1, 8)
            slider.setValue(2)
            slider.setPageStep(1)
            slider.setFixedWidth(64)
            value = QLabel('2')
            value.setMinimumWidth(12)
            slider.valueChanged.connect(lambda v, value=value: (value.setText(str(v)), self.refresh()))
            self.sliders[key] = slider
            sizes.addWidget(label)
            sizes.addWidget(slider)
            sizes.addWidget(value)
            sizes.addSpacing(8)
        sizes.addStretch()

        self.hand_buttons = self._toggle(('lh', 'rh'), self._set_hand)
        self.kind_buttons = self._toggle((False, True), self._set_stretched)
        self.open_button = QPushButton()
        self.open_button.setObjectName('samplesPrimary')
        self.open_button.setFixedHeight(32)
        self.open_button.clicked.connect(self._open)
        controls = QVBoxLayout()
        controls.setSpacing(5)
        controls.addWidget(self.title)
        controls.addLayout(sizes)
        for group in (self.hand_buttons, self.kind_buttons):
            row = QHBoxLayout()
            row.setSpacing(0)
            for button in group.buttons():
                row.addWidget(button)
            row.addStretch()
            controls.addLayout(row)
        controls.addWidget(self.open_button, 0, Qt.AlignLeft)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self.preview, 0, Qt.AlignTop)
        layout.addLayout(controls, 1)
        self.retranslate()

    def _toggle(self, values, handler):
        group = QButtonGroup(self)
        group.setExclusive(True)
        for index, value in enumerate(values):
            button = QPushButton(self)  # a parent keeps it: the group does not own its buttons
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.setObjectName('samplesToggle')
            button.setFixedHeight(26)
            button.clicked.connect(lambda _=False, value=value: handler(value))
            group.addButton(button, index)
        return group

    def _set_hand(self, hand):
        self.hand = hand
        self.refresh()

    def _set_stretched(self, stretched):
        self.stretched = stretched
        self.refresh()

    def chosen(self):
        return self.sliders['m'].value(), self.sliders['n'].value()

    def refresh(self):
        m, n = self.chosen()
        _, thumb = self.library.mxn_paths(m, n, self.hand, self.stretched)
        self.preview.setPixmap(tile_pixmap(thumb, MXN_PREVIEW, self.devicePixelRatioF()))
        self.open_button.setText(self.tr('samples_mxn_open').format(m=m, n=n))

    def retranslate(self):
        self.title.setText(self.tr('samples_mxn_title'))
        for button, key in zip(self.hand_buttons.buttons(), ('samples_mxn_left', 'samples_mxn_right')):
            button.setText(self.tr(key))
        for button, key in zip(self.kind_buttons.buttons(), ('samples_mxn_loose', 'samples_mxn_stretched')):
            button.setText(self.tr(key))
        self.refresh()

    def _open(self):
        m, n = self.chosen()
        path, _ = self.library.mxn_paths(m, n, self.hand, self.stretched)
        self.open_requested.emit(path, self.tr('samples_mxn_tab').format(m=m, n=n))


class SamplesLibraryPage(QWidget):
    """The Samples page. Emits open_requested([(path, tab title), ...]): one design, or
    every step of a tutorial in order."""
    open_requested = pyqtSignal(list)

    def __init__(self, translations_of, parent=None, folder=None):
        """translations_of() gives the dialog's current translation dict."""
        super().__init__(parent)
        self.translations_of = translations_of
        self.library = Library(folder)
        self.shelf_key = self.library.shelves[0] if self.library.shelves else None
        self.selected = None
        self._icons = {}

        self.search = QLineEdit()
        self.search.setObjectName('samplesSearch')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.fill_grid)
        self.search.returnPressed.connect(self.open_selected)
        self.count = QLabel()
        self.count.setObjectName('samplesMuted')
        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.count)

        self.crafts = QListWidget()
        self.crafts.setObjectName('samplesCrafts')
        self.crafts.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.crafts.currentRowChanged.connect(self._craft_chosen)

        self.mxn = MxnBuilder(self.library, self.tr)
        self.mxn.open_requested.connect(lambda path, title: self.open_requested.emit([(path, title)]))
        self.grid = QListWidget()
        self.grid.setObjectName('samplesGrid')
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setMovement(QListView.Static)
        self.grid.setWrapping(True)
        self.grid.setWordWrap(True)
        self.grid.setIconSize(QSize(ICON, ICON))
        self.grid.setGridSize(QSize(ICON + 18, ICON + 44))
        self.grid.setSpacing(2)
        self.grid.setSelectionMode(QAbstractItemView.SingleSelection)
        self.grid.setTextElideMode(Qt.ElideNone)
        self.grid.currentItemChanged.connect(self._design_chosen)
        self.grid.itemActivated.connect(lambda _: self.open_selected())  # double-click and Enter
        self.empty = QLabel()
        self.empty.setObjectName('samplesMuted')
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        middle = QVBoxLayout()
        middle.setContentsMargins(0, 0, 0, 0)
        middle.addWidget(self.mxn)
        middle.addWidget(self.grid, 1)
        middle.addWidget(self.empty, 1)

        self.detail = self._build_detail()

        body = QHBoxLayout()
        body.addWidget(self.crafts)
        body.addLayout(middle, 1)
        body.addWidget(self.detail)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addLayout(body, 1)
        self.setMinimumHeight(440)

        self.retranslate()

    # The page fills the dialog and scrolls inside itself (the grid, the detail
    # text): it never asks the settings scroll area for the height of its content.
    def sizeHint(self):
        return QSize(760, 520)

    def hasHeightForWidth(self):
        return False

    # ----------------------------------------------------------- building
    def _build_detail(self):
        panel = QWidget()
        panel.setObjectName('samplesDetail')
        self.picture = QLabel()
        self.picture.setFixedSize(DETAIL, DETAIL)
        self.name = QLabel()
        self.name.setWordWrap(True)
        font = QFont(self.name.font())
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.15)
        self.name.setFont(font)
        self.meta = QLabel()
        self.meta.setObjectName('samplesMuted')
        self.also = QLabel()
        self.also.setObjectName('samplesMuted')
        self.about = QLabel()
        self.step_list = QLabel()
        self.step_list.setObjectName('samplesMuted')
        for label in (self.meta, self.also, self.about, self.step_list):
            label.setWordWrap(True)
            label.setTextFormat(Qt.PlainText)
        self.open_button = QPushButton()
        self.open_button.setObjectName('samplesPrimary')
        self.open_button.clicked.connect(self.open_selected)
        self.steps_button = QPushButton()
        for button in (self.open_button, self.steps_button):
            button.setFixedHeight(34)
        self.steps_button.clicked.connect(self.open_steps)
        self.hint = QLabel()
        self.hint.setObjectName('samplesMuted')
        self.hint.setWordWrap(True)

        text = QWidget()
        column = QVBoxLayout(text)
        column.setContentsMargins(0, 0, 4, 0)
        column.setSpacing(6)
        column.addWidget(self.picture, 0, Qt.AlignHCenter)
        for widget in (self.name, self.meta, self.also, self.about, self.step_list):
            column.addWidget(widget)
        column.addStretch()
        scroller = scroll_area(panel, Qt.ScrollBarAlwaysOff)
        scroller.setWidget(text)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 0, 0, 0)
        layout.addWidget(scroller, 1)
        layout.addWidget(self.open_button)
        layout.addWidget(self.steps_button)
        layout.addWidget(self.hint)
        panel.setFixedWidth(DETAIL + 34)
        return panel

    # ------------------------------------------------------------ texts
    def tr(self, key):
        found = self.translations_of() or {}
        return found.get(key) or ENGLISH.get(key, key)

    def title_of(self, item):
        key = item.get('title_key')
        return self.tr(key) if key and key in (self.translations_of() or {}) else item['title']

    def retranslate(self):
        self.search.setPlaceholderText(self.tr('samples_search_placeholder').format(count=len(self.library.items)))
        current = self.shelf_key
        self.crafts.blockSignals(True)
        self.crafts.clear()
        bold = QFont(self.crafts.font())
        bold.setBold(True)
        widest = 0
        for key in self.library.shelves:
            text = '%s  (%d)' % (self.tr('samples_shelf_' + key), len(self.library.shelf(key)))
            entry = QListWidgetItem(text)
            entry.setData(SHELF_ROLE, key)
            self.crafts.addItem(entry)
            widest = max(widest, QFontMetrics(bold).horizontalAdvance(text))
        # As wide as the longest craft in this language, never cut off
        self.crafts.setFixedWidth(max(150, widest + 30))
        if current in self.library.shelves:
            self.crafts.setCurrentRow(self.library.shelves.index(current))
        self.crafts.blockSignals(False)
        self.mxn.retranslate()
        self.fill_grid()

    # ------------------------------------------------------------ filling
    def icon(self, item):
        if item['id'] not in self._icons:
            self._icons[item['id']] = QIcon(tile_pixmap(item['thumb_path'], ICON, self.devicePixelRatioF()))
        return self._icons[item['id']]

    def _craft_chosen(self, row):
        if 0 <= row < len(self.library.shelves):
            self.shelf_key = self.library.shelves[row]
            if self.search.text():
                self.search.clear()  # fills the grid
            else:
                self.fill_grid()

    def fill_grid(self, *_):
        text = self.search.text().strip()
        if not self.library.items:
            items = []
        elif text:
            items = self.library.search(text, self.title_of)
        else:
            items = self.library.shelf(self.shelf_key)
        self.crafts.setEnabled(bool(self.library.items))
        # While searching no craft is picked: the results come from every craft.
        self.crafts.blockSignals(True)
        if text:
            self.crafts.clearSelection()
            self.crafts.setCurrentRow(-1)
        elif self.shelf_key in self.library.shelves:
            self.crafts.setCurrentRow(self.library.shelves.index(self.shelf_key))
        self.crafts.blockSignals(False)
        self.mxn.setVisible(not text and self.shelf_key == 'boondoggle' and bool(self.library.mxn))
        self.count.setText(self.tr('samples_found').format(count=len(items)) if text else '')

        keep = self.selected['id'] if self.selected else None
        self.grid.blockSignals(True)
        self.grid.clear()
        current = None
        for item in items:
            entry = QListWidgetItem(self.icon(item), self.title_of(item))
            entry.setData(ID_ROLE, item['id'])
            entry.setToolTip(self.title_of(item))
            entry.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            self.grid.addItem(entry)
            if item['id'] == keep:
                current = entry
        if current is None and self.grid.count():
            current = self.grid.item(0)
        if current is not None:
            self.grid.setCurrentItem(current)
        self.grid.blockSignals(False)

        if not self.library.items:
            self.empty.setText(self.tr('samples_missing'))
        else:
            self.empty.setText(self.tr('samples_no_match').format(text=text))
        self.grid.setVisible(bool(items))
        self.empty.setVisible(not items)
        self._design_chosen(current)

    def _design_chosen(self, entry, *_):
        self.selected = self.library.by_id.get(entry.data(ID_ROLE)) if entry is not None else None
        self.show_detail(self.selected)

    def show_detail(self, item):
        filled = item is not None
        for widget in (self.picture, self.name, self.meta, self.open_button):
            widget.setVisible(filled)
        if not filled:
            for label in (self.also, self.about, self.step_list):
                label.setVisible(False)
            self.steps_button.setVisible(False)
            self.hint.setText(self.tr('samples_select_hint'))
            return
        self.picture.setPixmap(tile_pixmap(item['thumb_path'], DETAIL, self.devicePixelRatioF()))
        self.name.setText(self.title_of(item))
        meta = self.tr('samples_shelf_' + item['shelf'])
        if item['shelf'] == 'starters':
            meta = self.tr('samples_in_app')
        elif item['steps']:
            meta += ' · ' + self.tr('samples_steps_count').format(count=len(item['steps']))
        self.meta.setText(meta)
        also = item.get('also') or []
        self.also.setText(self.tr('samples_also').format(names=', '.join(also[:5])) if also else '')
        self.also.setVisible(bool(also))
        self.about.setText(item.get('about') or '')
        self.about.setVisible(bool(item.get('about')))
        steps = item['steps']
        self.step_list.setText('\n'.join('%d. %s' % (n, s['caption']) for n, s in enumerate(steps, 1)))
        self.step_list.setVisible(bool(steps))
        self.open_button.setText(self.tr('samples_open'))
        self.steps_button.setVisible(bool(steps))
        if steps:
            self.steps_button.setText(self.tr('samples_open_steps').format(count=len(steps)))
        hint = self.tr('samples_open_hint')
        if steps:
            hint += ' ' + self.tr('samples_steps_hint')
        self.hint.setText(hint)

    # ------------------------------------------------------------- opening
    def open_selected(self):
        item = self.selected
        if item is not None:
            self.open_requested.emit([(item['path'], self.title_of(item))])

    def open_steps(self):
        item = self.selected
        if item is None or not item['steps']:
            return
        count, title = len(item['steps']), self.title_of(item)
        self.open_requested.emit([
            (step['path'], self.tr('samples_step_tab').format(title=title, number=number, count=count))
            for number, step in enumerate(item['steps'], start=1)])

    # --------------------------------------------------------------- theme
    def apply_theme(self, theme):
        dark = theme == 'dark'
        accent = '#2f7fc4'
        muted = '#a9a9a9' if dark else '#666666'
        frame = '#505050' if dark else '#c9c9c9'
        field = '#3D3D3D' if dark else '#ffffff'
        hover = 'rgba(47,127,196,0.16)'
        toggle = '#3d3d3d' if dark else '#ececec'
        self.setStyleSheet(f"""
            QLabel#samplesMuted {{ color: {muted}; }}
            QLineEdit#samplesSearch {{ background: {field}; border: 1px solid {frame}; border-radius: 4px;
                padding: 5px 8px; color: {'white' if dark else 'black'}; }}
            QLineEdit#samplesSearch:focus {{ border-color: {accent}; }}
            QListWidget#samplesCrafts::item {{ padding: 5px 8px; border-radius: 3px; }}
            QListWidget#samplesCrafts::item:selected {{ background: {accent}; color: white; }}
            QListWidget#samplesGrid {{ padding: 4px; }}
            QListWidget#samplesGrid::item {{ padding: 2px; border: 1px solid transparent; border-radius: 5px; }}
            QListWidget#samplesGrid::item:hover {{ background: {hover}; }}
            QListWidget#samplesGrid::item:selected {{ background: rgba(47,127,196,0.22); border: 1px solid {accent};
                color: {'white' if dark else 'black'}; }}
            QFrame#samplesMxn {{ border: 1px dashed {frame}; border-radius: 6px; background: {field}; }}
            QFrame#samplesMxn QLabel {{ background: transparent; border: none; }}
            QPushButton#samplesPrimary {{ background: {accent}; color: white; border: 1px solid {accent};
                border-radius: 4px; padding: 6px 12px; font-weight: bold; min-width: 0px; }}
            QPushButton#samplesPrimary:hover {{ background: #3a8fd6; }}
            QPushButton#samplesPrimary:pressed {{ background: #276ba6; }}
            QPushButton#samplesToggle {{ background: {toggle}; border: 1px solid {frame}; border-radius: 0px;
                padding: 2px 8px; min-width: 0px; min-height: 0px; }}
            QPushButton#samplesToggle:checked {{ background: {accent}; border-color: {accent}; color: white; }}
        """)
