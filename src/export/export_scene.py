"""What gets exported, and the isolated canvas it is drawn from.

An ``ExportItem`` is one design: a project dict (exactly what Save writes
for a tab, or what a project file holds) with a title. Items come from the
open tabs (through TabManager's own serialization) or from JSON files on
disk; neither ever touches the visible editor.

``ExportCanvas`` is a hidden StrandDrawingCanvas of the export's own, with a
LayerStateManager of its own and no layer panel. A project is loaded into it
with the app's own loader (save_load_manager.apply_project_state), so every
strand, mask and shadow is the app's own object and draws with the app's own
code; the live canvas, its tabs, undo history and selection are never read
for drawing and never changed.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

from PyQt5.QtCore import QRectF


class ProjectError(ValueError):
    """A project file or tab that cannot be exported (the message says why)."""


# ---------------------------------------------------------------- sorting
def natural_key(text):
    """Sort key that orders numbers by value: Step_2 before Step_10."""
    # re.split with a capture alternates text, digits, text, ...: the odd
    # parts are the runs \d matched (str.isdigit would also accept "²",
    # which int() refuses).
    parts = re.split(r'(\d+)', str(text).casefold())
    return [(0, int(p), '') if n % 2 else (1, 0, p) for n, p in enumerate(parts)]


def natural_sorted(paths):
    return sorted(paths, key=lambda p: natural_key(os.path.basename(p)))


# ------------------------------------------------------------------ items
@dataclass
class ExportItem:
    """One design to export."""
    key: str                      # stable id inside one export (captions are keyed by it)
    title: str                    # tab title, or the file's name (and its tab)
    project: Optional[dict] = None
    source_path: str = ''         # the file it came from ('' for an open tab)
    tab_id: str = ''              # the open tab it came from
    error: str = ''               # why it cannot be exported ('' when it can)
    included: bool = True

    @property
    def project_name(self):
        if self.source_path:
            return os.path.splitext(os.path.basename(self.source_path))[0]
        return self.title

    @property
    def ok(self):
        return not self.error and self.project is not None


def project_state_of(project):
    """(state, settings) of a project dict: the state is the dict the app's
    loader reads (``strands``, ``groups``, ...), the settings the drawing
    settings saved with it (None in older files).

    A file saved with its undo history holds every step; the step that was
    showing when it was saved is the one exported."""
    from project_settings import read_project_settings
    if not isinstance(project, dict):
        raise ProjectError('not a project')
    settings = read_project_settings(project)
    if project.get('states'):
        if not isinstance(project['states'], list):
            raise ProjectError('the history cannot be read')
        states = [s for s in project['states'] if isinstance(s, dict) and isinstance(s.get('data'), dict)]
        if not states:
            raise ProjectError('the history holds no readable step')
        current = project.get('current_step')
        chosen = None
        for entry in states:
            if entry.get('step') == current:
                chosen = entry
        if chosen is None:
            try:
                chosen = states[max(0, min(int(current) - 1, len(states) - 1))]
            except (TypeError, ValueError, OverflowError):  # 1e400 reads as infinity
                chosen = states[-1]
        state = chosen['data']
    elif 'strands' in project:
        state = project
    else:
        raise ProjectError('no strands in the file')
    if not isinstance(state.get('strands'), list):
        raise ProjectError('the strands are not a list')
    for entry in state['strands']:
        if not isinstance(entry, dict) or 'type' not in entry:
            raise ProjectError('a strand entry cannot be read')
    return state, settings


def items_from_tabs(tab_manager, tab_ids=None):
    """One item per open tab, in tab-bar order. Only the tabs in
    ``tab_ids`` when given, in the order given.

    The active tab is read straight from the canvas with the app's own
    serializer, so its latest changes are in, saved to the undo history or
    not. That is a read only: TabManager.capture_for_save is not used here,
    because it ends a mask edit in progress and can add an undo step (and
    so drop the redo steps) when the canvas is ahead of its history. The
    other tabs come from their in-memory snapshots."""
    if tab_manager is None:
        return []
    tabs = list(tab_manager.tabs)
    if tab_ids is not None:
        by_id = {t.id: t for t in tabs}
        tabs = [by_id[i] for i in tab_ids if i in by_id]
    items = []
    for tab in tabs:
        if tab.id == tab_manager.active_tab_id:
            try:
                data = _live_project_data(tab_manager)
            except Exception as error:
                items.append(ExportItem(key='tab:' + tab.id, title=tab_manager.title_for(tab), tab_id=tab.id,
                                        error='cannot be read (%s)' % error.__class__.__name__))
                continue
        else:
            data = tab_manager.tab_file_data(tab.id)
        # The tab's title, not its file's name, is what the user sees: the
        # tab's file is never opened here.
        item = ExportItem(key='tab:' + tab.id, title=tab_manager.title_for(tab), project=data,
                          tab_id=tab.id)
        _check(item)
        items.append(item)
    return items


def _live_project_data(tab_manager):
    """The active tab as a project dict, read from the canvas without
    changing anything (what TabManager.capture_active_session serializes,
    minus the undo history)."""
    from project_settings import PROJECT_SETTINGS_KEY, capture_project_settings
    from save_load_manager import serialize_project_state
    window = tab_manager.main_window
    canvas = window.canvas
    groups = {}
    manager = getattr(window, 'group_layer_manager', None)
    if manager is not None:
        groups = manager.get_group_data()
    data = dict(serialize_project_state(canvas.strands, groups, canvas))
    data[PROJECT_SETTINGS_KEY] = capture_project_settings(canvas, getattr(window, 'settings_dialog', None))
    return data


def items_from_files(paths):
    """Items for project files, in natural order of their names. A session
    file (several tabs in one JSON) gives one item per tab. Unreadable files
    come back as items with ``error`` set; source files are only read."""
    from tab_session_file import is_session_file
    items = []
    for path in natural_sorted(paths):
        base = os.path.splitext(os.path.basename(path))[0]
        try:
            if os.path.getsize(path) == 0:
                raise ProjectError('the file is empty')
            with open(path, 'r', encoding='utf-8') as handle:
                data = json.load(handle)
        except ProjectError as error:
            items.append(ExportItem(key='file:' + path, title=base, source_path=path, error=str(error)))
            continue
        except (OSError, UnicodeDecodeError) as error:
            items.append(ExportItem(key='file:' + path, title=base, source_path=path,
                                    error='cannot be read (%s)' % error.__class__.__name__))
            continue
        except ValueError:
            items.append(ExportItem(key='file:' + path, title=base, source_path=path,
                                    error='not valid JSON'))
            continue
        if is_session_file(data):
            tabs = [t for t in data.get('tabs', []) if isinstance(t, dict)]
            if not tabs:
                items.append(ExportItem(key='file:' + path, title=base, source_path=path,
                                        error='the session holds no tab'))
            for n, entry in enumerate(tabs, start=1):
                title = entry.get('title') if isinstance(entry.get('title'), str) else ''
                item = ExportItem(key='file:%s#%d' % (path, n),
                                  title='%s - %s' % (base, title.strip() or str(n)),
                                  project=entry.get('project'), source_path=path)
                _check(item)
                items.append(item)
        else:
            item = ExportItem(key='file:' + path, title=base, project=data, source_path=path)
            _check(item)
            items.append(item)
    return items


def json_files_in(folder):
    """The .json files directly inside *folder*, in natural order."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    paths = [os.path.join(folder, n) for n in names
             if n.lower().endswith('.json') and os.path.isfile(os.path.join(folder, n))]
    return natural_sorted(paths)


def _check(item):
    try:
        project_state_of(item.project)
    except ProjectError as error:
        item.error = str(error)
        item.project = None


# ------------------------------------------------------------ the canvas
# Canvas attributes copied from the app's canvas: app-wide preferences that
# change how a drawing looks but do not travel with a project.
_MIRRORED_ATTRIBUTES = ('grid_size', 'is_dark_mode', 'default_end_style', 'language_code',
                        'highlight_color')


class _Inert:
    """Stands in for the layer panel: every call does nothing."""
    def __getattr__(self, name):
        return _Inert()

    def __call__(self, *args, **kwargs):
        return _Inert()

    def __bool__(self):
        return False

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0


_canvas_class = None


def _export_canvas_class():
    """A StrandDrawingCanvas that never shows, never repaints itself and
    never writes the canvas's debug log (made on first use: importing the
    canvas module pulls in the whole drawing code)."""
    global _canvas_class
    if _canvas_class is None:
        from strand_drawing_canvas import StrandDrawingCanvas

        class ExportCanvas(StrandDrawingCanvas):
            def __setattr__(self, name, value):
                if name == 'selection_debug_logging_enabled':
                    value = False
                super().__setattr__(name, value)

            def paintEvent(self, event):
                return

            def update(self, *args):
                return

        _canvas_class = ExportCanvas
    return _canvas_class


def _quiet_state_manager(canvas):
    from layer_state_manager import LayerStateManager

    class ExportLayerStateManager(LayerStateManager):
        def log_layer_state(self):
            # the app's manager also appends to its log file: not this one
            self.current_state = self.layer_state.copy()

    manager = ExportLayerStateManager()
    manager.canvas = canvas
    return manager


@dataclass
class LoadedScene:
    """A project loaded into an export canvas, ready to draw."""
    item: ExportItem
    canvas: object
    hidden_names: set = field(default_factory=set)

    @property
    def strands(self):
        return list(self.canvas.strands)


class ExportContext:
    """Owns the export canvas. ``load(item, options)`` puts one project on it
    (dropping the previous one) with the export's options applied to the
    copies on it; ``close()`` frees it.

    ``base_settings`` are the drawing settings of the app at the time of the
    export (project_settings.capture_project_settings): a project saved
    without its own settings is drawn as the app would draw it if opened."""

    def __init__(self, base_settings=None, app_canvas=None):
        self.base_settings = base_settings
        self.mirrored = {}
        if app_canvas is not None:
            for name in _MIRRORED_ATTRIBUTES:
                if hasattr(app_canvas, name):
                    self.mirrored[name] = getattr(app_canvas, name)
        self._canvas = None
        self._loaded_key = None

    def _new_canvas(self):
        canvas = _export_canvas_class()()
        canvas._suppress_repaint = True
        canvas._suppress_layer_panel_refresh = True
        canvas.layer_panel = _Inert()
        canvas.group_layer_manager = _Inert()  # groups are kept in canvas.groups; no group panel
        canvas.layer_state_manager = _quiet_state_manager(canvas)
        for name, value in self.mirrored.items():
            try:
                setattr(canvas, name, value)
            except Exception:
                pass
        return canvas

    def load(self, item, options):
        """The scene of *item* on a fresh export canvas. Raises ProjectError."""
        from project_settings import apply_project_settings
        from save_load_manager import apply_project_state
        if not item.ok:
            raise ProjectError(item.error or 'nothing to export')
        state, settings = project_state_of(item.project)
        self.close()
        canvas = self._new_canvas()
        self._canvas = canvas
        try:
            if self.base_settings:
                apply_project_settings(canvas, self.base_settings)
            if settings:
                apply_project_settings(canvas, settings)
            apply_project_state(canvas, state)
            canvas.layer_state_manager.save_current_state()
        except Exception as error:  # a damaged project: the loader's own error
            self.close()
            raise ProjectError('cannot be loaded (%s: %s)' % (error.__class__.__name__, error))
        scene = LoadedScene(item=item, canvas=canvas)
        _apply_options(scene, options)
        self._loaded_key = item.key
        return scene

    def close(self):
        if self._canvas is not None:
            try:
                self._canvas.strands = []
                self._canvas.deleteLater()
            except RuntimeError:
                pass
            self._canvas = None
            self._loaded_key = None


def _apply_options(scene, options):
    """Set up the export's copies for the options: nothing selected, no
    editor overlays, shadows / arrows / hidden layers as asked."""
    canvas = scene.canvas
    canvas.selected_strand = None
    canvas.selected_attached_strand = None
    canvas.show_control_points = False
    canvas.show_grid = False
    canvas.should_draw_names = False
    canvas.shadow_selected_only = False
    canvas.current_strand = None
    canvas.zoom_factor = 1.0
    canvas.pan_offset_x = 0.0
    canvas.pan_offset_y = 0.0
    if not options.include_shadows:
        canvas.shadow_enabled = False
    for strand in canvas.strands:
        if hasattr(strand, 'is_selected'):
            strand.is_selected = False
        if not options.include_shadows:
            strand.should_draw_shadow = False
        if getattr(strand, 'is_hidden', False):
            scene.hidden_names.add(getattr(strand, 'layer_name', ''))
            if options.include_hidden:
                strand.is_hidden = False
        if not options.include_arrows:
            for name in ('start_arrow_visible', 'end_arrow_visible', 'full_arrow_visible',
                         'start_extension_visible', 'end_extension_visible'):
                if getattr(strand, name, False):
                    setattr(strand, name, False)


def viewport_world_rect(app_canvas):
    """The part of the drawing the app's canvas shows right now, in world
    coordinates (the inverse of the canvas's zoom and pan)."""
    w, h = float(app_canvas.width()), float(app_canvas.height())
    zoom = float(getattr(app_canvas, 'zoom_factor', 1.0) or 1.0)
    pan_x = float(getattr(app_canvas, 'pan_offset_x', 0.0))
    pan_y = float(getattr(app_canvas, 'pan_offset_y', 0.0))

    def to_world(x, y):
        return ((x - w / 2 - pan_x) / zoom + w / 2, (y - h / 2 - pan_y) / zoom + h / 2)
    x0, y0 = to_world(0, 0)
    x1, y1 = to_world(w, h)
    return QRectF(x0, y0, x1 - x0, y1 - y0)
