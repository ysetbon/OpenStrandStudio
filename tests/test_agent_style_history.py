"""The agent's tools end to end on the real app, for what a person most often asks of
them and what must never be lost on the way: end styles (Stylize End Side) and
strand styles (Strand Style…) of every kind, undo and redo of each change, save
and load, and the group panel. Every change goes in as the agent sends it
(edit_layers_in_tab, edit_groups_in_tab, app_window, read_tab, read_tab_step),
through the bridge, into the app's own code in a real window; every check is
made on the live canvas, its undo history and the file the app writes.

test_agent_app_areas.py covers each op once; this file checks that each change
undoes back to exactly the tab before it, redoes to exactly the tab after it,
survives a save and a load, and keeps to its own strand, end, set and group.
"""
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_style_history_"))

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src", ROOT / "scripts", ROOT / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from test_agent_app_areas import TIGHT, groups, layers, live, window, window_op  # noqa: E402,F401

SHAPES = ('angled', 'rounded', 'pointed', 'notched', 'concave')
PRESETS = ('bevel', 'tube', 'soft', 'rope', 'braid', 'leather', 'gloss', 'wood', 'stripes', 'yarn', 'strap')


# --------------------------------------------------------------------------- fixtures
def open_design(window, path, title):
    """Open a design file in a new tab with the app's own loader, as Load does."""
    from PyQt5.QtWidgets import QApplication
    reply = window.agent_panel.bridge.handle({"id": 1, "name": "open_in_new_tab",
                                              "args": {"path": str(path), "title": title}})
    assert reply["ok"], reply
    QApplication.processEvents()
    return window.tab_manager.get_active()


def between_requests(seconds=0.06):
    """The app's event loop runs between two of the agent's requests (each one goes out
    as a line, through the panel, and back): the timers the app's own code started (a
    deferred undo save, the layer panel's refresh) fire there, as they do in the app."""
    import time
    from PyQt5.QtWidgets import QApplication
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)


def agent_on(window, session, out):
    """An agent whose app calls are answered by the real bridge, with the tab read."""
    from openstrand import agent
    from openstrand.app import AppError
    bridge = window.agent_panel.bridge

    def call(name, args):
        between_requests()
        reply = bridge.handle({"id": 100, "name": name, "args": args})
        if not reply["ok"]:
            raise AppError(reply["error"])
        return reply["result"]
    runner = agent.Agent(SimpleNamespace(), out, app=SimpleNamespace(call=call))
    runner.app_tool("read_tab", {"tab_id": session.id})
    return runner


@pytest.fixture()
def tab(window, monkeypatch, tmp_path):
    """The tight overhand in a new tab, plus a free strand of its own (set 2, both ends
    free), and the agent reading it."""
    panel = window.agent_panel
    run = tmp_path / "run"
    run.mkdir()
    panel.out_dir = str(run)
    monkeypatch.setattr(panel, "answer", lambda reply: None)
    panel.run_mode = "auto"
    design = run / "overhand.json"
    design.write_text(TIGHT.read_text(encoding="utf-8"), encoding="utf-8")
    session = open_design(window, design, "Style history")
    runner = agent_on(window, session, tmp_path / "out")
    t = SimpleNamespace(window=window, canvas=window.canvas, bridge=panel.bridge, runner=runner, id=session.id,
                        session=session, tmp=tmp_path,
                        steps=lambda: window.canvas.undo_redo_manager.current_step,
                        top=lambda: window.canvas.undo_redo_manager.max_step)
    window_op(t, "new_strand", start=[120, 620], end=[520, 600])
    t.free = next(s.layer_name for s in window.canvas.strands
                  if s.layer_name.endswith("_1") and s.layer_name != "1_1")
    return t


def state(tab):
    """Everything of the tab that a change, an undo or a load must keep: every strand with
    its points and looks, the groups and the project's strand style, as the app saves them.
    Read as the agent or the person sees it: after the event loop ran (an undo or redo puts
    the joints' circles back a moment after it loads the step)."""
    between_requests()
    data = tab.window.agent_canvas_snapshot()
    keep = {"strands": data.get("strands") or [], "groups": data.get("groups") or {},
            "strand_style": data.get("strand_style"), "shadow_overrides": data.get("shadow_overrides") or {}}
    return json.loads(json.dumps(keep, sort_keys=True, default=str))


def same(a, b):
    """Two states, the same to a thousandth of a pixel (an undo reloads floats through JSON)."""
    def round_all(value):
        if isinstance(value, float):
            return round(value, 3)
        if isinstance(value, dict):
            return {k: round_all(v) for k, v in value.items()}
        if isinstance(value, list):
            return [round_all(v) for v in value]
        return value
    return round_all(a) == round_all(b)


def differences(a, b, path="", out=None):
    """Where two states differ, as short lines (for a failing check's message)."""
    out = [] if out is None else out
    if len(out) >= 8:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: only in {'the first' if k in a else 'the second'}")
            else:
                differences(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            differences(x, y, f"{path}[{i}]", out)
    elif isinstance(a, float) and isinstance(b, float):
        if abs(a - b) > 1e-3:
            out.append(f"{path}: {a:.3f} != {b:.3f}")
    elif a != b:
        out.append(f"{path}: {str(a)[:60]} != {str(b)[:60]}")
    return out


def strand(tab, name):
    return live(tab.canvas, name)


def end_style(tab, name, side=1):
    return strand(tab, name).get_end_style(side)


def look(tab, name):
    import strand_style
    return strand_style.effective_style(live(tab.canvas, name))


def layer(tab, name):
    """A strand or a mask, by its layer name."""
    return next(s for s in tab.canvas.strands if s.layer_name == name)


def own_look(tab, name):
    import strand_style
    return strand_style.get_strand_style(layer(tab, name))


def picture(tab):
    from PyQt5.QtWidgets import QApplication
    QApplication.processEvents()
    tab.canvas.update()
    QApplication.processEvents()
    return tab.canvas.grab().toImage()


def read(tab):
    return tab.runner.app_tool("read_tab", {"tab_id": tab.id})


def undo(tab, steps=1):
    return window_op(tab, "undo", steps=steps)


def redo(tab, steps=1):
    return window_op(tab, "redo", steps=steps)


def checked(tab, change):
    """Make a change with the agent; check it is undone to exactly the tab before it and
    redone to exactly the tab after it, through the agent's own Undo and Redo. Returns
    (before, after, the change's reply)."""
    before, at = state(tab), tab.steps()
    reply = change()
    after, now = state(tab), tab.steps()
    assert now > at, f"the change made no undo step: {reply}"
    assert not same(before, after), f"the change changed nothing: {reply}"
    undo(tab)                                   # one click of Undo takes back the whole change
    # (Delete and Delete All keep the tab before them as a step of their own, so Undo
    # can land on that copy rather than on the step before.)
    assert at <= tab.steps() < now and same(state(tab), before), ("undo did not give back the tab before the change: "
                                                         f"{differences(before, state(tab))}")
    redo(tab)
    # One click of Redo gives the change back; where the app keeps a change as two identical
    # entries (a new strand), Redo stops on the first of them, as for the person.
    assert at < tab.steps() <= now and same(state(tab), after), ("redo did not give back the tab after the change: "
                                                        f"{differences(after, state(tab))}")
    return before, after, reply


def save(tab, name="saved.json"):
    """Save the tab with the agent's Save, in the request's folder (only designs from there
    may be opened by the agent's bridge)."""
    path = Path(tab.window.agent_panel.out_dir) / name
    window_op(tab, "save", path=str(path), overwrite=True)
    return path


def reload(tab, path, title="Loaded"):
    """Load a saved file in a new tab, as Load does, and point the agent at it."""
    session = open_design(tab.window, path, title)
    runner = agent_on(tab.window, session, tab.tmp / f"out_{title}")
    return SimpleNamespace(**dict(vars(tab), runner=runner, id=session.id, session=session))


# =========================================================================== end styles
@pytest.mark.parametrize("shape", SHAPES)
def test_every_end_shape_is_one_step_that_undoes_and_redoes_exactly(tab, shape):
    name = tab.free
    plain = picture(tab)
    value = {"shape": shape, "depth": 0.7, "tilt": 20 if shape != "angled" else 25, "offset": 4}
    before, after, (summary, text) = checked(
        tab, lambda: layers(tab, "end_style", [name], side="end", value=value))
    record = end_style(tab, name)
    assert record["shape"] == shape and record["offset"] == 4
    if shape != "angled":
        assert record["depth"] == pytest.approx(0.7)
    assert record["tilt"] == pytest.approx(value["tilt"])
    assert end_style(tab, name, 0) is None            # the other end stays plain
    assert picture(tab) != plain                      # and the end shows it
    assert f"end: style {shape}" in strand_line(tab, name)    # and read_tab tells the agent


def strand_line(tab, name):
    """read_tab's line for one strand."""
    return next(line for line in read(tab)[1].splitlines() if line.strip().startswith(f"strand {name}:"))


def test_end_style_on_the_start_and_both_ends(tab):
    name = tab.free
    checked(tab, lambda: layers(tab, "end_style", [name], side="start", value={"shape": "pointed"}))
    assert end_style(tab, name, 0)["shape"] == "pointed" and end_style(tab, name, 1) is None
    # both_ends: one step, both ends alike
    before = tab.steps()
    layers(tab, "end_style", [name], side="end", value={"shape": "notched", "depth": 0.4, "both_ends": True})
    assert tab.steps() == before + 1
    assert end_style(tab, name, 0)["shape"] == end_style(tab, name, 1)["shape"] == "notched"
    undo(tab)
    assert end_style(tab, name, 0)["shape"] == "pointed" and end_style(tab, name, 1) is None


def test_straight_takes_the_style_off_and_values_not_given_go_back_to_plain(tab):
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "rounded", "depth": 0.9, "tilt": 30})
    layers(tab, "end_style", [name], side="end", value={"shape": "rounded"})
    record = end_style(tab, name)
    assert record["depth"] == pytest.approx(0.5) and record["tilt"] == 0  # not kept from before
    layers(tab, "end_style", [name], side="end", value={"shape": "straight"})
    assert end_style(tab, name) is None
    undo(tab)
    assert end_style(tab, name)["shape"] == "rounded"


def test_a_straight_end_can_still_be_extended_or_trimmed(tab):
    name = tab.free
    s = strand(tab, name)
    end = (s.end.x(), s.end.y())
    longer = picture(tab)
    layers(tab, "end_style", [name], side="end", value={"shape": "straight", "offset": 25})
    record = end_style(tab, name)
    assert record is not None and record["offset"] == 25
    assert (strand(tab, name).end.x(), strand(tab, name).end.y()) == end   # the endpoint itself stays
    assert picture(tab) != longer
    layers(tab, "end_style", [name], side="end", value={"shape": "straight", "offset": -25})
    assert end_style(tab, name)["offset"] == -25


def test_side_line_hidden_thickened_and_recoloured(tab):
    name = tab.free
    layers(tab, "end_style", [name], side="end",
           value={"shape": "pointed", "line_width": 6, "line_color": "#ff0000"})
    record = end_style(tab, name)
    assert record["line_width"] == 6 and record["line_color"].name() == "#ff0000"
    with_line = picture(tab)
    checked(tab, lambda: layers(tab, "end_style", [name], side="end",
                                value={"shape": "pointed", "line_width": 6, "line_color": "#ff0000",
                                       "show_line": False}))
    assert strand(tab, name).end_line_visible is False
    assert picture(tab) != with_line


def test_a_stopper_knot_finish_ties_undoes_and_comes_off_with_straight(tab):
    name = tab.free
    plain = picture(tab)
    checked(tab, lambda: layers(tab, "end_style", [name], side="end", value={"shape": "angled", "finish": "knot"}))
    assert strand(tab, name).end_has_knot(1) and not strand(tab, name).end_has_knot(0)
    knotted = picture(tab)
    assert knotted != plain
    layers(tab, "end_style", [name], side="end", value={"shape": "straight"})
    assert not strand(tab, name).end_has_knot(1)
    undo(tab)
    assert strand(tab, name).end_has_knot(1)


def test_the_same_end_style_twice_makes_no_second_step(tab):
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "concave", "depth": 0.3})
    steps = tab.steps()
    summary, text = layers(tab, "end_style", [name], side="end", value={"shape": "concave", "depth": 0.3})
    assert "already so" in text and tab.steps() == steps


def test_end_styles_on_joints_are_refused_and_change_nothing(tab):
    from openstrand.app import AppError
    from openstrand.errors import ToolError
    before, steps = state(tab), tab.steps()
    joined = next(s.layer_name for s in tab.canvas.strands
                  if not hasattr(s, "get_mask_path") and all(s.has_circles))
    for side in ("start", "end"):
        with pytest.raises((AppError, ToolError)):
            layers(tab, "end_style", [joined], side=side, value={"shape": "pointed"})
    attached = next(s.layer_name for s in tab.canvas.strands
                    if type(s).__name__ == "AttachedStrand" and not s.has_circles[1])
    with pytest.raises((AppError, ToolError)):
        layers(tab, "end_style", [attached], side="start", value={"shape": "pointed"})
    assert tab.steps() == steps and same(state(tab), before)


def test_an_end_style_after_the_person_changed_the_tab_is_refused(tab):
    from openstrand.app import AppError
    name = tab.free
    tab.canvas.undo_redo_manager.undo()            # the person undoes the new strand
    with pytest.raises(AppError, match="changed since you read it"):
        layers(tab, "end_style", ["1_2"], side="end", value={"shape": "pointed"})
    assert end_style(tab, "1_2") is None
    tab.canvas.undo_redo_manager.redo()
    read(tab)
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed"})
    assert end_style(tab, name)["shape"] == "pointed"


def test_end_style_waits_for_allow_in_ask_mode_and_plan_mode_refuses(tab):
    from openstrand.app import AppError
    panel, bridge = tab.window.agent_panel, tab.bridge
    name = tab.free
    call = {"id": 77, "name": "edit_layers", "args": {
        "tab_id": tab.id, "layers": [name], "op": "end_style", "side": "end",
        "value": {"shape": "rounded"}, "version": tab.runner.workspace.tab_version}}
    panel.run_mode = "ask"
    try:
        assert bridge.handle(call) is None and end_style(tab, name) is None
        assert bridge.decide(77, False)["error"] == "the person declined this change"
        assert end_style(tab, name) is None
        assert bridge.handle(dict(call, id=78)) is None
        assert bridge.decide(78, True)["ok"] and end_style(tab, name)["shape"] == "rounded"
        panel.run_mode = "plan"
        read(tab)
        with pytest.raises(AppError, match="plan mode"):
            layers(tab, "end_style", [name], side="end", value={"shape": "pointed"})
        assert end_style(tab, name)["shape"] == "rounded"
    finally:
        panel.run_mode = "auto"


def test_read_tab_step_shows_the_end_before_the_style(tab):
    name = tab.free
    step = tab.steps()
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed"})
    summary, text = tab.runner.app_tool("read_tab_step", {"tab_id": tab.id, "step": step})
    line = next(l for l in text.splitlines() if l.strip().startswith(f"strand {name}"))
    assert "pointed" not in line
    summary, text = read(tab)
    line = next(l for l in text.splitlines() if l.strip().startswith(f"strand {name}"))
    assert "style pointed" in line


# =========================================================================== strand styles
@pytest.mark.parametrize("preset", PRESETS)
def test_every_strand_style_is_one_step_that_undoes_and_redoes_exactly(tab, preset):
    import strand_style
    name = tab.free
    plain = picture(tab)
    assert not strand_style.project_enabled(tab.canvas)
    checked(tab, lambda: layers(tab, "strand_style", [name], value=preset))
    assert strand_style.styles_equal(look(tab, name), strand_style.preset_style(preset))
    assert all(look(tab, s.layer_name) is None for s in tab.canvas.strands
               if not hasattr(s, "get_mask_path") and s.layer_name != name)
    assert picture(tab) != plain
    undo(tab)
    assert not strand_style.project_enabled(tab.canvas) and look(tab, name) is None


def test_strand_style_values_build_on_what_the_layer_paints_with(tab):
    import strand_style
    name = tab.free
    layers(tab, "strand_style", [name], value="rope")
    layers(tab, "strand_style", [name], value={"pattern": 80, "scale": 150})
    record = look(tab, name)
    rope = strand_style.preset_style("rope")
    assert (record["texture"], record["pattern"], record["scale"]) == ("rope", 80, 150)
    assert (record["edge"], record["highlight"], record["shade"]) == (rope["edge"], rope["highlight"], rope["shade"])
    undo(tab)
    assert strand_style.styles_equal(look(tab, name), rope)


@pytest.mark.parametrize("value, message", [
    ("shiny", "classic"), ({"edge": 46}, "edge: 0 to 45"), ({"highlight": 101}, "highlight"),
    ({"shade": -1}, "shade"), ({"scale": 10}, "scale"), ({"pattern": 101}, "pattern"),
    ({"texture": "velvet"}, "texture"), ({"glow": 1}, "glow")])
def test_bad_strand_style_values_change_nothing(tab, value, message):
    from openstrand.app import AppError
    from openstrand.errors import ToolError
    before, steps = state(tab), tab.steps()
    with pytest.raises((AppError, ToolError), match=message):
        layers(tab, "strand_style", [tab.free], value=value)
    assert tab.steps() == steps and same(state(tab), before)


def test_set_scope_styles_the_set_and_its_masks_and_undoes_as_one(tab):
    import strand_style
    members = [s.layer_name for s in tab.canvas.strands if s.layer_name.startswith("1_")]
    before, after, _ = checked(tab, lambda: layers(tab, "strand_style", ["1_3"], value="braid", scope="set"))
    assert all(own_look(tab, n)["preset"] == "braid" for n in members)
    assert own_look(tab, tab.free) is None and look(tab, tab.free) is None   # set 2 untouched
    undo(tab)
    assert all(own_look(tab, n) is None for n in members) and not strand_style.project_enabled(tab.canvas)


def test_all_scope_is_the_project_default_and_undo_turns_the_look_off_again(tab):
    import strand_style
    layers(tab, "strand_style", ["1_4"], value="leather")        # a style of its own
    checked(tab, lambda: layers(tab, "strand_style", ["1_1"], value="gloss", scope="all"))
    assert strand_style.project_enabled(tab.canvas)
    assert strand_style.project_default(tab.canvas)["preset"] == "gloss"
    assert strand_style.styles_equal(look(tab, tab.free), strand_style.preset_style("gloss"))
    assert strand_style.styles_equal(look(tab, "1_4"), strand_style.preset_style("leather"))
    undo(tab)
    assert strand_style.styles_equal(look(tab, "1_4"), strand_style.preset_style("leather"))
    assert look(tab, tab.free) is None


def test_mask_follows_its_top_strand_then_its_own_then_follows_again(tab):
    import strand_style
    mask = next(s for s in tab.canvas.strands if hasattr(s, "get_mask_path"))
    top = mask.first_selected_strand.layer_name
    layers(tab, "strand_style", [top], value="wood")
    mask_look = lambda: strand_style.effective_style(next(s for s in tab.canvas.strands  # noqa: E731
                                                          if s.layer_name == mask.layer_name))
    assert strand_style.styles_equal(mask_look(), strand_style.preset_style("wood"))
    checked(tab, lambda: layers(tab, "strand_style", [mask.layer_name], value="stripes"))
    assert strand_style.styles_equal(mask_look(), strand_style.preset_style("stripes"))
    layers(tab, "strand_style", [mask.layer_name], value=None)
    assert strand_style.styles_equal(mask_look(), strand_style.preset_style("wood"))


def test_strand_style_and_end_style_on_one_strand_undo_separately(tab):
    import strand_style
    name = tab.free
    layers(tab, "strand_style", [name], value="tube")
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed"})
    undo(tab)                                   # the end style only
    assert end_style(tab, name) is None
    assert strand_style.styles_equal(look(tab, name), strand_style.preset_style("tube"))
    redo(tab)
    assert end_style(tab, name)["shape"] == "pointed"
    undo(tab, 2)                                # both
    assert end_style(tab, name) is None and look(tab, name) is None


# =========================================================================== undo and redo
def test_a_long_run_of_agent_edits_undoes_and_redoes_step_by_step(tab):
    """Every kind of change, one after the other; then walked back and forward again, the
    tab must be exactly as it was at each point."""
    name = tab.free
    edits = [
        lambda: layers(tab, "color", [name], value="crimson"),
        lambda: layers(tab, "width", [name], value={"width": 26, "stroke_width": 3}, scope="layer"),
        lambda: layers(tab, "end_style", [name], side="end", value={"shape": "pointed", "depth": 0.8}),
        lambda: layers(tab, "end_style", [name], side="start", value={"shape": "notched"}),
        lambda: layers(tab, "strand_style", [name], value="tube"),
        lambda: layers(tab, "strand_style", ["1_1"], value="rope", scope="set"),
        lambda: layers(tab, "arrow", [name], side="end", value=True),
        lambda: groups(tab, "create", "Free", sets=[name.split("_")[0]]),
        lambda: groups(tab, "move", "Free", dx=30, dy=-20),
        lambda: groups(tab, "rotate", "Free", angle=45),
        lambda: groups(tab, "rename", "Free", new_name="Ribbon"),
        lambda: layers(tab, "visible", ["1_3"], value=False),
        lambda: window_op(tab, "new_strand", start=[700, 120], end=[900, 300]),
    ]
    marks = [(tab.steps(), state(tab))]
    for edit in edits:
        edit()
        assert tab.steps() > marks[-1][0], edit
        marks.append((tab.steps(), state(tab)))
    # One click of Undo per edit (some make two entries in the history, which one click
    # takes back together, as for the person), each landing exactly on the tab before it.
    for step, expected in reversed(marks[:-1]):
        undo(tab)
        assert tab.steps() == step and same(state(tab), expected), f"undo to step {step}"
    for (earlier, _), (step, expected) in zip(marks[:-1], marks[1:]):
        redo(tab)
        assert earlier < tab.steps() <= step and same(state(tab), expected), f"redo to step {step}"
    # and all at once, by the number of clicks
    undo(tab, len(edits))
    assert same(state(tab), marks[0][1])
    redo(tab, len(edits))
    assert same(state(tab), marks[-1][1])


def test_undo_and_redo_many_steps_at_once_and_past_either_end(tab):
    from openstrand.app import AppError
    name = tab.free
    start, first = tab.steps(), state(tab)
    for shape in ("angled", "rounded", "pointed"):
        layers(tab, "end_style", [name], side="end", value={"shape": shape})
    last = state(tab)
    summary, text = undo(tab, 3)
    assert tab.steps() == start and same(state(tab), first) and f"to step {start}" in text
    summary, text = redo(tab, 99)                # past the newest: stops there
    assert tab.steps() == tab.top() and same(state(tab), last)
    with pytest.raises(AppError, match="nothing to redo"):
        redo(tab)
    with pytest.raises(AppError, match="whole number"):
        redo(tab, 0)
    with pytest.raises(AppError, match="whole number"):
        undo(tab, -2)
    # Past the start: stops at step 0, before the design was opened: an empty tab. The agent
    # is told so, and can still bring it all back.
    summary, text = undo(tab, 999)
    assert tab.steps() == 0 and not tab.canvas.strands and "empty" in text
    with pytest.raises(AppError, match="nothing to undo"):
        undo(tab)
    redo(tab, 999)
    assert same(state(tab), last) and "pointed" in strand_line(tab, name)


def test_delete_all_by_the_agent_is_undone_by_the_agent(tab):
    """Delete All empties the tab: nothing is left to read, yet the agent's next Undo must
    work (it used to be refused: the agent's copy was the tab before the delete)."""
    layers(tab, "end_style", [tab.free], side="end", value={"shape": "pointed"})
    kept, step = state(tab), tab.steps()
    summary, text = window_op(tab, "delete_all", value="strands")
    assert not tab.canvas.strands and "empty" in text
    undo(tab)
    assert same(state(tab), kept)
    redo(tab)
    assert not tab.canvas.strands
    undo(tab)
    assert end_style(tab, tab.free)["shape"] == "pointed" and same(state(tab), kept)


def test_deleting_a_set_by_the_agent_is_undone_by_the_agent(tab):
    from openstrand.app import AppError
    kept = state(tab)
    checked(tab, lambda: window_op(tab, "delete", layers=[tab.free]))
    assert not any(s.layer_name.startswith(tab.free.split("_")[0] + "_") for s in tab.canvas.strands)
    undo(tab)
    assert same(state(tab), kept)
    with pytest.raises(AppError, match="cannot be deleted"):   # joined at both ends: refused, as in the app
        window_op(tab, "delete", layers=["1_1"])
    assert same(state(tab), kept)


def test_after_a_delete_undo_and_redo_still_draw_the_joints(tab):
    """Delete Strand turned the canvas's attachment updates off and nothing turned them on
    again: every later Undo or Redo, in any tab, left the joints drawn as free ends."""
    joints = lambda: [tuple(s.has_circles) for s in tab.canvas.strands]  # noqa: E731
    window_op(tab, "delete", layers=[tab.free])
    state(tab)
    assert not getattr(tab.canvas, "_suppress_attachment_updates_during_deletion", False)
    circles = joints()
    assert any(all(c) for c in circles)
    free = next(s.layer_name for s in tab.canvas.strands if not hasattr(s, "get_mask_path") and s.is_attachable()
                and not s.layer_name.endswith("_1"))
    groups(tab, "create", "Knot", sets=["1"])
    checked(tab, lambda: groups(tab, "angles", "Knot", angles={free: 100}))
    assert joints() == circles


def test_a_strand_attached_where_one_was_deleted_draws_its_joint(tab):
    """Delete Strand marks the parent's end as freed, so the attachment updates (back on
    after the deletion) keep it a free end; a new strand attached at that end must take
    the mark off, or its joint is drawn as a free end."""
    from PyQt5.QtCore import QPointF
    canvas = tab.canvas
    child = next(s for s in canvas.strands if type(s).__name__ == "AttachedStrand"
                 and not getattr(s, "attached_strands", None) and not hasattr(s, "get_mask_path"))
    parent = child.parent
    side = 0 if canvas.points_are_close(child.start, parent.start) else 1
    point = QPointF(child.start)
    window_op(tab, "delete", layers=[child.layer_name])
    state(tab)
    assert not parent.has_circles[side]
    canvas.set_mode("attach")
    mode = canvas.attach_mode
    mode.start_attachment(parent, point, side)
    release = SimpleNamespace(pos=lambda: QPointF(point.x() + 90, point.y() + 70))
    mode.mouseReleaseEvent(release)
    between_requests()
    canvas.update_attachment_statuses()
    assert parent.has_circles[side], "the new joint is drawn as a free end"
    assert any(getattr(s, "parent", None) is parent and canvas.points_are_close(s.start, point)
               for s in canvas.strands), "no strand was attached"
    assert ("start", "end")[side] not in getattr(parent, "_deletion_freed_ends", set())


def test_on_a_design_with_attached_strands_no_empty_step_is_saved(tab):
    """The same-state check read the attached strands from a key the state file never
    has, so on a design with an attached strand nothing was ever "the same": the
    shadow switch and every Save added an undo step that changed nothing."""
    assert any(type(s).__name__ == "AttachedStrand" for s in tab.canvas.strands)
    window, steps = tab.window, (tab.steps(), tab.top())
    try:
        for shadows in (False, True):
            window_op(tab, "shadow", value=shadows)
            assert (tab.steps(), tab.top()) == steps, f"shadows {shadows} added a step"
        save(tab)
        save(tab, "again.json")
        assert (tab.steps(), tab.top()) == steps, "Save added a step"
        assert tab.canvas.undo_redo_manager._would_be_identical_save()
    finally:
        if not window.canvas.shadow_enabled:
            window.toggle_shadow_button.click()
            between_requests()


@pytest.mark.parametrize("edit", ["color", "width", "end_style", "strand_style", "hide", "group"])
def test_on_a_design_with_attached_strands_each_edit_is_still_one_step(tab, edit):
    """With the same-state check working, a real change must still be a step of its own
    (and Undo must take it back)."""
    name = next(s.layer_name for s in tab.canvas.strands if type(s).__name__ == "AttachedStrand")
    change = {
        "color": lambda: layers(tab, "color", [name], value="teal", scope="layer"),
        "width": lambda: layers(tab, "width", [name], value={"width": 60, "stroke_width": 4}, scope="layer"),
        "end_style": lambda: layers(tab, "end_style", [tab.free], side="end", value={"shape": "pointed"}),
        "strand_style": lambda: layers(tab, "strand_style", [name], value="rope"),
        "hide": lambda: layers(tab, "visible", [name], value=False),
        "group": lambda: groups(tab, "create", "Loop", sets=["2"]),
    }[edit]
    at = tab.steps()
    assert tab.top() == at
    checked(tab, change)
    assert tab.top() == at + 1, f"{edit} made {tab.top() - at} steps"


def test_a_change_only_the_whole_state_shows_is_still_a_step(tab):
    """Fields the same-state check does not name one by one (here a strand's elliptical
    end caps) are still compared, through what the state file would hold."""
    manager = tab.canvas.undo_redo_manager
    s = next(x for x in tab.canvas.strands if type(x).__name__ == "AttachedStrand")
    between_requests()
    manager.save_state()                          # whatever the set-up left unsaved
    assert manager._would_be_identical_save()
    at = tab.steps()
    s.elliptical_end_caps = not s.elliptical_end_caps
    assert not manager._would_be_identical_save()
    manager.save_state()
    assert tab.steps() == at + 1


def test_undo_and_redo_stop_on_a_change_only_the_whole_state_shows(tab):
    """Undo and Redo skip a step that looks the same as the one they left, by their own list
    of fields: a step that only changed a field off that list (elliptical end caps) was
    skipped, so one Undo took back the edit before it too."""
    manager = tab.canvas.undo_redo_manager
    name = next(x.layer_name for x in tab.canvas.strands if type(x).__name__ == "AttachedStrand")
    layers(tab, "color", [name], value="teal", scope="layer")
    teal = live(tab.canvas, name).color.name()
    s = live(tab.canvas, name)
    caps = s.elliptical_end_caps
    s.elliptical_end_caps = not caps
    at = tab.steps()
    manager.save_state()
    assert tab.steps() == at + 1
    manager.undo()
    between_requests()
    s = live(tab.canvas, name)
    assert tab.steps() == at and s.elliptical_end_caps == caps
    assert s.color.name() == teal, "one Undo also took back the color before it"
    manager.redo()
    between_requests()
    assert tab.steps() == at + 1 and live(tab.canvas, name).elliptical_end_caps == (not caps)


def test_a_new_change_after_undo_drops_the_steps_that_were_undone(tab):
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "rounded"})
    layers(tab, "color", [name], value="teal")
    undo(tab, 2)
    assert tab.top() > tab.steps()
    layers(tab, "end_style", [name], side="end", value={"shape": "concave"})
    assert tab.top() == tab.steps()
    from openstrand.app import AppError
    with pytest.raises(AppError, match="nothing to redo"):
        redo(tab)
    assert end_style(tab, name)["shape"] == "concave" and strand(tab, name).color.name() != "#257d98"


def test_read_tab_lists_each_agent_step_and_read_tab_step_loads_any(tab):
    name = tab.free
    marks = []
    for shape in ("angled", "pointed"):
        layers(tab, "end_style", [name], side="end", value={"shape": shape})
        marks.append(tab.steps())
    summary, text = read(tab)
    assert f"at step {tab.steps()} of {tab.top()}" in text
    lines = [l for l in text.splitlines() if l.strip().startswith(f"step {marks[-1]}")]
    assert lines and "(now)" in lines[0]
    # a step undone can still be read, and reading it changes nothing
    undo(tab)
    now = state(tab)
    summary, text = tab.runner.app_tool("read_tab_step", {"tab_id": tab.id, "step": marks[-1]})
    assert "style pointed" in text and same(state(tab), now)
    # the copy it reads is not the tab: tab edits need read_tab again
    from openstrand.errors import ToolError
    from openstrand.app import AppError
    with pytest.raises((ToolError, AppError)):
        layers(tab, "color", [name], value="gold")
    read(tab)
    layers(tab, "color", [name], value="gold")


def test_reset_history_keeps_the_tab_and_forgets_its_steps(tab):
    from openstrand.app import AppError
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed"})
    layers(tab, "strand_style", [name], value="soft")
    kept = state(tab)
    window_op(tab, "reset_history")
    assert same(state(tab), kept)
    assert tab.steps() == tab.top() and tab.top() <= 1
    with pytest.raises(AppError, match="nothing to redo"):
        redo(tab)
    if tab.steps() > 0:                 # the one step left is the tab as it is: undo goes nowhere older
        undo(tab)
        redo(tab)
    assert same(state(tab), kept) and end_style(tab, name)["shape"] == "pointed"
    with pytest.raises(AppError, match="nothing to redo"):
        redo(tab)


# =========================================================================== save and load
def styled(tab):
    """A tab with something of every kind on it: end styles, a stopper knot, strand styles
    of a layer, a set and the project, a group moved and turned, a hidden layer."""
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed", "depth": 0.8, "tilt": 15,
                                                         "offset": 5, "line_width": 3, "line_color": "#112233"})
    layers(tab, "end_style", [name], side="start", value={"shape": "angled", "tilt": -20, "finish": "knot"})
    layers(tab, "end_style", ["1_7"], side="end", value={"shape": "concave", "depth": 0.3, "show_line": False})
    layers(tab, "strand_style", ["1_1"], value="tube", scope="all")
    layers(tab, "strand_style", ["1_2"], value="braid", scope="set")
    layers(tab, "strand_style", [name], value={"preset": "rope", "pattern": 70, "scale": 140, "light": 60})
    groups(tab, "create", "Knot", sets=["1"])
    groups(tab, "move", "Knot", dx=25, dy=10)
    groups(tab, "rotate", "Knot", angle=30)
    groups(tab, "create", "Free", sets=[name.split("_")[0]])
    layers(tab, "visible", ["1_3"], value=False)
    return name


def test_save_writes_every_style_and_group_and_load_gives_the_same_tab(tab):
    import strand_style
    name = styled(tab)
    saved = state(tab)
    path = save(tab)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "OpenStrandStudioHistory"
    loaded = reload(tab, path)
    assert loaded.id != tab.id
    assert same(state(loaded), saved)
    assert end_style(loaded, name, 1)["shape"] == "pointed" and end_style(loaded, name, 1)["line_width"] == 3
    assert strand(loaded, name).end_has_knot(0)
    assert strand(loaded, "1_7").end_line_visible is False
    assert strand_style.project_default(loaded.canvas)["preset"] == "tube"
    assert own_look(loaded, "1_2")["preset"] == "braid"
    record = look(loaded, name)
    assert (record["texture"], record["pattern"], record["scale"], record["light"]) == ("rope", 70, 140, 60)
    panel = loaded.window.group_layer_manager.group_panel
    assert {"Knot", "Free"} <= set(panel.groups)
    assert strand(loaded, "1_3").is_hidden


def test_a_loaded_file_keeps_its_undo_history(tab):
    name = tab.free
    marks = []
    for shape in ("rounded", "pointed", "notched"):
        layers(tab, "end_style", [name], side="end", value={"shape": shape})
        marks.append((tab.steps(), state(tab)))
    path = save(tab)
    loaded = reload(tab, path)
    assert loaded.steps() >= marks[-1][0] and same(state(loaded), marks[-1][1])
    undo(loaded)
    assert end_style(loaded, name)["shape"] == "pointed" and same(state(loaded), marks[-2][1])
    undo(loaded)
    assert end_style(loaded, name)["shape"] == "rounded"
    redo(loaded, 2)
    assert end_style(loaded, name)["shape"] == "notched"


@pytest.mark.parametrize("shadows", [True, False])
def test_a_loaded_file_shows_its_shadows_as_they_were_saved(tab, shadows):
    """Load turned the shadow button off before reading a saved history, and the
    history's load kept the button as it was: every saved file came back flat."""
    window = tab.window
    try:
        if window.canvas.shadow_enabled != shadows:
            window.toggle_shadow_button.click()
        between_requests()
        assert window.canvas.shadow_enabled == shadows
        window_op(tab, "zoom", value="fit")
        shown = picture(tab)
        loaded = reload(tab, save(tab))
        window_op(loaded, "zoom", value="fit")
        canvas = loaded.canvas
        assert canvas.shadow_enabled == shadows and window.toggle_shadow_button.isChecked() == shadows
        assert {s.should_draw_shadow for s in canvas.strands} == {shadows}
        assert picture(loaded) == shown
        for step in (undo, redo):         # undo and redo keep the button as it is
            step(loaded)
            assert canvas.shadow_enabled == shadows and window.toggle_shadow_button.isChecked() == shadows
    finally:
        if not window.canvas.shadow_enabled:
            window.toggle_shadow_button.click()
            between_requests()


@pytest.mark.parametrize("after_undo", [False, True])
def test_a_file_saved_right_after_the_shadow_switch_keeps_the_switch(tab, after_undo):
    """The shadow switch records no undo step, so a Save right after it found the tab
    unchanged and wrote the switch as the last step had it: the file came back with
    the shadows the person had just turned off (or on). (Free strands only: a design
    with an attached strand never counts as unchanged, so its Save adds a step.)"""
    window = tab.window
    try:
        window_op(tab, "delete_all", value="strands")
        window_op(tab, "new_strand", start=[120, 300], end=[520, 320])
        name = window.canvas.strands[0].layer_name
        for value in ({"shape": "rounded"}, {"shape": "pointed"}):
            layers(tab, "end_style", [name], side="end", value=value)
        if after_undo:
            undo(tab)
        for turn, shadows in enumerate((False, True, False)):
            window_op(tab, "shadow", value=shadows)
            assert window.canvas.shadow_enabled == shadows
            steps = (tab.steps(), tab.top())
            loaded = reload(tab, save(tab, f"shadows-{turn}.json"))
            assert (loaded.steps(), loaded.top()) == steps  # no step added, no Redo lost
            assert loaded.canvas.shadow_enabled == shadows
            assert window.toggle_shadow_button.isChecked() == shadows
            assert {s.should_draw_shadow for s in loaded.canvas.strands} == {shadows}
            assert end_style(loaded, name)["shape"] == ("rounded" if after_undo else "pointed")
            if after_undo:
                redo(loaded)
                assert end_style(loaded, name)["shape"] == "pointed"
                assert loaded.canvas.shadow_enabled == shadows
                undo(loaded)
            tab = loaded
    finally:
        if not window.canvas.shadow_enabled:
            window.toggle_shadow_button.click()
            between_requests()


def test_saving_after_an_undo_keeps_the_undone_steps_for_redo(tab):
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "rounded"})
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed"})
    undo(tab)
    path = save(tab)
    loaded = reload(tab, path)
    assert end_style(loaded, name)["shape"] == "rounded"
    redo(loaded)
    assert end_style(loaded, name)["shape"] == "pointed"


def test_save_then_load_then_save_again_gives_the_same_tab(tab):
    styled(tab)
    first = reload(tab, save(tab, "first.json"), "First")
    loaded = state(first)                 # state() reads the tab on show: before the second opens
    second = reload(first, save(first, "second.json"), "Second")
    assert same(state(second), loaded)


def test_the_tab_is_unsaved_after_a_change_and_saved_after_save(tab):
    def unsaved():
        return next(t for t in json.loads(tab.runner.app_tool("list_tabs", {})[1]) if t["id"] == tab.id)["unsaved"]
    save(tab)
    assert not unsaved()
    layers(tab, "end_style", [tab.free], side="end", value={"shape": "pointed"})
    assert unsaved()
    window_op(tab, "save")                       # its own file now
    assert not unsaved()


def test_save_image_shows_the_styles(tab):
    from PyQt5.QtGui import QImage
    plain = tab.tmp / "plain"
    window_op(tab, "save_image", path=str(plain))
    layers(tab, "strand_style", ["1_1"], value="rope", scope="all")
    layers(tab, "end_style", [tab.free], side="end", value={"shape": "pointed", "offset": 30})
    styled_path = tab.tmp / "styled"
    window_op(tab, "save_image", path=str(styled_path))
    a, b = QImage(str(plain) + ".png"), QImage(str(styled_path) + ".png")
    assert not a.isNull() and not b.isNull() and a.size() == b.size()
    assert a != b
    from openstrand.app import AppError
    with pytest.raises(AppError, match="exists"):
        window_op(tab, "save_image", path=str(plain))


def test_the_openstrand_command_reads_what_the_agent_saved(tab):
    """The saved file through the terminal command (a separate process): validate finds no
    problem and info lists the groups; the agent's describe lists every style."""
    from openstrand import project
    name = styled(tab)
    path = save(tab)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    run = lambda *a: subprocess.run([sys.executable, "-m", "openstrand", *a], cwd=ROOT, env=env,  # noqa: E731
                                    capture_output=True, text=True, timeout=300)
    validate = run("validate", str(path))
    assert validate.returncode == 0 and validate.stdout.startswith("valid"), validate.stdout + validate.stderr
    info = run("info", str(path), "--json")
    assert info.returncode == 0, info.stdout + info.stderr
    assert {"Knot", "Free"} <= set(json.loads(info.stdout)["groups"])
    styles = "\n".join(project.styles_text(project.read(path)))
    assert "tube" in styles and "braid" in styles and "rope" in styles, styles
    assert f"{name} end: end style pointed" in styles and "1_7 end: end style concave" in styles, styles


# =========================================================================== groups
def test_every_group_op_undoes_and_redoes_exactly(tab):
    import math as _m
    checked(tab, lambda: groups(tab, "create", "Knot", sets=["1"]))
    checked(tab, lambda: groups(tab, "rename", "Knot", new_name="Overhand"))
    checked(tab, lambda: groups(tab, "move", "Overhand", dx=33, dy=-12))
    checked(tab, lambda: groups(tab, "move", "Overhand", grid_steps=[2, 1]))
    checked(tab, lambda: groups(tab, "rotate", "Overhand", angle=-60))
    free = next(s for s in tab.canvas.strands if not hasattr(s, "get_mask_path") and s.is_attachable()
                and s.layer_name.startswith("1_") and not s.layer_name.endswith("_1"))
    checked(tab, lambda: groups(tab, "angles", "Overhand", angles={free.layer_name: 120}))
    s = strand(tab, free.layer_name)
    assert abs(_m.degrees(_m.atan2(s.end.y() - s.start.y(), s.end.x() - s.start.x())) - 120) < 0.5
    checked(tab, lambda: groups(tab, "shadow", "Overhand", receivers="below", visible=False))


def test_duplicate_and_delete_each_undo_in_one_click(tab):
    checked(tab, lambda: groups(tab, "create", "Knot", sets=["1"]))
    checked(tab, lambda: groups(tab, "rotate", "Knot", angle=30))
    checked(tab, lambda: groups(tab, "duplicate", "Knot"))
    checked(tab, lambda: groups(tab, "delete", "Knot"))


@pytest.mark.parametrize("op", ["duplicate", "delete"])
def test_duplicate_or_delete_after_angles_and_shadows_undoes_in_one_click(tab, op):
    """Once a group's strand angles and shadows were changed, one Undo of Duplicate or
    Delete stopped part way: it landed on an empty extra step (the same-state check never
    matched on a design with attached strands). That step is no longer saved."""
    groups(tab, "create", "Knot", sets=["1"])
    groups(tab, "move", "Knot", grid_steps=[2, 1])
    free = next(s.layer_name for s in tab.canvas.strands if not hasattr(s, "get_mask_path") and s.is_attachable()
                and s.layer_name.startswith("1_") and not s.layer_name.endswith("_1"))
    groups(tab, "angles", "Knot", angles={free: 120})
    groups(tab, "shadow", "Knot", receivers="below", visible=False)
    checked(tab, lambda: groups(tab, op, "Knot"))


def test_moving_and_turning_a_group_carries_its_styles(tab):
    import strand_style
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "pointed", "tilt": 20})
    layers(tab, "strand_style", [name], value="leather")
    groups(tab, "create", "Free", sets=[name.split("_")[0]])
    s = strand(tab, name)
    start = (s.start.x(), s.start.y())
    groups(tab, "move", "Free", dx=-40, dy=55)
    groups(tab, "rotate", "Free", angle=90)
    s = strand(tab, name)
    assert (s.start.x(), s.start.y()) != start
    assert end_style(tab, name)["shape"] == "pointed" and end_style(tab, name)["tilt"] == pytest.approx(20)
    assert strand_style.styles_equal(look(tab, name), strand_style.preset_style("leather"))
    # a full turn back: where it was before the turn
    groups(tab, "rotate", "Free", angle=-90)
    groups(tab, "move", "Free", dx=40, dy=-55)
    s = strand(tab, name)
    assert math.dist((s.start.x(), s.start.y()), start) < 0.5


def test_a_duplicated_group_copies_the_styles_and_the_copy_changes_alone(tab):
    import strand_style
    name = tab.free
    layers(tab, "end_style", [name], side="end", value={"shape": "notched", "depth": 0.6})
    layers(tab, "strand_style", [name], value="yarn")
    groups(tab, "create", "Free", sets=[name.split("_")[0]])
    panel = tab.window.group_layer_manager.group_panel
    had_groups = set(panel.groups)
    had_sets = {s.layer_name.split("_")[0] for s in tab.canvas.strands}
    groups(tab, "duplicate", "Free")
    copy_group = (set(panel.groups) - had_groups).pop()
    new_set = ({s.layer_name.split("_")[0] for s in tab.canvas.strands} - had_sets).pop()
    copy = f"{new_set}_1"
    assert end_style(tab, copy)["shape"] == "notched" and end_style(tab, copy)["depth"] == pytest.approx(0.6)
    assert strand_style.styles_equal(look(tab, copy), strand_style.preset_style("yarn"))
    groups(tab, "move", copy_group, dx=0, dy=-150)
    layers(tab, "end_style", [copy], side="end", value={"shape": "rounded"})
    layers(tab, "strand_style", [copy], value="gloss")
    assert end_style(tab, name)["shape"] == "notched"
    assert strand_style.styles_equal(look(tab, name), strand_style.preset_style("yarn"))
    assert strand(tab, copy).start.y() < strand(tab, name).start.y() - 100


def test_a_group_survives_save_and_load_and_still_moves_as_one(tab):
    groups(tab, "create", "Knot", sets=["1"])
    groups(tab, "move", "Knot", dx=10, dy=10)
    loaded = reload(tab, save(tab))
    panel = loaded.window.group_layer_manager.group_panel
    assert "Knot" in panel.groups
    one = strand(loaded, "1_1")
    start = (one.start.x(), one.start.y())
    seven = strand(loaded, "1_7")
    end7 = (seven.end.x(), seven.end.y())
    checked(loaded, lambda: groups(loaded, "move", "Knot", dx=-20, dy=30))
    one, seven = strand(loaded, "1_1"), strand(loaded, "1_7")
    assert (round(one.start.x() - start[0], 3), round(one.start.y() - start[1], 3)) == (-20, 30)
    assert (round(seven.end.x() - end7[0], 3), round(seven.end.y() - end7[1], 3)) == (-20, 30)
    free = strand(loaded, loaded.free)
    assert free is not None


@pytest.mark.parametrize("op, more, message", [
    ("create", {"sets": []}, "sets"),
    ("create", {"sets": ["9"]}, "no set 9"),
    ("rename", {"new_name": ""}, "new_name"),
    ("move", {"dx": 1}, "dx and dy"),
    ("rotate", {"angle": "x"}, "angle"),
    ("duplicate", {}, "no group"),
])
def test_bad_group_requests_change_nothing(tab, op, more, message):
    from openstrand.app import AppError
    from openstrand.errors import ToolError
    if op != "create" and op != "duplicate":
        groups(tab, "create", "G", sets=["1"])
    before, steps = state(tab), tab.steps()
    with pytest.raises((AppError, ToolError), match=message):
        groups(tab, op, "G" if op not in ("create", "duplicate") else ("New" if op == "create" else "Nope"), **more)
    assert tab.steps() == steps and same(state(tab), before)


def test_group_ops_wait_for_allow_in_ask_mode(tab):
    panel, bridge = tab.window.agent_panel, tab.bridge
    before = state(tab)
    call = {"id": 91, "name": "edit_groups", "args": {"tab_id": tab.id, "op": "create", "group": "Asked",
                                                      "sets": ["1"], "version": tab.runner.workspace.tab_version}}
    panel.run_mode = "ask"
    try:
        assert bridge.handle(call) is None
        assert "Asked" not in tab.window.group_layer_manager.group_panel.groups and same(state(tab), before)
        assert bridge.decide(91, True)["ok"]
        assert "Asked" in tab.window.group_layer_manager.group_panel.groups
    finally:
        panel.run_mode = "auto"
