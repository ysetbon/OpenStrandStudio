"""Paint the scenes of strand_texture_scenes.py into a page to look through.

    python tests/strand_texture_gallery.py OUT_FOLDER [--checks "1,851 checks passed"] [--no-app]

writes OUT_FOLDER/index.html and OUT_FOLDER/img/*.png: every scene once plain
(Strand Style off) and once with each material, and (unless --no-app) a few
pictures of the real window after strands were drawn, attached and dragged in
it with the mouse. The pictures of one scene share one file, a sheet of three
by three. The page lets a person mark the pictures that look wrong and copy
the list.
"""

import html
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

TESTS_DIR = Path(__file__).resolve().parent
ROOT = TESTS_DIR.parent
for folder in (ROOT, ROOT / "src", TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import strand_style
import strand_texture_scenes as scenes
from strand_texture_scenes import MATERIALS, SCENES

LABELS = {name: name.capitalize() for name in MATERIALS}
GROUPS = []
for _scene in SCENES:
    if _scene.group not in GROUPS:
        GROUPS.append(_scene.group)

APP_SHOTS = (
    ('app_drawn', 'Drawn, attached and bent in the app',
     'Strand 1_1 was drawn with the mouse, 1_2 attached to its end with the mouse, 2_1 drawn across, all three '
     'bent, and a mask puts 1_1 on top. The pattern runs through the joint and through the crossing.'),
    ('app_dragged', 'After dragging the joint and an end with the mouse',
     'The joint of 1_1 and 1_2 and the lower end of 2_1 were dragged in Move mode. Every pattern follows its '
     'strand; nothing is left where the strands were.'),
    ('app_ends', 'A pointed end, a folded start edge, a hidden layer',
     'The lower end of 2_1 is pointed, the start edge of 1_2 was folded the other way, and the mask is hidden: '
     '2_1 is on top at the crossing again.'),
    ('app_zoomed', 'The same tab at 200 %',
     'Zoomed in to 200 %: the pattern is the same picture, larger.'),
)


COLUMNS = 3     # pictures across (and down) one sheet


def place(names):
    """Where each picture of a sheet lies: name -> (column, row)."""
    return {name: (index % COLUMNS, index // COLUMNS) for index, name in enumerate(names)}


def sheet(pictures, names, path):
    """Save the pictures (name -> QImage or QPixmap, all one size) as one sheet."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QImage, QPainter
    first = pictures[names[0]]
    width, height = first.width(), first.height()
    whole = QImage(width * COLUMNS, height * COLUMNS, QImage.Format_RGB32)
    whole.fill(Qt.white)
    painter = QPainter(whole)
    for name, (column, row) in place(names).items():
        picture = pictures[name]
        if isinstance(picture, QImage):
            painter.drawImage(column * width, row * height, picture)
        else:
            painter.drawPixmap(column * width, row * height, picture)
    painter.end()
    whole.save(str(path))


def paint_scenes(out, scale=2):
    """Every scene, plain and with each material. Returns how many pictures."""
    names = ('plain',) + MATERIALS
    for one in SCENES:
        pictures = {}
        for material in names:
            canvas, layers = one.make(MATERIALS[0] if material == 'plain' else material)
            if material == 'plain':
                canvas.strand_style_enabled = False
            pictures[material] = scenes.paint(one, layers, scale)
        sheet(pictures, names, out / f"{one.key}.png")
    return len(SCENES) * len(names)


def paint_app(out):
    """The real window, worked with the mouse (tests/test_strand_texture_app.py does the same)."""
    import tempfile

    from PyQt5.QtWidgets import QApplication
    os.environ["OPENSTRAND_KEYCHAIN"] = "off"
    import test_strand_texture_app as live_tests
    # the app's settings and undo files go to folders of this run's own
    for name in live_tests.OWN_FOLDERS:
        if name != "HOME" or sys.platform == "darwin":
            os.environ[name] = tempfile.mkdtemp(prefix="oss_gallery_")
    if sys.platform == "darwin":
        (Path(os.environ["HOME"]) / "Library" / "Application Support").mkdir(parents=True)
    app = QApplication.instance() or QApplication([])
    cwd = os.getcwd()
    os.chdir(ROOT / "src")
    try:
        from main_window import MainWindow
        window = MainWindow()
    finally:
        os.chdir(cwd)
    window.resize(1400, 900)
    window.show()
    app.processEvents()
    window.agent_panel.answer = lambda reply: None
    window.agent_panel.run_mode = "auto"
    pictures = {key: {} for key, _title, _look_for in APP_SHOTS}
    try:
        for material in MATERIALS:
            live = live_tests.Live(window, [], Path(tempfile.mkdtemp(prefix="oss_gallery_run_")))
            live_tests.weave(live, material)

            def shot(key):
                live.call('window_view', op='deselect')
                live.call('window_view', op='mode', value='view')
                shown = live.canvas.show_control_points
                live.canvas.show_control_points = False     # the handles would cover the pattern
                live.canvas.update()
                live_tests.pump(60)
                pictures[key][material] = live.canvas.grab()
                live.canvas.show_control_points = shown
            shot('app_drawn')
            live.drag('1_1', 'end', (500, 470))
            live.drag('2_1', 'end', (400, 600))
            shot('app_dragged')
            live.layers('end_style', ['2_1'], side='end', value={'shape': 'pointed', 'depth': 0.8})
            folded = live.strand('1_2').circle_stroke_color.alpha() != 0
            live.layers('start_edge', ['1_2'], value='unfold' if folded else 'fold')
            live.layers('visible', ['1_1_2_1'], value=False)
            shot('app_ends')
            live.call('window_view', op='zoom', value=200)
            shot('app_zoomed')
            live.call('window_view', op='zoom', value=100)
            window.tab_manager.close_tab(live.tab)
            live_tests.pump(40)
        for key, shots in pictures.items():
            sheet(shots, MATERIALS, out / f"{key}.png")
    finally:
        window._confirm_close_with_dirty_tabs = lambda *a, **k: True
        window.close()
    return len(APP_SHOTS) * len(MATERIALS)


def tile(key, material, title, at):
    label = 'Plain' if material == 'plain' else LABELS[material]
    ident = f"{key}-{material}"
    mark = '' if material == 'plain' else (
        f'<div class="mark"><button type="button" class="flag" id="mark-{ident}" data-id="{ident}" '
        f'aria-pressed="false">Looks wrong</button>'
        f'<input type="text" class="note" id="note-{ident}" data-id="{ident}" placeholder="What is wrong?" '
        f'aria-label="What is wrong with {html.escape(title)}, {label}" hidden></div>')
    return (f'<figure class="tile" data-material="{material}" data-id="{ident}">'
            f'<button type="button" class="shot" aria-label="Enlarge: {html.escape(title)}, {label}">'
            f'<span class="pic" role="img" aria-label="{html.escape(title)}, {label}" '
            f'style="--col:{at[0]};--row:{at[1]}"></span></button><figcaption><span class="name">{label}</span>{mark}</figcaption></figure>')


def section(key, title, look_for, materials):
    spots = place(materials)
    tiles = ''.join(tile(key, material, title, spots[material]) for material in materials)
    return (f'<article class="scene" id="{key}" data-sheet="img/{key}.png"><header><h3>{html.escape(title)}</h3>'
            f'<code class="key">{key}</code></header>'
            f'<p class="look">{html.escape(look_for)}</p><div class="tiles">{tiles}</div></article>')


def page(checks, with_app):
    parts = []
    for group in GROUPS:
        inner = ''.join(section(one.key, one.title, one.look_for, ('plain',) + MATERIALS)
                        for one in SCENES if one.group == group)
        parts.append(f'<section class="group" data-group="{html.escape(group)}"><h2>{html.escape(group)}</h2>'
                     f'{inner}</section>')
    if with_app:
        inner = ''.join(section(key, title, look_for, MATERIALS) for key, title, look_for in APP_SHOTS)
        parts.append('<section class="group app" data-group="The real window"><h2>The real window</h2>'
                     '<p class="group-note">These are pictures of the app itself, with its grid. The strands '
                     f'were drawn, attached and dragged with the mouse.</p>{inner}</section>')
    chips = ''.join(f'<button type="button" class="chip" data-material="{name}" aria-pressed="false">{LABELS[name]}'
                    '</button>' for name in MATERIALS)
    pictures = len(SCENES) * len(MATERIALS) + (len(APP_SHOTS) * len(MATERIALS) if with_app else 0)
    return TEMPLATE.replace('@@SECTIONS@@', ''.join(parts)).replace('@@CHIPS@@', chips).replace(
        '@@PICTURES@@', str(pictures)).replace('@@SCENES@@', str(len(SCENES))).replace(
        '@@CHECKS@@', html.escape(checks)).replace('@@MATERIALS@@', str(len(MATERIALS)))


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Strand Style visual tests</title>
<meta name="claude:search" content="A review page of test pictures for the Strand Style materials of OpenStrand Studio: Rope, Braid, Leather, Gloss, Wood, Stripes, Yarn and Strap. Each situation (one strand, attached strands, after dragging, masks, styled ends, hidden and folded strands, zoom, values) is shown plain and with every material. A person filters by material, enlarges a picture, marks the ones that look wrong with a note and copies the list as a report.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root {
  /* layout: a review bench. A sticky bar of filters on top, scenes as rows of same-size pictures, a sticky
     report bar at the bottom. Cord-blue accent on cool paper greys; red is kept for "looks wrong" only. */
  --paper: #f3f4f1;
  --sheet: #ffffff;
  --ink: #1b2330;
  --quiet: #5b6676;
  --line: #d5d9d3;
  --accent: #2f5fa8;
  --accent-ink: #ffffff;
  --wrong: #b3261e;
  --wrong-soft: #fbe9e7;
  --display: "Bricolage Grotesque", "Trebuchet MS", sans-serif;
  --body: "IBM Plex Sans", "Segoe UI", system-ui, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, "SFMono-Regular", Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --paper: #14181f; --sheet: #1d232d; --ink: #e7eaf0; --quiet: #9aa5b5; --line: #323a47;
    --accent: #8db4f2; --accent-ink: #0f1620; --wrong: #ff8a80; --wrong-soft: #3a1f1d;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --paper: #14181f; --sheet: #1d232d; --ink: #e7eaf0; --quiet: #9aa5b5; --line: #323a47;
  --accent: #8db4f2; --accent-ink: #0f1620; --wrong: #ff8a80; --wrong-soft: #3a1f1d;
}
* { box-sizing: border-box; }
html { scroll-padding-top: 9rem; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 400 1rem/1.5 var(--body); padding-bottom: 6rem; }
button, input { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
.wrap { max-width: 1500px; margin: 0 auto; padding: 0 clamp(16px, 3vw, 40px); }
.intro { padding-top: 2rem; padding-bottom: 1.25rem; display: grid; gap: .75rem; }
h1 { font: 700 clamp(1.7rem, 3.2vw, 2.5rem)/1.1 var(--display); margin: 0; text-wrap: balance; }
.intro p { margin: 0; max-width: 68ch; color: var(--quiet); }
.intro p strong { color: var(--ink); font-weight: 600; }
.facts { display: flex; flex-wrap: wrap; gap: .5rem 1.5rem; font: 500 .85rem/1.4 var(--mono); color: var(--quiet); }
.facts b { color: var(--ink); font-weight: 500; }
.bar { position: sticky; top: 0; z-index: 5; background: var(--paper); border-bottom: 1px solid var(--line); }
.bar .wrap { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; padding-top: .6rem; padding-bottom: .6rem; }
.bar .label { font: 500 .8rem/1 var(--mono); color: var(--quiet); margin-right: .25rem; }
.chip { border: 1px solid var(--line); background: var(--sheet); border-radius: 999px; padding: .35rem .8rem;
  cursor: pointer; font-weight: 500; font-size: .9rem; }
.chip:hover { border-color: var(--accent); }
.chip[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.spacer { flex: 1 1 1rem; }
.group { padding-top: 2rem; }
h2 { font: 700 1.45rem/1.2 var(--display); margin: 0 0 .25rem; padding-bottom: .5rem; border-bottom: 2px solid var(--ink); }
.group-note { color: var(--quiet); margin: .5rem 0 0; max-width: 68ch; }
.scene { padding: 1.25rem 0 1.5rem; border-bottom: 1px solid var(--line); }
.scene header { display: flex; flex-wrap: wrap; align-items: baseline; gap: .25rem .75rem; }
h3 { font: 600 1.08rem/1.3 var(--body); margin: 0; }
.key { font: 400 .8rem/1.3 var(--mono); color: var(--quiet); }
.look { margin: .3rem 0 .9rem; max-width: 80ch; color: var(--quiet); }
.tiles { display: grid; gap: .75rem; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); }
.tile { margin: 0; background: var(--sheet); border: 1px solid var(--line); border-radius: 8px; overflow: hidden;
  display: flex; flex-direction: column; min-width: 0; }
.tile[data-material="plain"] { border-style: dashed; }
.tile.wrong { border-color: var(--wrong); box-shadow: 0 0 0 2px var(--wrong); }
.shot { display: block; padding: 0; border: 0; background: #ffffff; cursor: zoom-in; width: 100%; }
/* the pictures of a scene are one file, three by three; a picture shows its part of it */
.pic { display: block; width: 100%; aspect-ratio: var(--ratio, 21 / 13); background-color: #ffffff;
  background-image: var(--pictures, none); background-repeat: no-repeat; background-size: 300% 300%;
  background-position: calc(var(--col) * 50%) calc(var(--row) * 50%); }
.app { --ratio: 1; }
figcaption { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem .6rem; padding: .45rem .6rem .55rem;
  border-top: 1px solid var(--line); }
.name { font-weight: 600; font-size: .9rem; margin-right: auto; }
.tile[data-material="plain"] .name { font-weight: 400; color: var(--quiet); }
.mark { display: contents; }
.flag { border: 1px solid var(--line); background: transparent; border-radius: 6px; padding: .2rem .55rem;
  font-size: .8rem; cursor: pointer; }
.flag:hover { border-color: var(--wrong); color: var(--wrong); }
.flag[aria-pressed="true"] { background: var(--wrong); border-color: var(--wrong); color: #ffffff; }
:root[data-theme="dark"] .flag[aria-pressed="true"] { color: #2a0f0d; }
.note { flex: 1 1 100%; min-width: 0; border: 1px solid var(--wrong); background: var(--wrong-soft);
  border-radius: 6px; padding: .3rem .5rem; font-size: .85rem; }
/* one material chosen: its pictures and the plain ones, larger */
body[data-material] .tile:not([data-material="plain"]) { display: none; }
body[data-material="rope"] .tile[data-material="rope"], body[data-material="braid"] .tile[data-material="braid"],
body[data-material="leather"] .tile[data-material="leather"], body[data-material="gloss"] .tile[data-material="gloss"],
body[data-material="wood"] .tile[data-material="wood"], body[data-material="stripes"] .tile[data-material="stripes"],
body[data-material="yarn"] .tile[data-material="yarn"], body[data-material="strap"] .tile[data-material="strap"] { display: flex; }
body[data-material] .tiles { grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr)); }
body[data-only-marked] .tile:not(.wrong) { display: none !important; }
body[data-only-marked] .scene:not(.has-wrong), body[data-only-marked] .group:not(.has-wrong) { display: none; }
.report { position: fixed; left: 0; right: 0; bottom: 0; z-index: 6; background: var(--sheet);
  border-top: 1px solid var(--line); box-shadow: 0 -6px 18px rgba(0, 0, 0, .08); }
.report .wrap { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1rem; padding-top: .7rem; padding-bottom: .7rem; }
.count { font-weight: 600; font-variant-numeric: tabular-nums; }
.count.some { color: var(--wrong); }
.action { border: 1px solid var(--accent); background: var(--accent); color: var(--accent-ink); border-radius: 8px;
  padding: .45rem .9rem; cursor: pointer; font-weight: 600; }
.action.plain { background: transparent; color: var(--ink); border-color: var(--line); }
.action:disabled { opacity: .45; cursor: default; }
.said { color: var(--quiet); font-size: .9rem; }
#report-text { flex: 1 1 100%; min-height: 7rem; border: 1px solid var(--line); border-radius: 8px; padding: .6rem;
  background: var(--paper); font: 400 .85rem/1.45 var(--mono); }
.light { position: fixed; inset: 0; z-index: 10; background: rgba(12, 16, 22, .86); display: grid;
  grid-template-rows: 1fr auto; padding: clamp(12px, 3vw, 32px); gap: .75rem; }
.light[hidden] { display: none; }
.light .stage { min-height: 0; display: grid; place-items: center; container-type: size; }
.light .pic { width: min(100cqw, 100cqh * var(--number, 1.615)); border-radius: 6px; }
.light .foot { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: .5rem 1rem; color: #e7eaf0; }
.light .foot .action.plain { color: #e7eaf0; border-color: #5b6676; }
@media (max-width: 420px) { .tiles { grid-template-columns: 1fr 1fr; } }
@media (prefers-reduced-motion: no-preference) { .chip, .flag, .action { transition: background-color .12s, border-color .12s; } }
</style>
</head>
<body>
<div class="wrap intro">
  <h1>Strand Style visual tests</h1>
  <p>Every picture is one situation painted with one material. The dashed picture at the start of a row is the
  same strands <strong>plain</strong> (Strand Style off), to tell what the material adds from how the app draws
  anyway. Under each title is what to look for.</p>
  <p>Press <strong>Looks wrong</strong> under a picture that is off, write a word about it, then
  <strong>Copy report</strong> at the bottom and paste it in the chat.</p>
  <div class="facts"><span><b>@@SCENES@@</b> situations</span><span><b>@@MATERIALS@@</b> materials</span>
  <span><b>@@PICTURES@@</b> pictures to check</span><span>automatic tests: <b>@@CHECKS@@</b></span></div>
</div>
<div class="bar"><div class="wrap">
  <span class="label">Material</span>
  <button type="button" class="chip" data-material="" aria-pressed="true">All</button>@@CHIPS@@
  <span class="spacer"></span>
  <button type="button" class="chip" id="only-marked" aria-pressed="false">Only marked</button>
</div></div>
<main class="wrap">@@SECTIONS@@</main>
<div class="report"><div class="wrap">
  <span class="count" id="count">Nothing marked</span>
  <button type="button" class="action" id="copy" disabled>Copy report</button>
  <button type="button" class="action plain" id="show-report" disabled>Show report</button>
  <button type="button" class="action plain" id="clear" disabled>Clear marks</button>
  <span class="said" id="said" role="status"></span>
  <textarea id="report-text" aria-label="Report of the pictures marked as wrong" readonly hidden></textarea>
</div></div>
<div class="light" id="viewer" role="dialog" aria-modal="true" aria-label="Enlarged picture" hidden>
  <div class="stage"><span class="pic" id="viewer-pic" role="img"></span></div>
  <div class="foot">
    <button type="button" class="action plain" id="prev">Previous</button>
    <span id="viewer-name"></span>
    <button type="button" class="action plain" id="next">Next</button>
    <button type="button" class="action" id="close">Close</button>
  </div>
</div>
<script>
(function () {
  var KEY = 'strand-style-visual-marks-v1';
  var marks = {};
  try { marks = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (error) { marks = {}; }
  function keep() { try { localStorage.setItem(KEY, JSON.stringify(marks)); } catch (error) { /* not kept */ } }
  function each(selector, run) { Array.prototype.forEach.call(document.querySelectorAll(selector), run); }
  function tileOf(id) { return document.querySelector('.tile[data-id="' + id + '"]'); }

  function show(id) {
    var tile = tileOf(id);
    if (!tile) { return; }
    var on = Object.prototype.hasOwnProperty.call(marks, id);
    tile.classList.toggle('wrong', on);
    var flag = tile.querySelector('.flag'), note = tile.querySelector('.note');
    flag.setAttribute('aria-pressed', on ? 'true' : 'false');
    note.hidden = !on;
    if (on && note.value !== marks[id]) { note.value = marks[id]; }
  }
  function report() {
    var lines = [];
    each('.tile.wrong', function (tile) {
      var id = tile.getAttribute('data-id');
      var scene = tile.closest('.scene');
      var material = tile.getAttribute('data-material');
      var text = '- ' + scene.id + ' / ' + material + ' (' + scene.querySelector('h3').textContent + ')';
      if (marks[id]) { text += ': ' + marks[id]; }
      lines.push(text);
    });
    return lines.length ? 'Strand Style visual tests, pictures that look wrong:\n' + lines.join('\n') : '';
  }
  function summary() {
    var count = Object.keys(marks).filter(tileOf).length;
    var label = document.getElementById('count');
    label.textContent = count ? count + (count === 1 ? ' picture marked' : ' pictures marked') : 'Nothing marked';
    label.classList.toggle('some', count > 0);
    ['copy', 'show-report', 'clear'].forEach(function (id) { document.getElementById(id).disabled = !count; });
    each('.scene', function (scene) { scene.classList.toggle('has-wrong', !!scene.querySelector('.tile.wrong')); });
    each('.group', function (group) { group.classList.toggle('has-wrong', !!group.querySelector('.tile.wrong')); });
    var box = document.getElementById('report-text');
    if (!box.hidden) { box.value = report(); if (!count) { box.hidden = true; } }
  }
  Object.keys(marks).forEach(show);
  summary();

  document.addEventListener('click', function (event) {
    var flag = event.target.closest('.flag');
    if (flag) {
      var id = flag.getAttribute('data-id');
      if (Object.prototype.hasOwnProperty.call(marks, id)) { delete marks[id]; } else { marks[id] = ''; }
      keep(); show(id); summary();
      if (Object.prototype.hasOwnProperty.call(marks, id)) { tileOf(id).querySelector('.note').focus(); }
      return;
    }
    var chip = event.target.closest('.chip[data-material]');
    if (chip) {
      var material = chip.getAttribute('data-material');
      if (material) { document.body.setAttribute('data-material', material); } else { document.body.removeAttribute('data-material'); }
      each('.chip[data-material]', function (other) { other.setAttribute('aria-pressed', other === chip ? 'true' : 'false'); });
      return;
    }
    var shot = event.target.closest('.shot');
    if (shot) { open(shot); }
  });
  document.addEventListener('input', function (event) {
    if (event.target.classList.contains('note')) {
      marks[event.target.getAttribute('data-id')] = event.target.value;
      keep(); summary();
    }
  });
  document.getElementById('only-marked').addEventListener('click', function () {
    var on = this.getAttribute('aria-pressed') !== 'true';
    this.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (on) { document.body.setAttribute('data-only-marked', ''); } else { document.body.removeAttribute('data-only-marked'); }
  });
  document.getElementById('clear').addEventListener('click', function () {
    var ids = Object.keys(marks);
    marks = {}; keep();
    ids.forEach(function (id) { var tile = tileOf(id); if (tile) { tile.querySelector('.note').value = ''; } show(id); });
    summary();
    document.getElementById('said').textContent = 'Marks cleared.';
  });
  function reveal() {
    var box = document.getElementById('report-text');
    box.hidden = false; box.value = report(); box.focus(); box.select();
  }
  document.getElementById('show-report').addEventListener('click', reveal);
  document.getElementById('copy').addEventListener('click', function () {
    var said = document.getElementById('said'), text = report();
    function fallback() { reveal(); said.textContent = 'Copying is not allowed here: the report is selected below, copy it from there.'; }
    try {
      navigator.clipboard.writeText(text).then(function () { said.textContent = 'Report copied. Paste it in the chat.'; }, fallback);
    } catch (error) { fallback(); }
  });

  // a scene's sheet of pictures is fetched when the scene comes near the screen
  function load(scene) {
    if (!scene.style.getPropertyValue('--pictures')) {
      scene.style.setProperty('--pictures', 'url("' + scene.getAttribute('data-sheet') + '")');
    }
  }
  if ('IntersectionObserver' in window) {
    var watch = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) { if (entry.isIntersecting) { load(entry.target); watch.unobserve(entry.target); } });
    }, { rootMargin: '900px 0px' });
    each('.scene', function (scene) { watch.observe(scene); });
  } else {
    each('.scene', load);
  }

  // the enlarged picture
  var light = document.getElementById('viewer'), current = null, opener = null;
  function visibleShots() {
    return Array.prototype.filter.call(document.querySelectorAll('.shot'), function (shot) { return shot.offsetParent !== null; });
  }
  function open(shot) {
    if (light.hidden) { opener = shot; }
    current = shot;
    var tile = shot.closest('.tile'), scene = shot.closest('.scene');
    var small = shot.querySelector('.pic'), big = document.getElementById('viewer-pic'), real = !!shot.closest('.app');
    load(scene);
    ['--col', '--row'].forEach(function (name) { big.style.setProperty(name, small.style.getPropertyValue(name)); });
    big.style.setProperty('--pictures', scene.style.getPropertyValue('--pictures'));
    big.style.setProperty('--ratio', real ? '1' : '21 / 13');
    big.style.setProperty('--number', real ? '1' : '1.615');
    big.setAttribute('aria-label', small.getAttribute('aria-label'));
    document.getElementById('viewer-name').textContent = scene.querySelector('h3').textContent + ' · ' + tile.querySelector('.name').textContent;
    light.hidden = false;
    document.getElementById('close').focus();
  }
  function step(by) {
    var shots = visibleShots(), at = shots.indexOf(current);
    if (shots.length) { open(shots[(at + by + shots.length) % shots.length]); }
  }
  function close() {
    light.hidden = true;
    if (opener) { opener.focus(); }
  }
  document.getElementById('prev').addEventListener('click', function () { step(-1); });
  document.getElementById('next').addEventListener('click', function () { step(1); });
  document.getElementById('close').addEventListener('click', close);
  light.addEventListener('click', function (event) { if (event.target === light || event.target.classList.contains('stage')) { close(); } });
  document.addEventListener('keydown', function (event) {
    if (light.hidden) { return; }
    if (event.key === 'Escape') { close(); }
    if (event.key === 'ArrowLeft') { step(-1); }
    if (event.key === 'ArrowRight') { step(1); }
  });
})();
</script>
</body>
</html>
'''


def main(argv):
    if not argv or argv[0].startswith('-'):
        print(__doc__)
        return 2
    out = Path(argv[0])
    checks = argv[argv.index('--checks') + 1] if '--checks' in argv else 'run tests/test_strand_texture_scenes.py'
    with_app = '--no-app' not in argv
    (out / 'img').mkdir(parents=True, exist_ok=True)
    count = paint_scenes(out / 'img')
    if with_app:
        count += paint_app(out / 'img')
    (out / 'index.html').write_text(page(checks, with_app), encoding='utf-8')
    print(f"{count} pictures and index.html in {out}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
