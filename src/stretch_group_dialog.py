"""Stretch Group: pull a group's strands tight, as if their free ends were pulled.

The physics lives in stretch_group (pure, no widgets). This dialog:

- lets the person stretch every strand of the group, or only the ones they pick
  (one row per set, every strand under it; locked strands can't be picked).
  Strands left out don't move: the picked ones pack against them;
- says, before anything moves, what will happen (stretch_group.analyse): pulls
  tight, comes apart, closed loops that shrink, crossings it can't read, and
  marks it on the canvas: arrows on the ends it pulls, outlines on the strands
  it stops against, red rings on unclear crossings;
- pulls in a worker thread (Preview), then a Loose-to-Tight slider blends
  between the shape it started from and the fully stretched one, live;
- Stretch keeps what the slider shows, as one undo step; Cancel (or closing)
  puts every strand back where it was.
"""
import math

from PyQt5.QtCore import Qt, QThread, QTimer, QPointF, pyqtSignal
from PyQt5.QtGui import QColor, QPen, QBrush, QPainterPath, QPolygonF, QPainterPathStroker
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QRadioButton,
                             QButtonGroup, QTreeWidget, QTreeWidgetItem, QSlider, QDoubleSpinBox,
                             QCheckBox, QProgressBar, QFrame, QSizePolicy)

from masked_strand import MaskedStrand
from shrinkable_dialog import make_shrinkable, cap_to_screen, relax
from translations import translations

SLIDER_STEPS = 1000
ANIMATE_MS = 1600
ANALYSE_DELAY_MS = 120
PULL_SECONDS = 60.0     # a large weave needs half a minute; the bar shows progress and Cancel stops it
UNCLEAR_KINDS = ('self_crossing', 'conflicting_masks', 'partly_erased')   # crossings with no clear over/under

STATUS_COLORS = {          # (accent, light background, dark background)
    'tight': ('#2e9d4f', '#e6f5ea', '#1f3a27'),
    'comes_apart': ('#d48a00', '#fff4dc', '#3d3218'),
    'closed': ('#3d7bff', '#e4edff', '#1e2b45'),
    'unreadable': ('#d0453a', '#fde8e6', '#45201d'),
    'nothing': ('#888888', '#eeeeee', '#333333'),
    'error': ('#d0453a', '#fde8e6', '#45201d'),
}


def _xy(p):
    return (float(p.x()), float(p.y())) if p is not None else None


def snapshot(strands):
    """Where every strand is now, in stretch_group's geometry form, to put it back."""
    shot = {}
    for s in strands:
        name = getattr(s, 'layer_name', None)
        if not name:
            continue
        g = {}
        for key in ('start', 'end', 'control_point1', 'control_point2', 'control_point_center'):
            value = getattr(s, key, None)
            if value is not None and hasattr(value, 'x'):
                g[key] = _xy(value)
        for flag in ('control_point_center_locked', 'triangle_has_moved', 'control_point2_activated'):
            if hasattr(s, flag):
                g[flag] = bool(getattr(s, flag))
        if isinstance(s, MaskedStrand) and hasattr(s, 'deletion_rectangles'):
            import copy
            g['deletion_rectangles'] = copy.deepcopy(s.deletion_rectangles)
        shot[name] = g
    return shot


class _StretchWorker(QThread):
    progressed = pyqtSignal(float, str)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, project, picked, options, parent=None):
        super().__init__(parent)
        self.project, self.picked, self.options = project, picked, options
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            import stretch_group
            result = stretch_group.stretch(self.project, self.picked,
                                           progress=lambda f, stage='': self.progressed.emit(float(f), str(stage)),
                                           cancel=lambda: self._stop, time_limit=PULL_SECONDS, **self.options)
        except Exception as error:  # the dialog shows it; the canvas is untouched
            if not self._stop:
                self.failed.emit(f'{type(error).__name__}: {error}')
            return
        if not self._stop:
            self.succeeded.emit(result)


class _PrepareWorker(QThread):
    """Loads the ready-made knot library once, so bends get their names.
    One per process, with no parent, so closing a dialog never destroys it mid-run."""
    ready = pyqtSignal()
    done_ok = False

    def run(self):
        try:
            import stretch_group
            _PrepareWorker.done_ok = bool(stretch_group.prepare())
        except Exception:
            _PrepareWorker.done_ok = False
        if _PrepareWorker.done_ok:
            self.ready.emit()


_PREPARER = None


def _preparer():
    global _PREPARER
    if _PREPARER is None or (_PREPARER.isFinished() and not _PrepareWorker.done_ok):
        _PREPARER = _PrepareWorker()        # the first, or another go after one that failed
        _PREPARER.start()
    return _PREPARER


class StretchGroupDialog(QDialog):
    def __init__(self, canvas, group_name, parent=None):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setModal(False)
        self.canvas = canvas
        self.group_name = group_name
        self.language_code = getattr(canvas, 'language_code', 'en') or 'en'
        self._ = translations.get(self.language_code, translations['en'])

        self.strands = self._group_strands()
        if not self.strands:
            return
        self._original = snapshot(self.canvas.strands)
        self._report = None          # the last analyse() result
        self._frames = None          # stretch() frames, once pulled
        self._final_report = None
        self._worker = None
        self._hovered = set()
        self._then = None            # what to do once the pull is done: 'animate' / 'apply'
        self._committed = False

        self._analyse_timer = QTimer(self)
        self._analyse_timer.setSingleShot(True)
        self._analyse_timer.timeout.connect(self._analyse)
        self._animation = QTimer(self)
        self._animation.setInterval(16)
        self._animation.timeout.connect(self._animate_step)

        self._build()
        self._apply_theme()
        self.canvas.dialog_overlay = self._paint_overlay
        self._schedule_analysis()
        self._preparer = None
        if not _PrepareWorker.done_ok:
            self._preparer = _preparer()
            self._preparer.ready.connect(self._on_names_ready)

    def _on_names_ready(self):
        if self._worker is None and self._frames is None:
            self._schedule_analysis()

    # ----------------------------------------------------------------- strands
    def _group_strands(self):
        data = None
        if hasattr(self.canvas, '_resolve_group_strands'):
            data = self.canvas._resolve_group_strands(self.group_name)
        if not data:
            data = getattr(self.canvas, 'groups', {}).get(self.group_name)
        strands = [s for s in (data or {}).get('strands', []) if s is not None and not isinstance(s, MaskedStrand)]
        return sorted(strands, key=lambda s: _layer_key(s.layer_name))

    def _locked(self, strand):
        try:
            return bool(self.canvas._is_layer_locked(strand))
        except Exception:
            return False

    def picked(self):
        movable = [s for s in self.strands if not self._locked(s)]
        if self.all_radio.isChecked():
            return [s.layer_name for s in movable]
        return [name for name, item in self._strand_items.items()
                if item.checkState(0) == Qt.Checked and item.flags() & Qt.ItemIsEnabled]

    # ---------------------------------------------------------------------- UI
    def _build(self):
        _ = self._
        self.setWindowTitle(_['stretch_group_title'].format(self.group_name))
        if self.language_code == 'he':
            self.setLayoutDirection(Qt.RightToLeft)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # Strands to stretch
        root.addWidget(self._heading(_['stretch_strands_heading']))
        self.all_radio = QRadioButton(_['stretch_all_strands'])
        self.pick_radio = QRadioButton(_['stretch_pick_strands'])
        self.all_radio.setChecked(True)
        scope = QButtonGroup(self)
        scope.addButton(self.all_radio)
        scope.addButton(self.pick_radio)
        root.addWidget(self.all_radio)
        root.addWidget(self.pick_radio)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMouseTracking(True)
        self.tree.setMinimumHeight(140)
        self._strand_items = {}
        self._fill_tree()
        self.tree.itemChanged.connect(self._on_item_changed)
        self.tree.itemEntered.connect(self._on_item_hovered)
        self.tree.viewport().installEventFilter(self)
        root.addWidget(self.tree, 1)

        picks = QHBoxLayout()
        self.select_all_button = QPushButton(_['stretch_select_all'])
        self.select_none_button = QPushButton(_['stretch_select_none'])
        self.select_all_button.clicked.connect(lambda: self._check_all(True))
        self.select_none_button.clicked.connect(lambda: self._check_all(False))
        picks.addWidget(self.select_all_button)
        picks.addWidget(self.select_none_button)
        picks.addStretch()
        root.addLayout(picks)
        hint = QLabel(_['stretch_walls_hint'])
        hint.setWordWrap(True)
        hint.setObjectName('hint')
        relax(hint)
        root.addWidget(hint)
        self.all_radio.toggled.connect(self._on_scope_changed)
        self._on_scope_changed()

        # What will happen
        root.addWidget(self._heading(_['stretch_what_heading']))
        self.status_box = QFrame()
        self.status_box.setObjectName('statusBox')
        box = QVBoxLayout(self.status_box)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(4)
        self.status_title = QLabel()
        self.status_title.setObjectName('statusTitle')
        self.status_text = QLabel()
        self.status_text.setWordWrap(True)
        relax(self.status_text)
        box.addWidget(self.status_title)
        box.addWidget(self.status_text)
        root.addWidget(self.status_box)

        # How tight
        root.addWidget(self._heading(_['stretch_tight_heading']))
        row = QHBoxLayout()
        row.addWidget(QLabel(_['stretch_loose']))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, SLIDER_STEPS)
        self.slider.setEnabled(False)
        self.slider.valueChanged.connect(self._on_slider)
        row.addWidget(self.slider, 1)
        row.addWidget(QLabel(_['stretch_tight']))
        root.addLayout(row)
        gap_row = QHBoxLayout()
        gap_row.addWidget(QLabel(_['stretch_gap']))
        gap_row.addStretch()
        self.gap_spin = QDoubleSpinBox()
        self.gap_spin.setRange(0.0, 100.0)
        self.gap_spin.setDecimals(1)
        self.gap_spin.setSingleStep(1.0)
        self.gap_spin.setSuffix(' px')
        self.gap_spin.valueChanged.connect(self._on_settings_changed)
        gap_row.addWidget(self.gap_spin)
        root.addLayout(gap_row)

        # Free ends
        root.addWidget(self._heading(_['stretch_ends_heading']))
        self.keep_length_radio = QRadioButton(_['stretch_keep_length_short'])
        self.keep_length_radio.setToolTip(_['stretch_keep_length'])
        self.hold_radio = QRadioButton(_['stretch_hold_ends'])
        self.keep_length_radio.setChecked(True)
        ends = QButtonGroup(self)
        ends.addButton(self.keep_length_radio)
        ends.addButton(self.hold_radio)
        self.keep_length_radio.toggled.connect(self._on_settings_changed)
        self.keep_centre_check = QCheckBox(_['stretch_keep_centre'])
        self.keep_centre_check.setChecked(True)
        self.keep_centre_check.toggled.connect(self._on_settings_changed)
        root.addWidget(self.keep_length_radio)
        ends_hint = QLabel(_['stretch_keep_length_hint'])
        ends_hint.setObjectName('hint')
        ends_hint.setWordWrap(True)
        ends_hint.setContentsMargins(22, 0, 0, 0)
        relax(ends_hint)
        root.addWidget(ends_hint)
        root.addWidget(self.hold_radio)
        root.addWidget(self.keep_centre_check)
        # The middle control point: on already where the project uses the third control point
        self._third_at_open = bool(getattr(self.canvas, 'enable_third_control_point', False))
        self._locks_cleared = []
        self.middle_check = QCheckBox(_['stretch_use_middle'])
        self.middle_check.setChecked(self._third_at_open)
        self.middle_check.toggled.connect(self._on_middle_toggled)
        root.addWidget(self.middle_check)
        middle_hint = QLabel(_['stretch_use_middle_hint'])
        middle_hint.setObjectName('hint')
        middle_hint.setWordWrap(True)
        middle_hint.setContentsMargins(22, 0, 0, 0)
        relax(middle_hint)
        root.addWidget(middle_hint)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(True)
        self.progress.hide()
        root.addWidget(self.progress)

        # Buttons
        buttons = QHBoxLayout()
        self.preview_button = QPushButton(_['stretch_preview'])
        self.animate_button = QPushButton('▶ ' + _['stretch_animate'])
        self.cancel_button = QPushButton(_['cancel'])
        self.stretch_button = QPushButton(_['stretch_apply'])
        self.stretch_button.setDefault(True)
        self.preview_button.clicked.connect(lambda: self._pull())
        self.animate_button.clicked.connect(self._animate)
        self.cancel_button.clicked.connect(self.reject)
        self.stretch_button.clicked.connect(self._commit)
        buttons.addWidget(self.preview_button)
        buttons.addWidget(self.animate_button)
        buttons.addStretch()
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.stretch_button)
        root.addLayout(buttons)

        make_shrinkable(self, minimum=(360, 300), pinned=[buttons], horizontal=Qt.ScrollBarAlwaysOff)
        cap_to_screen(self, 470, 820)

    def _heading(self, text):
        label = QLabel(text.upper())
        label.setObjectName('heading')
        return label

    def _fill_tree(self):
        self.tree.blockSignals(True)
        sets = {}
        for s in self.strands:
            sets.setdefault(_set_of(s), []).append(s)
        for number in sorted(sets, key=_layer_key):
            members = sets[number]
            top = QTreeWidgetItem([_join(m.layer_name for m in members)])
            top.setFlags(top.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
            top.setIcon(0, _swatch(members[0]))
            top.setData(0, Qt.UserRole, [m.layer_name for m in members])
            self.tree.addTopLevelItem(top)
            for s in members:
                text = s.layer_name
                child = QTreeWidgetItem([text])
                child.setData(0, Qt.UserRole, [s.layer_name])
                child.setIcon(0, _swatch(s))
                if self._locked(s):
                    child.setText(0, f"{text}  ({self._['stretch_locked']})")
                    child.setFlags((child.flags() | Qt.ItemIsUserCheckable) & ~Qt.ItemIsEnabled)
                    child.setCheckState(0, Qt.Unchecked)
                else:
                    child.setFlags(child.flags() | Qt.ItemIsUserCheckable)
                    child.setCheckState(0, Qt.Checked)
                top.addChild(child)
                self._strand_items[s.layer_name] = child
        self.tree.blockSignals(False)

    def _check_all(self, on):
        self.tree.blockSignals(True)
        for item in self._strand_items.values():
            if item.flags() & Qt.ItemIsEnabled:
                item.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self.tree.blockSignals(False)
        self._on_settings_changed()

    def _on_scope_changed(self, *_):
        picking = self.pick_radio.isChecked()
        self.tree.setEnabled(picking)
        self.select_all_button.setEnabled(picking)
        self.select_none_button.setEnabled(picking)
        if picking:
            self.tree.expandAll()
        self._on_settings_changed()

    def _on_item_changed(self, *_):
        self._on_settings_changed()

    def _on_item_hovered(self, item, _column):
        names = item.data(0, Qt.UserRole) or []
        self._hovered = set(names)
        self.canvas.update()

    def eventFilter(self, watched, event):
        if watched is self.tree.viewport() and event.type() == event.Leave and self._hovered:
            self._hovered = set()
            self.canvas.update()
        return super().eventFilter(watched, event)

    # ---------------------------------------------------------------- analyse
    def _project(self):
        from save_load_manager import serialize_project_state
        project = serialize_project_state(self.canvas.strands, getattr(self.canvas, 'groups', {}), self.canvas)
        try:  # the curve settings, so the solver fits the app's own curve
            from project_settings import capture_project_settings
            project['project_settings'] = capture_project_settings(self.canvas)
        except Exception:
            pass
        return project

    def _options(self):
        return dict(gap=float(self.gap_spin.value()),
                    ends='keep_length' if self.keep_length_radio.isChecked() else 'hold',
                    keep_centre=self.keep_centre_check.isChecked(), middle=self.middle_check.isChecked())

    # ------------------------------------------------- the middle control point
    def _settings_dialog(self):
        window = self.parent()
        while window is not None and not hasattr(window, 'settings_dialog'):
            window = window.parent()
        return getattr(window, 'settings_dialog', None) if window is not None else None

    def _on_middle_toggled(self, on):
        self._on_settings_changed()         # back to the design as it was, any preview dropped
        self._set_third(on)
        self.canvas.update()

    def _set_third(self, on):
        """Turn the project's third control point on for the stretch (or back off).
        Middle points placed earlier were not drawn while it was off: they are let
        go first, so every strand keeps the shape it has on the canvas."""
        if self._third_at_open or bool(getattr(self.canvas, 'enable_third_control_point', False)) == bool(on):
            return
        from project_settings import apply_project_settings
        if on:
            self._locks_cleared = [s for s in self.canvas.strands if getattr(s, 'control_point_center_locked', False)]
        for strand in self._locks_cleared:
            strand.control_point_center_locked = not on
            name = getattr(strand, 'layer_name', None)
            if name in self._original and 'control_point_center_locked' in self._original[name]:
                self._original[name]['control_point_center_locked'] = not on
        if not on:
            self._locks_cleared = []
        apply_project_settings(self.canvas, {'enable_third_control_point': bool(on)}, self._settings_dialog())
        for strand in self.canvas.strands:
            if hasattr(strand, 'update_shape'):
                strand.update_shape()

    def _schedule_analysis(self):
        self._analyse_timer.start(ANALYSE_DELAY_MS)

    def _analyse(self):
        picked = self.picked()
        try:
            import stretch_group
            # Read the design as it was when the dialog opened, not a preview of it
            restore = self._frames is not None
            if restore:
                self._show(self._original)
            self._report = stretch_group.analyse(self._project(), picked, gap=float(self.gap_spin.value()))
        except Exception as error:
            self._report = {'status': 'error', 'problems': [], 'walls': [], 'detail': str(error)}
        self._show_report(self._report)

    def _show_report(self, report, reached=None):
        _ = self._
        status = report.get('status', 'nothing')
        if status == 'error':
            title, text = _['stretch_failed'].format(''), report.get('detail', '')
        else:
            title = _.get(f'stretch_status_{status}_title', status)
            body = _.get(f'stretch_status_{status}', '')
            if status == 'tight':
                body = body.format(report.get('free_ends', 0))
            elif status == 'unreadable':
                count = sum(1 for p in report.get('problems', []) if p.get('kind') in UNCLEAR_KINDS) or 1
                body = body.format(count)
            lines = [body]
            if report.get('knots'):
                lines.append(_['stretch_status_knots'].format(', '.join(report['knots'])))
            if report.get('walls') and status != 'nothing':
                lines.append(_['stretch_walls_note'].format(len(report['walls'])))
            others = [p for p in report.get('problems', []) if p.get('kind') not in ('lets_go', 'too_few_strands')]
            for problem in others[:4]:
                if problem.get('detail') and status != 'unreadable':
                    lines.append('• ' + problem['detail'])
            lets_go = sum(1 for p in report.get('problems', []) if p.get('kind') == 'lets_go')
            if lets_go:
                lines.append(_['stretch_lets_go_note'].format(lets_go))
            if reached is not None:
                lines.append(_['stretch_reached'].format(int(round(100 * reached))))
            if report.get('stopped_by') == 'strands':
                lines.append(_['stretch_stopped_strands'])
                if not self.middle_check.isChecked():
                    lines.append(_['stretch_try_middle'])
            text = '\n'.join(lines)
        self.status_title.setText(title)
        self.status_text.setText(text)
        self._style_status(status)
        can_pull = status not in ('nothing', 'error')
        self.preview_button.setEnabled(can_pull and self._worker is None)
        self.animate_button.setEnabled(can_pull and self._worker is None)
        self.stretch_button.setEnabled(can_pull and self._worker is None)
        self.canvas.update()

    # ------------------------------------------------------------------- pull
    def _on_settings_changed(self, *_):
        if self._worker is not None:
            self._worker.stop()
            self._worker = None
            self.progress.hide()
        self._animation.stop()
        if self._frames is not None:
            self._frames = None
            self._show(self._original)
            self.slider.blockSignals(True)
            self.slider.setValue(0)
            self.slider.blockSignals(False)
            self.slider.setEnabled(False)
        self._then = None
        self._schedule_analysis()

    def _pull(self, then=None):
        if self._worker is not None:
            return
        picked = self.picked()
        if not picked:
            return
        self._then = then
        self._show(self._original)
        self._worker = _StretchWorker(self._project(), picked, self._options(), self)
        self._worker.progressed.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_pulled)
        self._worker.failed.connect(self._on_failed)
        self.progress.setValue(0)
        self.progress.setFormat(self._['stretch_working'])
        self.progress.show()
        for button in (self.preview_button, self.animate_button, self.stretch_button):
            button.setEnabled(False)
        self._worker.start()

    def _on_progress(self, fraction, stage):
        self.progress.setValue(int(round(100 * max(0.0, min(1.0, fraction)))))
        if stage:
            self.progress.setFormat(f"{self._['stretch_working']} {stage} %p%")

    def _on_pulled(self, result):
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.wait(100)
        self.progress.hide()
        frames = list(result.get('frames') or [])
        if len(frames) < 2:
            frames = [self._original, frames[-1]] if frames else None
        self._frames = frames
        self._final_report = result.get('report') or self._report or {}
        self._show_report(self._final_report, reached=self._final_report.get('reached'))
        if not self._frames:
            return
        self.slider.setEnabled(True)
        then, self._then = self._then, None
        if then == 'animate':
            self._animate()
        else:
            self.slider.setValue(SLIDER_STEPS)
            self._on_slider(SLIDER_STEPS)
            if then == 'apply':
                self._commit()

    def _on_failed(self, message):
        self._worker = None
        self._then = None
        self.progress.hide()
        self._show(self._original)
        self._show_report({'status': 'error', 'detail': message})

    def _on_slider(self, value):
        if not self._frames:
            return
        self._show(self._at(value / SLIDER_STEPS))

    def _at(self, t):
        import stretch_group
        frames = self._frames
        position = max(0.0, min(1.0, t)) * (len(frames) - 1)
        i = min(int(position), len(frames) - 2)
        return stretch_group.blend(frames[i], frames[i + 1], position - i)

    def _animate(self):
        if self._frames is None:
            self._pull(then='animate')
            return
        self._animation_t = 0.0
        self.slider.setValue(0)
        self._animation.start()

    def _animate_step(self):
        self._animation_t += self._animation.interval() / ANIMATE_MS
        t = min(1.0, self._animation_t)
        eased = t * t * (3 - 2 * t)
        self.slider.setValue(int(round(eased * SLIDER_STEPS)))
        if t >= 1.0:
            self._animation.stop()

    def _show(self, geometry):
        """Put the canvas strands where geometry says (a frame, a blend, or the original)."""
        import stretch_group
        stretch_group.apply(self.canvas.strands, geometry)
        self.canvas.update()

    # ---------------------------------------------------------------- finish
    def _commit(self):
        if self._frames is None:
            self._pull(then='apply')
            return
        self._animation.stop()
        self._show(self._at(self.slider.value() / SLIDER_STEPS))
        self._committed = True
        if hasattr(self.canvas, 'refresh_group_data'):
            try:
                self.canvas.refresh_group_data(self.group_name)
            except Exception:
                pass
        self._save_undo()
        self.accept()

    def _save_undo(self):
        manager = None
        panel = getattr(self.canvas, 'layer_panel', None)
        if panel is not None and getattr(panel, 'undo_redo_manager', None) is not None:
            manager = panel.undo_redo_manager
        elif getattr(self.canvas, 'undo_redo_manager', None) is not None:
            manager = self.canvas.undo_redo_manager
        if manager is None:
            return
        manager._skip_save = False
        manager._last_save_time = 0
        manager.save_state(action='group.stretch', source='dialog', targets=[self.group_name])

    def done(self, result):
        self._analyse_timer.stop()
        self._animation.stop()
        if self._worker is not None:
            self._worker.stop()
            self._worker.wait(2000)
            self._worker = None
        preparer = getattr(self, '_preparer', None)
        if preparer is not None:
            try:
                preparer.ready.disconnect(self._on_names_ready)
            except TypeError:
                pass
        if not self._committed:
            try:
                self._show(self._original)
                self._set_third(False)          # the project's setting as it was, if the stretch turned it on
            except Exception:
                pass
        if getattr(self.canvas, 'dialog_overlay', None) == self._paint_overlay:
            self.canvas.dialog_overlay = None
        self.canvas.update()
        super().done(result)

    # --------------------------------------------------------------- overlay
    def _paint_overlay(self, painter):
        """On the canvas, under the dialog: what the pull will do."""
        if not self.isVisible():
            return
        by_name = {s.layer_name: s for s in self.canvas.strands if getattr(s, 'layer_name', None)}
        report = self._final_report if self._frames is not None and self._final_report else self._report or {}
        status = report.get('status')

        # Strands it packs against: dashed grey outline
        pen = QPen(QColor(110, 110, 110, 220), 3, Qt.DashLine)
        pen.setCosmetic(True)
        for name in report.get('walls', []):
            s = by_name.get(name)
            if s is not None:
                _outline(painter, s, pen)

        # Hovered rows: soft yellow over the strands
        for name in self._hovered:
            s = by_name.get(name)
            if s is not None:
                _glow(painter, s, QColor(255, 210, 60, 110))

        # The ends it pulls (or holds)
        if status in ('tight', 'comes_apart') and self._frames is None:
            hold = self.hold_radio.isChecked()
            for s, side in _free_ends([by_name[n] for n in self.picked() if n in by_name]):
                _end_mark(painter, s, side, hold)

        # Crossings that may come undone (orange), then the ones it can't read (red, on top)
        painter.setBrush(Qt.NoBrush)
        for lets_go, color, radius in ((True, QColor(232, 140, 30), 28), (False, QColor(208, 69, 58), 34)):
            ring = QPen(color, 4)
            ring.setCosmetic(True)
            painter.setPen(ring)
            for problem in report.get('problems', []):
                point = problem.get('point')
                if point is not None and (problem.get('kind') == 'lets_go') == lets_go:
                    painter.drawEllipse(QPointF(point[0], point[1]), radius, radius)

    # ------------------------------------------------------------------ theme
    def _theme(self):
        window = self.parent()
        while window is not None and not hasattr(window, 'current_theme'):
            window = window.parent()
        return getattr(window, 'current_theme', 'light') if window is not None else 'light'

    def _apply_theme(self):
        dark = self._theme() == 'dark'
        self._dark = dark
        fg, bg, muted = ('#f0f0f0', '#2c2c2c', '#aaaaaa') if dark else ('#202020', '#f7f7f9', '#666666')
        self.setStyleSheet(f"""
            QDialog {{ background-color: {bg}; color: {fg}; }}
            QLabel, QRadioButton, QCheckBox {{ color: {fg}; background: transparent; }}
            QLabel#heading {{ color: {muted}; font-weight: 600; letter-spacing: 1px; margin-top: 6px; }}
            QLabel#hint {{ color: {muted}; }}
            QLabel#statusTitle {{ font-weight: 600; }}
        """)
        self._style_status(self._report.get('status') if self._report else 'nothing')

    def _style_status(self, status):
        accent, light, dark = STATUS_COLORS.get(status, STATUS_COLORS['nothing'])
        side = 'right' if self.language_code == 'he' else 'left'
        self.status_box.setStyleSheet(
            f"QFrame#statusBox {{ background-color: {dark if getattr(self, '_dark', False) else light}; "
            f"border-{side}: 4px solid {accent}; border-radius: 4px; }}"
            f"QLabel#statusTitle {{ color: {accent}; }}")


# ------------------------------------------------------------------ helpers
def _layer_key(name):
    parts = []
    for piece in str(name).split('_'):
        parts.append((0, int(piece), '') if piece.isdigit() else (1, 0, piece))
    return parts


def _set_of(strand):
    number = getattr(strand, 'set_number', None)
    if number is not None:
        return str(number)
    return str(strand.layer_name).split('_')[0]


def _join(names):
    names = list(names)
    return ' · '.join(names) if len(names) <= 4 else f"{' · '.join(names[:3])} … {names[-1]}"


def _swatch(strand):
    from PyQt5.QtGui import QPixmap, QPainter, QIcon
    pixmap = QPixmap(22, 12)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setPen(QPen(QColor(0, 0, 0), 1.5))
    color = getattr(strand, 'color', None)
    painter.setBrush(QBrush(color if isinstance(color, QColor) else QColor(200, 200, 200)))
    painter.drawRoundedRect(1, 1, 20, 10, 2, 2)
    painter.end()
    return QIcon(pixmap)


def _centreline(strand):
    try:
        return strand.get_path()
    except Exception:
        path = QPainterPath(strand.start)
        path.lineTo(strand.end)
        return path


def _outline(painter, strand, pen):
    stroker = QPainterPathStroker()
    stroker.setWidth(float(getattr(strand, 'width', 40)) + 2 * float(getattr(strand, 'stroke_width', 4)) + 6)
    stroker.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawPath(stroker.createStroke(_centreline(strand)).simplified())


def _glow(painter, strand, color):
    stroker = QPainterPathStroker()
    stroker.setWidth(float(getattr(strand, 'width', 40)) + 12)
    stroker.setCapStyle(Qt.RoundCap)
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawPath(stroker.createStroke(_centreline(strand)).simplified())


def _free_ends(strands):
    """(strand, side) for every end of these strands nothing is attached to (side 0 start, 1 end)."""
    ends = []
    for s in strands:
        circles = list(getattr(s, 'has_circles', [False, False]) or [False, False])
        attached_start = hasattr(s, 'attached_to') and getattr(s, 'attached_to', None) is not None
        if not circles[0] and not attached_start:
            ends.append((s, 0))
        if len(circles) > 1 and not circles[1]:
            ends.append((s, 1))
    return ends


def _end_mark(painter, strand, side, hold):
    """An arrow pointing the way the end is pulled, or a pin when it is held."""
    if side == 0:
        tip, toward = strand.start, getattr(strand, 'control_point1', None)
    else:
        tip, toward = strand.end, getattr(strand, 'control_point2', None)
    if toward is None or (abs(toward.x() - tip.x()) < 1e-6 and abs(toward.y() - tip.y()) < 1e-6):
        toward = strand.end if side == 0 else strand.start
    dx, dy = tip.x() - toward.x(), tip.y() - toward.y()
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    accent = QColor(61, 123, 255)
    if hold:
        painter.setPen(QPen(QColor(255, 255, 255), 2))
        painter.setBrush(accent)
        painter.drawEllipse(tip, 9, 9)
        return
    gap = float(getattr(strand, 'width', 40)) / 2 + 8
    base = QPointF(tip.x() + ux * gap, tip.y() + uy * gap)
    point = QPointF(base.x() + ux * 46, base.y() + uy * 46)
    pen = QPen(accent, 6, Qt.SolidLine, Qt.RoundCap)
    painter.setPen(pen)
    painter.drawLine(base, point)
    nx, ny = -uy, ux
    head = QPolygonF([QPointF(point.x() + ux * 16, point.y() + uy * 16),
                      QPointF(point.x() + nx * 12, point.y() + ny * 12),
                      QPointF(point.x() - nx * 12, point.y() - ny * 12)])
    painter.setPen(Qt.NoPen)
    painter.setBrush(accent)
    painter.drawPolygon(head)
