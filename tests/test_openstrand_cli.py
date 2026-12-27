"""The openstrand command: make, info, validate, recolor and render projects.

The make commands that fit a new curve take a minute, so these tests use the
designs that come from published samples, plus one render through the real
canvas.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from openstrand import colors, edit, project
from openstrand.cli import main


def run(*args):
    """Run the command in a child process, as a person or an agent would."""
    result = subprocess.run([sys.executable, "-m", "openstrand", *args], cwd=ROOT,
                            capture_output=True, text=True, timeout=300)
    return result.returncode, result.stdout, result.stderr


def test_read_takes_the_current_state_of_a_history_file():
    data = project.read(ROOT / "mxn_samples/lh/stretched/json/mxn_lh_stretch_4x3.json")
    assert isinstance(data["strands"], list) and data["strands"]


def test_read_rejects_a_file_that_is_not_a_project(tmp_path):
    path = tmp_path / "x.json"
    path.write_text('{"hello": 1}', encoding="utf-8")
    with pytest.raises(ValueError, match="not an OpenStrand Studio project"):
        project.read(path)


def test_describe_tells_vertical_from_horizontal_ribbons():
    data = project.read(ROOT / "mxn_samples/lh/stretched/json/mxn_lh_stretch_4x3.json")
    runs = [s["runs"] for s in project.describe(data)["sets"].values()]
    assert runs.count("vertical") == 4 and runs.count("horizontal") == 3


def test_recolor_changes_the_set_its_masks_and_the_color_table():
    data = project.read(ROOT / "knot_samples/links/json/hopf_link.json")
    edit.recolor(data, {1: "red"})
    red = colors.rgba("red")
    for s in data["strands"]:
        if project.set_of(s) == 1:
            assert s["color"] == red
        else:
            assert s["color"] != red
    assert data["strand_colors"]["1"] == red


def test_recolor_names_the_sets_a_project_has():
    data = project.read(ROOT / "knot_samples/links/json/hopf_link.json")
    with pytest.raises(ValueError, match="no set 9"):
        edit.recolor(data, {9: "red"})


def test_colors_accept_names_and_hex_and_explain_the_rest():
    assert colors.parse("Gold") == colors.NAMES["gold"]
    assert colors.parse("C83E4D") == "#c83e4d"
    with pytest.raises(ValueError, match="unknown color"):
        colors.parse("sparkly")


def test_make_mxn_info_validate_recolor(tmp_path, capsys):
    out = tmp_path / "bracelet.json"
    assert main(["make", "mxn", "--m", "4", "--n", "3", "--stretch", "--out", str(out)]) == 0
    assert "7 sets" in capsys.readouterr().out
    assert main(["validate", str(out)]) == 0
    assert capsys.readouterr().out.startswith("valid")
    assert main(["recolor", str(out), "--set", "1,2,3", "--color", "gold"]) == 0
    assert "sets 4, 5, 6, 7 unchanged" in capsys.readouterr().out
    info = project.describe(project.read(out))
    assert all(info["sets"][n]["colors"] == [colors.NAMES["gold"]] for n in (1, 2, 3))
    assert main(["info", str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["masks"] > 0


def test_make_turks_head_copies_a_published_size(tmp_path, capsys):
    out = tmp_path / "mat.json"
    assert main(["make", "turks_head", "--leads", "3", "--bights", "5", "--color", "red", "--out", str(out)]) == 0
    assert "turks_head_3x5" in capsys.readouterr().out
    assert project.describe(project.read(out))["sets"][1]["colors"] == [colors.NAMES["red"]]


def test_errors_say_what_to_do_and_exit_with_1():
    code, _, err = run("make", "turks_head", "--leads", "3", "--bights", "6")
    assert code == 1 and "share a factor of 3" in err and "7 bights" in err
    code, _, err = run("make", "sample", "no_such_design")
    assert code == 1 and "no sample named" in err


def test_broken_files_give_one_line_and_no_traceback(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text('{"strands": [{"type": "Strand", "layer_name": "1_1"}]}', encoding="utf-8")
    for command in ("info", "render", "validate", "make-steps"):
        code, _, err = run(command, str(broken))
        assert code == 1 and "strand 1 is not one the app saves (it has no set_number" in err, command
        assert "Traceback" not in err
    code, _, err = run("draw", str(tmp_path))
    assert code == 1 and err.startswith("error: ") and "Traceback" not in err


def test_make_steps_writes_each_step_and_a_picture_of_all(tmp_path, capsys):
    design = ROOT / "knot_samples/knots/json/trefoil_3_1.json"
    assert main(["make-steps", str(design), "--count", "3", "--out-dir", str(tmp_path)]) == 0
    assert {"step_1.json", "step_2.json", "step_3.json", "steps.png"} <= {p.name for p in tmp_path.iterdir()}
    assert not (tmp_path / "step_4.json").exists()
    counts = [len(project.read(tmp_path / f"step_{n}.json")["strands"]) for n in (1, 2, 3)]
    assert counts == sorted(counts) and counts[-1] == len(project.read(design)["strands"])
    assert "Step 3 of 3" in capsys.readouterr().out


@pytest.mark.parametrize("leads, bights", [(3, 7), (3, 8), (5, 7), (7, 4), (6, 7)])
def test_a_turks_head_of_any_size_comes_out_clean(leads, bights):
    """Fitted sizes had a cord too thick for the ring: 5x7 touched itself in 7 places, 3x8 in
    masks, and 3x7 stops the fitter at the thickest cord, so a thinner one is tried."""
    from openstrand import check, generators, identify, invariants, masks
    data, warnings, _ = generators.turks_head(leads, bights, colors.NAMES["teal"])
    assert warnings == [] and check.problems(data) == [] and masks.check(data)["problems"] == []
    pattern = invariants.pattern(identify.code(data), 0)
    assert len(pattern) == 2 * bights * (leads - 1) and "OO" not in pattern and "UU" not in pattern


def test_a_turks_head_with_a_hole_or_cord_that_does_not_fit_says_so():
    from openstrand import generators
    for inner, width in ((300, None), (0, None), (-5, 20), (285, None), (260, 40)):
        with pytest.raises(ValueError, match="--inner must be between 1 and"):
            generators.turks_head(3, 7, colors.NAMES["teal"], width=width, inner=inner)
    with pytest.raises(ValueError, match="thinner --width"):
        generators.turks_head(3, 7, colors.NAMES["teal"], width=300)


def test_a_size_the_fitter_cannot_build_leads_to_the_next(monkeypatch):
    """2x13 with a cord 40 px wide tries holes of 210 and wider, and 250 leaves it no ring: that one
    is left out, not the design. Only when no size is left does it say it cannot be built."""
    from openstrand import generators
    from openstrand.generators import application
    application()
    import generate_creative_samples
    import generate_knot_samples
    tried = []
    ring, fit = generate_knot_samples.turks_head, generate_creative_samples.Scene.interlace
    monkeypatch.setattr(generate_knot_samples, "turks_head",
                        lambda leads, bights, inner, outer: tried.append(inner) or ring(leads, bights, inner, outer))

    def fails(times):
        def interlace(scene, *args):
            assert len(tried) > times, "no way through"
            return fit(scene, *args)
        tried.clear()
        monkeypatch.setattr(generate_creative_samples.Scene, "interlace", interlace)
    fails(1)
    data, _, _ = generators.turks_head(3, 7, colors.NAMES["teal"], width=40)
    assert data["strands"] and len(tried) == 2
    fails(99)
    with pytest.raises(ValueError, match="the fitter cannot build"):
        generators.turks_head(2, 13, colors.NAMES["teal"], width=40)
    assert len(tried) > 1 and all(r < generators.TURKS_OUTER - 40 for r in tried)


def test_render_draws_the_project_with_the_real_canvas(tmp_path):
    out = tmp_path / "hopf.png"
    code, stdout, err = run("render", str(ROOT / "knot_samples/links/json/hopf_link.json"), "--out", str(out))
    assert code == 0, err
    assert stdout.startswith("rendered") and out.stat().st_size > 10_000
