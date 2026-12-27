# Craft library

Ready-made designs by craft (boondoggle, macrame, Chinese knotting, knitting,
crochet, knots, knot theory, Turk's heads, links, Celtic knots,
symbols), found by any name people use for them. `catalog.json` is the whole
library: one entry per design.

**The app never reads this folder.** The `openstrand` command and the agent
read it (`openstrand/library.py`). The Samples page of the app's settings shows
the whole library too, but from `src/samples/library/`, which
`scripts/build_samples_library.py` makes from it: every design made ahead of
time, gzipped, with its picture and its steps. This folder is not part of the
app's installers; `src/samples/library/` is.
`tests/test_samples_library_page.py` fails when the two drift apart.

```
python -m openstrand samples boondoggle
python -m openstrand samples "mystic knot"
python -m openstrand make sample chinese_pan_chang --out designs/pan_chang.json
```

The agent uses the same lookup: `search_samples` with the person's words, then
the tool call the match ends with.

## An entry

```json
{
  "name": "box_stitch",
  "craft": "boondoggle",
  "title": "Box stitch",
  "also": ["square stitch", "scoubidou", "two-string stitch"],
  "about": "One or two sentences: what it is, how it is built, what is shown.",
  "build": {"mxn": {"m": 1, "n": 1}}
}
```

- `name`: unique, lower case with underscores; what `make sample` and
  `load_sample` take.
- `also`: every other name people use, any spelling. Search and `make sample`
  match these too.
- `patterns` (for a design drawn for the library): each cord's over and under
  in order, `O` or `U` at every crossing it passes, as the design must read
  back. The tests check the file against it, and that its masks are right.
- `build`, one of:
  - `{"file": "craft_library/<craft>/json/<name>.json"}`: a project file in
    this repository.
  - `{"steps": [{"file": "craft_library/<craft>/steps/<name>/step_1.json",
    "caption": "..."}, ...]}`: a tutorial drawn step by step, one project per
    step, each with what to do in it (a full stop at the end). For knots
    whose pictures are not the cord drawn further and further, such as the
    crowned knots: drawn by hand in the app, or with `draw-steps`. The agent's
    `load_sample` gives every step; `make sample <name> --out-dir DIR`
    writes them.
  - `{"sample": "hopf_link"}`: a published file in `knot_samples/` or
    `mxn_samples/`.
  - `{"mxn": {"m": 2, "n": 1}}` (also `hand`, `stretch`), or
    `{"turks_head": {"leads": 3, "bights": 4}}`: a generator with its sizes.
  - `{"tie": "bowline"}`: a knot `openstrand tie` makes, with its tying steps.
  - `{"make": "mxn"}`: a whole family; the size comes from the request.

The craft "knot theory" is the knot table, 3_1 to 7_7: each entry is the
closed diagram in `knot_samples/knots/`, found by its number however it is
written (`6_1`, `6,1`, `6 1`, `6₁`). A number in a request finds only that
number, and numbers written together only a name that has them together, so
`6_1` is never the 6 and the 1 of some other name. Their common names
(stevedore, figure-eight) are other names here, not titles: asked for by
those, the rope knots `tie` makes come first.

The knots `tie` makes are listed from their own libraries
(`openstrand/tying.py`, `openstrand/bends.py`); they need no entry here unless
a craft has its own name for one (knitting's magic knot).

## A recipe: a knot with its tying steps

`<craft>/recipes/<name>.json` holds a knot as data: its cords, the reference
(O or U at every crossing each cord passes) and the tying steps with what to
do at each. A recipe needs no entry in `catalog.json`: it is listed from its
own file, and `openstrand tie "<its title>"` makes its steps, every one
checked. `AUTHORING.md` says how to write one and try it with
`openstrand recipe`.

## The crowned knots

The good luck knot (its steps 3 and 4), the chrysanthemum knot and the
five-sided good luck knot are tied by crowning: the cord laid in a star of
bights, each folded over the next, and crowned again on top. `scripts/build_crown_steps.py` writes each one's
`draw-steps` design (`chinese_knotting/spec/<name>.json`) from the geometry
of a crown, with over and under at every crossing, and draws its steps into
`chinese_knotting/steps/<name>/`, with one picture of them all under
`chinese_knotting/images/`. A knot with `"after": n` continues a tutorial
drawn by hand: its steps are numbered after the first n, which it leaves as
they are. Change a knot there and run it again.

The Pan Chang knot is drawn the same way by `scripts/build_pan_chang_steps.py`,
from Lydia Chen's five pictures: two upright hairpins and four rows over,
under, over, under; four rows of the other end between them, over all and
under all in turn; that end woven up (under the first end's 2nd and 4th
rows, over the rest) and down (over only its 1st and 3rd rows); the ears
pulled out; the knot shaped. The pipa knot (琵琶结) comes from
`scripts/build_pipa_knot_steps.py` the same way: the ear, then round after
round behind the ear's legs and down over everything, each loop inside the
last, the end out at the back.

The shoelace bow (`knots/`) comes from `scripts/build_shoelace_bow_steps.py`, drawn after
Wikipedia's diagram of the standard shoelace knot (File:Shoelace_knot.svg): its last step is
that diagram's two paths, over and under at all 13 crossings as there, and each earlier step
is the same pieces of lace before they were made. With both loops pulled out straight it is a
square knot, which the tests check. The same script makes two knots Wikipedia describes beside it:
the granny bow (the wrap taken the other way round, so every crossing of the second half is turned
over and its core is a granny knot) and the slipped reef knot or half bow (one loop only).

## From the old books

Nine knots were drawn from Paul N. Hasluck, *Knotting and Splicing Ropes and Cordage* (1907), and
A. Hyatt Verrill, *Knots, Splices and Rope Work* (1917): the crown and wall knots, the slippery hitch,
the topsail halyard bend, the crabber's eye, the fisherman's eye, the artillery loop, the pitcher
knot and the jury mast knot. Both books are out of copyright and online at Project Gutenberg
(gutenberg.org/ebooks/70874 and /13510). Each knot is drawn again here from the book's description,
with steps in our own words; no text or picture of a book is in this repository. What is not one flat
knot (splices, whippings, lashings) is in the agent's `rope-work` skill. A book is used this way only
when it is out of copyright: its author dead more than 70 years, and published before 1930.

## The fabrics, the Celtic panels and the rings

The knitted fabrics (stockinette, its reverse, garter, 1x1 rib, seed stitch), the Celtic plaits,
the trinity knot and the infinity symbol come from `scripts/build_pattern_samples.py`. Each is a
formula: a stitch crosses the loop it is pulled through four times, one way for a knit stitch and the
other way for a purl, and a fabric only says which stitches are which. The script checks each project
and prints its `patterns`. A new fabric is one line in its `FABRICS`, a new panel one line in `PANELS`.

Links and most of the Turk's heads are the published files of `knot_samples/`, listed here so
that people's names for them find them ("wedding rings", "woggle", "coaster", "Star of David").
A `{"make": ...}` entry (MxN stitch, Turk's head, heart) stands for a tool that takes a size or a
color: it has no design of its own on the Samples page.

## Adding a design

1. Build it with the `openstrand` command, never by hand: keep the drawing
   it was made from under `craft_library/<craft>/spec/` (`openstrand draw`
   makes the project from it again), the project under
   `craft_library/<craft>/json/`, its picture under
   `craft_library/<craft>/images/`.
2. Check it: `validate`, `masks`, `identify`, and look at the render beside a
   picture of the real thing.
3. Add its entry to `catalog.json`. A file with no entry is not in the library.
4. Run `python scripts/build_samples_library.py` so the app's Samples page
   has it. Do not add it to `SettingsDialog.SAMPLES` (the app's own samples).
