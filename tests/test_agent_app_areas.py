"""The agent's tools for the layer panel's right-click menu, the group panel, the
main window's buttons and the Settings dialog, run end to end: the agent's
tool, the bridge, the app's own code in a real window. Each change is checked
on the live app (and as its undo steps)."""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_app_areas_"))

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src", ROOT / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

TIGHT = ROOT / "tests" / "mask_tools" / "tight_overhand.json"


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    old_appdata = os.environ.get("APPDATA")
    os.environ["APPDATA"] = str(tmp_path_factory.mktemp("appdata"))
    cwd = os.getcwd()
    os.chdir(ROOT / "src")
    try:
        from main_window import MainWindow
        w = MainWindow()
    finally:
        os.chdir(cwd)
    w.resize(1400, 900)
    w.show()
    app.processEvents()
    yield w
    w._confirm_close_with_dirty_tabs = lambda *a, **k: True
    w.close()
    if old_appdata is None:
        os.environ.pop("APPDATA", None)
    else:
        os.environ["APPDATA"] = old_appdata


@pytest.fixture()
def tab(window, monkeypatch, tmp_path):
    """The tight overhand in a new tab, the agent's runner answered by the real bridge, the tab read."""
    from PyQt5.QtWidgets import QApplication
    from openstrand import agent
    from openstrand.app import AppError
    panel = window.agent_panel
    run = tmp_path / "run"
    run.mkdir()
    panel.out_dir = str(run)
    design = run / "overhand.json"
    design.write_text(TIGHT.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(panel, "answer", lambda reply: None)
    panel.run_mode = "auto"
    bridge = panel.bridge
    assert bridge.handle({"id": 1, "name": "open_in_new_tab", "args": {"path": str(design), "title": "Areas"}})["ok"]
    session = window.tab_manager.get_active()
    QApplication.processEvents()

    def call(name, args):          # the agent's AppClient, answered by the real bridge
        reply = bridge.handle({"id": 100, "name": name, "args": args})
        if not reply["ok"]:
            raise AppError(reply["error"])
        return reply["result"]
    runner = agent.Agent(SimpleNamespace(), tmp_path / "out", app=SimpleNamespace(call=call))
    runner.app_tool("read_tab", {"tab_id": session.id})
    return SimpleNamespace(window=window, canvas=window.canvas, bridge=bridge, runner=runner, id=session.id,
                           steps=lambda: window.canvas.undo_redo_manager.current_step)


def live(canvas, name):
    return next(s for s in canvas.strands if s.layer_name == name and not hasattr(s, "get_mask_path"))


def layers(tab, op, names, **more):
    return tab.runner.app_tool("edit_layers_in_tab", dict({"tab_id": tab.id, "layers": names, "op": op}, **more))


def groups(tab, op, group, **more):
    return tab.runner.app_tool("edit_groups_in_tab", dict({"tab_id": tab.id, "op": op, "group": group}, **more))


# ------------------------------------------------------------------ layers
def test_agent_folds_the_start_edge_and_recolors_through_the_layer_menu(tab):
    canvas = tab.canvas
    one = live(canvas, "1_1")
    assert "start edge unfolded" in project_detail(tab)
    before = tab.steps()
    summary, text = layers(tab, "start_edge", ["1_1"], value="fold")
    assert one.start_circle_stroke_color.alpha() == 255 and tab.steps() == before + 1
    assert "folded over the start edge of 1_1" in text and "start edge folded" in project_detail(tab)
    # Gold for the whole set, as Change Color does: every layer of set 1.
    layers(tab, "color", ["1_1"], value="gold")
    assert {s.color.name() for s in canvas.strands if s.layer_name.startswith("1_") and not hasattr(s, "get_mask_path")} \
        == {"#e5a13b"}
    # This layer only, with alpha.
    layers(tab, "color", ["1_4"], value="#257d9880", scope="layer")
    assert live(canvas, "1_4").color.name() == "#257d98" and live(canvas, "1_4").color.alpha() == 0x80
    assert live(canvas, "1_3").color.name() == "#e5a13b"
    layers(tab, "stroke_color", ["1_2"], value="#112233", scope="layer")
    assert live(canvas, "1_2").stroke_color.name() == "#112233" and live(canvas, "1_3").stroke_color.name() != "#112233"


def project_detail(tab):
    from openstrand import project
    return project.detail(tab.runner.workspace.data)


def test_agent_sets_widths_ends_arrows_and_styles_as_the_menu_does(tab):
    canvas = tab.canvas
    layers(tab, "width", ["1_1"], value={"width": 20, "stroke_width": 3})
    assert {(s.width, s.stroke_width) for s in canvas.strands if s.layer_name.startswith("1_")} == {(20, 3)}
    layers(tab, "width", ["1_4"], value={"width": 30, "stroke_width": 2, "elliptical_ends": True}, scope="layer")
    four = live(canvas, "1_4")
    assert (four.width, four.stroke_width, four.elliptical_end_caps) == (30, 2, True)
    assert live(canvas, "1_3").width == 20
    # A free end: an arrow, a dash, a style.
    free = next(s for s in canvas.strands if not hasattr(s, "get_mask_path") and not s.has_circles[1])
    name = free.layer_name
    layers(tab, "arrow", [name], side="end", value=True)
    layers(tab, "dash", [name], side="end", value=True)
    assert free.end_arrow_visible and free.end_extension_visible
    before = tab.steps()
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed", "depth": 0.7, "line_color": "crimson"})
    assert free.get_end_style(1)["shape"] == "pointed" and tab.steps() == before + 1
    assert f"end: arrow dash style pointed" in project_detail(tab)
    # The full arrow, then its style; the menu saves these only once it closes: one step each here.
    before = tab.steps()
    layers(tab, "full_arrow", [name], value=True)
    layers(tab, "arrow_style", [name], value={"texture": "stripes", "shaft": "dots", "head": False,
                                              "color": "teal", "transparency": 60})
    assert free.full_arrow_visible and free.arrow_texture == "stripes" and free.arrow_shaft_style == "dots"
    assert free.arrow_head_visible is False and free.arrow_transparency == 60 and free.arrow_color.name() == "#257d98"
    assert tab.steps() == before + 2
    # The same again changes nothing and says so.
    summary, text = layers(tab, "arrow", [name], side="end", value=True)
    assert "already so" in text


def test_agent_hides_shadows_and_pastes_and_is_told_when_the_app_keeps_no_step(tab):
    canvas = tab.canvas
    layers(tab, "visible", ["1_2"], value=False)
    assert live(canvas, "1_2").is_hidden
    layers(tab, "visible", ["1_2"], value=True)
    assert not live(canvas, "1_2").is_hidden
    summary, text = layers(tab, "shadow_only", ["1_3"], value=True)
    assert live(canvas, "1_3").shadow_only
    assert "keeps no undo step" in text or "in the tab" in text   # the app does not tell this change apart
    layers(tab, "shadow", ["1_4"], value={"receiver": "1_3", "visible": False, "subtract": ["1_2"]})
    store = canvas.layer_state_manager
    assert store.get_shadow_override("1_4", "1_3")["visibility"] is False
    assert store.get_subtracted_layers("1_4", "1_3") == ["1_2"]
    assert "shadow of 1_4 on 1_3: hidden, minus 1_2" in project_detail(tab)
    # Copy and paste strand data, the person's clipboard kept.
    canvas.strand_clipboard = "the person's"
    layers(tab, "width", ["1_4"], value={"width": 34, "stroke_width": 3}, scope="layer")
    layers(tab, "paste_from", ["1_3"], value={"source": "1_4", "properties": ["width"]})
    assert live(canvas, "1_3").width == 34 and canvas.strand_clipboard == "the person's"


def test_bad_layer_requests_say_what_is_wrong(tab):
    from openstrand.app import AppError
    from openstrand.errors import ToolError
    mask = next(s.layer_name for s in tab.canvas.strands if hasattr(s, "get_mask_path"))
    for op, names, more, message in [
            ("color", [mask], {"value": "gold"}, "is a mask"),
            ("color", ["1_1"], {"value": "not a color"}, "unknown color"),
            ("line", ["1_3"], {"side": "start", "value": True}, "no start line"),
            ("arrow_style", ["1_1"], {"value": {"texture": "stripes"}}, "no full arrow"),
            ("width", ["1_1"], {"value": {"width": 10}}, "stroke_width"),
            ("end_style", ["1_1"], {"side": "start", "value": {"shape": "pointed"}}, "circle covers"),
            ("start_edge", ["1_1"], {"value": "half"}, "fold"),
            ("visible", ["9_9"], {"value": True}, "no layer 9_9")]:
        with pytest.raises((AppError, ToolError), match=message):
            layers(tab, op, names, **more)


def strand_look(tab, name):
    import strand_style
    return strand_style.effective_style(live(tab.canvas, name))


def picture(tab):
    from PyQt5.QtWidgets import QApplication
    QApplication.processEvents()
    return tab.canvas.grab().toImage()


def test_agent_gives_one_strand_a_strand_style_and_the_others_stay_plain(tab):
    import strand_style
    canvas = tab.canvas
    assert not strand_style.project_enabled(canvas)
    assert "strand style (project): off" in project_detail(tab)
    mask = next(s for s in canvas.strands if hasattr(s, "get_mask_path"))
    name = mask.first_selected_strand.layer_name          # the strand on top of a crossing
    others = [s.layer_name for s in canvas.strands if not hasattr(s, "get_mask_path") and s.layer_name != name]
    plain = picture(tab)
    before = tab.steps()
    summary, text = layers(tab, "strand_style", [name], value="Tube")  # a preset, any case
    assert tab.steps() == before + 1
    assert f"{name} strand style tube" in text and "turned on for the project" in text
    assert strand_style.project_enabled(canvas) and strand_style.project_default(canvas)["preset"] == "classic"
    assert strand_style_look_is(tab, name, "tube")
    assert all(strand_look(tab, n) is None for n in others)  # classic: the plain look
    assert picture(tab) != plain                                                # and it shows
    detail = project_detail(tab)
    assert "strand style tube" in detail.split(f"strand {name}")[1].splitlines()[0]
    assert "strand style (project): on, default classic" in detail and "1 layer with a style of its own" in detail
    # Some values only: the rest from what the layer paints with now (the tube).
    layers(tab, "strand_style", [name], value={"light": 45})
    look = strand_look(tab, name)
    tube = strand_style.preset_style("tube")
    assert look["light"] == 45 and (look["edge"], look["highlight"], look["shade"]) == \
        (tube["edge"], tube["highlight"], tube["shade"])
    assert "strand style tube, light 45°" in project_detail(tab)
    summary, text = layers(tab, "strand_style", [name], value={"preset": "tube", "light": 45})
    assert "already so" in text
    # A mask follows its top strand until it gets its own.
    assert strand_style.effective_style(mask)["light"] == 45
    layers(tab, "strand_style", [mask.layer_name], value={"preset": "soft", "edge": 12})
    assert strand_style.effective_style(mask)["edge"] == 12 and f"strand style custom" in project_detail(tab)
    layers(tab, "strand_style", [mask.layer_name], value=None)
    assert strand_style.effective_style(mask)["light"] == 45
    # null: the strand follows the project default again (classic: plain).
    summary, text = layers(tab, "strand_style", [name], value=None)
    assert "follows the project default again" in text and strand_look(tab, name) is None
    # Every step undoes as one.
    steps = tab.steps()
    tab.canvas.undo_redo_manager.undo()
    assert strand_look(tab, name)["light"] == 45 and tab.steps() == steps - 1


def strand_style_look_is(tab, name, preset):
    import strand_style
    return strand_style.styles_equal(strand_look(tab, name), strand_style.preset_style(preset))


def test_agent_sets_the_strand_style_of_the_whole_design_in_one_step(tab):
    import strand_style
    canvas = tab.canvas
    layers(tab, "strand_style", ["1_4"], value="soft")   # a style of its own, kept by "all"
    names = [s.layer_name for s in canvas.strands if not hasattr(s, "get_mask_path")]
    before = tab.steps()
    summary, text = layers(tab, "strand_style", ["1_1"], value="bevel", scope="all")
    assert tab.steps() == before + 1 and "project strand style bevel" in text
    assert strand_style.project_default(canvas)["preset"] == "bevel"
    assert all(strand_style_look_is(tab, n, "bevel") for n in names if n != "1_4")
    assert strand_style_look_is(tab, "1_4", "soft")
    assert "strand style (project): on, default bevel" in project_detail(tab)
    # Every strand given, as the agent sends it for "make it look 3D": one note for the project
    # (not one naming each layer), the layer that had its own style named, one short undo step.
    before = tab.steps()
    summary, text = layers(tab, "strand_style", names, value="tube", scope="all")
    assert text.count("project strand style tube") == 1 and "1_4 had its own style" in text
    assert "1_2" not in text and tab.steps() == before + 1
    assert all(strand_style_look_is(tab, n, "tube") for n in names)
    history = project_detail(tab) + "\n" + tab.runner.app_tool("read_tab", {"tab_id": tab.id})[1]
    assert any(line.rstrip().endswith("all strands  ·  agent") and "1_2" not in line
               for line in history.splitlines() if "strand style" in line.lower())
    # Off for the project through Settings: every strand plain again.
    tab.runner.app_tool("app_settings", {"op": "set", "values": {"strand_style": False}})
    assert all(strand_look(tab, n) is None for n in names)
    assert "strand style (project): off" in project_detail(tab)
    assert all(strand_style.get_strand_style(live(canvas, n)) is None for n in names)


def test_agent_styles_one_set_as_the_menus_strand_style_does(tab):
    import strand_style
    canvas = tab.canvas
    members = [s for s in canvas.strands if s.layer_name.startswith("1_")]
    masks = [s for s in members if hasattr(s, "get_mask_path")]
    assert masks, "the overhand's masks are named after set 1"
    before = tab.steps()
    summary, text = layers(tab, "strand_style", ["1_2"], value="tube", scope="set")
    assert tab.steps() == before + 1
    assert f"set 1 strand style tube: {len(members) - len(masks)} strands and {len(masks)} masks" in text
    assert "turned on for the project" in text and strand_style.project_default(canvas)["preset"] == "classic"
    assert all(strand_style.get_strand_style(s)["preset"] == "tube" for s in members)
    history = tab.runner.app_tool("read_tab", {"tab_id": tab.id})[1]
    assert any("whole set" in line for line in history.splitlines() if line.strip().startswith("step"))
    summary, text = layers(tab, "strand_style", ["1_1"], value="tube", scope="set")
    assert "already so" in text
    # null: the whole set follows again
    layers(tab, "strand_style", ["1_3"], value=None, scope="set")
    assert all(strand_style.get_strand_style(s) is None for s in members)
    from openstrand.app import AppError
    with pytest.raises(AppError, match="is a mask"):
        layers(tab, "strand_style", [masks[0].layer_name], value="tube", scope="set")


def test_bad_strand_and_end_style_requests_say_what_is_wrong(tab):
    from openstrand.app import AppError
    from openstrand.errors import ToolError
    free = next(s for s in tab.canvas.strands if not hasattr(s, "get_mask_path") and not s.has_circles[1])
    for op, names, more, message in [
            ("strand_style", ["1_1"], {"value": "shiny"}, "classic"),
            ("strand_style", ["1_1"], {"value": {"edge": 80}}, "edge: 0 to 45"),
            ("strand_style", ["1_1"], {"value": {"glow": 3}}, "glow"),
            ("strand_style", ["1_1"], {"value": None, "scope": "all"}, "strand_style"),
            ("strand_style", ["1_1"], {"value": "tube", "scope": "group"}, "layer"),
            ("end_style", [free.layer_name], {"side": "end", "value": {"shape": "pointed", "tilt": 90}}, "tilt: -60 to 60"),
            ("end_style", [free.layer_name], {"side": "end", "value": {"shape": "pointy"}}, "pointed"),
            ("end_style", [free.layer_name], {"side": "end", "value": {"shape": "rounded", "depth": 2}}, "depth: 0 to 1"),
            ("end_style", [free.layer_name], {"side": "end", "value": {"shape": "angled", "angle": 20}}, "angle"),
            ("end_style", [free.layer_name], {"side": "end", "value": {"line_width": 0}}, "line_width: 0.5 to 100"),
            ("end_style", [free.layer_name], {"side": "end", "value": {"finish": "bow"}}, "finish: none, knot")]:
        with pytest.raises((AppError, ToolError), match=message):
            layers(tab, op, names, **more)
    import strand_style
    assert not strand_style.project_enabled(tab.canvas) and free.get_end_style(1) is None


def test_read_tab_gives_every_value_of_an_end_style(tab):
    free = next(s for s in tab.canvas.strands if not hasattr(s, "get_mask_path") and not s.has_circles[1])
    layers(tab, "end_style", [free.layer_name], side="end",
           value={"shape": "concave", "depth": 0.3, "tilt": -15, "offset": 6, "line_width": 2.5, "line_color": "#112233"})
    line = project_detail(tab).split(f"strand {free.layer_name}")[1].splitlines()[0]
    assert "end: style concave depth 0.3 tilt -15° offset +6 px line 2.5 px #112233" in line
    from openstrand import project
    assert f"{free.layer_name} end: end style concave" in "\n".join(project.styles_text(tab.runner.workspace.data))
    layers(tab, "end_style", [free.layer_name], side="end", value={"shape": "angled", "tilt": 10, "finish": "knot"})
    assert free.end_has_knot(1)
    assert "stopper knot" in project_detail(tab).split(f"strand {free.layer_name}")[1].splitlines()[0]


# ------------------------------------------------------------------ groups
def test_agent_makes_moves_rotates_and_duplicates_a_group(tab):
    canvas = tab.canvas
    one = live(canvas, "1_1")
    before = tab.steps()
    summary, text = groups(tab, "create", "Knot", sets=["1"])
    assert "Knot" in tab.window.group_layer_manager.group_panel.groups and tab.steps() == before + 1
    assert "group Knot: sets 1" in project_detail(tab)
    with pytest.raises(Exception, match="exists"):
        groups(tab, "create", "Knot", sets=["1"])
    groups(tab, "rename", "Knot", new_name="Overhand")
    panel = tab.window.group_layer_manager.group_panel
    assert "Overhand" in panel.groups and "Knot" not in panel.groups
    # Move: every strand of the group by the same offset, one step.
    start = (one.start.x(), one.start.y())
    before = tab.steps()
    groups(tab, "move", "Overhand", dx=40, dy=-25)
    assert (round(one.start.x() - start[0], 3), round(one.start.y() - start[1], 3)) == (40, -25)
    assert tab.steps() == before + 1
    # Rotate half a turn and back: where it started.
    groups(tab, "rotate", "Overhand", angle=180)
    assert abs(one.start.x() - (start[0] + 40)) > 1
    groups(tab, "rotate", "Overhand", angle=-180)
    assert abs(one.start.x() - (start[0] + 40)) < 0.5 and abs(one.start.y() - (start[1] - 25)) < 0.5
    # Turn an attached strand with a free end; its length stays.
    import math
    free = next(s for s in canvas.strands if not hasattr(s, "get_mask_path") and s.is_attachable()
                and not s.layer_name.endswith("_1"))
    length = math.dist((free.start.x(), free.start.y()), (free.end.x(), free.end.y()))
    groups(tab, "angles", "Overhand", angles={free.layer_name: 30})
    angle = math.degrees(math.atan2(free.end.y() - free.start.y(), free.end.x() - free.start.x()))
    assert abs(angle - 30) < 0.5
    assert abs(math.dist((free.start.x(), free.start.y()), (free.end.x(), free.end.y())) - length) < 0.5
    # Shadows of the whole group onto what is under each strand.
    groups(tab, "shadow", "Overhand", receivers="below", visible=False)
    assert canvas.layer_state_manager.get_shadow_override("1_3", "1_1")["visibility"] is False
    # Duplicate: a new group of new sets, on top of the original.
    had = set(panel.groups)
    summary, text = groups(tab, "duplicate", "Overhand")
    made = set(panel.groups) - had
    assert len(made) == 1 and any(s.layer_name.startswith("2_") for s in canvas.strands)
    copy = made.pop()
    groups(tab, "delete", copy)
    assert copy not in panel.groups and any(s.layer_name.startswith("2_") for s in canvas.strands)
    # The panel view: focus a group, fold and open the column.
    tab.runner.app_tool("show_group", {"op": "focus", "group": "Overhand"})
    tab.runner.app_tool("show_group", {"op": "panel", "collapsed": True})
    tab.runner.app_tool("show_group", {"op": "panel", "collapsed": False})


def test_bad_group_requests_say_what_is_wrong(tab):
    from openstrand.app import AppError
    groups(tab, "create", "G", sets=["1"])
    for op, more, message in [("move", {"dx": 5}, "dx and dy"), ("rotate", {}, "angle"),
                              ("angles", {"angles": {"1_1": 10}}, "cannot be turned"),
                              ("mask_grid", {"pairs": [["1_1", "9_9"]]}, "no strand 9_9"),
                              ("rename", {"new_name": "G"}, "different")]:
        with pytest.raises(AppError, match=message):
            groups(tab, op, "G", **more)
    with pytest.raises(AppError, match="no group Nope"):
        groups(tab, "delete", "Nope")
    with pytest.raises(AppError, match="no set 7"):
        groups(tab, "create", "H", sets=["7"])


# ------------------------------------------------------------- main window
def window_op(tab, op, **more):
    return tab.runner.app_tool("app_window", dict({"tab_id": tab.id, "op": op}, **more))


def test_agent_uses_the_view_buttons_without_touching_the_design(tab):
    from PyQt5.QtCore import QPointF
    canvas, panel = tab.canvas, tab.window.layer_panel
    before, version = tab.steps(), tab.runner.workspace.tab_version
    window_op(tab, "zoom", value="reset")
    summary, text = window_op(tab, "zoom", value="in", steps=2)
    assert round(canvas.zoom_factor, 4) == 1.21 and "zoom 121 %" in text
    # A percent zooms about the middle of the view: what is there stays there.
    middle = QPointF(canvas.width() / 2, canvas.height() / 2)
    under = canvas.screen_to_canvas(middle)
    window_op(tab, "zoom", value=250)
    again = canvas.canvas_to_screen(under)
    assert canvas.zoom_factor == 2.5 and abs(again.x() - middle.x()) < 0.01 and abs(again.y() - middle.y()) < 0.01
    # Fit on one strand: up close, in the middle.
    one = live(canvas, "1_3")
    window_op(tab, "zoom", value="fit", layers=["1_3"])
    box = tab.bridge.layers_box(["1_3"])
    middle_of = canvas.canvas_to_screen(QPointF((box[0] + box[2]) / 2, (box[1] + box[3]) / 2))
    assert abs(middle_of.x() - canvas.width() / 2) < 0.5 and abs(middle_of.y() - canvas.height() / 2) < 0.5
    window_op(tab, "center")
    window_op(tab, "zoom", value="fit")
    # The toggles, as their buttons leave them.
    shown = canvas.show_grid
    window_op(tab, "grid", value=not shown)
    assert canvas.show_grid is (not shown) and tab.window.toggle_grid_button.isChecked() is shown
    window_op(tab, "grid", value=shown)
    window_op(tab, "names", value=True)
    assert canvas.should_draw_names and panel.should_draw_names
    window_op(tab, "names", value=False)
    window_op(tab, "layer_tab", value="masks")
    assert panel.layer_tab == "masks" and panel.masks_tab_button.isChecked()
    window_op(tab, "layer_tab", value="strands")
    assert panel.layer_tab == "strands" and panel.strands_tab_button.isChecked()
    window_op(tab, "mode", value="move")
    assert tab.window.current_mode == "move"
    window_op(tab, "mode", value="attach")
    summary, text = window_op(tab, "select", layer="1_2")
    assert canvas.selected_strand.layer_name == "1_2" and "selected 1_2" in text
    window_op(tab, "deselect")
    assert canvas.selected_strand is None
    # Nothing of the design changed: no step, the same version.
    assert tab.steps() == before and tab.bridge.version(tab.window.tab_manager.get_active()) == version
    assert one in canvas.strands
    from openstrand.app import AppError
    for op, more, message in [("zoom", {"value": 1000}, "10 to 500"), ("select", {"layer": "9_9"}, "no layer 9_9"),
                              ("mode", {"value": "fly"}, "mode: value"), ("grid", {"value": "yes"}, "true or false")]:
        with pytest.raises(AppError, match=message):
            window_op(tab, op, **more)


def test_agent_draws_undoes_deletes_and_locks_with_the_window_buttons(tab):
    from openstrand.app import AppError
    canvas, panel = tab.canvas, tab.window.layer_panel
    before = tab.steps()
    summary, text = window_op(tab, "new_strand", start=[100, 100], end=[300, 140])
    made = next(s for s in canvas.strands if s.layer_name.endswith("_1") and s.layer_name != "1_1")
    # Saved as the app saves a strand drawn by hand (its step comes a moment after the strand;
    # the app records it twice, and one Undo takes back both, as for the person).
    assert tab.steps() > before and made.layer_name in text
    assert any(s["layer_name"] == made.layer_name for s in tab.runner.workspace.data["strands"])  # read back
    window_op(tab, "undo")
    assert made not in canvas.strands and tab.steps() == before
    window_op(tab, "redo")
    assert any(s.layer_name == made.layer_name for s in canvas.strands) and tab.steps() > before
    # The toolbar's Points and Shadow, their buttons following.
    window_op(tab, "points", value=False)
    assert canvas.show_control_points is False and not tab.window.toggle_control_points_button.isChecked()
    window_op(tab, "points", value=True)
    window_op(tab, "shadow", value=not canvas.shadow_enabled)
    assert tab.window.toggle_shadow_button.isChecked() is bool(canvas.shadow_enabled)
    # Lock 1_1: lock mode on, that layer locked; then off.
    window_op(tab, "lock", value=True, layers=["1_1"])
    one = canvas.strands.index(live(canvas, "1_1"))
    assert panel.lock_mode and panel.locked_layers == {one}
    with pytest.raises(AppError, match="locked"):
        window_op(tab, "delete", layers=["1_1"])
    window_op(tab, "lock", value=False)
    assert not panel.lock_mode
    # Delete the new set; a strand joined at both ends cannot be deleted.
    window_op(tab, "delete", layers=[made.layer_name])
    assert not any(s.layer_name.split("_")[0] == made.layer_name.split("_")[0] for s in canvas.strands)
    joined = next(s for s in canvas.strands if not hasattr(s, "get_mask_path") and all(s.has_circles)
                  and not getattr(s, "knot_connections", None))
    with pytest.raises(AppError, match="cannot be deleted"):
        window_op(tab, "delete", layers=[joined.layer_name])
    levels = canvas.level_count
    window_op(tab, "new_level")
    assert canvas.level_count == levels + 1
    # Delete All on the Masks tab, answered Yes; one undo brings them back.
    masks = [s.layer_name for s in canvas.strands if hasattr(s, "get_mask_path")]
    assert masks
    window_op(tab, "delete_all", value="masks")
    assert not any(hasattr(s, "get_mask_path") for s in canvas.strands)
    window_op(tab, "undo")
    assert sorted(s.layer_name for s in canvas.strands if hasattr(s, "get_mask_path")) == sorted(masks)
    # The person changes the tab: the agent's next edit is refused until it reads again.
    live(canvas, "1_1").start.setX(live(canvas, "1_1").start.x() + 5)
    with pytest.raises(AppError, match="changed since you read it"):
        window_op(tab, "new_level")
    tab.runner.app_tool("read_tab", {"tab_id": tab.id})
    window_op(tab, "undo")


def test_agent_saves_the_tab_and_the_view_as_files(tab, tmp_path):
    import json
    from openstrand.app import AppError
    from PyQt5.QtGui import QImage
    session = tab.window.tab_manager.get_active()
    path = tmp_path / "saved.json"
    summary, text = window_op(tab, "save", path=str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "OpenStrandStudioHistory" and session.file_path == str(path)
    window_op(tab, "save")  # its own file now: no path, no overwrite needed
    image = tmp_path / "view"
    summary, text = window_op(tab, "save_image", path=str(image))
    picture = QImage(str(image) + ".png")
    assert picture.width() == tab.canvas.width() * 4 and picture.height() == tab.canvas.height() * 4
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    for more, message in [({"path": str(other)}, "exists: give overwrite"), ({"path": "saved.json"}, "full path"),
                          ({"path": str(tmp_path / "nope" / "a.json")}, "no folder"),
                          ({"path": str(tmp_path / "a.txt")}, "ending in .json")]:
        with pytest.raises(AppError, match=message):
            window_op(tab, "save", **more)
    # Another file is never replaced without the person's yes, in auto mode too.
    args = {"op": "save", "path": str(other), "overwrite": True, "tab_id": tab.id}
    for call_id, allowed in ((31, False), (32, True)):
        assert tab.bridge.handle({"id": call_id, "name": "window_file", "args": args}) is None
        assert other.read_text(encoding="utf-8") == "{}"
        card = [e for e in tab.window.agent_panel.entries if e["kind"] == "confirm"][-1]
        assert "replacing the file there now" in card["what"][2]
        assert tab.bridge.decide(call_id, allowed)["ok"] is allowed
    assert json.loads(other.read_text(encoding="utf-8"))["type"] == "OpenStrandStudioHistory"


# ---------------------------------------------------------------- settings
@pytest.fixture()
def kept_settings(tab):
    """The settings as they were, and the repo's copy of the settings file, put back after."""
    copy = ROOT / "user_settings.txt"
    text = copy.read_bytes() if copy.exists() else None
    dialog = tab.window.settings_dialog
    keys = ("theme", "control_points_selected_only", "shadow_color", "default_strand_width", "sounds",
            "curve_shape", "language")
    old = {key: tab.bridge.setting_value(key) for key in keys}
    yield old
    reply = tab.bridge.handle({"id": 9, "name": "settings", "args": {"values": old}})  # the old values set back
    dialog.hide()
    assert reply["ok"], reply
    assert {key: tab.bridge.setting_value(key) for key in keys} == old
    if text is not None:
        copy.write_bytes(text)


def test_agent_reads_and_changes_settings_as_the_dialog_does(tab, kept_settings):
    from PyQt5.QtGui import QColor
    canvas, dialog = tab.canvas, tab.window.settings_dialog
    summary, text = tab.runner.app_tool("read_settings", {})
    assert "control_points_selected_only = " in text and "[selected_strand]" in text and "theme = " in text
    steps = tab.steps()
    # Control points of the selected strand only: the checkbox and the canvas, as OK leaves them.
    summary, text = tab.runner.app_tool("app_settings", {"op": "set", "values": {"control_points_selected_only": True}})
    assert canvas.show_cp_selected_only and dialog.show_cp_selected_only_checkbox.isChecked()
    assert "Old values" in text and tab.steps() == steps
    # Dark mode: the window, the canvas and the dialog's own combobox.
    tab.runner.app_tool("app_settings", {"op": "set", "values": {"theme": "dark"}})
    assert tab.window.current_theme == "dark" and dialog.theme_combobox.currentData() == "dark"
    # A color through its chooser: every strand's shadow too.
    tab.runner.app_tool("app_settings", {"op": "set", "values": {"shadow_color": "#11223344"}})
    assert canvas.default_shadow_color == QColor(0x11, 0x22, 0x33, 0x44)
    assert all(s.shadow_color == QColor(0x11, 0x22, 0x33, 0x44) for s in canvas.strands if hasattr(s, "shadow_color"))
    # Default Strand Width: 6 grid squares, half of it the color.
    tab.runner.app_tool("app_settings", {"op": "set", "values": {"default_strand_width": {"squares": 6,
                                                                                          "color_percent": 50}}})
    assert (canvas.strand_width, canvas.stroke_width) == (69, 34)
    from openstrand.app import AppError
    for values, message in [({"third_control_point": False, "curvature_bias": True}, "needs third_control_point"),
                            ({"nope": 1}, "no setting nope"), ({"shadow_blur_steps": 1000}, "1..100"),
                            ({"theme": "pink"}, "default / light / dark"), ({"sounds": "on"}, "true/false")]:
        with pytest.raises((AppError, Exception), match=message):
            tab.runner.app_tool("app_settings", {"op": "set", "values": values})
    tab.runner.app_tool("app_settings", {"op": "show", "page": "selected_strand"})
    assert dialog.isVisible() and dialog.categories_list.currentRow() == 2


def test_agent_sets_the_project_strand_style_in_settings_with_one_undo_step(tab, kept_settings):
    import strand_style
    canvas = tab.canvas
    summary, text = tab.runner.app_tool("read_settings", {})
    assert "[selected_strand]" in text and "- strand_style = False" in text and "strand_style_default = " in text
    old = (strand_style.project_enabled(canvas), strand_style.project_default(canvas))
    steps = tab.steps()
    try:
        summary, text = tab.runner.app_tool("app_settings", {"op": "set", "values": {
            "strand_style": True, "strand_style_default": "Tube"}})
        assert strand_style.project_enabled(canvas) and strand_style.project_default(canvas)["preset"] == "tube"
        assert tab.steps() == steps + 1
        assert "strand style (project): on, default tube" in project_detail(tab)  # the tab was read again
        # Some values: the rest from the project's default.
        tab.runner.app_tool("app_settings", {"op": "set", "values": {"strand_style_default": {"light": 60}}})
        record = strand_style.project_default(canvas)
        assert record["light"] == 60 and record["edge"] == strand_style.preset_style("tube")["edge"]
        # Undo in the tab, then another setting: the Settings section is reloaded from the
        # project first, so the theme change does not put the undone style back.
        canvas.undo_redo_manager.undo()
        assert strand_style.project_default(canvas)["light"] == 135
        tab.runner.app_tool("app_settings", {"op": "set", "values": {"theme": "dark"}})
        assert strand_style.project_default(canvas)["light"] == 135
        summary, text = tab.runner.app_tool("read_settings", {})
        assert "'preset': 'tube'" in text and "'light': 135" in text
        from openstrand.app import AppError
        for values, message in [({"strand_style_default": "shiny"}, "classic"),
                                ({"strand_style_default": {"shade": 200}}, "shade: 0 to 100"),
                                ({"strand_style": "yes"}, "true/false")]:
            with pytest.raises((AppError, Exception), match=message):
                tab.runner.app_tool("app_settings", {"op": "set", "values": values})
        # A material: its pattern strength and size are read and reported like the other values.
        tab.runner.app_tool("app_settings", {"op": "set", "values": {
            "strand_style_default": {"preset": "rope", "pattern": 30}}})
        summary, text = tab.runner.app_tool("app_settings", {"op": "set", "values": {
            "strand_style_default": {"pattern": 80, "scale": 150}}})
        record = strand_style.project_default(canvas)
        assert (record["texture"], record["pattern"], record["scale"]) == ("rope", 80, 150)
        assert "nothing to change" not in summary + text and "strand_style_default" in summary + text
        summary, text = tab.runner.app_tool("read_settings", {})
        assert "'texture': 'rope'" in text and "'pattern': 80" in text and "'scale': 150" in text
        # what was read, given back, changes nothing
        read = tab.bridge.setting_value("strand_style_default")
        summary, text = tab.runner.app_tool("app_settings", {"op": "set", "values": {"strand_style_default": read}})
        assert "nothing to change" in summary + text and strand_style.project_default(canvas) == record
    finally:
        tab.runner.app_tool("app_settings", {"op": "set", "values": {
            "strand_style": old[0], "strand_style_default": dict(old[1])}})


def test_settings_from_another_tab_never_restyle_this_one(tab, kept_settings):
    """The Strand Style section left showing one project must not be applied over another:
    any setting the agent changes applies the whole dialog, the section included."""
    import strand_style
    window, bridge = tab.window, tab.bridge
    layers(tab, "strand_style", ["1_1"], value="tube", scope="all")
    window.settings_dialog.strand_style_section.load_from_canvas()   # Settings showing this tab
    plain = Path(window.agent_panel.out_dir) / "plain.json"
    plain.write_text(TIGHT.read_text(encoding="utf-8"), encoding="utf-8")
    reply = bridge.handle({"id": 2, "name": "open_in_new_tab", "args": {"path": str(plain), "title": "Plain"}})
    assert reply["ok"], reply
    canvas = window.canvas                       # the tabs share the canvas: it shows the plain one now
    assert not strand_style.project_enabled(canvas)
    sounds = bridge.setting_value("sounds")
    reply = bridge.handle({"id": 3, "name": "settings", "args": {"values": {"sounds": not sounds}}})
    assert reply["ok"], reply
    assert not strand_style.project_enabled(canvas)                      # the plain tab stays plain
    assert bridge.handle({"id": 4, "name": "settings", "args": {"values": {"sounds": sounds}}})["ok"]
    reply = bridge.handle({"id": 5, "name": "switch_tab", "args": {"tab_id": tab.id}})
    assert reply["ok"], reply
    assert strand_style.project_enabled(canvas)                          # and the first keeps its tube
    assert strand_style.project_default(canvas)["preset"] == "tube"


def test_settings_and_window_changes_wait_for_the_person_in_ask_mode(tab, kept_settings):
    panel, bridge = tab.window.agent_panel, tab.bridge
    sounds = tab.bridge.setting_value("sounds")
    panel.run_mode = "ask"
    try:
        assert bridge.handle({"id": 41, "name": "settings", "args": {"values": {"sounds": not sounds}}}) is None
        card = panel.entries[-1]
        assert card["kind"] == "confirm" and card["what"][0] == "settings" and "sounds" in card["what"][2]
        assert tab.bridge.setting_value("sounds") is sounds  # nothing yet
        assert bridge.decide(41, True)["ok"] and tab.bridge.setting_value("sounds") is (not sounds)
        version = tab.runner.workspace.tab_version
        call = {"id": 42, "name": "window", "args": {"tab_id": tab.id, "op": "new_level", "version": version}}
        assert bridge.handle(call) is None and panel.entries[-1]["what"][0] == "window"
        assert "add a new level" in panel.entries[-1]["what"][2]
        assert bridge.decide(42, False)["error"] == "the person declined this change"
        # The view needs no Allow: it changes nothing of the design.
        assert bridge.handle({"id": 43, "name": "window_view", "args": {"op": "zoom", "value": "reset"}})["ok"]
    finally:
        panel.run_mode = "auto"


def test_settings_restyle_after_a_color_dialog(window):
    """A color chooser leaves its QColorDialog under Settings; Qt made its spin boxes, so their
    Python side (the -/+ buttons' layout) is gone by the next restyle. Changing the theme then
    raised AttributeError: '_segmented_layout' (and in a slot, aborted the app)."""
    import gc
    from PyQt5.QtWidgets import QColorDialog
    from segmented_spin_box import upgrade_and_style_all
    dialog = window.settings_dialog
    left = QColorDialog(dialog)  # what a chooser leaves behind
    try:
        upgrade_and_style_all(dialog, "dark")
        gc.collect()
        upgrade_and_style_all(dialog, "default")
    finally:
        left.setParent(None)
        left.deleteLater()
