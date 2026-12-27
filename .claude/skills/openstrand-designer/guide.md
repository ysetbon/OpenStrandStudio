# OpenStrand guide

What a designer needs to know to turn a request into designs. Commands are written as
`openstrand` takes them; in the app's agent the tool of the same name does it: `make turks_head`
is make_turks_head, `make mxn` make_mxn, `make heart` make_heart, `make sample` load_sample,
`samples` search_samples, `tie` tie_knot, `draw` draw_design, `draw-steps` draw_steps,
`make-steps` make_steps, `masks` check_masks. An option such as `--leads 3` is the argument leads.

## Projects

- A project is a list of **strands**. Each is a curved band from a start to an
  end point, with control points that shape the curve.
- A **set** is one cord: a main strand (`1_1`) and the strands attached to it in
  a chain (`1_2`, `1_3`, ...). Set 2 is `2_1`, `2_2`, ... One set has one color.
- **Masks** make over and under: where two strands cross, a mask hides the one
  underneath. A well woven design alternates over, under, over along every cord.
  A mask is named by its two strands, the one on top first (`1_1_2_1`: 1_1
  over 2_1), and can have erase boxes (Edit Mask) that take part of it away.
  Where cords touch (a knot pulled tight, a stretched stitch, a Turk's head
  with a small inner radius) a mask can cover a strand beside its crossing:
  check_masks finds such places and edit_mask fixes them.
- **Groups** name parts of a design ("Turk's head", "Gold lacing") in the app's
  layer panel.
- Files: the app saves plain projects and history files (with undo states).
  The command reads both and writes plain projects.

## Turk's heads (`make turks_head`)

A ring knot woven in a round, as on a sailor's mat or a bracelet.

- **Leads**: how many times the cord goes around the ring.
- **Bights**: the loops on the rim, counted around the outside.
- Crossings = bights x (leads - 1).
- Leads and bights must share no factor, or the design falls apart into
  separate cords: 3 and 5 works, 3 and 6 does not.
- Known names: trefoil = 2 leads x 3 bights; figure-eight = 3 x 2;
  cinquefoil = 2 x 5; Carrick mat = 3 x 4.
- Published sizes copy instantly: 2x3, 3x2, 2x5, 2x7, 3x4, 3x5, 4x3, 4x5.
  Other sizes are fitted from scratch, in 2 to 20 seconds; the cord is as thick as the
  ring has room for. The tightest (7 leads, and 6x13) can come out with a warning where
  two parts touch: say so, or offer a size with fewer leads or more bights.
- On the command line `--width` (cord width, px) and `--inner` (inner radius, px;
  outer is 290) change the look.
- 3x4 is the Carrick mat (a mat, a coaster), 3x5 the scouts' woggle; many bights
  make a bracelet.

## MxN stitches (`make mxn`)

A woven patch of ribbons, the base of many bracelets and braids.

- **m** vertical ribbons, **n** horizontal ribbons, each 1 to 8.
- **Hand**: `lh` (left) or `rh` (right), mirror images of each other.
- **Stretched** (`--stretch`): ribbons packed closer, no sideways offset.
- Each ribbon is its own set. `openstrand info` says which sets run vertical
  and which horizontal, so a two-color weave is two recolor commands.

## Hearts (`make heart`)

A ribbon heart from one cord whose two ends cross below the tip. `--color`
and `--width` change it.

## Samples (`make sample NAME`)

Ready-made designs from `knot_samples/` (knots, Turk's heads, links such as
hopf_link, borromean_rings, solomons_knot, five_ring_chain) and `mxn_samples/`.
`openstrand samples <word>` searches them.

## The craft library (`samples <any name>`, the agent's `search_samples`)

Designs by craft, found by any name people use for them. Each match says
what it is and ends with the exact command or tool call that makes it: run
that one. Search before you draw anything.

- **Boondoggle** (scoubidou, gimp, lanyard, plastic lace): every stitch is an
  MxN stitch. Box or square stitch = 1x1 (two strings); brick stitch = 2x1
  (three strings); any other size is `make mxn`. Starting a box stitch, with
  steps: `tie "box stitch start"`.
- **Macrame**, each with its tying steps: lark's head, half hitch, double half
  hitch (clove hitch; the knot of friendship bracelets), half and square knots,
  their sennits and spirals, Josephine knot, braids of three to seven strands.
- **Chinese knotting**, with steps: double coin, Pan Chang (mystic, endless),
  good luck, cloverleaf, cross, snake, phoenix tail, pipa and more. (The sample
  `chinese_cloverleaf` is the cloverleaf finished, as a closed cord.)
- **Knitting**: fabrics as seen from the right side, every loop over and under
  as in the cloth: stockinette, reverse stockinette (the purl side), garter,
  1x1 rib, seed stitch. The knit stitch step by step, and the magic knot that
  joins two yarns. No steps for the purl stitch.
- **Crochet**: the slip knot every piece starts from, and the chain stitch,
  step by step. Other stitches: say so, then draw them.
- **Knots**: every knot `tie` makes, by all its names, with steps: stopper
  knots, bends, loops, hitches, fishing knots, and the shoelace bow, the
  granny bow and the half bow. From the old rope books: crown and wall knots
  (rope ends), slippery hitch, topsail halyard bend, artillery loop, crabber's
  and fisherman's eyes, pitcher knot, jury mast knot, and the old names of the
  others ("builder's knot", "Flemish knot").
- **Turk's heads**, **links** (Hopf link, Solomon's knot, Borromean rings, ring
  chains, the Star of David), **Celtic** (trinity knot, plaited panels) and
  **symbols** (heart, infinity).
- **Knot theory**: the knot table from 3_1 to 7_7.
- Not in the library (say so, then draw with a pattern and check): Albright
  knot, Palomar knot, angler's loop, farmer's loop, button knot, plafond
  knot, ocean plait mat, manrope and diamond knots, splices.

## Knots by name (`tie`)

`openstrand tie NAME` (the agent's `tie_knot`) makes a knot with its tying
steps, every step checked to be that knot, crossing by crossing.

- Stopper knots tied in one cord: overhand, figure-eight, double overhand,
  stevedore, triple overhand. Simulated with a real cord: laid out, drawn up,
  pulled tight.
- Knots that join two cords (bends): square knot (reef knot), sheet bend
  (weaver's knot), fisherman's knot (the knitters' magic knot), double
  fisherman's knot (grapevine), and the granny knot, shown so it can be told
  from a square knot. A loop knot: bowline. Macrame: the square knot round
  two filler cords. From a checked drawing, shown loose.
- These do not alternate over and under, so a freehand drawing of one comes
  out as another knot: use `tie`.

## Words people use

| They say | Build |
| --- | --- |
| mat, round mat, ring, coaster, sailor's knot | `make turks_head` |
| trefoil, three-lobed knot | `make turks_head --leads 2 --bights 3` |
| Carrick mat | `make turks_head --leads 3 --bights 4` |
| 6_1, "6,1", 5₂, knot theory, knot table, prime knot | `make sample 6_1`: that knot of the table (3_1 to 7_7) as one closed cord, not a stopper knot tied in rope |
| stitch, weave, bracelet weave, braid, basket weave | `make mxn` |
| boondoggle, scoubidou, gimp, lanyard, plastic lace | `samples boondoggle`, then `make mxn` |
| box stitch, square stitch | `make mxn --m 1 --n 1` |
| brick stitch | `make mxn --m 2 --n 1` |
| Chinese knot, mystic knot, Pan Chang, double coin, good luck knot | `samples "chinese knot"`, then the `tie` or `make sample` it names |
| half hitch, clove hitch, lark's head, sennit, spiral, braid, plait | `samples <the name>`, then the `tie` it names |
| macrame, crochet, knitting, any knot or stitch by name | `samples <the name>` first |
| "4 by 3", "4x3" | `--m 4 --n 3` |
| left-handed / right-handed | `--hand lh` / `--hand rh` |
| tight, packed, close together | `--stretch` |
| heart, love knot (simple) | `make heart` |
| linked rings, chain | `make sample` with a link sample |
| how to tie, tutorial, steps for a knot | `tie NAME`, then its steps |
| square knot, reef knot | `tie "square knot"` |
| magic knot, fisherman's knot, joining two yarns | `tie "fisherman's knot"` |
| sheet bend, weaver's knot | `tie "sheet bend"` |
| bowline, a loop that does not slip | `tie bowline` |
| macrame square knot, cobra knot | `tie "macrame square knot"` |

## Colors

Names: teal, gold, rose, violet, jade, copper, ink, crimson, sky, red, yellow,
orange, green, blue, purple, pink, brown, black, white, grey; or hex like
`#c83e4d`. "Red and gold" on a stitch usually means one color for the
vertical ribbons and the other for the horizontal ones.

## Checking a picture

- Count what the request names: bights around the rim, ribbons each way.
- Every crossing shows one cord clearly on top.
- Colors match, set by set.
- Nothing is cut off at the edge of the picture.
