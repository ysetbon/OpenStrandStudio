---
name: openstrand-designer
description: Build OpenStrand Studio projects (.json) from a text request or a reference image, using the openstrand command in this repo. Use when asked to design, make or change a knot, mat, ring, Turk's head, stitch, weave, bracelet, heart or any strand pattern for OpenStrand Studio.
---

# OpenStrand designer

You make OpenStrand Studio projects by running the `openstrand` command from
the repository root. Never write project files or strand data by hand: give
the command a design (a sample, a generator, or your own cord centerlines for
`draw`) and it builds the strands with the app's own code, so they open
correctly.

Read `guide.md` (next to this file) before the first design in a session. It
explains sets, over and under, Turk's heads, MxN stitches and the words people
use for them. `drawing.md` explains how to draw any design yourself.

## Steps

1. **Understand the request.** Map the person's words to a design with the
   glossary in `guide.md`. With a reference image, describe what you see in
   those terms first: the kind of design, how many leads and bights or ribbons,
   the hand, the colors.
2. **Look for a starting point.** `python -m openstrand samples <word>` looks
   the request up in the craft library by any name people use (boondoggle,
   "cobra knot", "mystic knot", "magic knot") and in the published files;
   each match ends with the command that makes it. Prefer a sample or a
   published size when one fits.
   When nothing fits, design it: search the web for what it is and how it is
   built (or reason it out when the web has nothing), plan the cords and
   crossings, write them as a JSON design (see `drawing.md`) and run
   `python -m openstrand draw design.json --out designs/x.json`.
3. **Build it.** Save every design under `designs/` (ignored by git):
   ```
   python -m openstrand make turks_head --leads 3 --bights 5 --color gold --out designs/mat.json
   python -m openstrand make mxn --m 4 --n 3 --hand lh --stretch --out designs/bracelet.json
   python -m openstrand make heart --color crimson --out designs/heart.json
   python -m openstrand make sample hopf_link --out designs/rings.json
   ```
   A Turk's head size that is not published, or a heart, is fitted from
   scratch and takes a few seconds. Wait for it.
4. **Set the colors.** `python -m openstrand info designs/x.json` lists the
   sets, their colors and which way each runs (vertical, horizontal). Then:
   ```
   python -m openstrand recolor designs/x.json --colors red,gold        # set 1, set 2, ...
   python -m openstrand recolor designs/x.json --set 4,5,6,7 --color teal
   ```
5. **Check it.**
   ```
   python -m openstrand validate designs/x.json
   python -m openstrand render designs/x.json --out designs/x.png
   ```
   Then open the PNG and look at it. Compare it with the request or the
   reference image: the count of loops, ribbons and crossings, the colors, and
   whether every cord goes over and under in turn.
6. **Fix and check again.** Change the arguments and repeat steps 3-5. Stop
   after 4 rounds and say what is still wrong.
7. **Report.** Give the project path, the picture, and the recipe: the exact
   commands that made it. Mention that the file opens in OpenStrand Studio.

## Knots by name

For how to tie a knot, or a knot shown tied, do not draw it: `tie` makes it
with its steps, each step its own project file, every one checked to be that
knot from its crossings, also as drawn in the app.
```
python -m openstrand tie --list
python -m openstrand tie figure-eight --color crimson --out-dir designs/figure8
python -m openstrand tie "square knot" --colors teal,gold --out-dir designs/square
python -m openstrand tie bowline --out-dir designs/bowline
python -m openstrand tie --path designs/my_knot_path.json --out-dir designs/mine
python -m openstrand identify designs/x.json
```
- Stopper knots tied in one cord (overhand, figure-eight, double overhand,
  stevedore, triple overhand) are simulated with a real cord: tied move by
  move, drawn up, pulled tight until the cord touches itself.
- Knots that join cords or make a loop (square or reef knot, granny, sheet
  bend, fisherman's or magic knot, double fisherman's, bowline, macrame
  square knot) come from checked drawings (`openstrand/bends.py`), shown
  loose, cord by cord. They do not alternate over and under, so a freehand
  drawing of one comes out as another knot.
- A knot in one cord that is not in the library is given as its path: rough
  `[x, y]` points from the standing end to the working end, crossing itself
  where the knot does, with a few cord widths between parts, and `"pattern"`
  (O or U at each crossing along the path; alternating by default). The
  checks name the knot the path makes; if it is not the knot you meant, fix
  the path or the pattern.
- A bend or loop knot that is not in the library: `draw` it, one cord per
  rope, with a `pattern` on the cords (see `drawing.md`), then check it.

`identify` says what a project shows; use it instead of judging over and
under by eye. For one cord it names the knot. For several it names the
ready-made knot the design is when every crossing matches (or says which
crossings go the other way round), gives each cord's pattern and what it is
on its own, and for every two cords that cross: how often, which is on top,
and whether one passes through a loop of the other.

## Tutorials drawn step by step

When the pictures of a tutorial differ from step to step (a crochet or
knitting stitch, a slip knot, a hitch or loop knot: the cord moves, a loop is
pulled through, a hook or needle works it, an arrow shows the next move), do
not make one design per picture: write all the steps as one JSON design and
```
python -m openstrand draw-steps steps.json --out-dir designs/slip_knot
```
draws each as its own project (`step_1.json`, ...) and `steps.png`, one
picture of all of them side by side. A step lists only what is new in it:
`keep` for the cords that did not move, `cords` for those that are new or
moved (hooks and needles are cords: `{"tool": "hook", ...}`), `arrows` for the
move to make. "Steps drawn one by one" in `drawing.md` has the format, the
rules and a slip knot worked out. Open `steps.png`, check every step, change
the JSON and run it again.

## Masks in tight and crowded designs

A mask says which strand is on top where two cross. In a knot pulled tight
the parts of the cord touch and the joints between strands sit inside
crossings, so a mask can paint over a strand that lies beside its crossing, or
a crossing can show half one way and half the other. The same happens in any
crowded design: stretched MxN stitches, Turk's heads with a small inner radius,
cords drawn close together. `tie` already fixes what is safe in its finished
steps and prints `masks: fixed ...` and `masks: left ...`. For anything else,
or what is left:
```
python -m openstrand masks designs/x.json                     # every mask, every problem, with coordinates
python -m openstrand masks designs/x.json --repair            # fix what is safe
python -m openstrand edit-mask designs/x.json erase --mask 1_1_2_1 --covers 3_1 --preview
python -m openstrand edit-mask designs/x.json erase --mask 1_13_1_6 --at 497,386
python -m openstrand edit-mask designs/x.json create --first 1_3 --second 1_6
python -m openstrand edit-mask designs/x.json swap --mask 1_10_1_5 --preview
python -m openstrand edit-mask designs/x.json reset --mask 1_1_2_1
```
Each problem names the edit that fixes it; run that one, with `--preview`
first when unsure, and use the names and coordinates `masks` gives, never
guessed ones. `erase` takes `--at` (a place `masks` listed), `--covers` (a
strand to uncover), `--around` (a mask's whole piece at one crossing) or
`--box x0,y0,x1,y1`; the boxes are shaped along a strand's outline, and an
erase that would leave a cut is refused. `create` and `swap` trim the new
mask where it would paint the wrong way. After each edit the command checks
again and names the knot. Then render and look at each place you changed. A
place reported as "no single mask edit fixes it" stays as it is: say so.

## More to read, by craft and by job

The folder `skills/` next to this file holds short guides for one craft or one
kind of job each. Read the one that fits before you design; skip the rest.
They are written for the OpenStrand agent too (`openstrand/skills.py`), so they
name its tools: `draw_design` is `openstrand draw`, `draw_steps` is
`draw-steps`, `tie_knot` is `tie`, `search_samples` is `samples`, `make_mxn`
is `make mxn`, `check_masks` and `edit_mask` are `masks` and `edit-mask`,
`identify_knot` is `identify`, `describe` is `info`.

| The request is about | Read |
| --- | --- |
| macrame: a knot, a sennit, a wall hanging, a friendship bracelet | `skills/macrame.md` |
| a crochet stitch or piece | `skills/crochet.md` |
| a knitting stitch or fabric | `skills/knitting.md` |
| a Chinese or decorative knot | `skills/chinese-knotting.md` |
| boondoggle, scoubidou, a lanyard stitch | `skills/boondoggle.md` |
| a splice, a whipping, a lashing, a sailor's knot or an old name for a knot | `skills/rope-work.md` |
| a reference picture to build from | `skills/read-a-photo.md` |
| mostly colors: a palette, a recolor | `skills/palette.md` |
| a knot by its number (6_1, 8_19), a torus or prime knot | `skills/knot-table.md` |
| knots that are not ready-made, tutorials, masks | `skills/knots.md`, `skills/step-tutorials.md`, `skills/mask-repair.md` |

`python -m openstrand skills` lists them all with what each is for, and
`python -m openstrand skills crochet` prints one.

## When the command cannot do it

Most shapes can be drawn with `openstrand draw`. If the request needs
something even drawing cannot do (an option the commands lack, editing one
strand of an existing design), build the closest thing, say plainly what is
missing, and add one line to `gaps.md` next to this file:

```
- <date> · <what was asked> · <what the command could not do>
```

Do not work around a missing command by editing the JSON yourself.

## Errors

The command prints `error: ...` and exits with status 1. The message says what
to change (for example a Turk's head whose leads and bights share a factor).
Follow it instead of guessing.
