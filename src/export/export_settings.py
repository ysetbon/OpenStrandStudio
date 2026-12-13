"""Advanced Export settings: one plain dataclass, presets and their file.

Everything the export dialog can set lives in ``ExportSettings``. It turns
into JSON and back (unknown keys are ignored, missing keys keep their
defaults), so a preset written by a later version still opens.

The settings are kept in ``export_settings.json`` next to the app's
``user_settings.txt``. That file holds only the export dialog's last
settings and the user's own presets: nothing in user_settings.txt is read
or written here.
"""

import copy
import json
import math
import os
import sys
import tempfile
from dataclasses import asdict, dataclass, field, fields

FORMAT_PNG = 'png'
FORMAT_SVG = 'svg'
FORMAT_PDF = 'pdf'
FORMATS = (FORMAT_PNG, FORMAT_SVG, FORMAT_PDF)

SOURCE_ACTIVE_TAB = 'active_tab'
SOURCE_ALL_TABS = 'all_tabs'
SOURCE_SELECTED_TABS = 'selected_tabs'
SOURCE_FILES = 'files'
SOURCE_FOLDER = 'folder'
SOURCES = (SOURCE_ACTIVE_TAB, SOURCE_ALL_TABS, SOURCE_SELECTED_TABS, SOURCE_FILES, SOURCE_FOLDER)

AREA_VIEWPORT = 'viewport'
AREA_ARTWORK = 'artwork'
AREA_SHARED = 'shared'
AREA_CUSTOM = 'custom'
AREAS = (AREA_VIEWPORT, AREA_ARTWORK, AREA_SHARED, AREA_CUSTOM)

BACKGROUND_TRANSPARENT = 'transparent'
BACKGROUND_WHITE = 'white'
BACKGROUND_CUSTOM = 'custom'
BACKGROUNDS = (BACKGROUND_TRANSPARENT, BACKGROUND_WHITE, BACKGROUND_CUSTOM)

SIZE_SCALE = 'scale'
SIZE_CUSTOM = 'custom'

OVERWRITE_ASK = 'ask'
OVERWRITE_SKIP = 'skip'
OVERWRITE_RENAME = 'rename'
OVERWRITE_REPLACE = 'replace'
OVERWRITE_POLICIES = (OVERWRITE_ASK, OVERWRITE_SKIP, OVERWRITE_RENAME, OVERWRITE_REPLACE)

SVG_EDITABLE = 'editable'
SVG_COMPATIBLE = 'compatible'

PAPER_A4 = 'a4'
PAPER_A3 = 'a3'
PAPER_LETTER = 'letter'
PAPER_CUSTOM = 'custom'
PAPER_ARTWORK = 'artwork'
PAPERS = (PAPER_A4, PAPER_A3, PAPER_LETTER, PAPER_CUSTOM, PAPER_ARTWORK)
# Paper sizes in millimetres, portrait.
PAPER_SIZES_MM = {PAPER_A4: (210.0, 297.0), PAPER_A3: (297.0, 420.0), PAPER_LETTER: (215.9, 279.4)}

LAYOUTS = ((1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (3, 2), (3, 3), (4, 4))

PDF_VECTOR = 'vector'
PDF_RASTER = 'raster'
PDF_DPIS = (150, 300, 600)

MM_PER_INCH = 25.4


def _finite(value):
    """A real number (JSON also reads NaN and Infinity, and 1e400 as inf)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


@dataclass
class ExportSettings:
    """Every option of the Advanced Export dialog (see docs/advanced_export.md)."""
    format: str = FORMAT_PNG
    source: str = SOURCE_ACTIVE_TAB

    # Shared options
    area: str = AREA_ARTWORK
    custom_rect: tuple = (0.0, 0.0, 800.0, 600.0)  # world x, y, width, height
    padding: float = 20.0                          # world units, round the artwork
    background: str = BACKGROUND_TRANSPARENT
    background_color: str = '#ffffff'
    include_shadows: bool = True
    include_grid: bool = False
    include_names: bool = False
    include_arrows: bool = True
    include_hidden: bool = False                   # draw normally hidden layers too

    # PNG
    size_mode: str = SIZE_SCALE
    scale: float = 4.0
    custom_width: int = 2000
    custom_height: int = 2000
    keep_aspect: bool = True
    write_dpi: bool = False
    dpi: int = 300

    # Files
    filename_template: str = '{project}_{index:03d}'
    start_index: int = 1
    overwrite: str = OVERWRITE_ASK
    output_folder: str = ''
    output_file: str = ''                          # PDF combined output / single file

    # SVG
    svg_mode: str = SVG_EDITABLE
    svg_include_centerlines: bool = True

    # PDF
    paper: str = PAPER_A4
    custom_paper_width: float = 210.0
    custom_paper_height: float = 297.0
    custom_paper_unit: str = 'mm'                  # 'mm' or 'in'
    landscape: bool = False
    rows: int = 1
    columns: int = 1
    margin_mm: float = 15.0
    spacing_h_mm: float = 8.0
    spacing_v_mm: float = 8.0
    cell_borders: bool = False
    page_numbers: bool = True
    step_numbers: bool = True
    title: str = ''
    subtitle: str = ''
    author: str = ''
    header_text: str = ''
    footer_text: str = ''
    logo_path: str = ''
    captions_from_tabs: bool = True
    font_family: str = ''
    font_size: float = 10.0
    text_color: str = '#000000'
    pdf_mode: str = PDF_VECTOR
    raster_dpi: int = 300
    separate_pdfs: bool = False
    captions: dict = field(default_factory=dict)   # item key -> caption text

    def copy(self):
        return copy.deepcopy(self)

    def to_dict(self):
        data = asdict(self)
        data['custom_rect'] = list(self.custom_rect)
        return data

    @classmethod
    def from_dict(cls, data):
        """Settings from JSON: unknown keys are dropped, values of the wrong
        type keep the default."""
        settings = cls()
        if not isinstance(data, dict):
            return settings
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            default = getattr(settings, f.name)
            try:
                if isinstance(default, bool):
                    if isinstance(value, bool):
                        setattr(settings, f.name, value)
                elif isinstance(default, int):
                    if _finite(value):
                        setattr(settings, f.name, int(value))
                elif isinstance(default, float):
                    if _finite(value):
                        setattr(settings, f.name, float(value))
                elif isinstance(default, str):
                    if isinstance(value, str):
                        setattr(settings, f.name, value)
                elif isinstance(default, tuple):
                    if isinstance(value, (list, tuple)) and len(value) == len(default) \
                            and all(_finite(v) for v in value):
                        setattr(settings, f.name, tuple(float(v) for v in value))
                elif isinstance(default, dict):
                    if isinstance(value, dict):
                        setattr(settings, f.name, {str(k): str(v) for k, v in value.items()})
            except (TypeError, ValueError, OverflowError):
                pass
        settings.clamp()
        return settings

    def clamp(self):
        """Keep every value inside what the exporters accept."""
        if self.format not in FORMATS:
            self.format = FORMAT_PNG
        if self.source not in SOURCES:
            self.source = SOURCE_ACTIVE_TAB
        if self.area not in AREAS:
            self.area = AREA_ARTWORK
        if self.background not in BACKGROUNDS:
            self.background = BACKGROUND_TRANSPARENT
        if self.overwrite not in OVERWRITE_POLICIES:
            self.overwrite = OVERWRITE_ASK
        if self.svg_mode not in (SVG_EDITABLE, SVG_COMPATIBLE):
            self.svg_mode = SVG_EDITABLE
        if self.paper not in PAPERS:
            self.paper = PAPER_A4
        if self.pdf_mode not in (PDF_VECTOR, PDF_RASTER):
            self.pdf_mode = PDF_VECTOR
        if self.size_mode not in (SIZE_SCALE, SIZE_CUSTOM):
            self.size_mode = SIZE_SCALE
        if self.custom_paper_unit not in ('mm', 'in'):
            self.custom_paper_unit = 'mm'
        self.scale = min(max(self.scale, 0.1), 32.0)
        self.padding = min(max(self.padding, 0.0), 10000.0)
        self.custom_width = min(max(self.custom_width, 1), 60000)
        self.custom_height = min(max(self.custom_height, 1), 60000)
        self.dpi = min(max(self.dpi, 1), 4800)
        self.raster_dpi = self.raster_dpi if self.raster_dpi in PDF_DPIS else 300
        self.rows = min(max(self.rows, 1), 12)
        self.columns = min(max(self.columns, 1), 12)
        self.font_size = min(max(self.font_size, 4.0), 72.0)
        self.margin_mm = min(max(self.margin_mm, 0.0), 100.0)
        self.spacing_h_mm = min(max(self.spacing_h_mm, 0.0), 100.0)
        self.spacing_v_mm = min(max(self.spacing_v_mm, 0.0), 100.0)
        # 10 mm to 5 m, whatever the unit the numbers are in (4 x 6 in stays 4 x 6)
        unit = MM_PER_INCH if self.custom_paper_unit == 'in' else 1.0
        low, high = 10.0 / unit, 5000.0 / unit
        self.custom_paper_width = min(max(self.custom_paper_width, low), high)
        self.custom_paper_height = min(max(self.custom_paper_height, low), high)
        self.start_index = min(max(self.start_index, 0), 10 ** 7)
        x, y, w, h = self.custom_rect
        self.custom_rect = (float(x), float(y), max(float(w), 1.0), max(float(h), 1.0))
        return self

    # ------------------------------------------------------------ helpers
    def paper_size_mm(self, artwork_aspect=1.0):
        """(width, height) of the page in mm, orientation applied. An
        artwork-sized page is A4-wide with the artwork's aspect ratio."""
        if self.paper == PAPER_CUSTOM:
            factor = MM_PER_INCH if self.custom_paper_unit == 'in' else 1.0
            w, h = self.custom_paper_width * factor, self.custom_paper_height * factor
        elif self.paper == PAPER_ARTWORK:
            w = 210.0
            grid_aspect = (artwork_aspect * self.columns) / max(self.rows, 1)
            inner_w = w - 2 * self.margin_mm
            h = inner_w / max(grid_aspect, 1e-6) + 2 * self.margin_mm + 30.0
            return w, h  # orientation is the artwork's own
        else:
            w, h = PAPER_SIZES_MM[self.paper]
        if self.landscape != (w > h):
            w, h = h, w
        return w, h

    def per_page(self):
        return self.rows * self.columns


# ------------------------------------------------------------------ presets
def builtin_presets():
    """The presets the dialog always offers: (key, settings changes)."""
    return [
        ('preset_png_transparent_4x', dict(format=FORMAT_PNG, size_mode=SIZE_SCALE, scale=4.0,
                                           background=BACKGROUND_TRANSPARENT, write_dpi=False)),
        ('preset_png_print_300', dict(format=FORMAT_PNG, size_mode=SIZE_SCALE, scale=300 / 96.0,
                                      background=BACKGROUND_WHITE, write_dpi=True, dpi=300)),
        ('preset_svg_editable', dict(format=FORMAT_SVG, svg_mode=SVG_EDITABLE, include_shadows=True,
                                     svg_include_centerlines=True)),
        ('preset_svg_technical', dict(format=FORMAT_SVG, svg_mode=SVG_COMPATIBLE, include_shadows=False,
                                      svg_include_centerlines=False, background=BACKGROUND_TRANSPARENT)),
        ('preset_pdf_a4_4', dict(format=FORMAT_PDF, paper=PAPER_A4, landscape=False, rows=2, columns=2,
                                 area=AREA_SHARED, step_numbers=True, page_numbers=True,
                                 pdf_mode=PDF_VECTOR, background=BACKGROUND_WHITE)),
        ('preset_pdf_a4_6', dict(format=FORMAT_PDF, paper=PAPER_A4, landscape=False, rows=3, columns=2,
                                 area=AREA_SHARED, step_numbers=True, page_numbers=True,
                                 pdf_mode=PDF_VECTOR, background=BACKGROUND_WHITE)),
        ('preset_animation_frames', dict(format=FORMAT_PNG, area=AREA_SHARED, size_mode=SIZE_SCALE, scale=2.0,
                                         background=BACKGROUND_WHITE, filename_template='frame_{index:04d}',
                                         start_index=1)),
        ('preset_book_pdf', dict(format=FORMAT_PDF, paper=PAPER_A4, rows=1, columns=1, area=AREA_ARTWORK,
                                 pdf_mode=PDF_VECTOR, background=BACKGROUND_TRANSPARENT,
                                 step_numbers=False, page_numbers=True)),
    ]


def apply_preset(settings, changes):
    """A copy of *settings* with a preset's changes; the source, files and
    captions of the current export stay."""
    data = settings.to_dict()
    data.update(changes)
    return ExportSettings.from_dict(data)


# --------------------------------------------------------------- the file
SETTINGS_FILE_NAME = 'export_settings.json'


def settings_directory():
    """The folder of user_settings.txt (main.get_settings_directory)."""
    app_name = 'OpenStrandStudio'
    if sys.platform.startswith('darwin'):
        return os.path.join(os.path.expanduser('~/Library/Application Support'), app_name)
    return os.path.join(os.environ.get('APPDATA', '') or os.path.expanduser('~'), app_name)


class SettingsStore:
    """export_settings.json: {"last": {...}, "presets": {name: {...}}}."""

    def __init__(self, path=None):
        self.path = path or os.path.join(settings_directory(), SETTINGS_FILE_NAME)
        self.last = ExportSettings()
        self.presets = {}
        self.load()

    def load(self):
        try:
            with open(self.path, 'r', encoding='utf-8') as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        self.last = ExportSettings.from_dict(data.get('last'))
        presets = data.get('presets')
        if isinstance(presets, dict):
            self.presets = {str(name): ExportSettings.from_dict(value)
                            for name, value in presets.items() if str(name).strip()}

    def save(self):
        """Written to a temporary file first and moved into place."""
        data = {'version': 1, 'last': self._portable(self.last),
                'presets': {name: self._portable(s) for name, s in self.presets.items()}}
        folder = os.path.dirname(self.path)
        temp = None
        try:
            os.makedirs(folder, exist_ok=True)
            fd, temp = tempfile.mkstemp(prefix='.export_settings_', suffix='.tmp', dir=folder)
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
            os.replace(temp, self.path)
            return True
        except OSError:
            if temp is not None:  # no half-made file is left behind
                try:
                    os.remove(temp)
                except OSError:
                    pass
            return False

    @staticmethod
    def _portable(settings):
        data = settings.to_dict()
        data.pop('captions', None)  # captions belong to one export, not to a preset
        return data

    def add_preset(self, name, settings):
        name = name.strip()
        if not name:
            return False
        return self._change(lambda presets: presets.__setitem__(name, settings.copy()))

    def _change(self, change):
        """Change the presets and save; a change that cannot be saved is
        taken back, so a later save never writes it."""
        before = dict(self.presets)
        change(self.presets)
        if self.save():
            return True
        self.presets = before
        return False

    def rename_preset(self, old, new):
        new = new.strip()
        if old not in self.presets or not new or (new in self.presets and new != old):
            return False
        return self._change(lambda presets: presets.__setitem__(new, presets.pop(old)))

    def delete_preset(self, name):
        if name not in self.presets:
            return False
        return self._change(lambda presets: presets.pop(name))
