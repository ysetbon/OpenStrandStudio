"""The Stretch Group dialog, on the real window: with a stand-in solver, then a few runs with the real one.

The physics has its own tests (test_stretch_group.py). Here stretch_group is
replaced by a stand-in that shrinks the picked strands toward the middle, so
these tests check only what the dialog does with whatever the solver gives it:

- it opens from the group menu, for the group's strands, one row per set;
- picking strands passes only those to the solver: strands left out never move;
- Preview fills the Loose-to-Tight slider, and the slider moves the canvas;
- Cancel (and closing) puts every strand back exactly;
- Stretch keeps the result as one 'group.stretch' undo step;
- what it marks on the canvas goes when it closes.
"""
import json
import os
import sys
import tempfile
import time
import types
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="oss_test_settings_")

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
os.chdir(SRC_DIR)  # the app loads icons relative to src

import pytest
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtWidgets import QApplication

APP = QApplication.instance() or QApplication([])
SAMPLE = ROOT / "mxn_samples" / "rh" / "starting" / "json" / "mxn_rh_2x2.json"
SHRINK = 0.35


def pump(seconds=0.05):
    end = time.time() + seconds
    while time.time() < end:
        APP.processEvents()


def stand_in():
    """stretch_group's API, shrinking the picked strands toward the middle of the design."""
    module = types.ModuleType("stretch_group")
    module.calls = []

    def analyse(project, picked, gap=0.0):
        walls = [s['layer_name'] for s in project['strands']
                 if s['type'] != 'MaskedStrand' and s['layer_name'] not in picked]
        return {'status': 'tight' if picked else 'nothing', 'free_ends': 8, 'closed_cords': 0, 'cords': 4,
                'knots': [], 'walls': walls, 'problems': []}

    def stretch(project, picked, gap=0.0, ends='keep_length', keep_centre=True, frames=12,
                progress=None, cancel=None, time_limit=None, middle=True):
        module.calls.append(dict(picked=list(picked), gap=gap, ends=ends, keep_centre=keep_centre))
        points = [(s[k]['x'], s[k]['y']) for s in project['strands'] for k in ('start', 'end')]
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        out = []
        for f in range(frames + 1):
            k = 1 - SHRINK * f / frames
            shrink = lambda p: (cx + (p['x'] - cx) * k, cy + (p['y'] - cy) * k)
            out.append({s['layer_name']: {'start': shrink(s['start']), 'end': shrink(s['end']),
                                          'control_point1': shrink(s['control_points'][0]),
                                          'control_point2': shrink(s['control_points'][1]),
                                          'control_point_center': shrink(s['control_point_center'])}
                        for s in project['strands']
                        if s['layer_name'] in picked and s['type'] != 'MaskedStrand'})
            if progress:
                progress(f / frames, 'pulling')
        return {'frames': out, 'report': dict(analyse(project, picked, gap), reached=1.0, stopped_by='jammed')}

    def blend(a, b, t):
        lerp = lambda p, q: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        return {n: {k: lerp(v, b[n][k]) if isinstance(v, tuple) else v for k, v in g.items()} for n, g in a.items()}

    def apply(strands, geometry):
        for s in strands:
            g = geometry.get(getattr(s, 'layer_name', None))
            if not g:
                continue
            for key in ('start', 'end'):
                if key in g:
                    setattr(s, '_' + key, QPointF(*g[key]))
            for key in ('control_point1', 'control_point2', 'control_point_center'):
                if key in g and hasattr(s, key):
                    setattr(s, key, QPointF(*g[key]))
            for flag in ('control_point_center_locked', 'triangle_has_moved', 'control_point2_activated'):
                if flag in g:
                    setattr(s, flag, g[flag])
            if hasattr(s, 'update_shape'):
                s.update_shape()

    module.analyse, module.stretch, module.blend, module.apply = analyse, stretch, blend, apply
    return module


@pytest.fixture
def scene(monkeypatch):
    solver = stand_in()
    monkeypatch.setitem(sys.modules, 'stretch_group', solver)
    from main_window import MainWindow
    from save_load_manager import apply_project_state
    win = MainWindow()
    win.show()
    canvas = win.canvas
    data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    apply_project_state(canvas, data['states'][-1].get('data', data['states'][-1]))
    panel = win.layer_panel.group_layer_manager.group_panel
    panel.create_group('stitch', list(canvas.strands))
    pump()
    yield types.SimpleNamespace(win=win, canvas=canvas, panel=panel, solver=solver)
    dialog = getattr(panel, '_stretch_group_dialog', None)
    if dialog is not None:
        try:
            dialog.reject()
        except RuntimeError:
            pass
    win._confirm_close_with_dirty_tabs = lambda *a, **k: True  # no "save?" prompt
    win.close()
    win.deleteLater()
    pump()


def positions(canvas):
    return {s.layer_name: (s.start.x(), s.start.y(), s.end.x(), s.end.y(),
                           s.control_point1.x(), s.control_point1.y(), s.control_point2.x(), s.control_point2.y())
            for s in canvas.strands if hasattr(s, 'control_point1') and s.control_point1 is not None}


def open_dialog(scene):
    scene.panel.open_stretch_group('stitch')
    dialog = scene.panel._stretch_group_dialog
    assert dialog is not None and dialog.isVisible()
    pump(0.3)  # the first reading of the design
    return dialog


def preview(dialog, seconds=10):
    dialog._pull()
    end = time.time() + seconds
    while dialog._worker is not None and time.time() < end:
        APP.processEvents()
    pump()
    assert dialog._frames, 'the pull gave no frames'


def test_opens_with_a_row_per_set_and_every_strand(scene):
    dialog = open_dialog(scene)
    assert dialog.tree.topLevelItemCount() == 4
    names = {s.layer_name for s in scene.canvas.strands if type(s).__name__ != 'MaskedStrand'}
    assert set(dialog._strand_items) == names
    assert dialog.all_radio.isChecked() and set(dialog.picked()) == names
    assert dialog.status_title.text() == 'Pulls tight'


def test_strands_left_out_do_not_move(scene):
    dialog = open_dialog(scene)
    before = positions(scene.canvas)
    dialog.pick_radio.setChecked(True)
    for name, item in dialog._strand_items.items():
        if name.startswith('4_'):
            item.setCheckState(0, Qt.Unchecked)
    pump(0.3)
    preview(dialog)
    assert not any(n.startswith('4_') for n in scene.solver.calls[-1]['picked'])
    after = positions(scene.canvas)
    for name in before:
        if name.startswith('4_'):
            assert after[name] == before[name], f'{name} moved'
    assert after['1_2'] != before['1_2']


def test_slider_moves_the_canvas_and_cancel_restores(scene):
    dialog = open_dialog(scene)
    before = positions(scene.canvas)
    preview(dialog)
    assert dialog.slider.isEnabled() and dialog.slider.value() == dialog.slider.maximum()
    tight = positions(scene.canvas)['1_2']
    dialog.slider.setValue(dialog.slider.maximum() // 2)
    half = positions(scene.canvas)['1_2']
    assert half != tight and half != before['1_2']
    dialog.reject()
    pump()
    assert positions(scene.canvas) == before
    assert getattr(scene.canvas, 'dialog_overlay', None) is None


def test_changing_a_setting_puts_the_preview_back(scene):
    dialog = open_dialog(scene)
    before = positions(scene.canvas)
    preview(dialog)
    dialog.gap_spin.setValue(4.0)
    pump(0.3)
    assert dialog._frames is None and not dialog.slider.isEnabled()
    assert positions(scene.canvas) == before
    preview(dialog)
    assert scene.solver.calls[-1]['gap'] == 4.0


def test_stretch_keeps_the_result_as_one_undo_step(scene):
    dialog = open_dialog(scene)
    before = positions(scene.canvas)
    dialog.hold_radio.setChecked(True)
    pump(0.3)
    dialog._commit()  # Stretch without a preview: pulls, then keeps it
    end = time.time() + 10
    while dialog.isVisible() and time.time() < end:
        APP.processEvents()
    assert not dialog.isVisible()
    assert scene.solver.calls[-1]['ends'] == 'hold'
    assert positions(scene.canvas) != before
    manager = scene.canvas.layer_panel.undo_redo_manager
    edits = [e for e in manager.history_journal if e['kind'] == 'edit']
    assert edits and edits[-1]['meta'].get('action') == 'group.stretch'
    assert getattr(scene.canvas, 'dialog_overlay', None) is None


def test_hebrew_lays_out_right_to_left(scene):
    scene.canvas.language_code = 'he'
    dialog = open_dialog(scene)
    assert dialog.layoutDirection() == Qt.RightToLeft
    assert dialog.windowTitle().startswith('מתיחת קבוצה')


# ------------------------------------------------- with the real solver
# A few runs end to end, the dialog and src/stretch_group.py together: what the
# solver reports is what the dialog says, and what it pulls is what the canvas shows.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def crossing_list(project, names):
    import stretch_group
    found = stretch_group._Scene(project, names).found
    return sorted((tuple(sorted(x['strands'])), x['strands'][x['over']]) for x in found)


@pytest.fixture
def real(request):
    """The window with a design loaded and grouped, the real solver behind the dialog."""
    sys.modules.pop('stretch_group', None) if getattr(sys.modules.get('stretch_group'), 'calls', None) is not None else None
    import stretch_group
    from main_window import MainWindow
    from save_load_manager import apply_project_state, serialize_project_state
    win = MainWindow()
    win.show()
    canvas = win.canvas
    apply_project_state(canvas, request.param())
    panel = win.layer_panel.group_layer_manager.group_panel
    panel.create_group('stitch', list(canvas.strands))
    pump()
    names = [s.layer_name for s in canvas.strands if type(s).__name__ != 'MaskedStrand']
    project = lambda: serialize_project_state(canvas.strands, getattr(canvas, 'groups', {}), canvas)
    yield types.SimpleNamespace(win=win, canvas=canvas, panel=panel, solver=stretch_group, names=names, project=project)
    dialog = getattr(panel, '_stretch_group_dialog', None)
    if dialog is not None:
        try:
            dialog.reject()
        except RuntimeError:
            pass
    win._confirm_close_with_dirty_tabs = lambda *a, **k: True
    win.close()
    win.deleteLater()
    pump()


def loose_overhand():
    return json.loads((ROOT / "tests" / "stretch_group" / "overhand_loose.json").read_text(encoding="utf-8"))


def stitch_with_a_crossing_that_holds_nothing():
    from openstrand import project as project_files
    data = project_files.read(ROOT / "mxn_samples" / "rh" / "starting" / "json" / "mxn_rh_1x1.json")
    data["strands"].remove(next(s for s in data["strands"] if s["type"] == "MaskedStrand"))
    for number, strand in enumerate(data["strands"]):       # the app's loader places strands by index
        strand["index"] = number
    return data


def good_luck_knot_of_long_strands():
    from openstrand import project as project_files
    return project_files.read(ROOT / "src" / "samples" / "chinese_good_luck.json")


def english(key):
    from translations import translations
    return translations['en'][key]


def wait_for(test, seconds=15.0):
    end = time.time() + seconds
    while not test() and time.time() < end:
        APP.processEvents()
    return test()


@pytest.mark.parametrize("real", [loose_overhand], indirect=True)
def test_an_overhand_knot_is_named_pulled_tight_and_kept(real):
    before = crossing_list(real.project(), real.names)
    dialog = open_dialog(real)
    assert dialog.status_title.text() == english('stretch_status_tight_title')
    assert wait_for(lambda: 'overhand knot' in dialog.status_text.text())
    was = positions(real.canvas)
    preview(dialog)
    assert len(dialog._frames) == 24 and dialog.slider.value() == dialog.slider.maximum()
    assert english('stretch_reached').format(100) in dialog.status_text.text()
    assert positions(real.canvas) != was
    assert crossing_list(real.project(), real.names) == before             # on the canvas: the same knot
    dialog._commit()
    assert wait_for(lambda: not dialog.isVisible())
    assert crossing_list(real.project(), real.names) == before
    span = lambda at: max(max(v[0], v[2]) for v in at.values()) - min(min(v[0], v[2]) for v in at.values())
    assert span(positions(real.canvas)) > 1.2 * span(was)                  # the ends went out as the knot closed


@pytest.mark.parametrize("real", [stitch_with_a_crossing_that_holds_nothing], indirect=True)
def test_crossings_that_hold_nothing_are_counted_and_ringed(real):
    dialog = open_dialog(real)
    assert wait_for(lambda: english('stretch_lets_go_note').format(2) in dialog.status_text.text())
    going = [p for p in dialog._report['problems'] if p['kind'] == 'lets_go']
    assert len(going) == 2 and all(p['point'] is not None for p in going)
    assert not real.canvas.grab().isNull()                                 # the rings are painted without a slip
    assert getattr(real.canvas, 'dialog_overlay', None) is not None


@pytest.mark.parametrize("real", [good_luck_knot_of_long_strands], indirect=True)
def test_strands_too_few_stop_part_way_and_the_dialog_says_why(real):
    real.canvas.enable_third_control_point = False          # two handles a strand: too few for this knot pulled tight
    before = crossing_list(real.project(), real.names)
    dialog = open_dialog(real)
    assert not dialog.middle_check.isChecked()
    preview(dialog, seconds=90)
    assert dialog._final_report['stopped_by'] == 'strands'
    assert english('stretch_stopped_strands') in dialog.status_text.text()
    assert english('stretch_try_middle') in dialog.status_text.text()      # and what would take it further
    assert crossing_list(real.project(), real.names) == before             # what is shown is still the same knot
    dialog.reject()
    pump()
    assert crossing_list(real.project(), real.names) == before


def middle_points(canvas):
    return sorted(s.layer_name for s in canvas.strands
                  if type(s).__name__ != 'MaskedStrand' and getattr(s, 'control_point_center_locked', False))


@pytest.mark.parametrize("real", [loose_overhand], indirect=True)
def test_the_middle_control_point_is_used_only_when_ticked_and_cancel_puts_the_setting_back(real):
    real.canvas.enable_third_control_point = False          # as a fresh install has it
    was = positions(real.canvas)
    dialog = open_dialog(real)
    assert not dialog.middle_check.isChecked()
    preview(dialog, seconds=30)
    assert middle_points(real.canvas) == []                 # two handles only
    plain = dialog._final_report['fit_error']
    dialog.middle_check.setChecked(True)                    # puts the preview back and turns the setting on
    pump(0.3)
    assert real.canvas.enable_third_control_point is True and positions(real.canvas) == was
    preview(dialog, seconds=30)
    assert middle_points(real.canvas)                       # some strands now have their middle point placed
    assert dialog._final_report['fit_error'] < plain        # and follow the cord closer
    dialog.reject()
    pump()
    assert real.canvas.enable_third_control_point is False  # cancelled: the project's setting is as it was
    assert positions(real.canvas) == was and middle_points(real.canvas) == []


@pytest.mark.parametrize("real", [loose_overhand], indirect=True)
def test_stretching_with_the_middle_point_keeps_the_third_control_point_on(real):
    real.canvas.enable_third_control_point = False
    before = crossing_list(real.project(), real.names)
    dialog = open_dialog(real)
    dialog.middle_check.setChecked(True)
    pump(0.3)
    preview(dialog, seconds=30)
    placed = middle_points(real.canvas)
    dialog._commit()
    assert wait_for(lambda: not dialog.isVisible())
    assert real.canvas.enable_third_control_point is True and middle_points(real.canvas) == placed and placed
    assert crossing_list(real.project(), real.names) == before
