"""Every end style and every strand style the agent can ask for, on the real app.

test_agent_style_history.py takes each end shape and each strand-style preset once.
This file goes through the rest:
- each end shape with and without a stopper knot, on either end;
- tilt and depth at both ends of their range;
- extend and trim (and a trim that would leave nothing of the strand);
- the side line's width, colour and visibility;
- both ends at once, and the free end of an attached strand;
- every bad value, and the whole lot saved and loaded;
- for strand styles, every preset at every scope, every texture on bands that are
  not its own, each value at both ends of its range, the light from each side,
  masks and attached strands, and what read_tab says of each.

Each change goes in as the agent sends it and must undo to exactly the tab before
it and redo to exactly the tab after it. Each look must also show on the canvas,
differently from the ones beside it.
"""
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_style_matrix_"))

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src", ROOT / "scripts", ROOT / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from test_agent_app_areas import layers, window, window_op  # noqa: E402,F401
from test_agent_style_history import (between_requests, checked, end_style, layer, look, own_look, read, redo, reload,  # noqa: E402
                                      same, save, state, strand, tab, undo)  # noqa: F401

ALL_SHAPES = ('straight', 'angled', 'rounded', 'pointed', 'notched', 'concave')
DEPTH_SHAPES = ('rounded', 'pointed', 'notched', 'concave')
TILTED = ('angled',) + DEPTH_SHAPES
PRESETS = ('classic', 'bevel', 'tube', 'soft', 'rope', 'braid', 'leather', 'gloss', 'wood', 'stripes', 'yarn',
           'strap')
TEXTURES = ('rope', 'braid', 'leather', 'gloss', 'wood', 'stripes', 'yarn', 'strap')


def refused():
    from openstrand.app import AppError
    from openstrand.errors import ToolError
    return (AppError, ToolError)


def shown(tab):
    """The canvas at 60 % from the reset view (the same view every time, in every tab; the
    agent's "fit" only ever zooms out, so it is not), with a stopper knot's tail and an
    extended end in the picture too."""
    from PyQt5.QtWidgets import QApplication
    window_op(tab, "zoom", value="reset")
    window_op(tab, "zoom", value=60)
    image = None
    for _ in range(20):          # until the canvas has settled: two grabs in a row alike
        between_requests(0.1)
        tab.canvas.update()
        QApplication.processEvents()
        again = tab.canvas.grab().toImage()
        if image is not None and again == image:
            break
        image = again
    return image


def strand_text(tab, name):
    """read_tab's words for one strand, after the points and the width (what the agent
    reads of its looks)."""
    line = next(l for l in read(tab)[1].splitlines() if l.strip().startswith(f"strand {name}:"))
    return line.split(" | ", 1)[-1]


def end(tab, side, value, name=None):
    return layers(tab, "end_style", [name or tab.free], side=side, value=value)


# =========================================================================== end styles
@pytest.mark.parametrize("side", ["start", "end"])
@pytest.mark.parametrize("finish", ["none", "knot"])
@pytest.mark.parametrize("shape", ALL_SHAPES)
def test_every_shape_with_and_without_a_knot_on_either_end(tab, shape, finish, side):
    name, index = tab.free, 0 if side == "start" else 1
    plain = shown(tab)
    value = {"shape": shape, "finish": finish}
    if shape in TILTED:
        value["tilt"] = 15
    if shape in DEPTH_SHAPES:
        value["depth"] = 0.8
    if shape == "straight" and finish == "none":
        value["offset"] = 30          # a straight end with no style at all is the plain end
    checked(tab, lambda: end(tab, side, value))
    record = end_style(tab, name, index)
    assert record["shape"] == shape and record["finish"] == finish
    assert end_style(tab, name, 1 - index) is None                 # the other end is untouched
    assert strand(tab, name).end_has_knot(index) == (finish == "knot")
    assert not strand(tab, name).end_has_knot(1 - index)
    assert shown(tab) != plain
    words = strand_text(tab, name)
    assert f"{side}: style {shape}" in words
    assert ("stopper knot" in words) == (finish == "knot")
    if shape in TILTED:
        assert "tilt 15°" in words
    if shape in DEPTH_SHAPES:
        assert "depth 0.8" in words


def test_every_end_shape_and_finish_looks_different(tab):
    """Twelve looks for one end, each its own picture (the knot's tail carries the shape)."""
    seen = {}
    for shape in ALL_SHAPES:
        for finish in ("none", "knot"):
            value = {"shape": shape, "finish": finish, "offset": 20}
            if shape == "angled":
                value["tilt"] = 25          # angled square to the strand is the straight cut
            if shape in DEPTH_SHAPES:
                value["depth"] = 1
            end(tab, "end", value)
            picture = shown(tab)
            twin = next((k for k, p in seen.items() if p == picture), None)
            assert twin is None, f"{shape}/{finish} looks the same as {twin}"
            seen[(shape, finish)] = picture


@pytest.mark.parametrize("shape", TILTED)
def test_tilt_at_both_ends_of_its_range_leans_each_way(tab, shape):
    pictures = {}
    for tilt in (-60, 0, 60):
        value = {"shape": shape, "tilt": tilt, "depth": 1}
        if shape == "angled" and tilt == 0:
            value["offset"] = 1       # angled with no tilt draws as the plain end
        checked(tab, lambda: end(tab, "end", value)) if tilt == -60 else end(tab, "end", value)
        assert end_style(tab, tab.free)["tilt"] == tilt
        if tilt:
            assert f"tilt {tilt}°" in strand_text(tab, tab.free)
        pictures[tilt] = shown(tab)
    assert len({p.cacheKey() for p in pictures.values()}) == 3
    assert pictures[-60] != pictures[60] != pictures[0] != pictures[-60]


@pytest.mark.parametrize("shape", DEPTH_SHAPES)
def test_depth_from_none_to_the_whole_width(tab, shape):
    pictures = []
    for depth in (0, 0.5, 1):
        end(tab, "end", {"shape": shape, "depth": depth})
        assert end_style(tab, tab.free)["depth"] == depth
        assert f"depth {depth:g}" in strand_text(tab, tab.free)
        pictures.append(shown(tab))
    assert pictures[0] != pictures[1] != pictures[2] != pictures[0]


@pytest.mark.parametrize("shape", ALL_SHAPES)
def test_extend_and_trim_move_the_cut_not_the_endpoint(tab, shape):
    name = tab.free
    s = strand(tab, name)
    endpoint = (s.end.x(), s.end.y())
    pictures = {}
    for offset in (-60, 60, 300):
        checked(tab, lambda: end(tab, "end", {"shape": shape, "offset": offset}))
        assert end_style(tab, name)["offset"] == offset
        assert f"offset {offset:+g} px" in strand_text(tab, name)
        assert (strand(tab, name).end.x(), strand(tab, name).end.y()) == endpoint
        pictures[offset] = shown(tab)
    assert pictures[-60] != pictures[60] != pictures[300] != pictures[-60]


def test_a_trim_that_would_leave_nothing_of_the_strand_is_refused(tab):
    """The agent may trim up to 1000 px, but a trim as long as the strand left it drawn
    as nothing at all: a layer the agent reads as there, gone from the canvas."""
    name = tab.free
    length = strand(tab, name).get_path().length()
    before, steps = state(tab), tab.steps()
    with pytest.raises(refused(), match="nothing of it would be drawn"):
        end(tab, "end", {"shape": "pointed", "offset": -1000})
    with pytest.raises(refused(), match="nothing of it would be drawn"):
        end(tab, "end", {"shape": "straight", "offset": -math.ceil(length / 2), "both_ends": True})
    assert tab.steps() == steps and same(state(tab), before)
    # Trims that leave some of it: fine, also one at each end...
    end(tab, "start", {"shape": "straight", "offset": -round(length * 0.4)})
    end(tab, "end", {"shape": "rounded", "offset": -round(length * 0.4)})
    assert end_style(tab, name, 0)["offset"] < 0 and end_style(tab, name)["offset"] < 0
    # ...but not one that, with the other end's, takes all of it.
    with pytest.raises(refused(), match="with the other end's trim"):
        end(tab, "end", {"shape": "rounded", "offset": -round(length * 0.7)})
    # A stopper knot's offset only makes its tail shorter: never refused.
    end(tab, "end", {"shape": "rounded", "finish": "knot", "offset": -1000})
    assert strand(tab, name).end_has_knot(1)


def test_the_trim_refusal_names_the_trim_that_would_be_allowed(tab):
    """The refusal tells the agent what it may trim: under half the strand at each end
    for both ends, else what the other end's trim leaves; and that trim is then taken."""
    name = tab.free
    length = strand(tab, name).get_path().length()
    half = math.floor(length / 2 * 10) / 10
    with pytest.raises(refused(), match=f"trim less than {half:g} px at each end"):
        end(tab, "end", {"shape": "straight", "offset": -round(length * 0.75), "both_ends": True})
    end(tab, "end", {"shape": "straight", "offset": -(half - 1), "both_ends": True})
    assert end_style(tab, name, 0)["offset"] == end_style(tab, name)["offset"] == pytest.approx(-(half - 1))
    other = round(length * 0.3)
    end(tab, "start", {"shape": "straight", "offset": -other})
    left = math.floor((length - other) * 10) / 10
    with pytest.raises(refused(), match=f"trim less than {left:g} px"):
        end(tab, "end", {"shape": "rounded", "offset": -round(length * 0.8)})
    end(tab, "end", {"shape": "rounded", "offset": -(left - 1)})
    assert end_style(tab, name)["offset"] == pytest.approx(-(left - 1))


def test_a_style_under_a_circle_does_not_count_toward_the_trim(tab):
    """An end under a circle keeps its style record but draws none of it (the circle wins):
    its trim takes nothing off the strand, so it must not stop the free end's trim."""
    s = next(x for x in tab.canvas.strands if type(x).__name__ == "AttachedStrand"
             and not (x.has_circles or [False, False])[1])
    name, length = s.layer_name, s.get_path().length()
    s.set_end_style(0, {"shape": "straight", "offset": -round(length * 0.6)})  # as a file can hold it
    assert not s._end_style_active(0)
    read(tab)                                   # the agent reads the tab as it now is
    end(tab, "end", {"shape": "rounded", "offset": -round(length * 0.5)}, name=name)
    assert end_style(tab, name)["offset"] == -round(length * 0.5)


def test_an_already_so_end_style_keeps_its_record_as_it_was(tab):
    """'Already so' saves no undo step, so it must leave the record untouched too: a value
    within the tolerance was written and then not kept by the history."""
    name = tab.free
    end(tab, "end", {"shape": "rounded", "offset": 20})
    steps = tab.steps()
    reply = end(tab, "end", {"shape": "rounded", "offset": 20.0000005})
    assert "already so" in json.dumps(reply)
    assert end_style(tab, name)["offset"] == 20 and tab.steps() == steps


def test_tilt_on_a_straight_end_is_refused_instead_of_dropped(tab):
    """A straight end is always square: the app dropped the tilt, and the agent was told
    "already so" (or, on a styled end, saw it turned straight)."""
    name = tab.free
    end(tab, "end", {"shape": "pointed"})
    before, steps = state(tab), tab.steps()
    for value in ({"shape": "straight", "tilt": 30}, {"tilt": 20}, {"tilt": -5, "finish": "knot"}):
        with pytest.raises(refused(), match="a straight end is always square"):
            end(tab, "end", value)
    assert tab.steps() == steps and same(state(tab), before)
    end(tab, "end", {"shape": "straight", "tilt": 0})       # tilt 0 is just the straight end
    assert end_style(tab, name) is None


@pytest.mark.parametrize("value, words", [
    ({"shape": "rounded", "line_width": 0.5}, "line 0.5 px"),
    ({"shape": "rounded", "line_width": 100}, "line 100 px"),
    ({"shape": "rounded", "line_color": "#1e90ff"}, "line #1e90ff"),
    ({"shape": "rounded", "line_color": "#ff000080"}, "line #ff000080"),
    ({"shape": "rounded", "line_width": 6, "line_color": "#228b22"}, "line 6 px #228b22"),
    ({"shape": "straight", "line_width": 8}, "line 8 px"),
])
def test_the_side_line_takes_every_width_and_colour(tab, value, words):
    plain = shown(tab)
    checked(tab, lambda: end(tab, "end", value))
    assert words in strand_text(tab, tab.free)
    assert shown(tab) != plain


def test_a_colour_by_name_is_the_app_palette_s_and_null_follows_the_stroke(tab):
    name = tab.free
    end(tab, "end", {"shape": "rounded", "line_color": "red", "line_width": 5})
    red = end_style(tab, name)["line_color"]
    assert red is not None and red.isValid()
    assert f"line 5 px {red.name()}" in strand_text(tab, name)
    end(tab, "end", {"shape": "rounded", "line_color": None, "line_width": None})
    record = end_style(tab, name)
    assert record["line_color"] is None and record["line_width"] is None
    assert "line" not in strand_text(tab, name).split("end: style", 1)[1].split(",")[0]


@pytest.mark.parametrize("side", ["start", "end"])
def test_the_side_line_hides_and_shows_on_its_own_end(tab, side):
    name, index = tab.free, 0 if side == "start" else 1
    attr = ("start_line_visible", "end_line_visible")
    with_line = shown(tab)
    checked(tab, lambda: end(tab, side, {"shape": "pointed", "show_line": False}))
    assert getattr(strand(tab, name), attr[index]) is False
    assert getattr(strand(tab, name), attr[1 - index]) is True
    assert f"{side}: no line style pointed" in strand_text(tab, name)
    hidden = shown(tab)
    assert hidden != with_line
    end(tab, side, {"shape": "pointed", "show_line": True})
    assert getattr(strand(tab, name), attr[index]) is True and shown(tab) != hidden


@pytest.mark.parametrize("finish", ["none", "knot"])
@pytest.mark.parametrize("shape", ALL_SHAPES)
def test_both_ends_gives_the_two_ends_one_look_in_one_step(tab, shape, finish):
    import end_style as es
    name = tab.free
    value = {"shape": shape, "finish": finish, "both_ends": True, "show_line": False, "line_width": 3}
    if shape in TILTED:
        value["tilt"] = 20
    at = tab.steps()
    assert tab.top() == at
    checked(tab, lambda: end(tab, "end", value))
    assert tab.top() == at + 1 and tab.steps() == at + 1  # both ends (and their knots) are one entry
    s = strand(tab, name)
    assert es.styles_equal(s.get_end_style(0), s.get_end_style(1))
    assert s.get_end_style(0)["shape"] == shape and s.get_end_style(0)["finish"] == finish
    assert s.start_line_visible is False and s.end_line_visible is False
    assert s.end_has_knot(0) == s.end_has_knot(1) == (finish == "knot")
    words = strand_text(tab, name)
    assert f"start: no line style {shape}" in words and f"end: no line style {shape}" in words


def test_the_free_end_of_an_attached_strand_takes_every_look(tab):
    attached = next(s for s in tab.canvas.strands
                    if type(s).__name__ == "AttachedStrand" and not s.has_circles[1])
    name = attached.layer_name
    for shape in ALL_SHAPES:
        for finish in ("none", "knot"):
            value = {"shape": shape, "finish": finish, "offset": 10}
            checked(tab, lambda: end(tab, "end", value, name))
            assert end_style(tab, name)["shape"] == shape
            assert strand(tab, name).end_has_knot(1) == (finish == "knot")
    with pytest.raises(refused(), match="only for a strand with two free ends"):
        end(tab, "end", {"shape": "pointed", "both_ends": True}, name)


def test_a_mask_takes_no_end_style(tab):
    mask = next(s.layer_name for s in tab.canvas.strands if hasattr(s, "get_mask_path"))
    before, steps = state(tab), tab.steps()
    with pytest.raises(refused()):
        end(tab, "end", {"shape": "pointed"}, mask)
    assert tab.steps() == steps and same(state(tab), before)


@pytest.mark.parametrize("value, message", [
    ({"shape": "round"}, "end_style shape"),
    ({"shape": "pointed", "finish": "bow"}, "end_style finish"),
    ({"shape": "angled", "tilt": 61}, "tilt: -60 to 60"),
    ({"shape": "angled", "tilt": -60.5}, "tilt: -60 to 60"),
    ({"shape": "rounded", "depth": 1.01}, "depth: 0 to 1"),
    ({"shape": "rounded", "depth": -0.1}, "depth: 0 to 1"),
    ({"shape": "rounded", "offset": 1001}, "offset: -1000 to 1000"),
    ({"shape": "rounded", "offset": "10"}, "offset"),
    ({"shape": "rounded", "line_width": 0.4}, "line_width: 0.5 to 100"),
    ({"shape": "rounded", "line_width": 101}, "line_width"),
    ({"shape": "rounded", "tilt": True}, "tilt"),
    ({"shape": "rounded", "show_line": "no"}, "show_line: true or false"),
    ({"shape": "rounded", "both_ends": 1}, "both_ends: true or false"),
    ({"shape": "rounded", "line_color": "rgb(1,2,3)"}, "color"),
    ({"shape": "rounded", "line_color": "#12345"}, "color"),
    ({"shape": "rounded", "colour": "red"}, "end_style has no colour"),
    ("pointed", "end_style: value is"),
])
def test_bad_end_styles_change_nothing(tab, value, message):
    before, steps = state(tab), tab.steps()
    with pytest.raises(refused(), match=message):
        end(tab, "end", value)
    assert tab.steps() == steps and same(state(tab), before)


def test_an_end_style_needs_a_side(tab):
    before, steps = state(tab), tab.steps()
    for side in (None, "middle"):
        with pytest.raises(refused()):
            layers(tab, "end_style", [tab.free], value={"shape": "pointed"},
                   **({} if side is None else {"side": side}))
    assert tab.steps() == steps and same(state(tab), before)


def test_every_end_look_survives_save_and_load(tab):
    """Twelve new strands, each with its own look at each end, saved and loaded: every
    record, every side line and the picture come back as they were."""
    import end_style as es
    looks = []
    for i, shape in enumerate(ALL_SHAPES):
        for j, finish in enumerate(("none", "knot")):
            y = 40 + (i * 2 + j) * 60
            window_op(tab, "new_strand", start=[40, y], end=[260, y])
            name = max((s for s in tab.canvas.strands if s.layer_name.endswith("_1")),
                       key=lambda s: int(s.layer_name.split("_")[0])).layer_name
            start = {"shape": shape, "finish": finish, "offset": -20, "line_width": 2 + j,
                     "line_color": "#8b4513", "show_line": j == 0}
            stop = {"shape": shape, "finish": "knot" if finish == "none" else "none", "offset": 25,
                    "line_color": "#2e8b5780"}
            if shape in TILTED:
                start["tilt"], stop["tilt"] = -45, 30
            if shape in DEPTH_SHAPES:
                start["depth"], stop["depth"] = 0.2, 0.9
            end(tab, "start", start, name)
            end(tab, "end", stop, name)
            looks.append(name)
    kept = state(tab)
    records = {n: [es.copy_style(strand(tab, n).get_end_style(k)) for k in (0, 1)] for n in looks}
    lines = {n: (strand(tab, n).start_line_visible, strand(tab, n).end_line_visible) for n in looks}
    picture = shown(tab)
    loaded = reload(tab, save(tab, "every_end.json"), "Every end")
    assert same(state(loaded), kept)
    for n in looks:
        s = strand(loaded, n)
        assert all(es.styles_equal(records[n][k], s.get_end_style(k)) for k in (0, 1)), n
        assert (s.start_line_visible, s.end_line_visible) == lines[n]
    assert shown(loaded) == picture
    # The agent reads the loaded tab with the same words.
    assert all(strand_text(loaded, n) == strand_text(tab, n) for n in looks[:3])


# =========================================================================== strand styles
@pytest.mark.parametrize("scope", ["layer", "set", "all"])
@pytest.mark.parametrize("preset", PRESETS)
def test_every_preset_at_every_scope_undoes_and_redoes_exactly(tab, preset, scope):
    import strand_style
    name = tab.free if scope != "set" else "1_3"
    plain = shown(tab)
    checked(tab, lambda: layers(tab, "strand_style", [name], value=preset, scope=scope))
    wanted = strand_style.preset_style(preset)
    assert strand_style.project_enabled(tab.canvas)
    if scope == "layer":
        assert strand_style.styles_equal(own_look(tab, name), wanted)
        assert all(look(tab, s.layer_name) is None or strand_style.is_flat(look(tab, s.layer_name))
                   for s in tab.canvas.strands if s.layer_name != name and not hasattr(s, "get_mask_path"))
    elif scope == "set":
        members = [s.layer_name for s in tab.canvas.strands if s.layer_name.startswith("1_")]
        assert all(strand_style.styles_equal(own_look(tab, n), wanted) for n in members)
        assert own_look(tab, tab.free) is None
    else:
        assert strand_style.styles_equal(strand_style.project_default(tab.canvas), wanted)
        assert all(strand_style.styles_equal(strand_style.style_source(s), wanted)
                   for s in tab.canvas.strands if not hasattr(s, "get_mask_path"))
    if preset == "classic":                            # a flat look paints as no style at all
        assert all(look(tab, s.layer_name) is None for s in tab.canvas.strands if not hasattr(s, "get_mask_path"))
        assert shown(tab) == plain                     # the plain look, switched on
    else:
        assert shown(tab) != plain
    words = strand_text(tab, name)
    assert (f"strand style {preset}" in words) == (scope != "all")
    if scope == "all":
        assert f"default {preset}" in read(tab)[1]


def test_every_preset_looks_different(tab):
    seen = {}
    for preset in PRESETS:
        layers(tab, "strand_style", [tab.free], value=preset)
        picture = shown(tab)
        twin = next((k for k, p in seen.items() if p == picture), None)
        assert twin is None, f"{preset} looks the same as {twin}"
        seen[preset] = picture


@pytest.mark.parametrize("texture", TEXTURES)
def test_every_texture_on_another_preset_s_bands(tab, texture):
    """A texture is drawn on whatever bands the preset gives: bevel's here, and none
    (classic) next, each its own look, named after the texture with its values."""
    import strand_style
    name = tab.free
    bevel = strand_style.preset_style("bevel")
    checked(tab, lambda: layers(tab, "strand_style", [name], value={"preset": "bevel", "texture": texture}))
    record = own_look(tab, name)
    assert record["texture"] == texture and record["preset"] == texture
    assert (record["edge"], record["highlight"], record["shade"]) == (bevel["edge"], bevel["highlight"],
                                                                     bevel["shade"])
    assert f"strand style {texture} (edge 16 %, highlight 40 %, shade 36 %" in strand_text(tab, name)
    on_bevel = shown(tab)
    layers(tab, "strand_style", [name], value={"preset": "classic", "texture": texture})
    assert own_look(tab, name)["edge"] == 0 and own_look(tab, name)["texture"] == texture
    on_nothing = shown(tab)
    layers(tab, "strand_style", [name], value={"preset": "bevel"})
    bands_only = shown(tab)
    assert len({on_bevel.cacheKey(), on_nothing.cacheKey(), bands_only.cacheKey()}) == 3
    assert on_bevel != on_nothing != bands_only != on_bevel


@pytest.mark.parametrize("field, low, high", [
    ("edge", 0, 45), ("highlight", 0, 100), ("shade", 0, 100), ("pattern", 0, 100), ("scale", 25, 300)])
def test_each_value_at_both_ends_of_its_range(tab, field, low, high):
    import strand_style
    name = tab.free
    base = "rope"                                   # bands and a texture: every value acts
    layers(tab, "strand_style", [name], value=base)
    middle = shown(tab)
    pictures = []
    for number in (low, high):
        checked(tab, lambda: layers(tab, "strand_style", [name], value={"preset": base, field: number}))
        assert own_look(tab, name)[field] == number
        assert f"{field} {number} %" in strand_text(tab, name)
        pictures.append(shown(tab))
    assert pictures[0] != pictures[1]
    assert middle not in pictures
    with pytest.raises(refused(), match=f"{field}: {low} to {high}"):
        layers(tab, "strand_style", [name], value={field: high + 1})
    with pytest.raises(refused(), match=f"{field}: {low} to {high}"):
        layers(tab, "strand_style", [name], value={field: low - 1})
    assert strand_style.styles_equal(own_look(tab, name), dict(strand_style.preset_style(base), **{field: high}))


def test_no_band_width_or_no_tint_paints_the_plain_look(tab):
    """Bands of width 0, or with no light and no shade, paint nothing; a texture with
    pattern 0 is not drawn: the bands alone."""
    name = tab.free
    plain = shown(tab)
    layers(tab, "strand_style", [name], value={"preset": "tube", "edge": 0})
    assert shown(tab) == plain
    layers(tab, "strand_style", [name], value={"preset": "tube", "highlight": 0, "shade": 0})
    assert shown(tab) == plain
    layers(tab, "strand_style", [name], value={"preset": "rope", "pattern": 0})
    no_pattern = shown(tab)
    layers(tab, "strand_style", [name], value={"preset": "rope", "texture": "none"})
    assert shown(tab) == no_pattern


def test_the_light_from_each_side_shades_the_other(tab):
    name = tab.free
    pictures = {}
    for light in (0, 90, 135, 180, 270, 359):
        layers(tab, "strand_style", [name], value={"preset": "tube", "light": light})
        assert own_look(tab, name)["light"] == light
        assert ("strand style tube" + ("" if light == 135 else f", light {light}°")) in strand_text(tab, name)
        pictures[light] = shown(tab)
    assert len({p.cacheKey() for p in pictures.values()}) == len(pictures)
    assert len(set(map(bytes_of, pictures.values()))) == len(pictures)
    with pytest.raises(refused(), match="light: 0 to 359"):
        layers(tab, "strand_style", [name], value={"preset": "tube", "light": 360})


def bytes_of(image):
    bits = image.constBits()
    bits.setsize(image.byteCount())
    return bytes(bits)


def test_values_are_whole_percents_and_names_are_read_loosely(tab):
    name = tab.free
    layers(tab, "strand_style", [name], value={"preset": "rope", "edge": 12.6, "scale": 99.4})
    record = own_look(tab, name)
    assert (record["edge"], record["scale"]) == (13, 99)
    assert "edge 13 %" in strand_text(tab, name) and "scale 99 %" in strand_text(tab, name)
    layers(tab, "strand_style", [name], value={"preset": " Braid "})
    assert own_look(tab, name)["preset"] == "braid"
    steps = tab.steps()
    summary, text = layers(tab, "strand_style", [name], value="BRAID")
    assert "already so" in text and tab.steps() == steps


def test_custom_keeps_what_the_layer_paints_with_and_changes_only_what_is_given(tab):
    import strand_style
    name = tab.free
    layers(tab, "strand_style", [name], value={"preset": "wood", "light": 45, "pattern": 90})
    layers(tab, "strand_style", [name], value={"preset": "custom", "edge": 20})
    record = own_look(tab, name)
    wood = strand_style.preset_style("wood")
    assert (record["edge"], record["light"], record["pattern"], record["texture"]) == (20, 45, 90, "wood")
    assert (record["highlight"], record["shade"]) == (wood["highlight"], wood["shade"])
    # A preset sets its own bands and texture; light, pattern and scale not given are the preset's too.
    layers(tab, "strand_style", [name], value="tube")
    assert strand_style.styles_equal(own_look(tab, name), strand_style.preset_style("tube"))


def style_from_words(words):
    """The strand_style value an agent writes from read_tab's words for a look: 'strap',
    'gloss, light 300°' or 'custom (edge 33 %, highlight 20 %, shade 18 %, light 135°)'."""
    import re
    match = re.fullmatch(r"(\w+)(?:, light (\d+)°)?(?: \((.*)\))?", words)
    assert match, f"read_tab's words for a strand style: {words!r}"
    name, light, fields = match.groups()
    value = {"preset": name}
    if light:
        value["light"] = int(light)
    for part in fields.split(", ") if fields else []:
        key, number = part.split(" ", 1)
        value[key] = int(number.rstrip(" %°"))
    return value


@pytest.mark.parametrize("value", [
    "strap", {"preset": "gloss", "light": 300, "scale": 250}, {"preset": "classic", "texture": "yarn", "pattern": 30},
    {"preset": "soft", "edge": 33}, {"preset": "tube", "light": 300}, {"preset": "rope", "edge": 5, "scale": 40}])
def test_what_read_tab_says_gives_the_same_look_back(tab, value):
    """The agent can give back what it read: a look written from read_tab's words (all
    the agent sees of it) is the look it read."""
    import strand_style
    from agent_bridge.layers import strand_style_record, strand_style_value
    name, other = tab.free, "1_3"
    layers(tab, "strand_style", [name], value=value)
    record = own_look(tab, name)
    words = strand_text(tab, name).split("strand style ", 1)[1]
    for key, number in (value.items() if isinstance(value, dict) else []):
        if key not in ("preset", "texture"):
            assert f"{key} {number}" in words, f"read_tab leaves out {key} {number}: {words!r}"
    layers(tab, "strand_style", [other], value=style_from_words(words))
    assert strand_style.styles_equal(own_look(tab, other), record)
    assert strand_text(tab, other).split("strand style ", 1)[1] == words
    # and the bridge's own record of it goes back the same way
    assert strand_style.styles_equal(strand_style_record(strand_style_value(record), None), record)


@pytest.mark.parametrize("value, message", [
    ("velvet", "classic, bevel"), ({"preset": "shiny"}, "strand_style preset"), ({"edge": "10"}, "edge: 0 to 45"),
    ({"edge": True}, "edge"), ({"light": -1}, "light: 0 to 359"), ({"texture": "silk"}, "texture"),
    ({"texture": 3}, "texture"), ({}, "value is a preset"), ([], "value is a preset"), (5, "value is a preset"),
    ({"preset": "rope", "colour": "red"}, "strand_style has no colour")])
def test_bad_strand_styles_change_nothing(tab, value, message):
    before, steps = state(tab), tab.steps()
    with pytest.raises(refused(), match=message):
        layers(tab, "strand_style", [tab.free], value=value)
    assert tab.steps() == steps and same(state(tab), before)


def test_bad_scopes_and_null_for_all_are_refused(tab):
    before, steps = state(tab), tab.steps()
    with pytest.raises(refused(), match="scope is"):
        layers(tab, "strand_style", [tab.free], value="tube", scope="everything")
    with pytest.raises(refused(), match='app_settings {"strand_style": false}'):
        layers(tab, "strand_style", [tab.free], value=None, scope="all")
    mask = next(s.layer_name for s in tab.canvas.strands if hasattr(s, "get_mask_path"))
    with pytest.raises(refused(), match="is a mask"):
        layers(tab, "strand_style", [mask], value="gloss", scope="set")
    assert tab.steps() == steps and same(state(tab), before)


def test_null_at_each_scope_lets_the_layers_follow_again(tab):
    import strand_style
    members = [s.layer_name for s in tab.canvas.strands if s.layer_name.startswith("1_")]
    layers(tab, "strand_style", ["1_1"], value="gloss", scope="all")
    layers(tab, "strand_style", ["1_3"], value="wood", scope="set")
    layers(tab, "strand_style", [tab.free], value="yarn")
    checked(tab, lambda: layers(tab, "strand_style", [tab.free], value=None))
    assert own_look(tab, tab.free) is None and look(tab, tab.free)["preset"] == "gloss"
    checked(tab, lambda: layers(tab, "strand_style", ["1_3"], value=None, scope="set"))
    assert all(own_look(tab, n) is None for n in members)
    assert all(strand_style.styles_equal(look(tab, n), strand_style.preset_style("gloss")) for n in members
               if not hasattr(layer(tab, n), "get_mask_path"))
    steps = tab.steps()
    summary, text = layers(tab, "strand_style", [tab.free], value=None)
    assert "already so" in text and tab.steps() == steps


def test_attached_strands_and_masks_take_every_preset(tab):
    import strand_style
    attached = next(s.layer_name for s in tab.canvas.strands if type(s).__name__ == "AttachedStrand")
    mask = next(s.layer_name for s in tab.canvas.strands if hasattr(s, "get_mask_path"))
    for preset in PRESETS[1:]:
        checked(tab, lambda: layers(tab, "strand_style", [attached], value=preset))
        assert strand_style.styles_equal(own_look(tab, attached), strand_style.preset_style(preset))
        layers(tab, "strand_style", [mask], value=preset)
        assert strand_style.styles_equal(own_look(tab, mask), strand_style.preset_style(preset))
    assert f"strand style {PRESETS[-1]}" in strand_text(tab, attached)


def test_every_strand_look_survives_save_and_load(tab):
    """Each preset on its own strand, the textures with values of their own, the project
    default on and a mask with a look of its own: saved, loaded, the same tab and picture."""
    import strand_style
    names = []
    for i, preset in enumerate(PRESETS):
        y = 40 + i * 50
        window_op(tab, "new_strand", start=[40, y], end=[300, y])
        name = max((s for s in tab.canvas.strands if s.layer_name.endswith("_1")),
                   key=lambda s: int(s.layer_name.split("_")[0])).layer_name
        value = {"preset": preset, "light": (i * 30) % 360}
        if preset in TEXTURES:
            value.update(pattern=20 + i * 5, scale=50 + i * 20)
        layers(tab, "strand_style", [name], value=value)
        names.append(name)
    layers(tab, "strand_style", ["1_1"], value={"preset": "soft", "light": 200}, scope="all")
    mask = next(s.layer_name for s in tab.canvas.strands if hasattr(s, "get_mask_path"))
    layers(tab, "strand_style", [mask], value="stripes")
    kept, picture = state(tab), shown(tab)
    records = {n: own_look(tab, n) for n in names + [mask]}
    loaded = reload(tab, save(tab, "every_look.json"), "Every look")
    assert same(state(loaded), kept)
    assert all(strand_style.styles_equal(own_look(loaded, n), records[n]) for n in records)
    assert strand_style.styles_equal(strand_style.project_default(loaded.canvas),
                                     dict(strand_style.preset_style("soft"), light=200))
    assert shown(loaded) == picture
