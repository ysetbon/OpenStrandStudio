"""The craft library: every entry can be found and made, and none of it reaches
the app's own Samples page.

craft_library/ is a backend library for the openstrand command and the agent.
The Samples page of the settings dialog stays the short list it is however
large the library grows.
"""
import ast
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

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
        assert value in ("mxn", "turks_head")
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
])
def test_search_finds_a_design_by_the_names_people_use(asked, name):
    assert library.search(asked)[0]["name"] == name


def test_search_by_craft_lists_that_craft():
    assert {e["name"] for e in library.search("chinese knot")} == {
        "chinese_cloverleaf", "cloverleaf_knot", "cross_knot", "double_coin_knot", "good_luck_knot", "pan_chang_knot",
        "good_luck_knot_crowned", "chrysanthemum_knot", "five_sided_good_luck_knot", "double_connection_knot",
        "stellar_knot", "sauvastika_knot", "mystic_knot_2x2", "six_cloverleaf_knot", "snake_knot",
        "phoenix_tail_knot", "pipa_knot"}
    assert {e["name"] for e in library.search("crochet")} == {"slip_knot", "crochet_chain_stitch"}
    assert library.search("knitting swatch") == [] and library.search("4x3 bracelet") == []


def test_a_match_ends_with_the_call_that_makes_it():
    assert library.line(BY_NAME["box_stitch"]).endswith("get it: make_mxn m=1, n=1")
    assert library.line(BY_NAME["box_stitch"], cli=True).endswith("get it: make mxn --m 1 --n 1")
    assert library.line(BY_NAME["chinese_cloverleaf"]).endswith('get it: load_sample name="chinese_cloverleaf"')
    assert library.line(library.find("mystic knot")).endswith('load_sample name="pan_chang_knot" (with its 5 steps)')
    assert library.line(BY_NAME["magic_knot"]).endswith('tie_knot name="fisherman\'s knot" (with its tying steps)')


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
    assert main(["samples", "hopf"]) in (0, None)
    assert capsys.readouterr().out.splitlines() == ["hopf_link"]


def test_the_agent_looks_designs_up_in_the_library(tmp_path):
    workspace = agent.Workspace(tmp_path)
    _, found = workspace.run("search_samples", {"text": "scoubidou"})
    assert "box_stitch · boondoggle" in found and "get it: make_mxn m=1, n=1" in found
    _, found = workspace.run("search_samples", {"text": "turks"})
    assert "Published files" in found and "turks_head_3x5" in found
    _, crafts = workspace.run("search_samples", {"text": ""})
    assert "chinese knotting:" in crafts and "mxn_lh_1x1" in crafts
    _, nothing = workspace.run("search_samples", {"text": "zzzz"})
    assert "nothing matches" in nothing
    workspace.run("load_sample", {"name": "chinese_cloverleaf"})
    assert workspace.data["strands"]


# ------------------------------------------- never on the app's Samples page
def test_the_samples_page_lists_nothing_from_the_library():
    on_page = dialog_samples()
    assert len(on_page) == 18, ("the Samples page changed: a design for the agent's craft library goes in "
                                "craft_library/catalog.json, not in SettingsDialog.SAMPLES")
    folder = ROOT / "src" / "samples"
    assert sorted(p.name for p in folder.glob("**/*.json")) == sorted(on_page), \
        "src/samples/ holds exactly the Samples page's files: library designs go in craft_library/"
    for entry in LISTED:
        if "file" in entry["build"]:
            path = library.path_of(entry)
            assert folder.resolve() not in path.parents or path.name in on_page, entry["name"]


def test_the_library_is_not_part_of_the_app():
    assert not (ROOT / "src" / "craft_library").exists()
    for spec in (ROOT / "src").glob("*.spec"):
        assert "craft_library" not in spec.read_text(encoding="utf-8"), spec.name
    for source in (ROOT / "src").glob("*.py"):
        if source.name == "agent_panel.py":  # shows the agent's tool rows, by tool name only
            continue
        assert "craft_library" not in source.read_text(encoding="utf-8", errors="ignore"), source.name
