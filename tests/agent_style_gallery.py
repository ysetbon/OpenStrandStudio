"""Pictures of what test_agent_style_history.py and test_agent_style_matrix.py check,
for a person to look through.

    python tests/agent_style_gallery.py OUT_FOLDER [--results junit.xml [junit.xml ...]]

drives the agent's own tools (edit_layers_in_tab, edit_groups_in_tab, app_window) on a
real app window, as the tests do, and writes OUT_FOLDER/index.html and OUT_FOLDER/img/*.png:

- every end shape (Stylize End Side), the stopper knot, a trim and an extension;
- every end shape with and without a knot, each tilt and depth at both ends of its range;
- every strand style (Strand Style…), on the whole design;
- every texture on bevel bands, the light from each side, each value at its limits;
- a change, its Undo and its Redo, with how many pixels differ from the picture before;
- a tab saved and loaded again, picture against picture;
- the group panel's ops (create, move, rotate, duplicate) and Undo of each.

With --results (pytest's --junitxml files), the page also lists every test and whether it passed.
"""
import html
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="oss_gallery_"))

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
for folder in (ROOT, ROOT / "src", ROOT / "scripts", TESTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from test_agent_app_areas import TIGHT, groups, layers, window_op  # noqa: E402
from test_agent_style_history import (PRESETS, SHAPES, agent_on, between_requests, open_design,  # noqa: E402
                                      reload, same, save, state)


END_BOX = (10, 190, 690, 420)    # around the strand from (60, 300) to (260, 300) and its knot's tail


APP = []  # the QApplication, kept for the whole run (PyQt deletes one no name holds)


def make_window():
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    APP[:] = [app]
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
    return w


class Gallery:
    def __init__(self, out):
        self.out, self.img = out, out / "img"
        self.img.mkdir(parents=True, exist_ok=True)
        self.sections = []
        self.window = make_window()
        panel = self.window.agent_panel
        panel.answer = lambda reply: None
        panel.run_mode = "auto"
        self.run = Path(tempfile.mkdtemp(prefix="oss_gallery_run_"))
        panel.out_dir = str(self.run)
        self.count = 0

    # ------------------------------------------------------------------ tabs
    def fresh(self, title, free=True):
        """The tight overhand in a new tab (plus a free strand), the agent reading it."""
        design = self.run / f"overhand_{self.count}.json"
        self.count += 1
        design.write_text(TIGHT.read_text(encoding="utf-8"), encoding="utf-8")
        session = open_design(self.window, design, title)
        tab = SimpleNamespace(window=self.window, canvas=self.window.canvas, bridge=self.window.agent_panel.bridge,
                              id=session.id, session=session, tmp=self.run,
                              runner=agent_on(self.window, session, self.run / f"out_{self.count}"),
                              steps=lambda: self.window.canvas.undo_redo_manager.current_step,
                              top=lambda: self.window.canvas.undo_redo_manager.max_step)
        if free:
            window_op(tab, "new_strand", start=[380, 560], end=[820, 520])
            tab.free = next(s.layer_name for s in self.window.canvas.strands
                            if s.layer_name.endswith("_1") and s.layer_name != "1_1")
        return tab

    def shot(self, tab, name, fit=None, crop=None):
        """The canvas as the person sees it, zoomed to fit the design (or some layers); or,
        with ``crop`` (x0, y0, x1, y1 on the canvas), at 100 % from the reset view and cut to
        that box (for what reaches past the points: a knot's tail)."""
        from PyQt5.QtCore import QRect
        from PyQt5.QtWidgets import QApplication
        if crop:
            window_op(tab, "zoom", value="reset")
        elif fit:
            window_op(tab, "zoom", value="fit", layers=fit)
        else:
            window_op(tab, "zoom", value="fit")
        image = None
        for _ in range(20):  # until the canvas has settled: two grabs in a row alike
            between_requests(0.15)
            tab.canvas.update()
            QApplication.processEvents()
            again = tab.canvas.grab().toImage()
            if image is not None and again == image:
                break
            image = again
        if crop:
            x0, y0, x1, y1 = crop
            image = image.copy(QRect(x0, y0, x1 - x0, y1 - y0))
        path = self.img / f"{name}.png"
        image.save(str(path))
        return f"img/{name}.png", image

    @staticmethod
    def differ(a, b):
        """How many pixels differ between two pictures of the same size."""
        if a.size() != b.size():
            return -1
        a = a.convertToFormat(a.Format_ARGB32)
        b = b.convertToFormat(b.Format_ARGB32)
        pa, pb = a.constBits(), b.constBits()
        pa.setsize(a.byteCount())
        pb.setsize(b.byteCount())
        ba, bb = bytes(pa), bytes(pb)
        return sum(1 for i in range(0, len(ba), 4) if ba[i:i + 4] != bb[i:i + 4])

    def section(self, title, intro, cards):
        self.sections.append((title, intro, cards))

    # ------------------------------------------------------------------ scenes
    def end_styles(self):
        tab = self.fresh("End styles")
        name = tab.free
        cards = []
        src, _ = self.shot(tab, "end_plain", fit=[name])
        cards.append(("Plain end", src, "no style: the classic square end", "ok"))
        values = [(s, {"shape": s, "depth": 0.7, "tilt": 20 if s != "angled" else 25}) for s in SHAPES]
        values += [("stopper knot", {"shape": "angled", "finish": "knot"}),
                   ("trimmed −30 px", {"shape": "straight", "offset": -30}),
                   ("extended +40 px", {"shape": "pointed", "offset": 40}),
                   ("red side line, 6 px", {"shape": "concave", "line_width": 6, "line_color": "#d12f2f"}),
                   ("side line hidden", {"shape": "rounded", "show_line": False})]
        for label, value in values:
            layers(tab, "end_style", [name], side="end", value=value)
            src, _ = self.shot(tab, "end_" + label.split()[0].replace("−", "m"), fit=[name])
            cards.append((label.capitalize(), src, "edit_layers_in_tab end_style " + json.dumps(value), "ok"))
        layers(tab, "end_style", [name], side="end", value={"shape": "pointed", "depth": 0.8, "both_ends": True})
        src, _ = self.shot(tab, "end_both", fit=[name])
        cards.append(("Both ends", src, 'both_ends: true: one undo step, both ends alike', "ok"))
        self.section("End styles (Stylize End Side)",
                     "Each picture is the free strand after one edit_layers_in_tab call with op end_style, "
                     "done by the app's own dialog code in a real window.", cards)

    def strand_styles(self):
        tab = self.fresh("Strand styles", free=False)
        cards = []
        src, _ = self.shot(tab, "style_classic")
        cards.append(("Classic (off)", src, "the project's strand style is off: plain fill", "ok"))
        for preset in PRESETS:
            layers(tab, "strand_style", ["1_1"], value=preset, scope="all")
            src, _ = self.shot(tab, f"style_{preset}")
            cards.append((preset.capitalize(), src, f'strand_style "{preset}", scope "all"', "ok"))
        layers(tab, "strand_style", ["1_1"], value={"preset": "rope", "pattern": 90, "scale": 180, "light": 45},
               scope="all")
        src, _ = self.shot(tab, "style_rope_custom")
        cards.append(("Rope, own values", src, "pattern 90, scale 180 %, light from 45°", "ok"))
        self.section("Strand styles (Strand Style…)",
                     "The whole design with each preset and material as the project default (scope \"all\").",
                     cards)

    def end_matrix(self):
        tab = self.fresh("Every end", free=False)
        window_op(tab, "new_strand", start=[60, 300], end=[260, 300])
        name = "2_1"
        cards = []
        for shape in ("straight",) + SHAPES:
            for finish in ("none", "knot"):
                value = {"shape": shape, "finish": finish, "offset": 15}
                if shape != "straight":
                    value["tilt"] = 20
                if shape in SHAPES[1:]:
                    value["depth"] = 0.8
                layers(tab, "end_style", [name], side="end", value=value)
                src, _ = self.shot(tab, f"every_{shape}_{finish}", crop=END_BOX)
                cards.append((f"{shape.capitalize()}{', stopper knot' if finish == 'knot' else ''}", src,
                              json.dumps(value), "ok"))
        self.section("Every end shape, with and without a stopper knot",
                     "The same end of one strand, each look one edit_layers_in_tab call. The knot's short tail "
                     "carries the shape and the offset.", cards)
        cards = []
        for shape in SHAPES:
            for tilt in (-60, 60):
                layers(tab, "end_style", [name], side="end", value={"shape": shape, "tilt": tilt, "depth": 1})
                src, _ = self.shot(tab, f"tilt_{shape}_{tilt}", crop=END_BOX)
                cards.append((f"{shape.capitalize()}, tilt {tilt}°", src, "depth 1: the deepest", "ok"))
        for shape in SHAPES[1:]:
            layers(tab, "end_style", [name], side="end", value={"shape": shape, "depth": 0})
            src, _ = self.shot(tab, f"depth_{shape}_0", crop=END_BOX)
            cards.append((f"{shape.capitalize()}, depth 0", src, "no depth: the end is cut straight", "ok"))
        self.section("Tilt and depth at the ends of their range",
                     "Tilt −60° and +60° lean the cut each way; depth runs from 0 to the whole width.", cards)

    def strand_matrix(self):
        tab = self.fresh("Every texture", free=False)
        window_op(tab, "new_strand", start=[200, 300], end=[520, 300])
        name = "2_1"
        cards = []
        for texture in ("rope", "braid", "leather", "gloss", "wood", "stripes", "yarn", "strap"):
            value = {"preset": "bevel", "texture": texture}
            layers(tab, "strand_style", [name], value=value)
            src, _ = self.shot(tab, f"texture_{texture}", fit=[name])
            cards.append((f"{texture.capitalize()} on bevel bands", src, json.dumps(value), "ok"))
        self.section("Every texture on another preset's bands",
                     "A texture draws on whatever bands it is given; here bevel's, on one strand.", cards)
        cards = []
        for light in (0, 90, 180, 270):
            value = {"preset": "tube", "light": light}
            layers(tab, "strand_style", [name], value=value)
            src, _ = self.shot(tab, f"light_{light}", fit=[name])
            cards.append((f"Light from {light}°", src, json.dumps(value), "ok"))
        for field, low, high in (("edge", 0, 45), ("highlight", 0, 100), ("shade", 0, 100), ("pattern", 0, 100),
                                 ("scale", 25, 300)):
            for number in (low, high):
                value = {"preset": "rope", field: number}
                layers(tab, "strand_style", [name], value=value)
                src, _ = self.shot(tab, f"field_{field}_{number}", fit=[name])
                cards.append((f"Rope, {field} {number}", src, json.dumps(value), "ok"))
        self.section("The light from each side, and each value at its limits",
                     "Tube lit from the right, top, left and bottom; then rope with each value at its lowest and "
                     "its highest.", cards)

    def undo_redo(self):
        cards = []
        cases = [
            ("End style", lambda t: layers(t, "end_style", [t.free], side="end",
                                           value={"shape": "pointed", "depth": 0.9, "offset": 30})),
            ("Strand style of one layer", lambda t: layers(t, "strand_style", [t.free], value="braid")),
            ("Strand style of the design", lambda t: layers(t, "strand_style", ["1_1"], value="tube", scope="all")),
            ("Hide a layer", lambda t: layers(t, "visible", ["1_3"], value=False)),
            ("Delete All", lambda t: window_op(t, "delete_all", value="strands")),
        ]
        for label, change in cases:
            tab = self.fresh("Undo " + label)
            key = label.split()[0].lower() + str(len(cards))
            before_state = state(tab)
            src0, img0 = self.shot(tab, f"undo_{key}_0")
            change(tab)
            after_state = state(tab)
            src1, img1 = self.shot(tab, f"undo_{key}_1")
            window_op(tab, "undo")
            ok_undo = same(state(tab), before_state)
            src2, img2 = self.shot(tab, f"undo_{key}_2")
            window_op(tab, "redo")
            ok_redo = same(state(tab), after_state)
            src3, img3 = self.shot(tab, f"undo_{key}_3")
            d_undo, d_redo = self.differ(img0, img2), self.differ(img1, img3)
            cards.append((label, [src0, src1, src2, src3],
                          f"after Undo: {d_undo} pixels differ from before · after Redo: {d_redo} pixels differ "
                          f"from the change · tab state {'identical' if ok_undo and ok_redo else 'DIFFERENT'}",
                          "ok" if ok_undo and ok_redo and d_undo == 0 and d_redo == 0 else "bad"))
        self.section("Undo and Redo",
                     "Before · after the agent's change · after the agent's Undo · after its Redo. Undo must "
                     "give back the first picture, Redo the second, pixel for pixel.", cards)

    def save_load(self):
        tab = self.fresh("Save and load")
        name = tab.free
        layers(tab, "end_style", [name], side="end", value={"shape": "pointed", "depth": 0.8, "offset": 20})
        layers(tab, "end_style", [name], side="start", value={"shape": "angled", "tilt": -20, "finish": "knot"})
        layers(tab, "strand_style", ["1_1"], value="rope", scope="all")
        layers(tab, "strand_style", [name], value="stripes")
        groups(tab, "create", "Knot", sets=["1"])
        groups(tab, "rotate", "Knot", angle=20)
        kept = state(tab)
        src0, img0 = self.shot(tab, "save_before")
        loaded = reload(tab, save(tab, "gallery_saved.json"), "Loaded")
        src1, img1 = self.shot(loaded, "save_after")
        d = self.differ(img0, img1)
        ok = same(state(loaded), kept)
        self.section("Save and load", "The agent saves the tab (app_window save) and the file is opened again "
                     "with the app's Load, in a new tab.",
                     [("Saved, then loaded", [src0, src1],
                       f"{d} pixels differ · strands, styles and groups {'identical' if ok else 'DIFFERENT'}",
                       "ok" if ok and d == 0 else "bad")])

    def groups(self):
        tab = self.fresh("Groups")
        free = tab.free
        layers(tab, "end_style", [free], side="end", value={"shape": "notched", "depth": 0.6})
        layers(tab, "strand_style", [free], value="leather")
        cards = []
        steps = [("Group made", lambda: groups(tab, "create", "Knot", sets=["1"])),
                 ("Moved 60, −40", lambda: groups(tab, "move", "Knot", dx=60, dy=-40)),
                 ("Turned 45°", lambda: groups(tab, "rotate", "Knot", angle=45)),
                 ("Free strand's group duplicated and moved",
                  lambda: (groups(tab, "create", "Free", sets=[free.split("_")[0]]),
                           groups(tab, "duplicate", "Free"),
                           groups(tab, "move", "Free(1)", dx=0, dy=-120)))]
        for label, change in steps:
            before = state(tab)
            change()
            src, img = self.shot(tab, "group_" + str(len(cards)))
            clicks = 3 if label.startswith("Free") else 1
            window_op(tab, "undo", steps=clicks)
            ok = same(state(tab), before)
            window_op(tab, "redo", steps=clicks)
            cards.append((label, src, f"Undo ({clicks} click{'s' if clicks > 1 else ''}) gives back the tab before: "
                                      f"{'yes' if ok else 'NO'}", "ok" if ok else "bad"))
        self.section("Groups", "The group panel's ops through edit_groups_in_tab; the copy keeps the notched end "
                     "and the leather style.", cards)

    # ------------------------------------------------------------------ page
    def page(self, results):
        passed = sum(1 for r in results if r[1] == "passed")
        expected = sum(1 for r in results if r[1] == "expected failure")
        fixed = FINDINGS.split("Found, not fixed")[0].count("<li>")
        figure = f"{passed}/{len(results) - expected}" if results else str(fixed)
        caption = ("tests passed" + (f" (and {expected} expected failures, a known bug)" if expected else "")
                   if results else "bugs found and fixed")
        parts = [HEAD, '<header><div><h1>The agent\'s tools: styles, undo and redo, save and load, groups</h1>'
                 '<p class="lead">Every picture comes from a real OpenStrand Studio window, changed only through '
                 'the agent\'s own tools (<code>edit_layers_in_tab</code>, <code>edit_groups_in_tab</code>, '
                 '<code>app_window</code>), as <code>tests/test_agent_style_history.py</code> and '
                 '<code>tests/test_agent_style_matrix.py</code> do. A ✓ means the '
                 'check held; a ✗ in red means it did not.</p></div>'
                 f'<div class="field"><b>{figure}</b><span>{caption}; {fixed} bugs found and fixed</span></div></header><main>']
        parts.append(FINDINGS)
        if results:
            parts.append('<section><h2>Test run</h2><p class="lead">Every test in '
                         '<code>tests/test_agent_style_history.py</code> and '
                         '<code>tests/test_agent_style_matrix.py</code>.</p><div class="scroll"><table>')
            for name, outcome, message in results:
                parts.append(f'<tr class="{outcome.split()[0]}"><td>{html.escape(name)}</td><td>{outcome}</td>'
                             f'<td>{html.escape(message[:200])}</td></tr>')
            parts.append('</table></div></section>')
        for title, intro, cards in self.sections:
            parts.append(f'<section><h2>{html.escape(title)}</h2><p class="lead">{html.escape(intro)}</p>'
                         '<div class="grid">')
            for label, src, note, status in cards:
                if isinstance(src, list):
                    tags = ''.join(f'<figure><img src="{s}" alt=""><figcaption>{c}</figcaption></figure>'
                                   for s, c in zip(src, ("before", "change", "undo", "redo")
                                                   if len(src) == 4 else ("saved", "loaded")))
                    parts.append(f'<div class="card wide {status}"><h3>{html.escape(label)}</h3>'
                                 f'<div class="row">{tags}</div><p>{html.escape(note)}</p></div>')
                else:
                    parts.append(f'<div class="card {status}"><h3>{html.escape(label)}</h3>'
                                 f'<img src="{src}" alt=""><p>{html.escape(note)}</p></div>')
            parts.append('</div></section>')
        parts.append('</main></body></html>')
        (self.out / "index.html").write_text('\n'.join(parts), encoding="utf-8")


def read_results(path):
    if not path:
        return []
    out = []
    for case in ET.parse(path).getroot().iter("testcase"):
        failure = case.find("failure") if case.find("failure") is not None else case.find("error")
        skipped = case.find("skipped")
        outcome = "failed" if failure is not None else "skipped" if skipped is not None else "passed"
        if skipped is not None and skipped.get("type") == "pytest.xfail":
            outcome = "expected failure"
        message = (failure if failure is not None else skipped)
        message = (message.get("message") if message is not None else "") or ""
        out.append((case.get("name"), outcome, message))
    return out


HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent tools: styles, undo, save, groups</title>
<meta name="claude:search" content="A visual test report for the OpenStrand Studio agent's app tools. Pictures of a real app window after each end style, strand style, undo and redo, save and load, and group operation, each marked as passing or failing, with the bugs the tests found. A gallery of screenshots with a results table.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Space+Grotesk:wght@700&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#0b0b0b);--ink:light-dark(#0b0b0b,#f4f4f4);--mute:light-dark(#555,#aaa);
--line:light-dark(#e6e6e6,#262626);--mint:#b8f5d0;--mintink:light-dark(#0b0b0b,#b8f5d0);--bad:#e0402f}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
h1,h2,h3{font-family:"Space Grotesk",Inter,sans-serif;font-weight:700;line-height:1.05;margin:0}
header{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
header>div{padding:40px max(16px,4vw)}
header .field{background:var(--mint);color:#0b0b0b;display:flex;flex-direction:column;justify-content:flex-end}
header .field b{font:700 clamp(64px,12vw,140px)/1.1 "Space Grotesk",sans-serif;margin-bottom:12px}
h1{font-size:clamp(32px,4.4vw,52px);margin-bottom:14px}
h2{font-size:28px;margin:56px 0 6px}h3{font-size:16px;margin:0 0 8px}
main{max-width:1240px;margin:0 auto;padding:0 max(16px,3vw) 72px}
.lead{color:var(--mute);margin:0 0 18px;max-width:70ch}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.card{border:1px solid var(--line);border-radius:8px;padding:12px}
.card.bad{border:2px solid var(--bad)}.card.wide{grid-column:1/-1}
.card img{width:100%;height:auto;border-radius:4px;background:#fff;display:block}
.card p{margin:8px 0 0;color:var(--mute);font-size:13px;overflow-wrap:anywhere}
.card.ok h3::after{content:" ✓";color:var(--mintink)}.card.bad h3::after{content:" ✗";color:var(--bad)}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
figure{margin:0}figcaption{font-size:13px;color:var(--mute);text-align:center;margin-top:4px}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px}
td{padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
tr.expected td:nth-child(2){color:var(--mute);font-weight:600}tr.passed td:nth-child(2){color:var(--mintink);font-weight:600}tr.failed td:nth-child(2){color:var(--bad);font-weight:600}
ul.find{padding-left:20px;max-width:80ch}ul.find li{margin:8px 0}code{font-size:14px;overflow-wrap:anywhere}
@media(max-width:700px){header{grid-template-columns:1fr}}
</style></head><body>
"""
FINDINGS = """<section><h2>Bugs these tests found</h2><p class="lead">Fixed in this change:</p><ul class="find">
<li><b>Undo cut off Redo while a layer was hidden.</b> When the layer panel rebuilt its buttons (after an undo, a
load or a new strand), a hidden layer's button saved a new undo step. That step landed in the middle of the undo and
dropped every step Redo would bring back. Showing a strand's state no longer saves a step.</li>
<li><b>Save after an Undo cut off Redo,</b> in the tab and in the file (switching tabs did the same). Saving
captured the canvas as a new step even when nothing had changed. In the middle of the history it now keeps the
canvas in the step it is at, and a hand-drawn strand's missing <code>closed_connections</code> no longer counts
as a change.</li>
<li><b>After one Delete Strand, Undo and Redo drew every joint as a free end,</b> in every tab, for the rest
of the session. Deleting turned the canvas's attachment updates off and nothing ever turned them back on (the
cleanup meant to do it was never called). They now come back on once the deletion's redraws have run.</li>
<li><b>The agent got stuck on an empty tab.</b> After Delete All, or an Undo back past the first strand, the
agent's tool reported an error although the change was made, and then refused its own Undo and Redo.</li>
<li><b>The same end style twice made a second undo step</b> and said "styled" instead of "already so".</li>
<li><b>Every saved file loaded without its shadows.</b> Load turned the shadow button off before reading a saved
history, and reading the history then kept the button as it was, so a design saved with shadows came back flat
(5,919 pixels of the knot's crossings in the save and load picture). Load now uses the shadows the file was saved
with; undo, redo and tab switches still leave the button alone.</li>
<li><b>A tilt on a straight end was dropped without a word.</b> The agent was told "already so", or, on a styled
end (values not given go back to plain), saw it turned straight. A straight end is always square, so the tilt is
now refused with what to give instead (angled, or another shape).</li>
<li><b>A trim as long as the strand made it vanish.</b> The agent may trim up to 1000 px (the dialog only half
the strand's width); a trim that, with the other end's, reached the strand's length left nothing drawn, while
read_tab still listed the strand. Such a trim is now refused with how much is left to trim.</li>
<li><b>A Save right after the shadow switch kept the old switch.</b> The switch records no undo step, so a Save
just after it found the tab unchanged and wrote the switch as the last step had it: the file opened with the
shadows the person had just turned off (or on). Save now writes the switch as it is, without adding a step.</li>
<li><b>A strand attached where one was deleted drew its joint as a free end, and Close Knot there did nothing.</b>
Delete Strand marks the freed end so it stays free; attaching a new strand there, or closing the knot with it, now
takes the mark off.</li>
<li><b>On a design with an attached strand, steps that changed nothing piled up.</b> The app's same-state check
counted attached strands under a key the saved state never has, so nothing was ever "the same": the shadow switch,
every Save and even hiding a layer (two steps) added an undo step that changed nothing, and once a group's angles
and shadows were changed, one Undo of its Duplicate or Delete stopped on such steps part way. It now compares
everything the state file holds, so a real change is still caught (fields it does not name one by one included),
and Undo and Redo never skip a step whose saved drawing differs.</li>
<li><b>One Undo of a group's Duplicate could land on the half-made copy.</b> Duplicate saved a step from inside
its group creation, before the layers took their final order, and a timer saved a second one for the copy's first
strand; whether that came in time depended on the moment. Duplicate now holds its saves and makes one step when the
copy is finished.</li>
</ul><p class="lead">Found, not fixed:</p><ul class="find">
<li>Redo stops on the first of two identical steps that one Undo click skips (a new strand records two), so the step
number after Undo then Redo is one lower. The design is the same.</li>
<li>Deleting one set renames the layers of other sets by position (e.g. 1_2 became 1_7 after 2_1 was deleted).
The agent reads the tab again after every change, so it is not misled, but the person's names change.</li>
</ul></section>
"""


def main():
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    out = Path(args[0]).resolve()
    results = []
    if "--results" in args:
        for path in args[args.index("--results") + 1:]:
            if path.startswith("--"):
                break
            results += read_results(path)
    gallery = Gallery(out)
    gallery.end_styles()
    gallery.end_matrix()
    gallery.strand_styles()
    gallery.strand_matrix()
    gallery.undo_redo()
    gallery.save_load()
    gallery.groups()
    gallery.page(results)
    gallery.window._confirm_close_with_dirty_tabs = lambda *a, **k: True
    gallery.window.close()
    print(f"wrote {out / 'index.html'}")


if __name__ == "__main__":
    main()
