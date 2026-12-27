"""The Samples page shows the whole sample library and opens a design without
touching the work on the canvas.

The library is src/samples/library/, made from craft_library/, knot_samples/
and mxn_samples/ by scripts/build_samples_library.py: the app ships it and never
imports openstrand. The page lists crafts, pictures and the picked design; Open
puts the design in a tab of its own, and "Open the N steps" puts every step of a
tutorial in its own tab, starting at step 1.
"""
import gzip
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_samples_page_"))

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

LIBRARY = ROOT / "src" / "samples" / "library"
INDEX = json.loads((LIBRARY / "index.json").read_text(encoding="utf-8"))
ITEMS = INDEX["items"]


def read_gz(path):
    with gzip.open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


# ------------------------------------------------------------- the library files
def test_the_library_holds_every_design_of_the_craft_library():
    """Built from craft_library/ as it is now: run scripts/build_samples_library.py after
    changing it."""
    from openstrand import library
    wanted = {"l_" + "".join(c if c.isalnum() else "_" for c in e["name"].lower()).strip("_")
              for e in library.entries() if "make" not in e["build"]}
    have = {item["id"] for item in ITEMS}
    assert wanted <= have, "run scripts/build_samples_library.py: missing %s" % sorted(wanted - have)[:5]


def test_the_library_keeps_every_other_name_of_a_design():
    """The page searches these names: it kept only eight, so "knotted bar" found nothing."""
    from openstrand import library
    also = {item["id"]: item["also"] for item in ITEMS}
    for e in library.entries():
        if "make" not in e["build"]:
            item_id = "l_" + "".join(c if c.isalnum() else "_" for c in e["name"].lower()).strip("_")
            assert also[item_id] == list(e.get("also", [])), "run scripts/build_samples_library.py"


def test_the_app_samples_are_the_first_shelf():
    from settings_dialog import SettingsDialog
    starters = [item for item in ITEMS if item["shelf"] == "starters"]
    assert [(i["title_key"], i["file"]) for i in starters] == [(key, file) for _, key, _, file in SettingsDialog.SAMPLES]
    assert INDEX["shelves"][0]["key"] == "starters"


@pytest.mark.parametrize("item", ITEMS, ids=[i["id"] for i in ITEMS])
def test_every_design_opens_and_has_its_picture(item):
    assert (LIBRARY / item["thumb"]).is_file()
    assert item["shelf"] in {s["key"] for s in INDEX["shelves"]}
    if item["shelf"] == "starters":
        assert (ROOT / "src" / "samples" / item["file"]).is_file()
        return
    data = read_gz(LIBRARY / item["file"])
    assert data["strands"], item["id"]
    for step in item["steps"]:
        assert step["caption"], item["id"]
        assert read_gz(LIBRARY / step["file"])["strands"]
    if item["steps"]:
        assert item["file"] == item["steps"][-1]["file"], "the finished design is the last step"


def test_the_mxn_builder_has_every_size():
    for hand in ("lh", "rh"):
        for kind in ("starting", "stretched"):
            for m in range(1, 9):
                for n in range(1, 9):
                    names = dict(hand=hand, kind=kind, m=m, n=n)
                    assert (LIBRARY / INDEX["mxn"]["file"].format(**names)).is_file()
                    assert (LIBRARY / INDEX["mxn"]["thumb"].format(**names)).is_file()


def test_the_installers_ship_the_library():
    for spec in ("OpenStrand Studio.spec", "main.spec", "OpenStrandStudio_mac.spec"):
        assert "samples/library" in (ROOT / "src" / spec).read_text(encoding="utf-8"), spec
    assert "('samples', 'samples')" in (ROOT / "src" / "OpenStrandStudio.spec").read_text(encoding="utf-8")
    # On Windows the library is inside the one-file exe (read from sys._MEIPASS): the 2.1
    # installer ships the exe and does not copy samples\ next to it a second time.
    iss = (ROOT / "src" / "inno setup" / "OpenStrand Studio2_1.iss").read_text(encoding="utf-8")
    assert 'Source: "{#ExePath}\\{#MyAppExeName}"; DestDir: "{app}"' in iss
    assert 'DestDir: "{app}\\samples"' not in iss


def test_every_language_has_the_page_texts():
    from samples_library_page import ENGLISH
    from translations import translations
    for language, texts in translations.items():
        missing = [key for key in ENGLISH if key not in texts]
        assert not missing, (language, missing)
        for key in ("samples_mxn_open", "samples_mxn_tab"):
            assert "{m}" in texts[key] and "{n}" in texts[key], (language, key)
        for key in ("samples_step_tab",):
            assert all(f"{{{f}}}" in texts[key] for f in ("title", "number", "count")), language


# ---------------------------------------------------------------------- the page
@pytest.fixture(scope="module")
def page():
    from PyQt5.QtWidgets import QApplication
    from samples_library_page import SamplesLibraryPage
    from translations import translations
    app = QApplication.instance() or QApplication([])
    widget = SamplesLibraryPage(lambda: translations["en"])
    widget.resize(900, 600)
    widget.show()
    app.processEvents()
    yield widget
    widget.close()


def shown(page):
    return [page.grid.item(i).text() for i in range(page.grid.count())]


def test_a_craft_shows_its_designs(page):
    page.search.clear()
    page.crafts.setCurrentRow(page.library.shelves.index("chinese"))
    assert "Pan Chang knot" in shown(page)
    assert page.selected is not None and page.name.text() == page.selected["title"]
    assert not page.mxn.isVisible()
    page.crafts.setCurrentRow(page.library.shelves.index("boondoggle"))
    assert page.mxn.isVisible()


@pytest.mark.parametrize("asked, first", [
    ("mystic knot", "Pan Chang knot"),
    ("clove hitch", "Double half hitch"),
    ("7_4", "Knot 7_4"),
    ("cobra knot", "Macrame square knot"),
])
def test_search_finds_a_design_by_any_of_its_names(page, asked, first):
    page.search.setText(asked)
    assert shown(page)[0] == first
    assert page.selected["title"] == first
    assert page.crafts.currentRow() == -1, "the results come from every craft"


def test_a_search_with_no_match_says_so(page):
    page.search.setText("no such knot anywhere")
    assert page.grid.count() == 0 and not page.grid.isVisible()
    assert "no such knot anywhere" in page.empty.text()
    page.search.clear()


def test_open_gives_the_design_and_the_steps_give_every_step(page):
    requests = []
    page.open_requested.connect(requests.append)
    page.search.setText("pan chang knot")
    assert page.steps_button.isVisible() and page.steps_button.text() == "Open the 5 steps"
    page.open_selected()
    page.open_steps()
    page.search.clear()
    page.open_requested.disconnect(requests.append)
    item = page.library.by_id["l_pan_chang_knot"]
    assert requests[0] == [(item["path"], "Pan Chang knot")]
    assert [title for _, title in requests[1]] == ["Pan Chang knot · step %d/5" % n for n in range(1, 6)]
    assert [path for path, _ in requests[1]] == [step["path"] for step in item["steps"]]


def test_the_mxn_builder_opens_the_stitch_chosen(page):
    requests = []
    page.mxn.open_requested.connect(lambda path, title: requests.append((path, title)))
    page.mxn.sliders["m"].setValue(3)
    page.mxn.sliders["n"].setValue(5)
    page.mxn.hand_buttons.buttons()[1].click()
    page.mxn.kind_buttons.buttons()[1].click()
    page.mxn.open_button.click()
    assert requests == [(str(LIBRARY / "mxn" / "rh_stretched_3x5.json.gz"), "Stitch 3×5")]


# --------------------------------------------------------------- opening, in the app
@pytest.fixture(scope="module")
def window(tmp_path_factory):
    from PyQt5.QtWidgets import QApplication
    import sound_manager
    app = QApplication.instance() or QApplication([])
    tmp_path = tmp_path_factory.mktemp("samples_page")
    previous = os.environ.get("APPDATA")
    os.environ["APPDATA"] = str(tmp_path / "appdata")
    real_play = sound_manager.play
    sound_manager.play = lambda cue: None
    cwd = os.getcwd()
    os.chdir(ROOT / "src")
    try:
        from main_window import MainWindow
        w = MainWindow()
    finally:
        os.chdir(cwd)
    states = tmp_path / "temp_states"
    states.mkdir()
    w.layer_panel.undo_redo_manager.temp_dir = str(states)
    w.resize(1400, 900)
    w.show()
    app.processEvents()
    yield w
    w._confirm_close_with_dirty_tabs = lambda *a, **k: True
    w.close()
    sound_manager.play = real_play
    if previous is None:
        os.environ.pop("APPDATA", None)
    else:
        os.environ["APPDATA"] = previous


def fresh(window, monkeypatch):
    tm = window.tab_manager
    monkeypatch.setattr(window.canvas, "skip_close_tab_warning", True, raising=False)
    tm.close_tabs([t.id for t in tm.tabs])
    window.tab_edge.hide()
    window.tabs_button.setChecked(False)
    assert len(tm.tabs) == 1 and not window.canvas.strands
    return tm


def test_a_sample_goes_into_the_empty_first_tab(window, monkeypatch):
    tm = fresh(window, monkeypatch)
    item = window.settings_dialog.samples_widget.library.by_id["l_pipa_knot"]
    assert window.open_samples_in_tabs([(item["path"], "Pipa knot")]) == 1
    assert [tm.title_for(t) for t in tm.tabs] == ["Pipa knot"]
    assert window.canvas.strands and not tm.get_active().dirty
    assert tm.get_active().file_path is None, "Save asks where: it never writes over the sample"


def test_a_sample_never_replaces_the_work_on_the_canvas(window, monkeypatch):
    tm = fresh(window, monkeypatch)
    assert window.load_project_file(str(ROOT / "src" / "samples" / "overhand_knot.json"))
    mine = sorted(s.layer_name for s in window.canvas.strands)
    first = tm.get_active().id
    item = window.settings_dialog.samples_widget.library.by_id["l_link_hopf"]
    assert window.open_samples_in_tabs([(item["path"], "Hopf link")]) == 1
    assert [tm.title_for(t) for t in tm.tabs] == ["overhand_knot", "Hopf link"]
    assert window.tab_edge.isVisible(), "the new tab is shown, not hidden away"
    assert tm.switch_to_tab(first)
    assert sorted(s.layer_name for s in window.canvas.strands) == mine


def test_the_steps_of_a_tutorial_open_one_tab_each_from_step_1(window, monkeypatch):
    tm = fresh(window, monkeypatch)
    item = window.settings_dialog.samples_widget.library.by_id["l_shoelace_bow"]
    steps = [(step["path"], "Shoelace bow · step %d/12" % n) for n, step in enumerate(item["steps"], start=1)]
    assert window.open_samples_in_tabs(steps) == 12
    assert [tm.title_for(t) for t in tm.tabs] == ["Shoelace bow · step %d/12" % n for n in range(1, 13)]
    assert tm.get_active().id == tm.tabs[0].id
    assert not any(t.dirty for t in tm.tabs)


def test_the_dialog_closes_then_opens(window, monkeypatch):
    from PyQt5.QtWidgets import QApplication
    fresh(window, monkeypatch)
    dialog = window.settings_dialog
    opened = []
    monkeypatch.setattr(window, "open_samples_in_tabs", opened.append)
    dialog.show()
    dialog.open_samples([("x.json", "X")])
    assert not dialog.isVisible()
    QApplication.processEvents()
    assert opened == [[("x.json", "X")]]
