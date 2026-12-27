"""The craft library: every entry can be found and made.

craft_library/ is the source of the library for the openstrand command and the
agent. The app's Samples page shows it too, but from src/samples/library/, which
scripts/build_samples_library.py makes from it (see test_samples_library_page.py):
the app itself never reads craft_library/.
"""
import ast
import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from openstrand import agent, bends, check, generators, identify, invariants, library, masks, recipes, tying
from openstrand.cli import main

CATALOG = library.read_catalog()
LISTED = CATALOG["entries"]
BY_NAME = {e["name"]: e for e in LISTED}
RECIPES = recipes.library()


def dialog_samples():
    """SettingsDialog.SAMPLES as written in the source: the files on the Samples page."""
    tree = ast.parse((ROOT / "src" / "settings_dialog.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "SAMPLES" for t in node.targets):
            return [row[3] for row in ast.literal_eval(node.value)]
    raise AssertionError("SettingsDialog.SAMPLES not found")


# ------------------------------------------------------------- the catalog
def test_every_entry_is_complete_and_named_once():
    names = [e["name"] for e in LISTED]
    assert len(names) == len(set(names))
    assert not set(names) & set(generators.samples()), "an entry would hide a published file of the same name"
    for entry in LISTED:
        assert re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)*", entry["name"]), entry["name"]
        assert entry["craft"] in CATALOG["crafts"], entry["name"]
        assert entry["title"] and entry["about"].endswith("."), entry["name"]
        assert len(entry["build"]) == 1 and next(iter(entry["build"])) in library.BUILDS, entry["name"]


def test_no_two_entries_answer_to_the_same_name():
    seen = {}
    for entry in LISTED:
        for name in [entry["name"], entry["title"]] + entry.get("also", []):
            key = tuple(library.words(name))
            # A whole craft's word ("scoubidou") may lead to several stitches; a name may not.
            if key in seen and seen[key] != entry["name"]:
                assert name.lower() in CATALOG["crafts"] or len(key) == 1, (name, seen[key], entry["name"])
            seen.setdefault(key, entry["name"])


@pytest.mark.parametrize("entry", LISTED, ids=[e["name"] for e in LISTED])
def test_every_entry_can_be_made(entry):
    kind, value = next(iter(entry["build"].items()))
    if kind == "tie":
        assert bends.find(value) or tying.find(value), f'tie does not know "{value}"'
        return
    if kind == "make":
        assert value in ("mxn", "turks_head", "heart")
        return
    data, _, _ = generators.sample(entry["name"])
    assert data["strands"]
    assert check.problems(data) == []
    if "patterns" in entry:
        # The design is the knot its entry says, crossing for crossing: each cord's over
        # and under in order, read back from the strands, masks and layers as the app draws them.
        code = identify.code(data)
        assert [invariants.pattern(code, k) for k in range(len(code["passes"]))] == entry["patterns"]
        assert masks.check(data)["problems"] == []


def test_files_of_the_library_are_all_listed():
    files = {p.resolve() for p in library.FOLDER.glob("**/json/*.json")}
    files |= {p.resolve() for p in library.FOLDER.glob("**/steps/**/*.json")}
    listed = {library.path_of(e) for e in LISTED if "file" in e["build"]}
    listed |= {(ROOT / step["file"]).resolve() for e in LISTED for step in e["build"].get("steps", ())}
    assert files <= listed, "a project in craft_library/ has no entry in catalog.json"
    assert {e["name"] for e in library.entries()} >= set(RECIPES)


STEPPED = [e for e in LISTED if "steps" in e["build"]]


@pytest.mark.parametrize("entry", STEPPED, ids=[e["name"] for e in STEPPED])
def test_a_tutorial_drawn_step_by_step_gives_every_step(entry, tmp_path):
    """A tutorial drawn by hand in the app: every step a project that opens, with a caption,
    and load_sample (the agent) and make sample --out-dir (the command) give them all."""
    steps = library.steps_of(entry)
    assert len(steps) >= 2
    for caption, data in steps:
        assert caption.endswith("."), entry["name"]
        assert check.problems(data) == [], entry["name"]
        assert masks.check(data)["problems"] == [], entry["name"]
    workspace = agent.Workspace(tmp_path / "agent")
    try:
        summary, text = workspace.run("load_sample", {"name": entry["title"]})
    finally:
        workspace.close()
    assert [title for title, _ in workspace.steps] == [caption for caption, _ in steps]
    assert workspace.data == steps[-1][1] and f"{len(steps)} steps" in summary
    assert main(["make", "sample", entry["name"], "--out-dir", str(tmp_path / "cli")]) in (0, None)
    assert {p.name for p in (tmp_path / "cli").iterdir()} == {f"step_{k}.json" for k in range(1, len(steps) + 1)}


@pytest.mark.parametrize("name, core, steps", [
    ("shoelace_bow", "Square knot (reef knot): all 6 crossings", 12),
    ("granny_bow", "Granny knot: all 6 crossings", 12),
    ("slipped_reef_knot", "Square knot (reef knot): all 6 crossings", 9),
])
def test_the_bows_are_the_knots_they_say(name, core, steps):
    """The bows are drawn after Wikipedia's diagram of the shoelace knot
    (scripts/build_shoelace_bow_steps.py). With their loops pulled out straight the shoelace bow
    and the half bow are square knots and the granny bow a granny knot; each cord on its own is
    not knotted, so pulling the ends undoes them."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_shoelace_bow_steps as bow
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    from openstrand import draw
    data, _ = draw.build(bow.core(name))
    assert identify.summary(data).startswith(core)
    made = library.steps_of(BY_NAME[name])
    assert len(made) == steps and "not knotted on its own" in identify.summary(made[-1][1], unknown=True)


def test_the_fabrics_are_knit_and_purl_where_they_say():
    """Each fabric's file is the one its formula draws, and stockinette and its reverse are
    the two sides of one cloth: every crossing the other way round."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_pattern_samples as fabrics
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    for name in fabrics.FABRICS:
        assert [c["pattern"] for c in fabrics.fabric(name)["cords"]] == BY_NAME[name]["patterns"], name
    turned = str.maketrans("OU", "UO")
    assert [p.translate(turned) for p in BY_NAME["stockinette_stitch"]["patterns"]] \
        == BY_NAME["reverse_stockinette_stitch"]["patterns"]
    for name, (p, q) in fabrics.PANELS.items():
        (pattern,) = BY_NAME[name]["patterns"]
        assert len(pattern) == 2 * (2 * p * q - p - q) and not re.search("OO|UU", pattern), name


# ------------------------------------------------------------- the recipes
def test_every_recipe_has_a_name_of_its_own():
    assert RECIPES, "craft_library/<craft>/recipes/ holds the library's knots"
    assert not set(RECIPES) & set(BY_NAME) and not set(RECIPES) & set(generators.samples())
    for name, recipe in RECIPES.items():
        assert recipe["craft"] in CATALOG["crafts"], name
        assert recipe["about"].endswith("."), name
        assert (library.FOLDER / recipe["craft"].replace(" ", "_") / "recipes" / f"{name}.json").exists(), name
        # tie finds it by its name, its title and every other name, and no older knot answers to them.
        for said in (name, recipe["title"]) + recipe["aliases"]:
            assert tying.find(said) is None and bends.find(said) == name, (name, said)


@pytest.mark.parametrize("name", sorted(RECIPES))
def test_every_recipe_ties_step_by_step(name):
    """The drawing passes its reference, and every step, read back from its strands, masks
    and layers as the app draws them, is the part of the knot it shows, its masks right."""
    made = bends.tie(name)
    assert made["ok"], [c for c in made["checks"] if not c["ok"]]
    assert made["patterns"] == list(RECIPES[name]["patterns"])
    assert len(made["steps"]) >= 2 and all(step["caption"].endswith(".") for step in made["steps"])
    last = made["steps"][-1]["data"]
    assert check.problems(last) == []
    # identify names it, crossing for crossing: as itself, or as the knot it is the back
    # or the mirror image of (a reverse lark's head is a lark's head seen from behind).
    # (identify compares designs of up to identify.COMPARED cords.)
    if len(RECIPES[name]["cords"]) <= identify.COMPARED:
        found = identify.named(last)
        assert found["how"] == "exact"
        assert found["key"] == name or invariants.compare(bends.reference(name), bends.reference(found["key"]))


@pytest.mark.parametrize("name", ["pitcher_knot", "jury_mast_knot", "artillery_loop", "slippery_hitch"])
def test_a_knot_tied_without_the_ends_pulls_out_to_a_plain_cord(name):
    """These are made of bights alone: whatever the drawing, the cord itself must not be knotted."""
    spec = json.loads((library.FOLDER / "knots" / "recipes" / f"{name}.json").read_text(encoding="utf-8"))
    cord = recipes._layout(spec["cords"], spec["patterns"], name)[-1]
    assert invariants.alexander(np.array([p[:3] for p in cord], dtype=float)) == (1,)


def test_a_wall_knot_is_a_crown_knot_turned_over():
    crown, wall = RECIPES["crown_knot"], RECIPES["wall_knot"]
    assert [p.translate(str.maketrans("OU", "UO")) for p in crown["patterns"]] == list(wall["patterns"])


def test_a_recipe_that_does_not_pass_its_reference_is_refused():
    spec = {"name": "wrong", "craft": "macrame", "title": "Wrong", "about": "Two cords that cross once.",
            "cords": [{"label": "A", "color": "teal", "points": [[100, 100], [500, 500]]},
                      {"label": "B", "color": "gold", "points": [[100, 500], [500, 100]]}],
            "patterns": ["O", "O"],
            "steps": [{"shown": ["all", None], "caption": "A."}, {"shown": ["all", "all"], "caption": "B."}]}
    with pytest.raises(recipes.RecipeError, match='both parts are "O"'):
        recipes.parse(spec)["layout"]()
    with pytest.raises(recipes.RecipeError, match="cord 2 passes 1 crossings, but its pattern"):
        recipes.parse(dict(spec, patterns=["O", "UU"]))["layout"]()
    with pytest.raises(recipes.RecipeError, match='"after": n'):
        recipes.parse(dict(spec, patterns=["O", "U"], steps=[
            {"shown": ["all", {"after": 3}], "caption": "A."}, {"shown": ["all", "all"], "caption": "B."}]))
    assert recipes.alternating(spec["cords"]) == ["O", "U"]


def test_a_step_can_stop_after_a_number_of_crossings():
    made = bends.tie("josephine knot", build=False)
    lines = bends.centrelines("josephine_knot", RECIPES["josephine_knot"]["steps"][1][0][0])
    assert len(bends.code_of(lines)["hand"]) == 3    # the left cord's own crossing and two of the right cord's
    assert made["crossings"] == 8


# -------------------------------------------------------------- the lookup
@pytest.mark.parametrize("asked, name", [
    ("boondoggle", "box_stitch"),
    ("scoubidou box stitch", "box_stitch"),
    ("square stitch", "box_stitch"),
    ("brick", "brick_stitch"),
    ("mystic knot", "pan_chang_knot"),
    ("endless knot", "pan_chang_knot"),
    ("double coin", "double_coin_knot"),
    ("clover knot", "chinese_cloverleaf"),
    ("clove hitch", "double_half_hitch"),
    ("spiral knot", "half_knot_spiral"),
    ("plait", "three_strand_braid"),
    ("slipknot", "slip_knot"),
    ("how to tie a magic knot", "magic_knot"),
    ("cobra knot", "macrame square knot"),
    ("lark's head", "larks_head_knot"),
    ("cow hitch", "larks_head_knot"),
    ("josephine", "josephine_knot"),
    ("carrick bend", "josephine_knot"),
    ("reverse larks head knot", "reverse_larks_head_knot"),
    ("Macramé", "macrame square knot"),
    ("weaver's knot", "sheet bend"),
    ("bowline", "bowline"),
    ("surgeon's knot", "surgeons_knot"),
    ("ring bend", "water_knot"),
    ("flemish bend", "figure_eight_bend"),
    ("figure eight on a bight", "figure_eight_loop"),
    ("round turn and two half hitches", "round_turn_and_two_half_hitches"),
    ("shoelace", "shoelace_bow"),
    ("how to tie a shoelace knot", "shoelace_bow"),
    ("bow knot", "shoelace_bow"),
    ("granny bow", "granny_bow"),
    ("half bow", "slipped_reef_knot"),
    ("slipped reef knot", "slipped_reef_knot"),
    ("reef knot", "square knot"),
    ("granny knot", "granny knot"),
    ("alternating square knots", "alternating_square_knots"),
    ("scoubidou start", "box_stitch_start"),
    ("chinese cross knot", "cross_knot"),
    ("6_1", "prime_knot_6_1"),
    ("6,1 knot theory", "prime_knot_6_1"),
    ("6₁", "prime_knot_6_1"),
    ("the 7 4 knot", "prime_knot_7_4"),
    ("trefoil", "prime_knot_3_1"),
    ("three-twist knot", "prime_knot_5_2"),
    ("stevedore", "stevedore knot"),               # by its rope name: the knot tied in a rope
    ("figure eight knot", "figure-eight knot"),
    ("reefknot", "square knot"),
    ("mat", "carrick_mat"),                        # not every "mathematics"
    ("coaster", "carrick_mat"),
    ("Turk's head", "turks_head_any_size"),
    ("turks head 3x5", "woggle"),
    ("heart", "ribbon_heart"),
    ("infinity", "infinity_symbol"),
    ("celtic trinity knot", "trinity_knot"),
    ("borromean rings", "link_borromean"),
    ("star of david", "link_interlaced_triangles"),
    ("friendship bracelet", "double_half_hitch"),
    ("purl fabric", "reverse_stockinette_stitch"),
    ("ribbing", "rib_1x1"),
    ("琵琶结", "pipa_knot"),                        # a name in its own script
    ("builder's knot", "double_half_hitch"),       # the names of the old rope books
    ("openhand knot", "overhand_bend"),
    ("double figure-eight knot", "figure_eight_bend"),
    ("monkey chain", "crochet_chain_stitch"),
    ("tom fool's knot", "pitcher_knot"),
    ("handcuff knot", "pitcher_knot"),
    ("true lover's knot", "jury_mast_knot"),
    ("artilleryman's knot", "artillery_loop"),
    ("wall knot", "wall_knot"),
    ("crown knot", "crown_knot"),
    ("fisherman's bend", "anchor_hitch"),          # and not the fisherman's eye
])
def test_search_finds_a_design_by_the_names_people_use(asked, name):
    assert library.search(asked)[0]["name"] == name


@pytest.mark.parametrize("asked, name", [("bow line", "bowline"), ("bow line knot", "bowline"),
                                         ("squareknot", "square knot"), ("sheetbend", "sheet bend")])
def test_a_name_with_other_spaces_is_still_that_name(asked, name):
    assert library.search(asked)[0]["name"] == name
    assert "bowline" not in [e["name"] for e in library.search("bow")]


def test_every_knot_the_agent_can_tie_is_found_by_its_names():
    """By its title: that knot first. By its other names: that knot or one of the same name."""
    named = lambda text: "".join(w for w in library.words(text) if w not in ("knot", "s"))
    for source in (bends, tying):
        for key, title, *_ in source.library():
            found = library.search(title)
            assert found and named(found[0]["title"]) == named(title), title
            entry = found[0]
            for other in (key.replace("_", " "), *source.LIBRARY[key]["aliases"]):
                assert entry in library.search(other), f"{other}: not {title}"


def test_a_design_name_the_pattern_script_does_not_know_is_an_error(capsys):
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_pattern_samples as patterns
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    with pytest.raises(SystemExit) as stopped:
        patterns.main(["--only", "celtic_plait_2x3", "celtic_plait_2X3"])
    assert stopped.value.code == 2 and "celtic_plait_2X3" in capsys.readouterr().err


def test_search_by_craft_lists_that_craft():
    assert {e["name"] for e in library.search("chinese knot")} == {
        "chinese_cloverleaf", "cloverleaf_knot", "cross_knot", "double_coin_knot", "good_luck_knot", "pan_chang_knot",
        "good_luck_knot_crowned", "chrysanthemum_knot", "five_sided_good_luck_knot", "double_connection_knot",
        "stellar_knot", "sauvastika_knot", "mystic_knot_2x2", "six_cloverleaf_knot", "snake_knot",
        "phoenix_tail_knot", "pipa_knot"}
    assert {e["name"] for e in library.search("crochet")} == {"slip_knot", "crochet_chain_stitch"}
    assert library.search("knitting swatch") == [] and library.search("4x3 bracelet") == []


@pytest.mark.parametrize("asked", ["monkey's fist", "midshipman's hitch", "double crochet", "?", "\u05e7\u05e9\u05e8 \u05de\u05e8\u05d5\u05d1\u05e2"])
def test_a_request_the_library_does_not_have_finds_nothing(asked):
    """Not all of it (a name in Hebrew was no words at all, so every entry came back), and
    not something else under that name (a midshipman's hitch is not a taut-line hitch)."""
    assert library.search(asked) == []


def test_what_shares_a_word_is_offered_as_that_and_not_as_a_match(tmp_path):
    assert [(word, e["name"]) for word, e in library.near("double crochet")] == [
        ("crochet", "crochet_chain_stitch"), ("crochet", "slip_knot")]
    assert library.near("palomar knot") == []
    assert [e["name"] for _, e in library.near("monkey's fist")] == ["crochet_chain_stitch"]     # a monkey chain
    summary, text = agent.Workspace(tmp_path).run("search_samples", {"text": "double crochet"})
    assert "0 samples" in summary and "nothing matches" in text
    assert text.index("Not what was asked") < text.index("crochet_chain_stitch")


def test_a_match_ends_with_the_call_that_makes_it():
    assert library.line(BY_NAME["box_stitch"]).endswith("get it: make_mxn m=1, n=1")
    assert library.line(BY_NAME["box_stitch"], cli=True).endswith("get it: make mxn --m 1 --n 1")
    assert library.line(BY_NAME["chinese_cloverleaf"]).endswith('get it: load_sample name="chinese_cloverleaf"')
    assert library.line(library.find("mystic knot")).endswith('load_sample name="pan_chang_knot" (with its 5 steps)')
    assert library.line(BY_NAME["magic_knot"]).endswith('tie_knot knot="fisherman\'s knot" (with its tying steps)')


def test_every_call_the_library_names_fits_its_tool():
    """The agent makes the call as written: the tool exists, and takes each argument it names."""
    import re
    from openstrand import agent
    tools = {t["name"]: t["input_schema"] for t in agent.TOOLS}
    for entry in library.entries():
        call = library.how(entry)
        name, _, rest = call.partition(" ")
        assert name in tools, call
        given = set(re.findall(r"(\w+)=", re.sub(r'"[^"]*"', '""', rest)))
        assert given <= set(tools[name]["properties"]), call
        if "with the size asked for" not in call:
            assert set(tools[name].get("required", [])) <= given, call
        if name == "tie_knot":
            assert "knot" in given, call


def test_make_sample_takes_any_name_of_an_entry():
    by_name, _, _ = generators.sample("chinese_cloverleaf")
    by_other_name, _, _ = generators.sample("Clover knot")
    assert by_name == by_other_name
    box, _, source = generators.sample("square stitch")
    assert source == "mxn_lh_1x1" and box == generators.mxn(1, 1)[0]
    with pytest.raises(ValueError, match="tie_knot"):
        generators.sample("magic knot")


def test_the_samples_command_lists_entries_then_files(capsys):
    assert main(["samples", "boondoggle"]) in (0, None)
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("box_stitch · boondoggle · Box stitch") and out[0].endswith("make mxn --m 1 --n 1")
    assert main(["samples", "hopf"]) in (0, None)  # the published file, listed by its entry only
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 1 and out[0].startswith("link_hopf · links · Hopf link")
    assert main(["samples", "mxn_rh_1x"]) in (0, None)
    assert "mxn_rh_1x1" in capsys.readouterr().out.splitlines()


def test_the_agent_looks_designs_up_in_the_library(tmp_path):
    workspace = agent.Workspace(tmp_path)
    _, found = workspace.run("search_samples", {"text": "scoubidou"})
    assert "box_stitch · boondoggle" in found and "get it: make_mxn m=1, n=1" in found
    _, found = workspace.run("search_samples", {"text": "turks"})
    assert "woggle · turk's heads" in found and "get it: make_turks_head with the size asked for" in found
    _, found = workspace.run("search_samples", {"text": "mxn_rh"})
    assert "Published files" in found and "mxn_rh_1x1" in found
    _, crafts = workspace.run("search_samples", {"text": ""})
    assert "chinese knotting:" in crafts and "mxn_lh_1x1" in crafts
    _, nothing = workspace.run("search_samples", {"text": "zzzz"})
    assert "nothing matches" in nothing
    workspace.run("load_sample", {"name": "chinese_cloverleaf"})
    assert workspace.data["strands"]


# ------------------------------------------------------------- the knot table
KNOT_TABLE = [e for e in LISTED if e["craft"] == "knot theory"]
NUMBERS = ["3_1", "4_1", "5_1", "5_2", "6_1", "6_2", "6_3", "7_1", "7_2", "7_3", "7_4", "7_5", "7_6", "7_7"]


def test_the_knot_table_is_whole_to_seven_crossings():
    assert [e["title"] for e in KNOT_TABLE] == [f"Knot {number}" for number in NUMBERS]
    for entry, number in zip(KNOT_TABLE, NUMBERS):
        assert entry["name"] == f"prime_knot_{number}" and number in entry["also"]
        assert entry["build"]["sample"].endswith(number)


@pytest.mark.parametrize("number", NUMBERS)
def test_a_knot_of_the_table_is_that_knot_drawn_closed(number):
    """One closed cord with as many crossings as the knot has, and the knot its number says
    (by its Alexander polynomial: no two knots of the table up to seven crossings share one)."""
    data, _, source = generators.sample(number.replace("_", ","))  # however the number is written
    assert source == library.find(number)["build"]["sample"]
    assert check.problems(data) == [] and masks.check(data)["problems"] == []
    summary = identify.summary(data)
    assert summary.startswith("cord 1:") and "cord 2" not in summary
    assert f"closed, {number[0]} crossings with itself" in summary
    assert number in summary.split("with itself:")[1]


def test_a_number_finds_only_that_number():
    """Asked for the knot 6_1, the search answered with the Prusik knot and the taut-line
    hitch: the 6 and the 1 were each found inside "ABOK #1763". A number is a whole word,
    and numbers written together are one name."""
    assert [e["name"] for e in library.search("6_1")] == ["prime_knot_6_1"]
    assert [e["name"] for e in library.search("make a 6,1 knot theory knot")] == ["prime_knot_6_1"]
    assert [e["name"] for e in library.search("7_7")] == ["prime_knot_7_7"]
    assert library.search("1_6") == [] and library.search("17") == []
    assert library.search("1763")[0]["name"] == "prusik_knot"
    assert library.search("3 strand braid")[0]["name"] == "three_strand_braid"
    assert {e["name"] for e in library.search("knot theory")} == {f"prime_knot_{number}" for number in NUMBERS}


def test_the_agent_gives_a_knot_of_the_table_closed_not_tied_in_a_rope(tmp_path):
    """"make a 6,1 knot theory knot": the agent looked up 6_1, found the stevedore stopper
    knot in knot_library and nothing else. The table's own knots are in the library now, and
    the instructions say which of the two such a name asks for."""
    workspace = agent.Workspace(tmp_path)
    try:
        summary, found = workspace.run("search_samples", {"text": "6_1"})
        assert summary == '"6_1" · 1 sample: Knot 6_1'
        assert 'get it: load_sample name="prime_knot_6_1"' in found and "rusik" not in found
        assert "Published files" not in found and workspace.match_count == 1  # its file is not listed again
        assert [p.name for p in workspace.found] == ["prime_knot_6_1.png"]
        workspace.run("load_sample", {"name": "prime_knot_6_1"})
        assert "closed, 6 crossings with itself: stevedore knot (6_1)" in identify.summary(workspace.data)
        _, rope = workspace.run("search_samples", {"text": "stevedore"})
        assert rope.splitlines()[1].startswith("stevedore knot · knots")  # by its rope name: the rope knot first
        assert rope.splitlines()[2].startswith("prime_knot_6_1 · knot theory") and "Published files" not in rope
        _, listed = workspace.run("knot_library", {})
        assert 'search_samples "6_1"' in listed.splitlines()[0]
    finally:
        workspace.close()
    table = agent.INSTRUCTIONS[agent.INSTRUCTIONS.index("A name from the knot table"):]
    assert "one closed cord" in table[:300] and "search_samples with the name" in table[:400]
    assert "never asks for a stopper knot tied in a rope" in table[:600]


def test_the_samples_command_gives_a_knot_of_the_table(capsys, tmp_path):
    assert main(["samples", "6_1"]) in (0, None)
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 1 and out[0].endswith("get it: make sample prime_knot_6_1")
    assert main(["make", "sample", "6_1", "--out", str(tmp_path / "knot.json")]) in (0, None)
    assert (tmp_path / "knot.json").read_text(encoding="utf-8") == \
        (ROOT / "knot_samples/knots/json/stevedore_6_1.json").read_text(encoding="utf-8")


# ------------------------------------------- never on the app's Samples page
def test_the_samples_page_files_stay_where_they_are():
    """src/samples/*.json are the app's own samples, the first shelf of the Samples page;
    the library's designs are in src/samples/library/, gzipped."""
    on_page = dialog_samples()
    folder = ROOT / "src" / "samples"
    assert sorted(p.name for p in folder.glob("**/*.json")) == sorted(on_page + ["index.json"])


def test_the_library_is_not_part_of_the_app():
    """Not on the Samples page nor among the app's files: an installed app carries it only
    as the agent's data (agent_bundle.py puts it in agent_data/, which only openstrand reads)."""
    assert not (ROOT / "src" / "craft_library").exists()
    for spec in (ROOT / "src").glob("*.spec"):
        assert "craft_library" not in spec.read_text(encoding="utf-8"), spec.name
    for source in (ROOT / "src").glob("*.py"):
        if source.name in ("agent_panel.py",  # shows the agent's tool rows, by tool name only
                           "agent_bundle.py"):  # packs the agent's data for an installed app
            continue
        assert "craft_library" not in source.read_text(encoding="utf-8", errors="ignore"), source.name
