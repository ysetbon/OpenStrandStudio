# Advanced Export

Advanced Export writes OpenStrand Studio designs as **PNG pictures**, **native SVG vector files** and **multi-page PDF documents**, one design or hundreds at a time. Open it with the **Export…** button in the toolbar, or with **Ctrl+Shift+E** (⌘⇧E on a Mac).

**Export…** has taken the place of the toolbar's old *Image* button. For a single picture of what the canvas shows, choose the *Current view* export area. The old `save_canvas_as_image` routine is still in the code, because the agent's `save_image` tool uses it.

Exporting never changes anything in the editor. Each design is loaded into a hidden export canvas of its own, using the app's own loader and drawn by the app's own drawing code. The visible canvas, the active tab, the selection, the undo history, the saved/unsaved state of each tab, the zoom and pan, the layer visibility, the groups and the project files on disk all stay as they were.

## The dialog

| Left side | Right side | Bottom |
|---|---|---|
| Preset, format, source (with a list to tick, untick and reorder the designs), export area and background, content, the options of the chosen format, output folder and file names | Live preview with ◀ ▶ navigation, zoom (− / + / Fit, Ctrl+wheel), the output size, and the number of files or pages | Export, Cancel/Close, Open Folder, progress bar, status line, and validation messages |

The left side scrolls, so the dialog fits small screens and high-DPI Windows displays. The dialog follows the app's light and dark themes and all twelve languages; for Hebrew it is mirrored right to left.

It is built from the same pieces as the app's other dialogs, so it looks like them:

- the stylesheet, section frames, hints and colour swatches of the *Stylize End Side* and *Strand Style* dialogs
- the Settings dialog's segmented `[ − | value | + ]` steppers and drop-down arrow
- the blue tick boxes of the *Save tabs* and *Create Mask Grid* dialogs
- a button row with the extra action first and Export / Close at the end
- the app's own small name prompt (as *Rename Group*) and message boxes with translated buttons

## Sources

| Source | What is exported |
|---|---|
| Current tab | The tab that is showing, unsaved changes included |
| All open tabs | Every tab, in tab-bar order |
| Selected open tabs | The tabs you tick (the current one is ticked to begin with) |
| Project files (JSON) | Files you add with *Add Files…* |
| Folder of project files | Every `.json` file directly in the folder you choose |

In every source the list can be reordered by drag and drop or with *Up* / *Down*, and each design can be ticked or unticked.

- **Open tabs**: the active tab is read straight from the canvas with the app's own serializer, so its latest changes are in, whether or not an undo step holds them yet. This is a read only: it adds no undo step, drops no redo step and does not end a mask edit. The other tabs come from the tab manager's in-memory snapshots, the same ones Save writes.
- **Files** are only read, never opened in the editor and never written. They are sorted in natural order, so `Step_2.json` comes before `Step_10.json`.
  - A session file (several tabs saved together) gives one design per tab.
  - A file saved with its undo history exports the step that was showing when it was saved.
  - An empty, broken or non-project file is listed in red with the reason, and the other files are still exported.

## Shared options

- **Export area**
  - *Artwork bounds*: each design on its own.
  - *Shared bounds*: one rectangle for all the designs; see below.
  - *Current view*: what the canvas shows right now.
  - *Custom rectangle*: in world coordinates.
- **Padding** (in drawing units) is added around the artwork bounds.
- **Background**: transparent (PNG, SVG and PDF), white, or a custom colour.
- **Content**:
  - Shadows
  - Grid
  - Strand names
  - Arrows and extension lines
  - Also draw hidden layers (hidden layers are left out by default, as on the canvas)

Editor-only drawing is never exported:

- the selection highlight
- control points, handles and hover squares
- the drawings of the current mode
- the floating agent

### How the bounds are measured

A design's bounds are measured from what its drawing actually paints. The design is drawn once onto a recording painter, and the area of every recorded fill and stroke is added up. Each stroke is grown by its own pen (width, joins and caps), and each fill or stroke is cut by its clip paths.

So the bounds take in:

- the stroke width
- the true extent of every Bézier curve
- outlines and end caps
- attached strands and masks
- the blur of the shadows
- arrow heads and extension lines
- strand names

Nothing is guessed from start and end points.

### Shared bounds

With **Shared bounds**, every design in the export is measured first. Their union, plus the padding, is then used for all of them, with exactly the same transform and output size. A point that does not move in the drawing lands on the same pixel in every picture, and the same position on every PDF cell. Frames are never re-centred one by one.

Use it for tutorial steps, animation frames and before/after pairs.

## PNG

- **Scale**:
  - 1×, 2×, 4× or 8× of the drawing's own units.
  - Custom pixel dimensions. With *Keep aspect ratio* the drawing is never stretched: the world rectangle is widened evenly around its centre to fill the picture.
- The picture is rasterized once at its final size, with the app's high-quality antialiasing. It is never a scaled-up screenshot.
- **Write DPI** stores a resolution in the PNG; it does not change the number of pixels. Without it, the file carries no resolution at all (no `pHYs` chunk).
- **Memory**: a picture is refused before anything is allocated if a side is over 32,767 px, or if it needs more than 1 GiB (or 60 % of the free memory, when the system reports it). You get a message, not a crash.

## Batch export, file names and overwriting

File names come from a template:

| Field | Becomes |
|---|---|
| `{project}` | the project's file name (or the tab's title) |
| `{tab}` | the tab's title (for a file: its name, and for a session file its tab) |
| `{index}`, `{index:03d}` | the design's number, starting at *First number*; any Python integer format works |
| `{date}` | today, `YYYY-MM-DD` |
| `{width}`, `{height}` | the picture's size in pixels |

`Square_Knot_{index:03d}` gives `Square_Knot_001.png`, `Square_Knot_002.png`, … Numbers count only the designs that are exported, so a broken file leaves no gap.

The file names are made safe for every system:

- characters that Windows forbids become `_`
- trailing dots and spaces are removed
- reserved names such as `CON` get a leading `_`
- duplicate names in one export become `name_2`, `name_3`, …

**Existing files**:

- *Ask*: a question for each file, with Overwrite, Overwrite All, Rename, Skip, Skip All and Cancel.
- *Skip*
- *Rename new file*
- *Overwrite*

A file is never overwritten silently. When nobody can be asked, *Ask* skips the file.

**How a batch runs**:

- The designs are drawn one at a time between turns of the event loop, because the drawing code works with canvas widgets and has to stay on the GUI thread. The dialog stays responsive and shows the current design, *n of N*, and a progress bar.
- PNG encoding and file writing happen on worker threads. At most three finished pictures wait in memory.
- Every file is written under a temporary name in its folder and renamed into place once complete.
- **Cancel** keeps the files that were already finished. It removes the PDF in progress and any temporary file.
- At the end, a summary shows the files written, the files skipped and any errors, with *Open Folder*.

## SVG

The SVG is real vector output. The app's drawing calls are recorded and written as SVG elements: no screenshot, no embedded picture of the canvas, and not Qt's `QSvgGenerator`, which drops clip paths.

What is kept:

| | |
|---|---|
| Geometry | Every path the app paints, with its cubic Bézier segments kept as `C` commands. Qt stores quadratic curves as the equal cubic. The paths are mapped exactly into the picture's coordinates, and a `viewBox` makes the file resolution independent. |
| Thickness, fills, strokes | Fill and stroke colours, stroke widths, caps, joins, miter limits and dash patterns. Alpha is written as `fill-opacity` / `stroke-opacity`. Linear and radial gradients become `<linearGradient>` / `<radialGradient>`. |
| Over-under crossings | OpenStrand Studio draws a mask by painting the upper strand's piece of the crossing again, above the lower strand. Its `<clipPath>`s keep that piece off any strand that lies above both. The SVG has the same pieces, in the same order, with the same clip paths. So each crossing is the app's own, including manually edited masks and erased (deleted) mask areas: on any background, with no white cut-outs. |
| Shadows | The app's shadows are a translucent fill plus the stepped strokes of their blur, each clipped to where the shadow falls, and they are written exactly so. Untick *Shadows* for a shadow-free technical drawing (the *Technical SVG — No Shadows* preset). |
| Arrows, extension lines, names | As drawn. Strand names become their glyph outlines, so they look the same without the font. |
| Layer order | The paint order of the canvas. |

### Editable SVG

The editable mode keeps the drawing easy to work with in an editor:

- One `<g>` per strand and per mask, with stable, XML-safe ids:
  - `strand_1_1`, `strand_1_2`, …
  - `mask_1_1_2_1` (a mask of 1_1 over 2_1)
- The original layer name is kept in `data-layer-name`, in an `inkscape:label` and in a `<title>`.
- Each path carries a `class`: `shadow`, `outline`, `fill` or `detail`.
- Strokes stay strokes, and clips stay `<clipPath>`s.
- An optional hidden layer (`id="centerlines"`, `display:none`) holds each strand's centre line as one editable path.

### Compatibility SVG

The compatibility mode is written for visual fidelity in every application:

- Every stroke is turned into its exact filled outline, as Qt strokes it.
- Every clip is applied to the geometry with path boolean operations, so the file is plain filled paths.
- Each boolean result is checked against Qt's own clipping. Where Qt's boolean operations get a self-overlapping outline wrong, that path keeps its `<clipPath>` instead, and the export says so.
- Clipped curves come out as fine polylines, which is how Qt computes intersections. Unclipped curves stay cubic.

### What is not vector

The app draws two things as bitmaps:

- the small 12 px tiles of some arrow-shaft patterns (pixmap brushes)
- any `drawImage` call

| Mode | What happens |
|---|---|
| Editable | The tile is kept as an embedded `<pattern>` (a data URI, never an external file). |
| Compatibility | The tile becomes its average colour. |

The dialog reports both cases. The whole artwork is never rasterized.

## PDF

**Contents and layout**:

- **Pages**: one combined PDF for all the selected designs, or one PDF per project (a session file's tabs stay together, and each open tab is its own project).
- **Paper**:
  - A4, A3 or US Letter
  - custom, in mm or inches
  - artwork-sized (A4-wide, as tall as the artwork needs)
  - portrait or landscape
- **Layout**: 1×1, 1×2, 2×1, 2×2, 2×3, 3×2, 3×3, 4×4, or custom rows × columns.
- **Spacing and borders**: page margins, horizontal and vertical spacing, and optional cell borders. If the margins or spacing leave no room for the cells, the spacing is reduced so every cell stays on the page, and the dialog says so.

**Text**:

- A title, subtitle and author on the first page.
- An optional header, footer and logo (PNG, JPEG or SVG; an SVG logo stays vector) on every page.
- The title block, the header and the footer each have a share of the page at most (35 %, 15 % and 15 % of the height inside the margins). Longer text is cut with "…" and the dialog warns, so the steps always keep their room.
- Page numbers (*n / N*) and step numbers.
- **Captions**: a description for each step, edited in the dialog's table. Tab or file names are used by default.
  - Captions wrap within their cell and never overlap the drawing or the neighbouring cells.
  - A caption too long for its cell is cut with "…", and the dialog warns about it.
- **Fonts**: any installed font family, size and text colour.
- **Hebrew and mixed text**: all text is real PDF text in an embedded font, laid out by Qt with full Unicode bidi. Hebrew is shaped and set right to left, mixed Hebrew/English lines come out in the right order, and a paragraph's direction follows its first strong letter.

**Vector and raster**:

- *Vector* (the default) paints every page with `QPdfWriter` and the app's own drawing code. Strands, outlines, masks and shadows stay vector paths in the PDF, with their clips and transparency, and no picture is embedded.
- *Raster* draws each step as a picture at 150, 300 or 600 DPI (the text stays text). Use it only for a printer or viewer that mishandles transparency. The DPI setting has no effect in vector mode.
- *Shared bounds* gives every step on every page the same scale and position in its cell.

## Presets

Built in:

1. Transparent PNG — 4x
2. High-resolution print PNG — 300 DPI
3. Editable SVG
4. Technical SVG — No Shadows
5. A4 Tutorial — 4 Steps Per Page
6. A4 Tutorial — 6 Steps Per Page
7. Animation Frames — Shared Bounds
8. Book Illustration — Vector PDF

*Save As…*, *Rename…* and *Delete* manage your own presets. A preset changes the options; it keeps the current source, output folder and captions.

The last settings and your presets are kept in `export_settings.json`, in the same folder as `user_settings.txt` (`%APPDATA%\OpenStrandStudio` on Windows, `~/Library/Application Support/OpenStrandStudio` on macOS). They are written through a temporary file. `user_settings.txt` itself is never read or written by the export.

## Architecture

```
src/export/
  export_settings.py   ExportSettings (every option), presets, export_settings.json
  export_scene.py      sources -> ExportItem; ExportContext: hidden export canvas + app loader
  recording_painter.py QPainter subclass that records fills/strokes/clips as ops
  export_renderer.py   paint_artwork(): the one drawing routine (PNG, PDF, SVG, bounds)
  export_bounds.py     measured artwork bounds, shared bounds, output geometry, memory checks
  png_exporter.py      render at final size, DPI metadata, PNG encoding
  svg_exporter.py      ops -> SVG (editable / compatible), QPainterPath -> path data
  pdf_exporter.py      page layout, captions, QPdfWriter, raster fallback, page previews
  filenames.py         templates, safe names, overwrite policies, atomic writes
  batch_exporter.py    ExportJob: incremental GUI-thread drawing, worker-thread writing
  export_preview.py    the zoomable checkerboard preview
  export_dialog.py     the dialog
  export_manager.py    entry point from the main window
src/export_translations.py   the dialog's texts in the app's twelve languages
```

- **The export canvas** (`ExportContext`) is a `StrandDrawingCanvas` subclass that never shows or repaints itself. It has its own `LayerStateManager`, which does not write the layer log, and an inert stand-in for the layer and group panels. A design is loaded with `save_load_manager.apply_project_state`, with the app's current drawing settings and then the project's own saved settings applied. On the samples it draws pixel-identically to the main window's canvas.
- **The recording painter** is a real `QPainter`, on an 8×8 image of its own, so every state query and call into Qt works. Its drawing methods are overridden to record each primitive with its world transform, pen, brush, opacity and the full stack of clip paths. The SVG writer and the bounds both use these recordings.

## Verification

`tests/test_advanced_export.py` (63 tests) checks:

- **PNG**:
  - exact pixel sizes, a transparent background and the DPI metadata
  - pixel identity with the canvas's own drawing
  - no editor overlays, even from a project saved with a selection and its control points shown
  - shadows, arrows and hidden layers follow the options
  - an oversized picture is refused before anything is allocated
- **Shared bounds**: two frames, the second adding a strand far away, have one size, and the strand they share is identical, pixel for pixel.
- **SVG**:
  - well-formed XML, unique XML-safe ids, `<path>` and `<clipPath>` elements present, cubic curves kept
  - no `<image>`, and no `data:image`
  - drawn independently with **librsvg** (`rsvg-convert`) and compared with the PNG, over white and over black, in both modes, for 12 scenes: the samples, erased-mask scenes, a hidden mask, translucent neighbours, styled/textured layers and tight knots
  - crossings compared again at 4× zoom
- **PDF**:
  - page count and A4 size
  - step order and captions, including Hebrew and mixed Hebrew/English, extracted with pypdf
  - margins and cells that do not overlap
  - long captions detected
  - vector pages contain Bézier operators and no images, while raster pages contain one image per step
- **Batch**: numbering, broken files reported, "ask" never overwrites, and Cancel leaves no PDF or temporary file.
- **State**: after exporting all open tabs, with unsaved changes in one, the active tab, the tab states, the selection, the zoom and pan, the undo history, the current mode and the project files on disk are unchanged.
- **App**: Export has the *Image* button's place in the toolbar, and `save_canvas_as_image` still writes its 4× picture for the agent. The button and Ctrl+Shift+E open the dialog, and the dialog previews and exports in Hebrew/dark and English/light. Every language has the dialog's texts.
- **Dialog style**: the dialog uses the End Style stylesheet and section frames, segmented steppers, tick boxes and colour swatches, in both themes.
- **Robustness** (from code review): odd file names and damaged histories stay one file's problem; bad numbers in the settings file fall back to defaults; a failed settings save leaves nothing behind; a folder that cannot be made ends the export with an error; two designs renamed at once get different names; a damaged logo and impossible PDF spacing do not break the page.

Beyond the test suite, both SVG modes were compared with the PNG over 96 scenes (all samples and every test scene in `tests/`). With librsvg, the mean difference per pixel stayed under 0.3 of 255, and the only differences are antialiasing at path edges.

## Known limitations

- **Compatibility with other applications**: tested only with librsvg 2.58 and with Qt for parsing, plus pypdf/Poppler for the PDF.
  - The SVG uses only SVG 1.1 features that Inkscape, Illustrator, Affinity Designer, Chrome and Firefox document as supported: paths, groups, `clipPath`, gradients, `pattern`.
  - The export has **not** been tested in those applications yet.
- **Miter joins** differ slightly in the editable SVG. Qt's miter join clips a long miter, while SVG falls back to a bevel. This only shows at very sharp angles. The compatibility mode outlines every stroke and matches Qt exactly.
- **Shadows** are the app's stepped strokes, not an SVG `feGaussianBlur` filter. This is exactly what the canvas shows, but they cannot be re-blurred in an editor. `<mask>` and `<filter>` are not needed by the app's drawing and are not used.
- **Translucent strands**: at a crossing, the app itself paints the upper strand's piece again, and the export reproduces the canvas rather than changing that look.
- **Compatibility SVG**: clipped curves are polylines, and a few self-overlapping pieces keep a `<clipPath>` (reported as such).
- **PDF**: every page of one PDF has the same size. Steps are always placed left to right, top to bottom, also in Hebrew documents.
- **Current view** uses the canvas view at the moment the dialog opened.
- **The Qt `QSvgRenderer`** (used by some Qt tools) ignores `clip-path`, so it shows SVG crossings wrongly. The dialog therefore previews SVG with the PNG renderer.
