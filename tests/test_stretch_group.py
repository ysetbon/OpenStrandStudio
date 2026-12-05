"""Stretch Group pulls the picked strands tight and never changes what they are.

src/stretch_group.py works on the project dict the app saves, so most of this
needs no window: a design is stretched, the last frame is written into a copy
of the project (stretch_group.applied) and read back the way the app draws it.

The designs:

- tests/stretch_group/*.json (built by make_samples.py there): a loose
  overhand and figure-eight knot, a loose square knot, and two cords that only
  look knotted (a plain loop; one half laid over the other);
- mxn_samples: the starting MxN stitches, with the stretched ones made by hand
  as what a stretch should come out as (ribbons a width apart, folds hooked on
  the outer ribbons);
- knot_samples: closed designs (a Hopf link, a Turk's head).

What is checked: the knot stays the knot (crossing code, crossing for
crossing), the cord keeps its length, parts that do not cross keep a width
apart, straight strands stay straight, strands that are not picked do not
move, attachments stay joined, masks stay on their crossings and erase boxes
ride along, a design that is tight already is left alone, and it is quick.
"""
import contextlib
import copy
import io
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import stretch_group
from openstrand import identify, invariants, project as project_files

SAMPLES = ROOT / "tests" / "stretch_group"
MXN = ROOT / "mxn_samples" / "rh"
KNOTS = ROOT / "knot_samples"


def sample(name):
    return json.loads((SAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def mxn(size, stretched=False):
    folder, stem = ("stretched", f"mxn_rh_stretch_{size}") if stretched else ("starting", f"mxn_rh_{size}")
    return project_files.read(MXN / folder / "json" / f"{stem}.json")


def strands(data):
    return [s["layer_name"] for s in data["strands"] if s["type"] != "MaskedStrand"]


_DONE = {}


def stretched(key, data, picked=None, **options):
    """stretch() of a design, worked out once for the tests that look at it."""
    if key not in _DONE:
        picked = picked if picked is not None else strands(data)
        result = stretch_group.stretch(data, picked, **options)
        _DONE[key] = (result, stretch_group.applied(data, result["frames"][-1]))
    return _DONE[key]


def code(data):
    return identify.code(data)


def same_knot(before, after):
    """Every crossing of before is in after, between the same cords, the same part on top."""
    found = invariants.compare(code(after), code(before))
    return found is not None and not found["flipped"] and not found["mirror"]


def crossings(data):
    """Every crossing as (its two strands, the one on top): for designs of too many cords to compare codes."""
    scene = stretch_group._Scene(data, strands(data))
    return sorted((tuple(sorted(x["strands"])), x["strands"][x["over"]]) for x in scene.found)


def width_of(data):
    s = next(s for s in data["strands"] if s["type"] != "MaskedStrand")
    return s["width"] + 2 * s["stroke_width"]


def cord_length(data, picked=None):
    scene = stretch_group._Scene(data, picked if picked is not None else strands(data))
    return sum(float(chain.s[-1]) for chain in scene.chains if any(chain.picked))


def knot_span(data):
    """How much cord the knot takes: from the first crossing to the last, over all cords."""
    read = identify.drawing(data)
    total = 0.0
    for cord in range(len(read["lines"])):
        at = [x["positions"][side] for x in read["found"] for side in (0, 1) if x["cords"][side] == cord]
        if at:
            total += max(at) - min(at)
    return total


def closest_parts(data, reach=1.6):
    """The least distance between two parts of the cords that do not cross
    there: points further than reach widths (along a cord) from every
    crossing of their two cords, and not neighbours along one cord."""
    width = width_of(data)
    read = identify.drawing(data)
    best = math.inf
    arcs = [np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))]) for line in read["lines"]]
    totals = [float(s[-1] + np.hypot(*(line[0] - line[-1]))) for s, line in zip(arcs, read["lines"])]
    for a in range(len(read["lines"])):
        for b in range(a, len(read["lines"])):
            pa, pb, sa, sb = read["lines"][a], read["lines"][b], arcs[a], arcs[b]
            d = np.hypot(pa[:, None, 0] - pb[None, :, 0], pa[:, None, 1] - pb[None, :, 1])
            ok = np.ones(d.shape, dtype=bool)
            ring = lambda s, at, cord: (np.minimum(np.abs(s - at), totals[cord] - np.abs(s - at))
                                        if read["closed"][cord] else np.abs(s - at))
            if a == b:
                ok &= ring(sa[:, None], sb[None, :], a) > 3.2 * width
            for x in read["found"]:
                if sorted(x["cords"]) != [a, b]:
                    continue
                for first, second in ((0, 1), (1, 0)):
                    if x["cords"][first] == a and x["cords"][second] == b:
                        near = (ring(sa[:, None], x["positions"][first], a) < reach * width) & \
                               (ring(sb[None, :], x["positions"][second], b) < reach * width)
                        ok &= ~near
            if ok.any():
                best = min(best, float(d[ok].min()))
    return best


def on_its_line(shape):
    """How far a strand's control points lie from the line through its ends."""
    start, end = np.array(shape["start"]), np.array(shape["end"])
    chord = end - start
    off = lambda p: abs(chord[0] * (p[1] - start[1]) - chord[1] * (p[0] - start[0])) / float(np.hypot(*chord))
    return max(off(shape[key]) for key in ("control_point1", "control_point2", "control_point_center"))


# --------------------------------------------------------------- analyse
def test_analyse_says_what_pulling_would_do():
    overhand = sample("overhand_loose")
    report = stretch_group.analyse(overhand, strands(overhand))
    assert report["status"] == "tight"
    assert report["free_ends"] == 2 and report["cords"] == 1 and report["closed_cords"] == 0
    assert report["knots"] == ["overhand knot (3_1)"]
    assert report["problems"] == [] and report["walls"] == []
    eight = sample("figure_eight_loose")
    assert stretch_group.analyse(eight, strands(eight))["knots"] == ["figure eight knot (4_1)"]
    square = sample("square_knot_loose")
    report = stretch_group.analyse(square, strands(square))
    assert (report["status"], report["cords"], report["free_ends"]) == ("tight", 2, 4)
    weave = mxn("2x2")
    report = stretch_group.analyse(weave, strands(weave))
    assert (report["status"], report["cords"], report["free_ends"]) == ("tight", 4, 8)


def test_analyse_names_a_bend_once_the_library_is_read():
    square = sample("square_knot_loose")
    assert stretch_group.prepare()
    assert stretch_group.analyse(square, strands(square))["knots"][0].startswith("Square knot")


def test_nothing_picked_is_nothing():
    weave = mxn("2x2")
    report = stretch_group.analyse(weave, [])
    assert report["status"] == "nothing" and report["cords"] == 0
    result = stretch_group.stretch(weave, [], frames=5)
    assert result["report"]["status"] == "nothing" and len(result["frames"]) == 5
    assert all(frame == {} for frame in result["frames"])
    # a locked layer does not move: picked alone, there is nothing to pull
    locked = copy.deepcopy(weave)
    locked["lock_mode"], locked["locked_layers"] = True, list(range(len(locked["strands"])))
    report = stretch_group.analyse(locked, strands(locked))
    assert report["status"] == "nothing" and report["problems"][0]["kind"] == "locked"


# ------------------------------------------------------------- 1, 2: knots
@pytest.mark.parametrize("name, knot", [("overhand_loose", (1, -1, 1)), ("figure_eight_loose", (1, -3, 1))])
def test_a_knot_pulled_tight_is_the_same_knot(name, knot):
    data = sample(name)
    result, after = stretched(name, data)
    report = result["report"]
    assert report["status"] == "tight" and report["stopped_by"] == "jammed" and report["reached"] == 1.0
    assert report["problems"] == []
    # the same knot, crossing for crossing
    cords = identify.cords(after)
    assert len(cords) == 1 and tuple(cords[0]["alexander"]) == knot
    assert same_knot(data, after)
    # much smaller, the cord as long as it was, the tails longer for it
    assert knot_span(after) < 0.6 * knot_span(data)
    assert abs(cord_length(after) / cord_length(data) - 1) < 0.02
    assert abs(report["length_change"] - 1) < 0.02
    read_before, read_after = identify.drawing(data), identify.drawing(after)
    span = lambda read: float(np.hypot(*(read["lines"][0][0] - read["lines"][0][-1])))
    assert span(read_after) > span(read_before) + 100
    # nothing pressed into anything else, and the strands follow the cord
    width = width_of(data)
    assert closest_parts(after) > 0.8 * width
    assert report["fit_error"] < 0.15 * width


def test_a_bend_pulled_tight_is_the_same_bend():
    data = sample("square_knot_loose")
    result, after = stretched("square", data)
    report = result["report"]
    assert report["status"] == "tight" and report["problems"] == []
    assert same_knot(data, after)
    assert identify.named(after)["key"] == "square" and identify.named(after)["how"] == "exact"
    assert knot_span(after) < 0.6 * knot_span(data)
    assert abs(cord_length(after) / cord_length(data) - 1) < 0.02
    assert closest_parts(after) > 0.8 * width_of(data)
    assert report["fit_error"] < 0.15 * width_of(data)


def test_held_ends_stay_and_the_cord_gets_shorter():
    data = sample("overhand_loose")
    result = stretch_group.stretch(data, strands(data), ends="hold")
    after = stretch_group.applied(data, result["frames"][-1])
    before_line, after_line = identify.drawing(data)["lines"][0], identify.drawing(after)["lines"][0]
    assert np.allclose(before_line[0], after_line[0], atol=1e-6)
    assert np.allclose(before_line[-1], after_line[-1], atol=1e-6)
    assert result["report"]["length_change"] < 0.8
    assert same_knot(data, after)


# ------------------------------------------------------------------ 3: MxN
@pytest.mark.parametrize("size", ["1x1", "2x2"])
def test_an_mxn_stitch_comes_out_as_the_stretched_one(size):
    data, made_by_hand = mxn(size), mxn(size, stretched=True)
    width = width_of(data)                      # 54: a 46 px strand with its 4 px outlines
    # the stretched sample leaves 2 px between its ribbons (56 apart)
    result, after = stretched(f"mxn {size}", data, gap=2.0)
    report = result["report"]
    assert report["status"] == "tight" and report["stopped_by"] == "jammed" and report["problems"] == []
    assert same_knot(made_by_hand, after)       # the weave of the sample, crossing for crossing
    last = result["frames"][-1]

    def ribbons(shape_of):
        """x of the upright ribbons and y of the level ones, and the two ends of each diagonal."""
        cols, rows, folds = [], [], []
        for name in strands(data):
            start, end = shape_of(name)
            if name.endswith("_1"):
                folds.append((start, end))
            elif abs(start[0] - end[0]) < abs(start[1] - end[1]):
                cols.append((start[0] + end[0]) / 2)
            else:
                rows.append((start[1] + end[1]) / 2)
        return np.sort(cols), np.sort(rows), folds
    by_name = {s["layer_name"]: s for s in made_by_hand["strands"]}
    theirs = ribbons(lambda n: ((by_name[n]["start"]["x"], by_name[n]["start"]["y"]),
                                (by_name[n]["end"]["x"], by_name[n]["end"]["y"])))
    mine = ribbons(lambda n: (last[n]["start"], last[n]["end"]))
    for got, want in zip(mine[:2], theirs[:2]):
        # ribbons a width and the gap apart, where the sample has them (up to where the whole stitch lies)
        assert np.allclose(np.diff(got), width + 2.0, atol=3.0), np.diff(got)
        assert np.allclose(got - got.mean(), want - want.mean(), atol=4.0)
    # every fold as far past the ribbon it hooks as the sample's: its diagonal as wide and as tall
    for (a, b), (c, d) in zip(mine[2], theirs[2]):
        assert abs(abs(a[0] - b[0]) - abs(c[0] - d[0])) < 4.0 and abs(abs(a[1] - b[1]) - abs(c[1] - d[1])) < 4.0
    # straight strands stay straight, level ones level: control points on the line, as the app keeps them
    for name in strands(data):
        shape = last[name]
        assert on_its_line(shape) < 1e-6
        assert shape["control_point1"] == shape["start"] and shape["control_point2"] == shape["end"]
        assert shape["control_point_center_locked"] is False
        if not name.endswith("_1"):
            assert min(abs(shape["start"][0] - shape["end"][0]), abs(shape["start"][1] - shape["end"][1])) < 1.0
    # the cords are as long as they were: what the weave gave up went into the tails
    assert abs(report["length_change"] - 1) < 0.02
    assert report["fit_error"] < 1e-6


def test_no_gap_packs_the_ribbons_a_width_apart():
    data = mxn("2x2")
    result, after = stretched("mxn 2x2 tight", data)
    last = result["frames"][-1]
    cols = np.sort([last[n]["start"][0] for n in strands(data) if n[0] in "34" and not n.endswith("_1")])
    rows = np.sort([last[n]["start"][1] for n in strands(data) if n[0] in "12" and not n.endswith("_1")])
    assert np.allclose(np.diff(cols), width_of(data), atol=2.5) and np.allclose(np.diff(rows), width_of(data), atol=2.5)


# --------------------------------------------------------------- 4: unknots
@pytest.mark.parametrize("name", ["loop", "lying_over"])
def test_a_cord_that_only_looks_knotted_comes_apart(name):
    data = sample(name)
    assert identify.drawing(data)["found"]                      # it does cross itself
    report = stretch_group.analyse(data, strands(data))
    assert report["status"] == "comes_apart" and report["knots"] == []
    result, after = stretched(name, data)
    assert result["report"]["stopped_by"] == "straight" and result["report"]["problems"] == []
    read = identify.drawing(after)
    assert read["found"] == []
    line = read["lines"][0]
    long = float(np.hypot(*np.diff(line, axis=0).T).sum())
    assert long - float(np.hypot(*(line[-1] - line[0]))) < 1.0   # straight
    assert abs(long / cord_length(data) - 1) < 0.02              # and as long as it was


# ---------------------------------------------------------------- 5: closed
@pytest.mark.parametrize("path", ["links/json/hopf_link.json", "turks_heads/json/turks_head_4x3.json"])
def test_closed_cords_shrink_until_they_jam(path):
    data = project_files.read(KNOTS / path)
    report = stretch_group.analyse(data, strands(data))
    assert report["status"] == "closed" and report["free_ends"] == 0
    assert report["closed_cords"] == report["cords"] >= 1
    result, after = stretched(path, data)
    assert result["report"]["stopped_by"] == "jammed" and result["report"]["problems"] == []
    assert result["report"]["length_change"] < 0.6
    assert same_knot(data, after)
    assert all(cord["closed"] for cord in identify.cords(after))
    assert closest_parts(after) > 0.75 * width_of(data)


# ----------------------------------------------------------------- 6: walls
def test_strands_that_are_not_picked_are_walls():
    data = mxn("2x2")
    picked = [name for name in strands(data) if name[0] in "34"]         # the two upright cords
    report = stretch_group.analyse(data, picked)
    assert report["status"] == "tight" and report["cords"] == 2 and report["free_ends"] == 4
    assert report["walls"] == [name for name in strands(data) if name[0] in "12"]
    result, after = stretched("walls", data, picked)
    assert result["report"]["problems"] == []
    for frame in result["frames"]:
        assert not [name for name in frame if name[0] in "12" and len(name) == 3]
    for was, now in zip(data["strands"], after["strands"]):
        if was["layer_name"][0] in "12":
            assert was == now                                             # not by a single pixel
    assert same_knot(data, after)
    last = result["frames"][-1]
    width = width_of(data)
    for cord in "34":
        left, right = sorted((last[f"{cord}_3"]["start"][0], last[f"{cord}_2"]["start"][0]))
        assert abs(right - left - width) < 2.5                           # its own two legs: a width apart
        # its folds stopped against the outer ribbons, which stayed where they were (y = 308 and 560)
        low, high = sorted((last[f"{cord}_1"]["start"][1], last[f"{cord}_1"]["end"][1]))
        assert abs((308 - low) - width / 2) < 2.0 and abs((high - 560) - width / 2) < 2.0
    # the walls are in the way: the two cords stay either side of where they were
    assert last["3_3"]["start"][0] < 1232 < last["4_3"]["start"][0]


def test_a_strand_joined_to_one_that_stays_keeps_that_end():
    data = sample("overhand_loose")
    names = strands(data)
    chain = stretch_group._Scene(data, names).chains[0].names
    picked = chain[3:]                                   # the first three strands of the cord stay
    report = stretch_group.analyse(data, picked)
    assert report["free_ends"] == 1 and set(chain[:3]) & set(report["walls"])
    result = stretch_group.stretch(data, picked)
    after = stretch_group.applied(data, result["frames"][-1])
    by_name = {s["layer_name"]: s for s in after["strands"]}
    was = {s["layer_name"]: s for s in data["strands"]}
    for name in chain[:3]:
        assert by_name[name] == was[name]
    scene = stretch_group._Scene(after, picked)
    line = scene.chains[0].line
    assert float(np.abs(np.hypot(*np.diff(line, axis=0).T)).max()) < 60      # no break where they join


# ------------------------------------------------- 7: attachments and masks
def joined(data, shape):
    """The largest gap between an attached strand's start and the end of its parent it is on."""
    by_name = {s["layer_name"]: s for s in data["strands"]}
    worst = 0.0
    for name, g in shape.items():
        s = by_name[name]
        parent = s.get("attached_to")
        if s["type"] != "AttachedStrand" or parent not in by_name:
            continue
        if parent in shape:
            where = shape[parent]["start" if s["attachment_side"] == 0 else "end"]
        else:
            p = by_name[parent]["start" if s["attachment_side"] == 0 else "end"]
            where = (p["x"], p["y"])
        worst = max(worst, math.dist(g["start"], where))
    return worst


@pytest.mark.parametrize("key, load", [("overhand_loose", lambda: sample("overhand_loose")),
                                       ("square", lambda: sample("square_knot_loose")),
                                       ("mxn 2x2", lambda: mxn("2x2"))])
def test_attachments_stay_joined_in_every_frame(key, load):
    data = load()
    result, _ = stretched(key, data, **({"gap": 2.0} if key.startswith("mxn") else {}))
    assert len(result["frames"]) == 24
    for frame in result["frames"]:
        assert joined(data, frame) < 0.5
    assert joined(data, stretch_group.blend(result["frames"][3], result["frames"][4], 0.4)) < 0.5


def test_masks_stay_on_their_crossings():
    data = mxn("2x2")
    result, after = stretched("mxn 2x2", data, gap=2.0)
    last = result["frames"][-1]
    masks = [s for s in data["strands"] if s["type"] == "MaskedStrand"]
    assert masks and all(m["layer_name"] in last for m in masks)
    scene = stretch_group._Scene(after, strands(data))
    for m in masks:
        top, under = scene.mask_parts[m["layer_name"]]
        assert stretch_group._cross_points(scene.drawn(top, None), scene.drawn(under, None))   # they still cross
        assert last[m["layer_name"]]["start"] == last[top]["start"]                      # the mask follows its first strand
        assert last[m["layer_name"]]["end"] == last[top]["end"]
    # and each crossing has the strand on top that its mask says
    for x in scene.found:
        pair = frozenset(x["strands"])
        if pair in scene.pair_masks:
            assert x["strands"][x["over"]] == scene.pair_masks[pair][0]["top"]


def test_an_erase_box_rides_on_its_crossing():
    data = mxn("2x2")
    mask = next(s for s in data["strands"] if s["layer_name"] == "3_3_1_2")
    # 3_3 (upright, x = 1148) crosses 1_2 (level, y = 392): a box erasing the mask there.
    # 3_3 is the later layer too, so it stays on top: the box changes nothing about the weave.
    box = {"top_left": [1118.0, 362.0], "top_right": [1178.0, 362.0],
           "bottom_left": [1118.0, 422.0], "bottom_right": [1178.0, 422.0]}
    mask["deletion_rectangles"] = [copy.deepcopy(box)]
    result = stretch_group.stretch(data, strands(data), gap=2.0)
    assert result["report"]["problems"] == [] and result["report"]["stopped_by"] == "jammed"
    assert result["frames"][0]["3_3_1_2"]["deletion_rectangles"] == [box]
    for frame in (result["frames"][8], result["frames"][-1]):
        moved = frame["3_3_1_2"]["deletion_rectangles"][0]
        scene = stretch_group._Scene(stretch_group.applied(data, frame), strands(data))
        crossing = next(x["point"] for x in scene.found if set(x["strands"]) == {"3_3", "1_2"})
        xs = [moved[k][0] for k in box]
        ys = [moved[k][1] for k in box]
        assert abs((min(xs) + max(xs)) / 2 - crossing[0]) < 1.5 and abs((min(ys) + max(ys)) / 2 - crossing[1]) < 1.5
        assert abs(max(xs) - min(xs) - 60) < 3 and abs(max(ys) - min(ys) - 60) < 3      # still the same box
    last = result["frames"][-1]["3_3_1_2"]["deletion_rectangles"][0]
    assert math.dist(last["top_left"], box["top_left"]) > 10                                # and it did move
    half = stretch_group.blend(result["frames"][0], result["frames"][-1], 0.5)["3_3_1_2"]["deletion_rectangles"][0]
    assert half["top_left"] == pytest.approx([(a + b) / 2 for a, b in zip(box["top_left"], last["top_left"])])


# ------------------------------------------------------------ 8: unreadable
def test_a_strand_that_crosses_itself_is_unreadable():
    data = sample("overhand_loose")
    names = strands(data)
    first = data["strands"][0]
    looped = copy.deepcopy(first)
    # one strand drawn as a loop: its two handles cross, so it crosses itself
    looped.update(layer_name="9_1", set_number=9, attached_to=None,
                  start={"x": 900.0, "y": 300.0}, end={"x": 940.0, "y": 300.0},
                  control_points=[{"x": 1200.0, "y": 520.0}, {"x": 640.0, "y": 520.0}],
                  control_point_center={"x": 920.0, "y": 520.0}, control_point_center_locked=False)
    looped["type"] = "Strand"
    data["strands"].append(looped)
    report = stretch_group.analyse(data, names + ["9_1"])
    assert report["status"] == "unreadable"
    problem = next(p for p in report["problems"] if p["kind"] == "self_crossing")
    assert problem["strands"] == ["9_1"]
    assert 880 < problem["point"][0] < 960 and 300 < problem["point"][1] < 520
    assert "9_1" in problem["detail"] and "on top" in problem["detail"]       # it says what a stretch assumes
    # the rest is read as it was, and a stretch still pulls it
    assert report["knots"] == ["overhand knot (3_1)"]
    result = stretch_group.stretch(data, names + ["9_1"])
    assert result["report"]["status"] == "unreadable" and result["report"]["stopped_by"] in ("jammed", "straight")
    assert same_knot(sample("overhand_loose"),
                     {**stretch_group.applied(data, result["frames"][-1]),
                      "strands": [s for s in stretch_group.applied(data, result["frames"][-1])["strands"]
                                  if s["layer_name"] != "9_1"]})


def test_masks_both_ways_are_unreadable():
    data = mxn("1x1")
    mask = next(s for s in data["strands"] if s["type"] == "MaskedStrand")
    scene = stretch_group._Scene(data, strands(data))
    top, under = scene.mask_parts[mask["layer_name"]]
    other = copy.deepcopy(mask)
    other["layer_name"] = f"{under}_{top}"
    data["strands"].append(other)
    report = stretch_group.analyse(data, strands(data))
    assert report["status"] == "unreadable"
    problem = next(p for p in report["problems"] if p["kind"] == "conflicting_masks")
    assert problem["strands"] == sorted([top, under]) and problem["point"] is not None


# ----------------------------------------------------------- 9: idempotence
@pytest.mark.parametrize("key, load, options", [
    ("overhand_loose", lambda: sample("overhand_loose"), {}),
    ("square", lambda: sample("square_knot_loose"), {}),
    ("mxn 2x2", lambda: mxn("2x2"), {"gap": 2.0}),
    ("links/json/hopf_link.json", lambda: project_files.read(KNOTS / "links/json/hopf_link.json"), {})])
def test_a_tight_design_is_left_as_it_is(key, load, options):
    data = load()
    _, after = stretched(key, data, **options)
    again = stretch_group.stretch(after, strands(after), **options)
    assert again["report"]["stopped_by"] == "jammed" and again["report"]["reached"] == 1.0
    first, last = again["frames"][0], again["frames"][-1]
    moved = max(math.dist(first[name][key], last[name][key]) for name in strands(after)
                for key in ("start", "end", "control_point1", "control_point2"))
    assert moved < 1.0


def test_the_stretched_sample_is_tight_already():
    made_by_hand = mxn("2x2", stretched=True)
    result = stretch_group.stretch(made_by_hand, strands(made_by_hand), gap=2.0)
    first, last = result["frames"][0], result["frames"][-1]
    cols = lambda shape: np.sort([shape[n]["start"][0] for n in strands(made_by_hand) if n[0] in "34" and n[-1] != "1"])
    assert np.allclose(np.diff(cols(last)), np.diff(cols(first)), atol=2.5)        # 56 apart, and it stays so


# ----------------------------------------------------------------- 10: speed
def test_it_is_quick():
    overhand, weave = sample("overhand_loose"), mxn("4x4")
    stretch_group.analyse(overhand, strands(overhand))               # the tools are loaded
    for data in (overhand, weave, mxn("8x8")):
        started = time.perf_counter()
        report = stretch_group.analyse(data, strands(data))
        assert time.perf_counter() - started < 0.2, report["cords"]
    for data in (overhand, weave):
        started = time.perf_counter()
        result = stretch_group.stretch(data, strands(data))
        took = time.perf_counter() - started
        assert took < 3.0, (took, result["report"]["steps"])
        assert result["report"]["stopped_by"] == "jammed"
    assert result["report"]["cords"] == 8
    assert crossings(stretch_group.applied(weave, result["frames"][-1])) == crossings(weave)


# ------------------------------------------------------- frames, blend, apply
def test_frames_run_from_the_shape_now_to_tight():
    data = sample("overhand_loose")
    result, _ = stretched("overhand_loose", data)
    frames = result["frames"]
    assert len(frames) == 24
    by_name = {s["layer_name"]: s for s in data["strands"]}
    for name, shape in frames[0].items():                       # frame 0 is the design as it is
        s = by_name[name]
        assert shape["start"] == (s["start"]["x"], s["start"]["y"]) and shape["end"] == (s["end"]["x"], s["end"]["y"])
        if s["type"] != "MaskedStrand":
            assert shape["control_point1"] == (s["control_points"][0]["x"], s["control_points"][0]["y"])
    assert set(frames[0]) == set(frames[-1]) == {s["layer_name"] for s in data["strands"]}
    # evenly spaced along the way: no frame jumps
    step = [max(math.dist(a[n]["start"], b[n]["start"]) for n in strands(data)) for a, b in zip(frames, frames[1:])]
    assert max(step) < 6 * (sum(step) / len(step))
    # every frame on the way is the same knot
    for frame in frames[1::4]:
        assert same_knot(data, stretch_group.applied(data, frame))
    seen = []
    stretch_group.stretch(data, strands(data), frames=4, progress=lambda share, stage: seen.append((share, stage)))
    assert seen[0] == (0.0, "reading") and seen[-1] == (1.0, "done")
    assert [share for share, _ in seen] == sorted(share for share, _ in seen)
    stopped = stretch_group.stretch(data, strands(data), frames=4, cancel=lambda: True)
    assert stopped["report"]["stopped_by"] == "cancelled" and len(stopped["frames"]) == 4


def test_blend_lies_between_two_frames():
    data = sample("overhand_loose")
    result, _ = stretched("overhand_loose", data)
    a, b = result["frames"][0], result["frames"][-1]
    assert stretch_group.blend(a, b, 0.0)["1_3"]["start"] == pytest.approx(a["1_3"]["start"])
    assert stretch_group.blend(a, b, 1.0)["1_3"]["control_point2"] == pytest.approx(b["1_3"]["control_point2"])
    half = stretch_group.blend(a, b, 0.5)
    for name in strands(data):
        for key in ("start", "end", "control_point1", "control_point2", "control_point_center"):
            assert half[name][key] == pytest.approx([(x + y) / 2 for x, y in zip(a[name][key], b[name][key])])


def test_apply_writes_a_frame_onto_the_live_strands():
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import save_load_manager
    from masked_strand import MaskedStrand
    from strand_drawing_canvas import StrandDrawingCanvas
    data = mxn("2x2")
    mask = next(s for s in data["strands"] if s["layer_name"] == "3_3_1_2")
    mask["deletion_rectangles"] = [{"top_left": [1118.0, 362.0], "top_right": [1178.0, 362.0],
                                    "bottom_left": [1118.0, 422.0], "bottom_right": [1178.0, 422.0]}]
    picked = [name for name in strands(data) if name[0] in "34"]
    result = stretch_group.stretch(data, picked)
    canvas = StrandDrawingCanvas()
    canvas._suppress_layer_panel_refresh = True
    with contextlib.redirect_stdout(io.StringIO()):
        canvas.strands = save_load_manager.load_strands_from_data(copy.deepcopy(data), canvas)[0]
        unpicked = {s.layer_name: save_load_manager.serialize_strand(s, canvas)
                    for s in canvas.strands if s.layer_name[0] in "12" and not isinstance(s, MaskedStrand)}
        for frame in (stretch_group.blend(result["frames"][0], result["frames"][-1], 0.5), result["frames"][-1]):
            stretch_group.apply(canvas.strands, frame)
        saved = {s.layer_name: save_load_manager.serialize_strand(s, canvas) for s in canvas.strands}
    last = result["frames"][-1]
    for name in picked:
        s = saved[name]
        assert (s["start"]["x"], s["start"]["y"]) == pytest.approx(last[name]["start"])
        assert (s["end"]["x"], s["end"]["y"]) == pytest.approx(last[name]["end"])
        assert (s["control_points"][1]["x"], s["control_points"][1]["y"]) == pytest.approx(last[name]["control_point2"])
        assert s["control_point_center_locked"] is False
    for strand in canvas.strands:                       # attached starts on their parents, exactly
        parent = getattr(strand, "parent", None)
        if parent is not None and hasattr(strand, "attachment_side") and not isinstance(strand, MaskedStrand):
            where = parent.start if strand.attachment_side == 0 else parent.end
            assert math.hypot(strand.start.x() - where.x(), strand.start.y() - where.y()) < 1e-9
    for name, was in unpicked.items():                  # what was not picked is as it was
        assert saved[name] == was
    box = saved["3_3_1_2"]["deletion_rectangles"][0]
    assert [list(box[k]) for k in ("top_left", "bottom_right")] == \
        [pytest.approx(list(last["3_3_1_2"]["deletion_rectangles"][0][k])) for k in ("top_left", "bottom_right")]
    from PyQt5.QtCore import QPointF
    erased = next(s for s in canvas.strands if s.layer_name == "3_3_1_2")
    assert not erased.get_mask_path().contains(QPointF(last["3_3"]["start"][0], 392.0))     # the box came along
    whole = next(s for s in canvas.strands if s.layer_name == "3_3_2_2")
    assert whole.get_mask_path().contains(QPointF(last["3_3"]["start"][0], 560.0))
    del app


# ------------------------------------------------ 11: other widths, and mixed
def widened(data, factor, pick=lambda s: True):
    """The design with the width of the picked strands times factor."""
    data = copy.deepcopy(data)
    for s in data["strands"]:
        if pick(s):
            s["width"] = round(s["width"] * factor)
    return data


def drawn_widths(data):
    return {s["layer_name"]: s["width"] + 2 * s["stroke_width"] for s in data["strands"] if s["type"] != "MaskedStrand"}


def ribbons(data, last, sets, axis):
    """The legs of the given sets that run side by side, in order across them: (where, name)."""
    return sorted((last[n]["start"][axis], n) for n in strands(data)
                  if n.split("_")[0] in sets and not n.endswith("_1"))


@pytest.mark.parametrize("factor", [0.5, 1.6])
def test_a_knot_of_another_width_is_the_same_knot(factor):
    data = widened(sample("overhand_loose"), factor)
    result = stretch_group.stretch(data, strands(data))
    report = result["report"]
    after = stretch_group.applied(data, result["frames"][-1])
    assert report["status"] == "tight" and report["stopped_by"] == "jammed" and report["problems"] == []
    assert same_knot(data, after)
    assert abs(report["length_change"] - 1) < 0.01
    assert closest_parts(after) > 0.75 * width_of(after)        # tight for its own width, not through itself


def test_a_thin_cord_ties_a_smaller_knot_than_a_thick_one():
    spans = []
    for factor in (0.5, 1.6):
        data = widened(sample("overhand_loose"), factor)
        result = stretch_group.stretch(data, strands(data))
        spans.append(knot_span(stretch_group.applied(data, result["frames"][-1])))
    assert spans[0] < 0.6 * spans[1]


@pytest.mark.parametrize("factor", [0.5, 1.4])
def test_a_weave_of_another_width_packs_to_that_width(factor):
    data = widened(mxn("2x2"), factor)
    width = width_of(data)
    result = stretch_group.stretch(data, strands(data))
    after = stretch_group.applied(data, result["frames"][-1])
    assert result["report"]["stopped_by"] == "jammed" and result["report"]["problems"] == []
    assert crossings(after) == crossings(data)
    last = result["frames"][-1]
    for sets, axis in (("34", 0), ("12", 1)):
        at = np.array([x for x, _ in ribbons(data, last, sets, axis)])
        assert np.allclose(np.diff(at), width, atol=2.5)
    assert max(on_its_line(last[name]) for name in strands(data)) < 0.01


def test_strands_of_different_widths_each_keep_their_own():
    # sets 1 and 3 half as wide as sets 2 and 4, all in one stretch
    data = widened(mxn("2x2"), 0.5, lambda s: s.get("set_number") in (1, 3))
    wide = drawn_widths(data)
    assert len(set(wide.values())) == 2
    report = stretch_group.analyse(data, strands(data))
    assert report["status"] == "tight" and not [p for p in report["problems"] if p["kind"] == "widths"]
    result = stretch_group.stretch(data, strands(data))
    assert result["report"]["stopped_by"] == "jammed" and result["report"]["problems"] == []
    after = stretch_group.applied(data, result["frames"][-1])
    assert crossings(after) == crossings(data)
    last = result["frames"][-1]
    for sets, axis in (("34", 0), ("12", 1)):
        row = ribbons(data, last, sets, axis)
        assert {wide[name] for _, name in row} == set(wide.values())          # thin and wide side by side
        for (a, first), (b, second) in zip(row, row[1:]):
            # two ribbons that touch: half of each one's width between their centre lines
            assert abs((b - a) - (wide[first] + wide[second]) / 2) < 2.5
    # so the thin ribbons take less room than they would pulled as wide ones
    same = stretch_group.stretch(mxn("2x2"), strands(data))["frames"][-1]
    span = lambda shape: np.ptp([x for x, _ in ribbons(data, shape, "34", 0)])
    assert span(last) < 0.8 * span(same)


def test_one_thin_strand_among_wide_ones():
    data = widened(mxn("2x2"), 0.5, lambda s: s["layer_name"] == "3_2")
    result = stretch_group.stretch(data, strands(data))
    after = stretch_group.applied(data, result["frames"][-1])
    assert result["report"]["stopped_by"] == "jammed"
    assert not [p for p in result["report"]["problems"] if p["kind"] != "widths"]
    assert crossings(after) == crossings(data)


def test_two_cords_of_different_widths_tie_the_same_bend():
    data = sample("square_knot_loose")
    first = stretch_group._Scene(data, strands(data)).chains[0].names
    thin = widened(data, 0.5, lambda s: s["layer_name"] in first)
    assert len(set(drawn_widths(thin).values())) == 2
    report = stretch_group.analyse(thin, strands(thin))
    assert not [p for p in report["problems"] if p["kind"] == "widths"]       # each cord has one width
    result = stretch_group.stretch(thin, strands(thin))
    after = stretch_group.applied(thin, result["frames"][-1])
    assert result["report"]["stopped_by"] == "jammed" and result["report"]["problems"] == []
    assert same_knot(thin, after)
    _, both_wide = stretched("square", data)
    assert knot_span(after) < knot_span(both_wide)                            # the thin cord takes less of the knot


def test_one_cord_of_mixed_widths_is_pulled_as_its_widest():
    # every other strand of one cord half as wide: a round cord has one width, its widest
    data = widened(sample("overhand_loose"), 0.5,
                   lambda s: s["type"] != "MaskedStrand" and int(s["layer_name"].split("_")[1]) % 2 == 0)
    report = stretch_group.analyse(data, strands(data))
    problem = next(p for p in report["problems"] if p["kind"] == "widths")
    assert sorted(problem["strands"]) == sorted(strands(data))
    low, high = sorted(set(drawn_widths(data).values()))
    assert f"{low:g}" in problem["detail"] and f"{high:g}" in problem["detail"]
    result = stretch_group.stretch(data, strands(data))
    after = stretch_group.applied(data, result["frames"][-1])
    assert result["report"]["stopped_by"] == "jammed" and same_knot(data, after)
    _, all_wide = stretched("overhand_loose", sample("overhand_loose"))
    assert abs(knot_span(after) - knot_span(all_wide)) < 0.15 * knot_span(all_wide)


# ------------------------------------------- 12: crossings that hold nothing
def without_first_mask(data):
    data = copy.deepcopy(data)
    mask = next(s for s in data["strands"] if s["type"] == "MaskedStrand")
    data["strands"].remove(mask)
    return data


def test_a_crossing_that_holds_nothing_is_said_to_let_go():
    whole = mxn("1x1")
    assert not [p for p in stretch_group.analyse(whole, strands(whole))["problems"] if p["kind"] == "lets_go"]
    data = without_first_mask(whole)                    # one crossing the other way up: a fold has no hook
    report = stretch_group.analyse(data, strands(data))
    assert report["status"] == "tight"
    going = [p for p in report["problems"] if p["kind"] == "lets_go"]
    assert len(going) == 2
    assert all(p["point"] is not None and len(p["strands"]) == 2 and "may come undone" in p["detail"] for p in going)
    result = stretch_group.stretch(data, strands(data))
    after = stretch_group.applied(data, result["frames"][-1])
    before, left = crossings(data), crossings(after)
    assert len(left) == len(before) - 2 and all(x in before for x in left)    # those two went, the rest are as they were
    assert not [p for p in result["report"]["problems"] if p["kind"] == "changed_crossing"]


def test_masks_both_ways_pull_as_the_upper_mask_alone():
    # what the app draws is the upper mask: the same pull as with only that one
    data = mxn("1x1")
    mask = next(s for s in data["strands"] if s["type"] == "MaskedStrand")
    top, under = stretch_group._Scene(data, strands(data)).mask_parts[mask["layer_name"]]
    other = copy.deepcopy(mask)
    other["layer_name"] = f"{under}_{top}"
    both = copy.deepcopy(data)
    both["strands"].append(other)
    alone = copy.deepcopy(both)
    alone["strands"].remove(next(s for s in alone["strands"] if s["layer_name"] == mask["layer_name"]))
    kinds = {p["kind"] for p in stretch_group.analyse(both, strands(both))["problems"]}
    assert kinds == {"conflicting_masks", "lets_go"}
    a = stretch_group.stretch(both, strands(both))["frames"][-1]
    b = stretch_group.stretch(alone, strands(alone))["frames"][-1]
    for name in strands(both):
        assert a[name]["start"] == pytest.approx(b[name]["start"]) and a[name]["end"] == pytest.approx(b[name]["end"])


# ------------------------------------------------------- 13: the time allowed
def test_a_short_time_limit_stops_on_the_way_and_a_second_stretch_goes_on():
    data = mxn("4x4")
    part = stretch_group.stretch(data, strands(data), time_limit=0.4)
    assert part["report"]["stopped_by"] == "time" and part["report"]["reached"] < 1.0
    half = stretch_group.applied(data, part["frames"][-1])
    assert crossings(half) == crossings(data)                               # part way is a sound design too
    rest = stretch_group.stretch(half, strands(half), time_limit=60)
    assert rest["report"]["stopped_by"] == "jammed" and rest["report"]["reached"] == 1.0
    last = rest["frames"][-1]
    apart = np.diff([x for x, _ in ribbons(data, last, "5678", 0)])
    # a width apart on the whole; each within a tenth of a width (picked up half way, less even than in one go)
    assert abs(apart.mean() - width_of(data)) < 2.0 and np.allclose(apart, width_of(data), atol=0.1 * width_of(data))
    assert crossings(stretch_group.applied(half, last)) == crossings(data)


def test_given_the_time_a_large_weave_jams():
    data = mxn("6x6")
    result = stretch_group.stretch(data, strands(data), time_limit=120)
    assert result["report"]["stopped_by"] == "jammed" and result["report"]["reached"] == 1.0
    after = stretch_group.applied(data, result["frames"][-1])
    assert crossings(after) == crossings(data)
    assert result["report"]["fit_error"] < 0.01
    apart = np.diff([x for x, _ in ribbons(data, result["frames"][-1], [str(k) for k in range(7, 13)], 0)])
    assert abs(apart.mean() - width_of(data)) < 2.0 and apart.min() > 0.9 * width_of(data)   # not pressed into each other


# --------------------------------------------- 14: strands too few for the knot
SAMPLES_OF_THE_APP = ROOT / "src" / "samples"


def test_strands_too_few_to_draw_the_tight_knot_stop_where_they_still_can():
    # the app's good luck knot is long curved strands of several bends each: with their two handles
    # alone they cannot draw it pulled all the way
    data = project_files.read(SAMPLES_OF_THE_APP / "chinese_good_luck.json")
    result = stretch_group.stretch(data, strands(data), time_limit=60, middle=False)
    report = result["report"]
    assert report["stopped_by"] == "strands" and 0.5 < report["reached"] < 1.0
    problem = next(p for p in report["problems"] if p["kind"] == "too_few_strands")
    assert "Split the long strands" in problem["detail"]
    assert not [p for p in report["problems"] if p["kind"] == "changed_crossing"]
    was = crossings(data)
    for frame in result["frames"]:                                          # every frame is the same knot
        assert crossings(stretch_group.applied(data, frame)) == was
    first, last = result["frames"][0], result["frames"][-1]
    moved = max(math.dist(first[name][key], last[name][key]) for name in strands(data) for key in ("start", "end"))
    assert moved > 5.0                                                      # and it did pull most of the way


# ------------------------------------------------- 15: the middle control point
def with_third(data, on):
    data = copy.deepcopy(data)
    data.setdefault("project_settings", {})["enable_third_control_point"] = on
    return data


def strays_most(data, result):
    """How far the last frame's strands lie from the cord they were fitted to (px), as the report has it."""
    return result["report"]["fit_error"]


def test_the_middle_control_point_lets_a_strand_draw_two_bends():
    # three strands for an overhand knot: with only their two handles they cannot draw it tight
    data = project_files.read(SAMPLES_OF_THE_APP / "overhand_knot.json")
    result = stretch_group.stretch(with_third(data, True), strands(data))
    report = result["report"]
    assert report["stopped_by"] == "jammed" and report["reached"] == 1.0 and report["problems"] == []
    assert abs(report["length_change"] - 1) < 0.01
    assert report["fit_error"] < 0.35 * width_of(data)      # a tail and a full turn of the knot in one strand
    last = result["frames"][-1]
    assert any(last[name]["control_point_center_locked"] for name in strands(data))
    was = crossings(with_third(data, True))
    for frame in result["frames"]:
        assert crossings(stretch_group.applied(with_third(data, True), frame)) == was


def test_without_the_third_control_point_no_middle_point_is_placed():
    data = with_third(sample("figure_eight_loose"), False)
    result = stretch_group.stretch(data, strands(data))
    assert result["report"]["stopped_by"] == "jammed"
    assert not any(result["frames"][-1][name]["control_point_center_locked"] for name in strands(data))
    assert same_knot(data, stretch_group.applied(data, result["frames"][-1]))


@pytest.mark.parametrize("name, least", [("chinese_good_luck", 2.0), ("twisted_pairs", 1.8)])
def test_with_the_middle_point_strands_follow_the_cord_closer(name, least):
    data = project_files.read(SAMPLES_OF_THE_APP / f"{name}.json")
    plain = stretch_group.stretch(with_third(data, False), strands(data), time_limit=60)
    placed = stretch_group.stretch(with_third(data, True), strands(data), time_limit=60)
    assert placed["report"]["stopped_by"] == "jammed"
    assert placed["report"]["fit_error"] * least < plain["report"]["fit_error"]
    assert placed["report"]["reached"] >= plain["report"]["reached"]


def test_an_erase_box_between_crossings_never_lands_on_one():
    # the app's overhand has erase boxes that sit on no crossing: pulled, they must not flip one
    data = with_third(project_files.read(SAMPLES_OF_THE_APP / "overhand_knot.json"), True)
    result = stretch_group.stretch(data, strands(data))
    after = stretch_group.applied(data, result["frames"][-1])
    scene = stretch_group._Scene(after, strands(after))
    assert not [x for x in scene.found if x["doubt"]]
    assert crossings(after) == crossings(data)


@pytest.mark.parametrize("name", ["box_stitch", "chinese_good_luck", "chinese_pan_chang", "three_strand_braid",
                                  "plait", "woven_heart", "twisted_pairs"])
def test_designs_of_the_app_keep_their_crossings(name):
    data = project_files.read(SAMPLES_OF_THE_APP / f"{name}.json")
    report = stretch_group.analyse(data, strands(data))
    going = {tuple(p["strands"]) for p in report["problems"] if p["kind"] == "lets_go"}
    result = stretch_group.stretch(data, strands(data), time_limit=30)
    assert result["report"]["stopped_by"] in ("jammed", "strands")
    assert not [p for p in result["report"]["problems"] if p["kind"] in ("changed_crossing", "check", "error")]
    before, after = crossings(data), crossings(stretch_group.applied(data, result["frames"][-1]))
    if not going:
        assert after == before
    else:                                               # only crossings that were said to hold nothing may go
        assert all(x in before for x in after)
        assert all(tuple(sorted(x[0])) in going for x in before if x not in after)



# ------------------------------------ 16: round cords, and strands drawn curved
def chain_of(data, name):
    scene = stretch_group._Scene(data, strands(data))
    return scene, next(c for c in scene.chains if name in c.names)


def straight(shape, tolerance=0.5):
    """A strand of a frame lies on the line between its two ends, its handles too."""
    a, b = np.array(shape["start"], dtype=float), np.array(shape["end"], dtype=float)
    long = float(np.hypot(*(b - a)))
    off = lambda p: abs((p[0] - a[0]) * (b - a)[1] - (p[1] - a[1]) * (b - a)[0]) / long
    return all(off(shape[key]) < tolerance for key in ("control_point1", "control_point2"))


def test_a_sharp_joint_is_a_fold_only_between_straight_strands():
    # a flat ribbon creases where two straight strands meet at a sharp angle; a strand drawn curved
    # is a round cord, and its sharp joint is a bend that rounds off as the cord is pulled
    stitch = mxn("1x1")
    scene = stretch_group._Scene(stitch, strands(stitch))
    folds = [(chain.names[j - 1], chain.names[j]) for chain in scene.chains for j in range(1, len(chain.names))
             if chain.fold(j)]
    assert len(folds) == 4 and len(scene.pieces) == 6                       # two Z ribbons: three pieces each

    knot = project_files.read(SAMPLES_OF_THE_APP / "overhand_knot.json")
    scene, chain = chain_of(knot, "1_1")
    assert chain.names == ["1_2", "1_1", "1_3"] and not any(chain.straight)
    assert all(chain.turn(j) > stretch_group.CORNER for j in (1, 2))        # both joints are sharp
    assert not any(chain.fold(j) for j in (1, 2))                           # and neither is a crease


def test_the_box_stitch_of_the_app_stretches_like_the_stitch_of_straight_strands():
    data = project_files.read(SAMPLES_OF_THE_APP / "box_stitch.json")
    result = stretch_group.stretch(data, strands(data), time_limit=60)
    report = result["report"]
    assert report["stopped_by"] == "jammed" and report["reached"] == 1.0 and report["problems"] == []
    assert report["fit_error"] < 0.5 and abs(report["length_change"] - 1) < 0.01
    last = result["frames"][-1]
    assert all(straight(last[name]) for name in strands(data))              # six straight strands
    assert not any(last[name]["control_point_center_locked"] for name in strands(data))
    after = stretch_group.applied(data, last)
    assert crossings(after) == crossings(data) and len(crossings(data)) == 9
    for frame in result["frames"]:
        assert crossings(stretch_group.applied(data, frame)) == crossings(data)
    # each cord is the Z of the stretched 1x1 stitch: a short middle leg, its two tails running out opposite ways
    for cord in ("1", "2"):
        leg, one, other = (last[f"{cord}_{k}"] for k in (1, 2, 3))
        assert math.dist(leg["start"], leg["end"]) < 3.2 * width_of(data)
        out = [np.subtract(tail["end"], tail["start"]) for tail in (one, other)]
        assert min(float(np.hypot(*v)) for v in out) > 6 * width_of(data)
        assert float(np.dot(out[0], out[1]) / (np.hypot(*out[0]) * np.hypot(*out[1]))) < -0.98


def test_the_overhand_of_the_app_pulls_to_a_small_knot():
    data = with_third(project_files.read(SAMPLES_OF_THE_APP / "overhand_knot.json"), True)
    result = stretch_group.stretch(data, strands(data))
    report = result["report"]
    assert report["stopped_by"] == "jammed" and report["reached"] == 1.0
    after = stretch_group.applied(data, result["frames"][-1])
    assert crossings(after) == crossings(data) and len(crossings(data)) == 4
    spread = lambda d: np.ptp(np.array([x["point"] for x in stretch_group._Scene(d, strands(d)).found], dtype=float), axis=0)
    assert float(np.hypot(*spread(after))) < 4.0 * width_of(data)           # the four crossings, in a knot
    assert float(np.hypot(*spread(after))) < 0.5 * float(np.hypot(*spread(data)))
    last = result["frames"][-1]
    tips = np.array([last["1_2"]["end"], last["1_3"]["end"]], dtype=float)
    assert float(np.hypot(*(tips[1] - tips[0]))) > 0.7 * cord_length(data)  # the tails run out, one each way
    for frame in result["frames"]:                                          # on the way too: no crossing in doubt
        scene = stretch_group._Scene(stretch_group.applied(data, frame), strands(data))
        assert not [x for x in scene.found if x["doubt"]]
        assert crossings(stretch_group.applied(data, frame)) == crossings(data)


def test_strands_that_twist_round_each_other_are_not_drawn_straight():
    # drawing a curved strand straight is only done where it reads as the same design
    data = project_files.read(SAMPLES_OF_THE_APP / "twisted_pairs.json")
    scene = stretch_group._Scene(data, strands(data))
    assert stretch_group._straightened(scene, scene.shape_now()) is None
    box = project_files.read(SAMPLES_OF_THE_APP / "box_stitch.json")
    scene = stretch_group._Scene(box, strands(box))
    made = stretch_group._straightened(scene, scene.shape_now())
    assert made is not None and stretch_group._reads(made[1]) == stretch_group._reads(scene)


def test_a_tight_stitch_stops_and_does_not_slide_on():
    # cords have no friction here: pulled at a slant a tight stitch would go on sliding through itself
    data = project_files.read(SAMPLES_OF_THE_APP / "box_stitch.json")
    once = stretch_group.stretch(data, strands(data), time_limit=60)
    assert once["report"]["stopped_by"] == "jammed" and once["report"]["steps"] < 200
    again = stretch_group.stretch(stretch_group.applied(data, once["frames"][-1]), strands(data), time_limit=60)
    assert again["report"]["stopped_by"] == "jammed"
    first, last = again["frames"][0], again["frames"][-1]
    moved = max(math.dist(first[name][key], last[name][key]) for name in strands(data) for key in ("start", "end"))
    assert moved < 0.5 * width_of(data)                                     # stretched twice is stretched once
