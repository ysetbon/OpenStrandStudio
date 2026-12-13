"""Advanced Export: batch PNG, native SVG and multi-page PDF (src/export).

What is checked:

* the pictures are drawn by the app's own drawing code at their own size,
  with nothing of the editor in them, and equal the canvas's drawing;
* shared bounds keep every frame of a sequence on one transform;
* the SVG is real vector geometry (paths, clip paths, no embedded
  screenshot) and an independent renderer (librsvg, when installed) draws
  it like the PNG, over light and dark backgrounds and zoomed in;
* the PDF has the pages, size, order, captions (Hebrew too) asked for, and
  keeps the artwork as vector paths;
* file names, overwriting, cancelling, presets;
* exporting leaves the window as it was: tabs, selection, undo history,
  saved state, zoom and pan, and the project files.
"""
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

SAMPLES = ROOT / "src" / "samples"
PLAIT = SAMPLES / "plait.json"
BRIDGE = SAMPLES / "bridge.json"
KAGOME = SAMPLES / "kagome_weave.json"
ERASED = ROOT / "tests" / "shadow_scenes" / "mask_with_erased_crossing.json"
HIDDEN = ROOT / "tests" / "shadow_scenes" / "erased_mask" / "mask_hidden.json"
TEXTURED = ROOT / "tests" / "levels" / "duplicate_samples" / "23_styled_layers.json"
SVG_NS = "{http://www.w3.org/2000/svg}"
RSVG = shutil.which("rsvg-convert")


@pytest.fixture(scope="module", autouse=True)
def own_settings_folder(tmp_path_factory):
    """The app's settings folder is this file's own while its tests run (the
    canvas and the dialog read it), and the environment is as it was after."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("APPDATA", str(tmp_path_factory.mktemp("export_appdata")))
        yield


@pytest.fixture(scope="module")
def app():
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def np_image(image):
    """A QImage (or a PNG path) as an RGBA float array."""
    import numpy as np
    from PyQt5.QtGui import QImage
    if not isinstance(image, QImage):
        image = QImage(str(image))
    image = image.convertToFormat(QImage.Format_RGBA8888)
    bits = image.constBits()
    bits.setsize(image.byteCount())
    return np.frombuffer(bits, np.uint8).reshape(image.height(), image.width(), 4).astype(float)


def over(rgba, background):
    alpha = rgba[..., 3:4] / 255.0
    return rgba[..., :3] * alpha + background * (1 - alpha)


def load(item_path, options=None, **changes):
    from export.export_scene import ExportContext, items_from_files
    from export.export_settings import ExportSettings
    options = options or ExportSettings(**changes)
    item = items_from_files([str(item_path)])[0]
    assert item.ok, item.error
    context = ExportContext()
    return context, context.load(item, options), options


def geometry_of(scene, options):
    from export.export_bounds import artwork_bounds, pixel_geometry, world_rect_for
    return pixel_geometry(options, world_rect_for(options, own_bounds=artwork_bounds(scene, options)))


def project_data(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data


def plain_strand_project(arrow=False, far=False, translucent=False, hidden=False):
    """A small project made of plait's first strand (a plain Strand), and,
    when asked, a second one far to the right: the shared-bounds and option
    tests need designs whose geometry they know."""
    data = project_data(PLAIT)
    state = data["states"][-1]["data"] if "states" in data else data
    first = copy.deepcopy(next(s for s in state["strands"] if s["type"] == "Strand"))
    first.update(index=0, knot_connections={}, closed_connections=[False, False] if isinstance(
        first.get("closed_connections"), list) else first.get("closed_connections"))
    first["full_arrow_visible"] = arrow
    first["is_hidden"] = hidden
    if translucent:
        first["color"] = dict(first["color"], a=128)
    strands = [first]
    if far:
        second = copy.deepcopy(first)

        def shift(value):
            if isinstance(value, dict):
                if set(value) >= {"x", "y"} and isinstance(value["x"], (int, float)):
                    return dict(value, x=value["x"] + 900)
                return {k: shift(v) for k, v in value.items()}
            if isinstance(value, list):
                return [shift(v) for v in value]
            return value
        second = shift(second)
        second.update(index=1, layer_name="2_1", set_number=2, full_arrow_visible=False, is_hidden=False)
        strands.append(second)
    return {"strands": strands, "groups": {}, "selected_strand_name": None, "locked_layers": [],
            "lock_mode": False, "shadow_enabled": True, "show_control_points": False, "shadow_overrides": {}}


def write_project(folder, name, data):
    path = Path(folder) / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# ------------------------------------------------------------- file names
def test_natural_sort():
    from export.export_scene import natural_sorted
    names = ["Step_10.json", "Step_2.json", "step_1.json", "Step_1b.json"]
    assert [os.path.basename(p) for p in natural_sorted(names)] == \
        ["step_1.json", "Step_1b.json", "Step_2.json", "Step_10.json"]


def test_filename_templates_and_safe_names():
    from export.filenames import expand_template, safe_name, unique_names
    assert expand_template("Square_Knot_{index:03d}", index=1) == "Square_Knot_001"
    assert expand_template("{project}-{tab}-{width}x{height}", project="a", tab="b", width=10, height=20) \
        == "a-b-10x20"
    assert expand_template("{unknown}_{index}", index=7) == "{unknown}_7"
    assert expand_template("{{literal}}") == "{literal}"
    assert expand_template('bad:<>|?*"name/\\x', index=1) == "bad_______name__x"
    assert safe_name("CON") == "_CON" and safe_name("name. ") == "name"
    assert unique_names(["a", "A", "a", "b"]) == ["a", "A_2", "a_3", "b"]


def test_overwrite_never_silent(tmp_path):
    from export.filenames import resolve_target
    existing = tmp_path / "x.png"
    existing.write_bytes(b"old")
    fresh = tmp_path / "new.png"
    assert resolve_target(str(fresh), "ask")[0] == str(fresh)
    assert resolve_target(str(existing), "skip")[0] is None
    assert resolve_target(str(existing), "rename")[0] == str(tmp_path / "x_2.png")
    assert resolve_target(str(existing), "replace")[0] == str(existing)
    # "ask" with nobody to ask skips: never overwrites
    assert resolve_target(str(existing), "ask", None)[0] is None
    assert resolve_target(str(existing), "ask", lambda p: "replace_all")[1] == "replace"
    assert resolve_target(str(existing), "ask", lambda p: "cancel")[2] is True


# ---------------------------------------------------------------- sources
def test_sources_report_broken_files(app, tmp_path):
    from export.export_scene import items_from_files, json_files_in
    from tab_session_file import build_session
    (tmp_path / "Step_10.json").write_text(PLAIT.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "Step_2.json").write_text(BRIDGE.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "empty.json").write_text("", encoding="utf-8")
    (tmp_path / "broken.json").write_text("{nope", encoding="utf-8")
    (tmp_path / "other.json").write_text('{"hello": 1}', encoding="utf-8")
    session = build_session([("first", project_data(PLAIT)), ("second", project_data(BRIDGE))])
    (tmp_path / "Step_3_session.json").write_text(json.dumps(session), encoding="utf-8")
    items = items_from_files(json_files_in(str(tmp_path)))
    titles = [i.title for i in items]
    assert titles == ["broken", "empty", "other", "Step_2", "Step_3_session - first",
                      "Step_3_session - second", "Step_10"]
    errors = {i.title: i.error for i in items if not i.ok}
    assert set(errors) == {"broken", "empty", "other"}
    assert all(errors.values())


# -------------------------------------------------------------------- PNG
def test_png_exact_size_transparent_and_dpi(app):
    from export.export_bounds import pixel_geometry, world_rect_for, artwork_bounds
    from export.export_settings import ExportSettings
    from export.png_exporter import render_image
    context, scene, options = load(PLAIT, scale=2.0, write_dpi=True, dpi=300)
    bounds = artwork_bounds(scene, options)
    geometry = pixel_geometry(options, world_rect_for(options, own_bounds=bounds))
    image = render_image(scene, options, geometry)
    import math
    assert image.width() == math.ceil((bounds.width() + 2 * options.padding) * 2 - 1e-6)
    assert image.height() == math.ceil((bounds.height() + 2 * options.padding) * 2 - 1e-6)
    pixels = np_image(image)
    assert pixels[0, 0, 3] == 0 and pixels[-1, -1, 3] == 0, "the background is not transparent"
    assert pixels[..., 3].max() == 255
    assert round(image.dotsPerMeterX() * 0.0254) == 300
    custom = ExportSettings(size_mode="custom", custom_width=640, custom_height=480, keep_aspect=True)
    image = render_image(scene, custom, pixel_geometry(custom, world_rect_for(custom, own_bounds=bounds)))
    assert (image.width(), image.height()) == (640, 480)
    white = ExportSettings(background="white", scale=1.0)
    image = render_image(scene, white, geometry_of(scene, white))
    assert tuple(np_image(image)[0, 0]) == (255, 255, 255, 255)
    context.close()


def test_png_equals_the_canvas_drawing_without_editor_overlays(app):
    """The export of a design equals the app canvas's own drawing of it
    (strand.draw in one paint pass, like Save as Image), and selecting a
    strand or showing control points in the editor does not reach it."""
    from PyQt5.QtGui import QImage, QPainter
    from PyQt5.QtCore import Qt
    from export.png_exporter import render_image
    from render_utils import RenderUtils
    from strand_style import paint_pass
    context, scene, options = load(KAGOME, scale=1.0)
    geometry = geometry_of(scene, options)
    exported = np_image(render_image(scene, options, geometry))
    canvas = scene.canvas
    image = QImage(geometry.width, geometry.height, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    RenderUtils.setup_painter(painter, enable_high_quality=True)
    painter.setTransform(geometry.transform())
    with paint_pass():
        for strand in canvas.strands:
            strand.draw(painter, skip_painter_setup=True)
    painter.end()
    assert abs(exported - np_image(image)).max() == 0
    context.close()


def test_no_editor_overlays_from_the_saved_editor_state(app, tmp_path):
    """A project saved with a strand selected and its control points shown
    exports exactly like one saved without."""
    from export.png_exporter import render_image
    data = project_data(BRIDGE)
    state = data["states"][-1]["data"] if "states" in data else data
    edited = copy.deepcopy(state)
    edited["selected_strand_name"] = edited["strands"][0]["layer_name"]
    edited["show_control_points"] = True
    plain = write_project(tmp_path, "plain.json", state)
    selected = write_project(tmp_path, "selected.json", edited)
    images = []
    for path in (plain, selected):
        context, scene, options = load(path, scale=1.0)
        assert scene.canvas.selected_strand is None and not scene.canvas.show_control_points
        images.append(np_image(render_image(scene, options, geometry_of(scene, options))))
        context.close()
    assert images[0].shape == images[1].shape and abs(images[0] - images[1]).max() == 0


def test_png_too_large_is_refused_before_allocating(app):
    from export.export_bounds import image_size_problem, pixel_geometry, world_rect_for, artwork_bounds
    from export.png_exporter import ImageTooLarge, render_image
    from export.export_settings import ExportSettings
    assert image_size_problem(40000, 10) == "too_large_side"
    assert image_size_problem(30000, 30000) is not None
    context, scene, options = load(BRIDGE)
    huge = ExportSettings(scale=32.0)
    geometry = pixel_geometry(huge, world_rect_for(huge, own_bounds=artwork_bounds(scene, huge)))
    with pytest.raises(ImageTooLarge):
        render_image(scene, huge, geometry)
    context.close()


def test_options_shadows_arrows_hidden(app, tmp_path):
    from export.export_bounds import artwork_bounds
    from export.export_settings import ExportSettings
    from export.png_exporter import render_image
    from export.export_scene import ExportContext, items_from_files
    # a hidden strand with a full arrow: the canvas draws the arrow in its place
    arrow = write_project(tmp_path, "arrow.json", plain_strand_project(arrow=True, hidden=True))
    plain = write_project(tmp_path, "plain.json", plain_strand_project())
    hidden = write_project(tmp_path, "hidden.json", plain_strand_project(hidden=True))
    context = ExportContext()
    arrow_scene = context.load(items_from_files([str(arrow)])[0], ExportSettings())
    from openstrand.render import arrow_heads
    heads = arrow_heads(arrow_scene.canvas)
    with_arrow = artwork_bounds(arrow_scene, ExportSettings())
    assert not artwork_bounds(context.load(items_from_files([str(plain)])[0], ExportSettings()),
                              ExportSettings()).isNull()
    no_arrows = ExportSettings(include_arrows=False)
    arrow_off = artwork_bounds(context.load(items_from_files([str(arrow)])[0], no_arrows), no_arrows)
    assert not with_arrow.isNull() and arrow_off.isNull(), (with_arrow, arrow_off)
    # the arrow head reaches past the strand's end: the bounds hold it
    # (arrow_heads grows the end and the tip by half the head's width and 4)
    reach = float(arrow_scene.canvas.arrow_head_width) / 2 + 4
    assert not heads.isNull() and with_arrow.contains(heads.adjusted(reach, reach, -reach, -reach)), \
        (heads, with_arrow)
    # hidden layers: not drawn, unless asked for
    shown = ExportSettings(include_hidden=True)
    assert artwork_bounds(context.load(items_from_files([str(hidden)])[0], ExportSettings()),
                          ExportSettings()).isNull()
    assert not artwork_bounds(context.load(items_from_files([str(hidden)])[0], shown), shown).isNull()
    # shadows off draws less (KAGOME has shadows)
    on = ExportSettings(scale=1.0, area="custom", custom_rect=(400, 200, 800, 800))
    off = ExportSettings(scale=1.0, area="custom", custom_rect=(400, 200, 800, 800), include_shadows=False)
    item = items_from_files([str(KAGOME)])[0]
    pictures = []
    for options in (on, off):
        scene = context.load(item, options)  # (a scene lasts until the next load)
        pictures.append(np_image(render_image(scene, options, geometry_of(scene, options))))
    a, b = pictures
    assert a[..., 3].max() == 255 and a.shape == b.shape
    # without shadows: less dark ink, nothing new
    assert abs(a - b).max() > 0 and (b[..., 3] <= a[..., 3] + 1).all()
    context.close()


def test_shared_bounds_keep_a_still_point_still(app, tmp_path):
    """Two frames: the second adds a strand far to the right. With shared
    bounds both pictures have one size and one transform, and the strand the
    frames share is the same pixels in both."""
    from export.batch_exporter import ExportJob
    from export.export_scene import ExportContext, items_from_files
    from export.export_settings import ExportSettings
    first = write_project(tmp_path, "Frame_1.json", plain_strand_project())
    second = write_project(tmp_path, "Frame_2.json", plain_strand_project(far=True))
    out = tmp_path / "out"
    options = ExportSettings(format="png", area="shared", scale=1.0, output_folder=str(out),
                             filename_template="frame_{index:03d}")
    summary = ExportJob(items_from_files([str(first), str(second)]), options, ExportContext()).run_blocking()
    assert [os.path.basename(p) for p in summary.written] == ["frame_001.png", "frame_002.png"]
    a, b = (np_image(p) for p in summary.written)
    assert a.shape == b.shape
    # the left part (the shared strand, well away from the far one) is identical
    width = a.shape[1] // 3
    assert abs(a[:, :width] - b[:, :width]).max() == 0
    assert abs(a[:, -width:] - b[:, -width:]).max() > 0, "the far strand is missing from the second frame"

    individual = ExportSettings(format="png", area="artwork", scale=1.0, output_folder=str(tmp_path / "own"))
    summary = ExportJob(items_from_files([str(first), str(second)]), individual, ExportContext()).run_blocking()
    a, b = (np_image(p) for p in summary.written)
    assert a.shape != b.shape


# -------------------------------------------------------------------- SVG
def build(path, **changes):
    from export.svg_exporter import build_svg
    context, scene, options = load(path, **changes)
    geometry = geometry_of(scene, options)
    document, warnings = build_svg(scene, options, geometry, title='A & <B> "q"')
    from export.png_exporter import render_image
    image = render_image(scene, options, geometry)
    context.close()
    return document, warnings, image, geometry


def test_svg_is_vector_and_well_formed(app):
    document, warnings, _image, geometry = build(KAGOME)
    root = ET.fromstring(document.encode("utf-8"))
    assert root.tag == SVG_NS + "svg"
    assert root.get("viewBox") == "0 0 %d %d" % (geometry.width, geometry.height)
    assert root.find(SVG_NS + "title").text == 'A & <B> "q"'
    paths = root.findall(".//" + SVG_NS + "path")
    assert len(paths) > 100
    assert not root.findall(".//" + SVG_NS + "image"), "a bitmap was embedded"
    assert "data:image" not in document
    curved, _w, _i, _g = build(SAMPLES / "curved_weave_6x6.json")
    curves = [p for p in ET.fromstring(curved.encode("utf-8")).iter(SVG_NS + "path") if "C" in p.get("d", "")]
    assert len(curves) > 20, "the curves were flattened"
    groups = [g.get("id") for g in root.iter(SVG_NS + "g") if g.get("id")]
    assert len(groups) == len(set(groups)), "duplicate ids"
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    assert all(__import__("re").match(r"^[A-Za-z_][A-Za-z0-9_.-]*$", i) for i in ids)
    assert any(i.startswith("strand_") for i in groups) and any(i.startswith("mask_") for i in groups)
    assert root.findall(".//" + SVG_NS + "clipPath"), "the masks' clips are missing"
    strand = next(g for g in root.iter(SVG_NS + "g") if (g.get("id") or "").startswith("strand_"))
    assert strand.get("data-layer-name")
    assert root.find(".//*[@id='centerlines']") is not None


def test_svg_compatible_mode_is_plain_filled_paths(app):
    document, warnings, _image, _geometry = build(PLAIT, svg_mode="compatible")
    root = ET.fromstring(document.encode("utf-8"))
    for path in root.iter(SVG_NS + "path"):
        assert path.get("stroke") is None, "a stroke was left in the compatible SVG"
    assert root.find(".//*[@id='centerlines']") is None


def rsvg(document, tmp_path, name, zoom=1.0):
    svg = tmp_path / (name + ".svg")
    svg.write_text(document, encoding="utf-8")
    png = tmp_path / (name + ".png")
    subprocess.run([RSVG, "-z", str(zoom), str(svg), "-o", str(png)], check=True, capture_output=True)
    return np_image(png)


SCENES = [PLAIT, BRIDGE, KAGOME, SAMPLES / "twisted_pairs.json", SAMPLES / "thick_and_thin.json",
          SAMPLES / "curved_weave_6x6.json", ERASED, HIDDEN, TEXTURED,
          ROOT / "tests" / "mask_piece" / "neighbour_translucent.json",
          ROOT / "tests" / "mask_piece" / "third_strand_between.json",
          ROOT / "tests" / "mask_tools" / "tight_figure_eight.json"]


@pytest.mark.skipif(RSVG is None, reason="librsvg (rsvg-convert) is not installed")
@pytest.mark.parametrize("path", SCENES, ids=lambda p: p.stem)
@pytest.mark.parametrize("mode", ["editable", "compatible"])
def test_svg_renders_like_the_png(app, tmp_path, path, mode):
    """librsvg draws the SVG like the app draws the PNG: crossings, erased
    mask parts, shadows and translucency, over white and over black."""
    document, _warnings, image, _geometry = build(path, scale=1.0, svg_mode=mode)
    png = np_image(image)
    drawn = rsvg(document, tmp_path, path.stem)
    assert drawn.shape == png.shape
    for background in (255.0, 0.0):
        difference = abs(over(png, background) - over(drawn, background)).max(axis=2)
        assert difference.mean() < 0.6, (path.stem, mode, background, difference.mean())
        assert (difference > 64).mean() < 0.004, (path.stem, mode, background)


@pytest.mark.skipif(RSVG is None, reason="librsvg (rsvg-convert) is not installed")
def test_svg_crossings_hold_at_high_zoom(app, tmp_path):
    document, _w, _image, _g = build(KAGOME, scale=1.0)
    _document, _w2, big, _g2 = build(KAGOME, scale=4.0)
    drawn = rsvg(document, tmp_path, "kagome4", zoom=4.0)
    png = np_image(big)
    h, w = min(png.shape[0], drawn.shape[0]), min(png.shape[1], drawn.shape[1])
    difference = abs(over(png[:h, :w], 255.0) - over(drawn[:h, :w], 255.0)).max(axis=2)
    assert difference.mean() < 0.6
    assert (difference > 64).mean() < 0.004


def test_svg_path_data_keeps_cubics():
    from PyQt5.QtCore import QPointF
    from PyQt5.QtGui import QPainterPath, QTransform
    from export.svg_exporter import path_data
    path = QPainterPath(QPointF(0, 0))
    path.cubicTo(QPointF(10, 0), QPointF(20, 10), QPointF(20, 20))
    path.quadTo(QPointF(20, 30), QPointF(10, 30))
    path.lineTo(QPointF(0, 0))
    data = path_data(path, QTransform().translate(5, 5))
    assert data.startswith("M5 5C15 5 25 15 25 25C")
    assert data.endswith("Z")
    assert data.count("C") == 2 and "L" in data


# -------------------------------------------------------------------- PDF
HEBREW = "שלב ראשון: מעבירים את החוט"
MIXED = "שלב 2: pass the cord over"


def export_pdf(tmp_path, items, **changes):
    from export.batch_exporter import ExportJob
    from export.export_scene import ExportContext
    from export.export_settings import ExportSettings
    options = ExportSettings(format="pdf", output_folder=str(tmp_path), filename_template="book", **changes)
    options.captions = {items[0].key: HEBREW, items[1].key: MIXED} if len(items) > 1 else {}
    summary = ExportJob(items, options, ExportContext()).run_blocking()
    assert not summary.errors, summary.errors
    return summary.written[0], options


def pdf_items():
    from export.export_scene import items_from_files
    return items_from_files([str(p) for p in (PLAIT, BRIDGE, KAGOME, SAMPLES / "twisted_pairs.json",
                                              SAMPLES / "thick_and_thin.json")])


def test_pdf_pages_size_order_and_captions(app, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    items = pdf_items()
    path, options = export_pdf(tmp_path, items, rows=2, columns=2, area="shared", title="Square Knot",
                               subtitle="Tutorial", author="Y. Setbon", page_numbers=True)
    reader = pypdf.PdfReader(path)
    assert len(reader.pages) == 2
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - 595.3) < 1.5 and abs(float(box.height) - 841.9) < 1.5
    import re
    text = re.sub(r"\s+", " ", " ".join(page.extract_text() for page in reader.pages))
    titles = [i.title for i in items]
    positions = [text.find("%d. %s" % (n + 3, t)) for n, t in enumerate(titles[2:])]
    assert all(p >= 0 for p in positions) and positions == sorted(positions), text
    assert "Square Knot" in text and "1 / 2" in text and "2 / 2" in text
    assert "pass the cord over" in text
    # Hebrew is real text in the PDF, in logical order once extracted
    assert any(word in text for word in ("שלב", "בלש")), text


def test_pdf_vector_has_paths_and_no_pictures(app, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    items = pdf_items()[:2]
    path, _ = export_pdf(tmp_path, items, rows=1, columns=2)
    page = pypdf.PdfReader(path).pages[0]
    assert not list(page.images), "the vector PDF holds pictures"
    content = page.get_contents().get_data()
    assert b" c\n" in content or b" c " in content, "no Bezier curves in the page"
    raster_folder = tmp_path / "raster"
    raster_folder.mkdir()
    path, _ = export_pdf(raster_folder, items, rows=1, columns=2, pdf_mode="raster", raster_dpi=150)
    assert len(list(pypdf.PdfReader(path).pages[0].images)) == 2


def test_pdf_layout_respects_margins_and_captions(app):
    from export.export_settings import ExportSettings
    from export.pdf_exporter import layout_page
    items = pdf_items()
    options = ExportSettings(format="pdf", rows=3, columns=2, margin_mm=12, spacing_h_mm=6, spacing_v_mm=9,
                             title="T", footer_text="F", step_numbers=True)
    options.captions = {items[1].key: "word " * 200}
    page = layout_page(options, 1, 1, list(range(len(items))), items, 0, 1.0)
    w, h = page.size_mm.width(), page.size_mm.height()
    for cell in page.cells:
        assert cell.cell.left() >= 12 - 1e-6 and cell.cell.right() <= w - 12 + 1e-6
        assert cell.cell.top() >= page.title_rect.bottom() and cell.cell.bottom() <= page.footer_rect.top() <= h - 12
        assert cell.art.bottom() <= cell.caption_rect.top() + 1e-6
        assert cell.caption_rect.bottom() <= cell.cell.bottom() + 1e-6
    for a in page.cells:
        for b in page.cells:
            if a is not b:
                assert not a.cell.intersects(b.cell)
    assert ("caption_too_long", 2) in page.warnings
    assert page.cells[0].caption.startswith("1. ")


def test_pdf_landscape_letter_and_custom(app):
    from export.export_settings import ExportSettings
    assert ExportSettings(paper="letter", landscape=True).paper_size_mm() == (279.4, 215.9)
    assert ExportSettings(paper="custom", custom_paper_width=4, custom_paper_height=6,
                          custom_paper_unit="in").paper_size_mm() == (4 * 25.4, 6 * 25.4)


# ------------------------------------------------------------------ jobs
def test_batch_numbering_skips_broken_files_and_cancel_cleans_up(app, tmp_path):
    from export.batch_exporter import ExportJob
    from export.export_scene import ExportContext, items_from_files
    from export.export_settings import ExportSettings
    (tmp_path / "a_bad.json").write_text("{", encoding="utf-8")
    items = items_from_files([str(tmp_path / "a_bad.json"), str(PLAIT), str(BRIDGE)])
    out = tmp_path / "png"
    options = ExportSettings(format="png", scale=1.0, output_folder=str(out), filename_template="Knot_{index:03d}")
    summary = ExportJob(items, options, ExportContext()).run_blocking()
    assert [os.path.basename(p) for p in summary.written] == ["Knot_001.png", "Knot_002.png"]
    assert summary.errors and summary.errors[0][0] == "a_bad"
    # again: "ask" with nobody to ask skips the existing files
    summary = ExportJob(items, options, ExportContext()).run_blocking()
    assert not summary.written and len(summary.skipped) == 2
    # cancelled PDF: no PDF and no temporary file left
    pdf = ExportSettings(format="pdf", output_folder=str(tmp_path / "pdf"), filename_template="book")
    job = ExportJob(items, pdf, ExportContext())
    job.progress.connect(lambda done, total, title: job.cancel())
    summary = job.run_blocking()
    assert summary.cancelled
    assert not list((tmp_path / "pdf").glob("*")), list((tmp_path / "pdf").glob("*"))


# --------------------------------------------------------------- settings
def test_settings_and_presets_keep_their_own_file(tmp_path):
    from export.export_settings import ExportSettings, SettingsStore, apply_preset, builtin_presets
    user_settings = tmp_path / "user_settings.txt"
    user_settings.write_text("Theme: dark\n", encoding="utf-8")
    store = SettingsStore(str(tmp_path / "export_settings.json"))
    store.last = ExportSettings(format="svg", scale=8.0)
    assert store.add_preset("Mine", ExportSettings(format="pdf", rows=3))
    assert store.rename_preset("Mine", "Book")
    again = SettingsStore(str(tmp_path / "export_settings.json"))
    assert again.last.format == "svg" and again.last.scale == 8.0
    assert list(again.presets) == ["Book"] and again.presets["Book"].rows == 3
    assert again.delete_preset("Book") and not SettingsStore(str(tmp_path / "export_settings.json")).presets
    assert user_settings.read_text(encoding="utf-8") == "Theme: dark\n"
    assert len(builtin_presets()) == 8
    applied = {key: apply_preset(ExportSettings(), changes) for key, changes in builtin_presets()}
    four = applied["preset_pdf_a4_4"]
    assert (four.format, four.rows, four.columns, four.area) == ("pdf", 2, 2, "shared")
    printed = applied["preset_png_print_300"]
    assert (printed.format, printed.write_dpi, printed.dpi) == ("png", True, 300)
    assert applied["preset_svg_technical"].include_shadows is False
    assert applied["preset_animation_frames"].filename_template == "frame_{index:04d}"
    assert ExportSettings.from_dict({"scale": "x", "rows": 99, "format": "gif"}).rows == 12


def test_every_language_has_the_dialog_texts():
    from export_translations import EXPORT_TRANSLATIONS, export_text
    from translations import translations
    english = set(EXPORT_TRANSLATIONS["en"])
    for language in translations:
        assert language in EXPORT_TRANSLATIONS, language
        missing = {"previous", "next", "dpi", "rect_x", "rect_y", "png_options", "svg_options", "pdf_options",
                   "paper_a4", "paper_a3", "paper_letter", "unit_mm", "unit_in", "dimensions_px",
                   "dimensions_mm", "images"}
        assert english - set(EXPORT_TRANSLATIONS[language]) <= missing, (
            language, sorted(english - set(EXPORT_TRANSLATIONS[language]) - missing))
    assert export_text("he", "export") == "ייצוא"
    assert export_text("xx", "export") == "Export"


# ------------------------------------------------------------ the window
@pytest.fixture(scope="module")
def window(app, tmp_path_factory):
    import sound_manager
    tmp = tmp_path_factory.mktemp("export_window")
    # Everything changed here is registered first, so it is put back even if
    # the window cannot be built.
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("APPDATA", str(tmp / "appdata"))
        if sys.platform == "darwin":
            home = tmp / "home"
            (home / "Library" / "Application Support").mkdir(parents=True)
            patch.setenv("HOME", str(home))
        patch.setattr(sound_manager, "play", lambda cue: None)
        patch.chdir(ROOT / "src")
        from main_window import MainWindow
        w = MainWindow()
        patch.chdir(ROOT)
        states = tmp / "temp_states"
        states.mkdir()
        w.layer_panel.undo_redo_manager.temp_dir = str(states)
        w.resize(1400, 900)
        w.show()
        app.processEvents()
        try:
            yield w
        finally:
            w._confirm_close_with_dirty_tabs = lambda *a, **k: True
            w.close()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_export_leaves_the_window_as_it_was(app, window, tmp_path):
    """Export every open tab, with unsaved changes in one: afterwards the
    active tab, the selection, the undo history, the saved state of each
    tab, the zoom and pan and the project files are all unchanged."""
    from export.batch_exporter import ExportJob
    from export.export_scene import ExportContext, items_from_tabs
    from export.export_settings import ExportSettings
    tm = window.tab_manager
    copies = []
    for source in (PLAIT, BRIDGE):
        copy_path = tmp_path / source.name
        shutil.copy(source, copy_path)
        copies.append(copy_path)
    before_files = {p: digest(p) for p in copies}
    assert window.load_project_file(str(copies[0]))
    tm.new_tab()
    assert window.load_project_file(str(copies[1]))
    app.processEvents()
    # an unsaved change in the active tab: hide its first strand (saved to
    # the undo history, as every edit in the app is)
    canvas = window.canvas
    undo = window.layer_panel.undo_redo_manager
    canvas.strands[0].is_hidden = True
    undo.save_state()
    tm.mark_active_dirty()
    window.select_strand(1)
    app.processEvents()
    canvas.zoom_factor, canvas.pan_offset_x, canvas.pan_offset_y = 0.7, 33.0, -12.0
    state = dict(active=tm.active_tab_id, tabs=[(t.id, t.dirty, t.file_path) for t in tm.tabs],
                 selected=getattr(canvas.selected_strand, 'layer_name', None),
                 view=(canvas.zoom_factor, canvas.pan_offset_x, canvas.pan_offset_y),
                 undo=(undo.current_step, undo.max_step, undo.can_undo() if hasattr(undo, 'can_undo') else None),
                 strands=[s.layer_name for s in canvas.strands], hidden=canvas.strands[0].is_hidden,
                 mode=getattr(window, 'current_mode', None))
    items = items_from_tabs(tm)
    assert [i.title for i in items] == [tm.title_for(t) for t in tm.tabs]
    options = ExportSettings(format="png", area="shared", scale=1.0, output_folder=str(tmp_path / "out"))
    summary = ExportJob(items, options, ExportContext()).run_blocking()
    assert len(summary.written) == 2 and not summary.errors
    after = dict(active=tm.active_tab_id, tabs=[(t.id, t.dirty, t.file_path) for t in tm.tabs],
                 selected=getattr(canvas.selected_strand, 'layer_name', None),
                 view=(canvas.zoom_factor, canvas.pan_offset_x, canvas.pan_offset_y),
                 undo=(undo.current_step, undo.max_step, undo.can_undo() if hasattr(undo, 'can_undo') else None),
                 strands=[s.layer_name for s in canvas.strands], hidden=canvas.strands[0].is_hidden,
                 mode=getattr(window, 'current_mode', None))
    assert after == state
    assert {p: digest(p) for p in copies} == before_files
    # the export has the unsaved change (the hidden first strand), the file
    # on disk does not
    from export.export_scene import ExportContext as Context
    scene = Context().load(items[1], options)
    assert scene.canvas.strands[0].is_hidden is True
    _context, scene, _options = load(copies[1], scale=1.0)
    assert scene.canvas.strands[0].is_hidden is False


def test_image_button_gave_its_place_to_export(app, window):
    """The toolbar has Export where Image was; save_canvas_as_image itself
    stays for the agent's "save_image"."""
    assert not hasattr(window, "save_image_button")
    row = window._toolbar_row_widgets()
    assert row[row.index(window.load_button) + 1] is window.advanced_export_button
    assert callable(window.save_canvas_as_image)


def test_save_canvas_as_image_still_works(app, window, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QFileDialog
    from PyQt5.QtGui import QImage
    target = tmp_path / "canvas"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target), "")))
    window.save_canvas_as_image()
    image = QImage(str(target) + ".png")
    assert not image.isNull()
    assert image.width() == window.canvas.width() * 4 and image.height() == window.canvas.height() * 4


def test_button_shortcut_and_dialog(app, window, tmp_path, monkeypatch):
    """The toolbar button and Ctrl+Shift+E open the dialog; it shows a
    preview, mirrors for Hebrew, takes the dark theme, and exports."""
    import time
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QKeySequence
    from export.export_dialog import ExportDialog
    from export.export_settings import SettingsStore
    assert window.advanced_export_button.isVisible()
    assert window.advanced_export_shortcut.key() == QKeySequence("Ctrl+Shift+E")
    opened = []
    monkeypatch.setattr("export.export_manager.open_advanced_export", lambda w: opened.append(w))
    window.advanced_export_button.click()
    assert opened == [window]
    store = SettingsStore(str(tmp_path / "export_settings.json"))
    for language, theme in (("he", "dark"), ("en", "light")):
        dialog = ExportDialog(window, language, theme, store=store)
        dialog.show()
        dialog.set_files([str(PLAIT), str(BRIDGE)])
        dialog.folder_edit.setText(str(tmp_path / language))
        deadline = time.time() + 20
        while dialog.preview.image is None and time.time() < deadline:
            app.processEvents()
        assert dialog.preview.image is not None and not dialog.preview.image.isNull()
        assert (dialog.layoutDirection() == Qt.RightToLeft) == (language == "he")
        assert dialog.export_button.isEnabled(), dialog.message_label.text()
        assert dialog.start_export() is not None
        deadline = time.time() + 60
        while dialog.last_summary is None and time.time() < deadline:
            app.processEvents()
        assert dialog.last_summary is not None and len(dialog.last_summary.written) == 2
        dialog.reject()
        dialog.deleteLater()
    assert SettingsStore(str(tmp_path / "export_settings.json")).last.output_folder == str(tmp_path / "en")


# ------------------------------------------------------- review findings
def test_odd_file_names_and_histories_stay_one_items_problem(app, tmp_path):
    """A name with a superscript digit sorts as text; a history that is not
    a list, or whose current step is not a usable number, is that file's own
    error (or falls back to its last step) and never stops the others."""
    from export.export_scene import items_from_files, natural_sorted, project_state_of
    assert [os.path.basename(p) for p in natural_sorted(["Step_10.json", "\u00b2.json", "Step_2.json"])] \
        == ["Step_2.json", "Step_10.json", "\u00b2.json"]
    good = write_project(tmp_path, "good.json", plain_strand_project())
    (tmp_path / "bad_history.json").write_text('{"states": 42}', encoding="utf-8")
    history = project_data(PLAIT)
    assert "states" in history
    history["current_step"] = float("inf")  # what 1e400 reads as
    state, _settings = project_state_of(history)
    assert state is history["states"][-1]["data"]
    items = items_from_files([str(tmp_path / "bad_history.json"), str(good)])
    assert [(i.title, i.ok) for i in items] == [("bad_history", False), ("good", True)]


def test_collecting_tabs_does_not_touch_the_undo_history(app, window):
    """The canvas ahead of its history (a change no undo step holds yet):
    reading the tabs for the export adds no step and drops no redo step, and
    the change is in the exported design."""
    from export.export_scene import items_from_tabs, project_state_of
    assert window.load_project_file(str(BRIDGE))
    app.processEvents()
    undo = window.layer_panel.undo_redo_manager
    undo.save_state()
    undo.undo()                    # one redo step is waiting
    app.processEvents()
    canvas = window.canvas
    before = (undo.current_step, undo.max_step)
    assert before[0] < before[1]
    canvas.strands[0].is_hidden = not canvas.strands[0].is_hidden
    hidden = canvas.strands[0].is_hidden
    items = items_from_tabs(window.tab_manager)
    assert (undo.current_step, undo.max_step) == before
    active = next(i for i in items if i.tab_id == window.tab_manager.active_tab_id)
    state, settings = project_state_of(active.project)
    assert state["strands"][0]["is_hidden"] is hidden and settings is not None
    canvas.strands[0].is_hidden = not hidden


def test_settings_survive_bad_numbers_and_failed_saves(tmp_path, monkeypatch):
    from export import export_settings
    from export.export_settings import ExportSettings, SettingsStore
    loaded = ExportSettings.from_dict({"dpi": float("inf"), "scale": float("nan"), "rows": 3,
                                       "custom_rect": [0, 0, float("nan"), 5]})
    assert (loaded.dpi, loaded.scale, loaded.rows) == (300, 4.0, 3)
    assert loaded.custom_rect == ExportSettings().custom_rect
    # 4 x 6 in stays 4 x 6 in through a save and a reload
    inches = ExportSettings(paper="custom", custom_paper_width=4, custom_paper_height=6, custom_paper_unit="in")
    again = ExportSettings.from_dict(json.loads(json.dumps(inches.to_dict())))
    assert (again.custom_paper_width, again.custom_paper_height) == (4, 6)
    assert again.paper_size_mm() == (4 * 25.4, 6 * 25.4)
    # a save that fails leaves no temporary file and no half-made change
    store = SettingsStore(str(tmp_path / "export_settings.json"))
    assert store.add_preset("Book", ExportSettings(rows=3))

    def refuse(source, target):
        raise OSError("disk full")
    monkeypatch.setattr(export_settings.os, "replace", refuse)
    assert not store.rename_preset("Book", "Draft") and list(store.presets) == ["Book"]
    assert not store.add_preset("Other", ExportSettings()) and list(store.presets) == ["Book"]
    assert not store.delete_preset("Book") and list(store.presets) == ["Book"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["export_settings.json"]


def png_chunks(data):
    position, kinds = 8, []
    while position + 8 <= len(data):
        length = int.from_bytes(data[position:position + 4], "big")
        kinds.append(data[position + 4:position + 8])
        position += 12 + length
    return kinds


def test_png_holds_a_resolution_only_when_asked(app):
    from PyQt5.QtGui import QImage
    from export.png_exporter import encode_png, render_image
    context, scene, options = load(BRIDGE, scale=0.5)
    plain = encode_png(render_image(scene, options, geometry_of(scene, options)))
    assert b"pHYs" not in png_chunks(plain) and png_chunks(plain)[0] == b"IHDR" and png_chunks(plain)[-1] == b"IEND"
    assert not QImage.fromData(plain, "PNG").isNull()
    context, scene, options = load(BRIDGE, scale=0.5, write_dpi=True, dpi=300)
    with_dpi = encode_png(render_image(scene, options, geometry_of(scene, options)))
    assert b"pHYs" in png_chunks(with_dpi)
    assert round(QImage.fromData(with_dpi, "PNG").dotsPerMeterX() * 0.0254) == 300
    context.close()


def test_recorder_follows_qpainter(app):
    """drawPoint is a dot, a clip set while clipping is off replaces, and a
    square cap's reach counts beside a miter join's."""
    from PyQt5.QtCore import QPointF, QRectF, Qt
    from PyQt5.QtGui import QColor, QPainterPath, QPen
    from export.recording_painter import RecordingPainter, recorded_bounds, _pen_reach
    painter = RecordingPainter()
    pen = QPen(QColor("red"), 6)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.drawPoint(QPointF(50, 50))
    dot = recorded_bounds(painter.ops)
    assert abs(dot.width() - 6) < 0.01 and abs(dot.center().x() - 50) < 0.01
    first, second = QPainterPath(), QPainterPath()
    first.addRect(QRectF(0, 0, 10, 10))
    second.addRect(QRectF(100, 100, 10, 10))
    painter.setClipPath(first)
    painter.setClipping(False)
    painter.setClipPath(second, Qt.IntersectClip)
    painter.fillRect(QRectF(100, 100, 10, 10), QColor("blue"))
    assert len(painter.ops[-1].clips) == 1
    assert painter.ops[-1].device_bounds() == QRectF(100, 100, 10, 10)
    painter.end()
    square = QPen(QColor("black"), 10)
    square.setCapStyle(Qt.SquareCap)
    square.setJoinStyle(Qt.MiterJoin)
    square.setMiterLimit(1)
    assert _pen_reach(square) > 7.07


def test_grid_far_away_and_pdf_cells_alike(app):
    """A grid at a huge coordinate ends at once (no stalled loop); two PDF
    cells of one design, painted with one painter, are the same pixels."""
    import time
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QImage
    from export.export_renderer import GuardedPainter, draw_grid, paint_into
    from export.recording_painter import RecordingPainter
    context, scene, options = load(BRIDGE)
    recorder = RecordingPainter()
    started = time.time()
    draw_grid(recorder, scene.canvas, QRectF(2.0 ** 60, 0, 1024, 1024))
    draw_grid(recorder, scene.canvas, QRectF(0, 0, 1e9, 1e9))   # far too many lines: none drawn
    count = len(recorder.ops)
    draw_grid(recorder, scene.canvas, QRectF(0, 0, 280, 280))
    recorder.end()
    assert time.time() - started < 2 and count < 200 and len(recorder.ops) - count == 22
    world = geometry_of(scene, options).world_rect
    image = QImage(400, 200, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.white)
    painter = GuardedPainter(image)
    for left in (0, 200):
        paint_into(painter, scene, options, world, QRectF(left, 0, 200, 200))
    painter.end()
    pixels = np_image(image)
    assert abs(pixels[:, :200] - pixels[:, 200:]).max() == 0
    context.close()


def test_svg_bitmap_clip_illegal_characters_and_lost_pieces(app):
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QColor, QImage, QPainterPath
    from export.recording_painter import RecordingPainter
    from export.svg_exporter import SvgWriter, _same_coverage, build_svg, xml_text
    # a bitmap keeps its clip in the compatibility mode too
    recorder = RecordingPainter()
    clip = QPainterPath()
    clip.addRect(QRectF(0, 0, 10, 20))
    recorder.setClipPath(clip)
    bitmap = QImage(20, 20, QImage.Format_ARGB32)
    bitmap.fill(QColor("green"))
    recorder.drawImage(QRectF(0, 0, 20, 20), bitmap)
    recorder.end()
    writer = SvgWriter(20, 20, "compatible")
    op = recorder.ops[0]
    assert "clip-path" in writer.wrap_clips(op, "".join(writer.op_elements(op, "")))
    # a control character in a title never reaches the file
    assert xml_text("a\x1fb\tc\nd \u05e9") == "ab\tc\nd \u05e9"
    context, scene, options = load(BRIDGE)
    document, _warnings = build_svg(scene, options, geometry_of(scene, options), title="Knot\x1f <1>")
    assert ET.fromstring(document.encode("utf-8")).find(SVG_NS + "title").text == "Knot <1>"
    context.close()
    # a clipped result that lost a small separate piece is not accepted
    shape = QPainterPath()
    shape.setFillRule(Qt.WindingFill)
    shape.addRect(QRectF(0, 0, 100, 100))
    shape.addRect(QRectF(150, 40, 12, 12))
    everything = QPainterPath()
    everything.addRect(QRectF(-10, -10, 400, 400))

    class Clip:
        path = everything
    lost = QPainterPath()
    lost.addRect(QRectF(0, 0, 100, 100))
    assert _same_coverage(shape, [Clip], shape)
    assert not _same_coverage(shape, [Clip], lost)


def test_pdf_bad_logo_and_impossible_spacing(app, tmp_path):
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QImage, QPainter
    from export.export_settings import ExportSettings
    from export.pdf_exporter import Logo, layout_page
    broken = tmp_path / "logo.png"
    broken.write_bytes(b"not a picture")
    logo = Logo(str(broken))
    assert not logo.ok and logo.size().isEmpty()
    image = QImage(20, 20, QImage.Format_ARGB32)
    image.fill(Qt.white)
    painter = QPainter(image)
    logo.draw(painter, QRectF(0, 0, 20, 20))   # draws nothing, raises nothing
    painter.end()
    items = pdf_items()[:3]
    options = ExportSettings(format="pdf", rows=1, columns=3, margin_mm=15, spacing_h_mm=100)
    page = layout_page(options, 1, 1, [0, 1, 2], items, 0, 1.0)
    assert "cells_too_small" in page.warnings
    for cell in page.cells:
        assert cell.cell.left() >= 15 - 1e-6 and cell.cell.right() <= page.size_mm.width() - 15 + 1e-6
    assert not any(a.cell.intersects(b.cell) for a in page.cells for b in page.cells if a is not b)
    roomy = layout_page(ExportSettings(format="pdf", rows=1, columns=3, spacing_h_mm=10), 1, 1, [0, 1, 2], items, 0, 1.0)
    assert abs(roomy.cells[1].cell.left() - roomy.cells[0].cell.right() - 10) < 1e-6


def test_job_ends_when_the_folder_cannot_be_made_and_renames_apart(app, tmp_path):
    from export.batch_exporter import ExportJob
    from export.export_scene import ExportContext, items_from_files
    from export.export_settings import ExportSettings
    # the output "folder" is a file: the job ends at once and says why
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("x", encoding="utf-8")
    items = items_from_files([str(PLAIT)])
    summary = ExportJob(items, ExportSettings(output_folder=str(blocker)), ExportContext()).run_blocking(timeout=20)
    assert summary is not None and not summary.written and summary.errors
    # two designs of one name, "a.png" already there, policy Rename: two files
    for folder in ("one", "two"):
        (tmp_path / folder).mkdir()
        write_project(tmp_path / folder, "a.json", plain_strand_project(far=folder == "two"))
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.png").write_bytes(b"mine")
    items = items_from_files([str(tmp_path / "one" / "a.json"), str(tmp_path / "two" / "a.json")])
    options = ExportSettings(format="png", scale=1.0, output_folder=str(out), filename_template="{project}",
                             overwrite="rename")
    summary = ExportJob(items, options, ExportContext()).run_blocking()
    assert sorted(os.path.basename(p) for p in summary.written) == ["a_2.png", "a_3.png"]
    assert (out / "a.png").read_bytes() == b"mine"
    assert digest(out / "a_2.png") != digest(out / "a_3.png")


def test_dialog_matches_the_apps_dialogs(app, tmp_path):
    """Built from the app's own pieces: the End Style stylesheet and section
    frames, the segmented steppers, the blue tick boxes, colour swatches;
    and its list is rebuilt, and measured again, from the files' own paths."""
    import time
    from PyQt5.QtWidgets import QAbstractSpinBox, QFrame, QGroupBox, QPushButton
    from end_style_dialog import _dialog_stylesheet
    from export.export_dialog import ExportDialog
    from export.export_settings import SettingsStore
    from save_tabs_dialog import TickCheckBox
    odd = tmp_path / "knot#1.json"
    odd.write_text(json.dumps(plain_strand_project()), encoding="utf-8")
    for theme in ("dark", "light"):
        dialog = ExportDialog(None, "en", theme, store=SettingsStore(str(tmp_path / (theme + ".json"))))
        assert dialog.styleSheet().startswith(_dialog_stylesheet(theme))
        assert not dialog.findChildren(QGroupBox)
        assert len([f for f in dialog.findChildren(QFrame) if f.objectName() == "section"]) >= 7
        spins = dialog.findChildren(QAbstractSpinBox)
        assert spins and all(spin.property("segmented") for spin in spins)
        assert dialog.shadows_check.__class__ is TickCheckBox
        assert dialog.color_button.objectName() == dialog.text_color_button.objectName() == "colorSwatch"
        assert all(b.text() or b.objectName() == "colorSwatch" for b in dialog.findChildren(QPushButton))
        dialog.set_files([str(odd), str(PLAIT)])
        deadline = time.time() + 20
        while dialog.preview.image is None and time.time() < deadline:
            app.processEvents()
        assert dialog._bounds, "nothing was measured"
        dialog.item_list.setCurrentRow(0)
        dialog.item_list.item(0).setSelected(True)
        assert dialog.item_list.item(0).text() == "knot#1"
        dialog._remove_items()
        assert [i.title for i in dialog.items] == ["plait"]
        assert not dialog._bounds, "the old measurements were kept for the new list"
        dialog.reject()
        dialog.deleteLater()


def test_pdf_preview_of_an_artwork_sized_page_uses_the_measured_artwork(app, tmp_path):
    """An artwork-sized PDF page takes its shape from the PDF's first design
    (here the tall Plait). Previewing the second page first, before that
    design was measured, must still give the page its real shape, not the
    shape of the fallback rectangle."""
    import time
    from export.export_bounds import artwork_bounds, world_rect_for
    from export.export_dialog import ExportDialog
    from export.export_settings import ExportSettings, SettingsStore
    files = []
    for name, source in (("a_plait.json", PLAIT), ("b_bridge.json", BRIDGE), ("c_bridge.json", BRIDGE)):
        shutil.copy(source, tmp_path / name)
        files.append(str(tmp_path / name))
    store = SettingsStore(str(tmp_path / "export_settings.json"))
    store.last = ExportSettings(format="pdf", paper="artwork", area="artwork", source="files", rows=1, columns=2)
    dialog = ExportDialog(None, "en", "light", store=store)
    dialog.set_files(files)
    dialog._preview_index = 1   # the second page, before anything is drawn
    deadline = time.time() + 20
    while dialog.preview.image is None and time.time() < deadline:
        app.processEvents()
    image = dialog.preview.image
    context, scene, options = load(PLAIT, format="pdf", paper="artwork", area="artwork", rows=1, columns=2)
    world = world_rect_for(options, own_bounds=artwork_bounds(scene, options))
    context.close()
    width, height = options.paper_size_mm(world.width() / world.height())
    assert abs(image.height() / image.width() - height / width) < 0.02
    fallback = options.paper_size_mm(440 / 340)
    assert abs(height / width - fallback[1] / fallback[0]) > 0.3, "the test cannot tell the two apart"
    dialog.reject()
    dialog.deleteLater()


def test_pdf_text_never_takes_the_steps_room(app):
    """A title, header or footer of any length is cut to its share of the
    page (and reported), so every cell and caption stays between them; in a
    very low cell the artwork still has room above its caption."""
    from export.export_settings import ExportSettings
    from export.pdf_exporter import layout_page
    items = pdf_items()[:4]
    long = "a long line of words " * 400
    options = ExportSettings(format="pdf", rows=2, columns=2, title=long, subtitle=long, author=long,
                             header_text=long, footer_text=long)
    page = layout_page(options, 1, 1, [0, 1, 2, 3], items, 0, 1.0)
    assert "text_too_long" in page.warnings
    assert page.header_rect.bottom() <= page.title_rect.top() and page.title_rect.bottom() <= page.footer_rect.top()
    for cell in page.cells:
        assert cell.cell.top() >= page.title_rect.bottom() and cell.cell.bottom() <= page.footer_rect.top() + 1e-6
        assert cell.cell.height() > 20 and cell.art.height() > cell.cell.height() * 0.5 - 1e-6
    # twelve rows on a small page: cells a few millimetres high
    low = ExportSettings(format="pdf", paper="custom", custom_paper_width=60, custom_paper_height=60, margin_mm=5,
                         rows=12, columns=1, spacing_v_mm=0, title="T")
    twelve = (pdf_items() * 3)[:12]
    page = layout_page(low, 1, 1, list(range(12)), twelve, 0, 1.0)
    for cell in page.cells:
        assert cell.art.height() > 0 and cell.caption_rect.bottom() <= cell.cell.bottom() + 1e-6
        assert 5 - 1e-6 <= cell.cell.top() and cell.cell.bottom() <= 55 + 1e-6
    # short text is laid out as before: nothing cut
    plain = layout_page(ExportSettings(format="pdf", rows=2, columns=2, title="Square Knot", footer_text="F"),
                        1, 1, [0, 1, 2, 3], items, 0, 1.0)
    assert not plain.warnings


def test_dialog_layout_warnings_belong_to_the_page_shown(app, tmp_path):
    """The warning about spacing that does not fit shows with the preview it
    is about, and goes when the layout fits again (not one refresh late)."""
    import time
    from export.export_dialog import ExportDialog
    from export.export_settings import ExportSettings, SettingsStore
    store = SettingsStore(str(tmp_path / "export_settings.json"))
    store.last = ExportSettings(format="pdf", source="files", rows=1, columns=3)
    dialog = ExportDialog(None, "en", "light", store=store)
    dialog.set_files([str(PLAIT), str(BRIDGE)])
    dialog.folder_edit.setText(str(tmp_path))
    deadline = time.time() + 20
    while dialog.preview.image is None and time.time() < deadline:
        app.processEvents()
    tight = dialog.t("warn_layout_tight")
    assert tight not in dialog.message_label.text()
    dialog.options.spacing_h_mm = 100.0
    dialog._update_preview()
    assert tight in dialog.message_label.text()
    dialog.options.spacing_h_mm = 8.0
    dialog._update_preview()
    assert tight not in dialog.message_label.text()
    dialog.options.title = "word " * 3000
    dialog._update_preview()
    assert dialog.t("warn_text_cut") in dialog.message_label.text()
    dialog.reject()
    dialog.deleteLater()


def test_dialog_says_after_the_export_what_was_cut_in_the_pdf(app, tmp_path):
    """Text the PDF had to cut, descriptions it had to cut and spacing it had
    to reduce are said when the export ends, from the job's own record: the
    preview's warning is replaced then, and may never have been drawn."""
    import time
    from export.export_dialog import ExportDialog
    from export.export_settings import ExportSettings, SettingsStore
    store = SettingsStore(str(tmp_path / "export_settings.json"))
    store.last = ExportSettings(format="pdf", source="files", rows=1, columns=3)
    dialog = ExportDialog(None, "en", "light", store=store)
    dialog.set_files([str(PLAIT), str(BRIDGE)])
    dialog.folder_edit.setText(str(tmp_path))
    deadline = time.time() + 20
    while dialog.preview.image is None and time.time() < deadline:
        app.processEvents()
    # Changed after the last preview, and exported before the next one.
    dialog.title_edit.setText("word " * 3000)
    dialog.spacing_h_spin.setValue(100.0)
    dialog.options.captions[dialog.items[1].key] = "a description " * 400
    dialog._preview_timer.stop()
    assert dialog.start_export() is not None
    deadline = time.time() + 60
    while dialog.last_summary is None and time.time() < deadline:
        app.processEvents()
    summary = dialog.last_summary
    assert summary is not None and len(summary.written) == 1 and not summary.errors
    assert ("caption_too_long", 2) in summary.warnings
    shown = dialog.message_label.text()
    assert dialog.t("warn_text_cut") in shown
    assert dialog.t("warn_layout_tight") in shown
    assert dialog.t("error_caption_long", n=2) in shown
    assert dialog.t("error_caption_long", n=1) not in shown
    dialog.reject()
    dialog.deleteLater()
