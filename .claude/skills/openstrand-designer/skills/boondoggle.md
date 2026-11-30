---
name: boondoggle
kind: craft
description: Boondoggle (scoubidou, gimp, lanyard, plastic lace). How its stitches map to MxN stitches by the count of strings, box, brick, circle and cobra stitches, starting a stitch, and coloring one string at a time. Read it for any lanyard or plastic lace stitch.
words: boondoggle, scoubidou, gimp, lanyard, plastic lace, craft lace, rexlace, box stitch, square stitch, brick stitch, circle stitch, barrel stitch
---
Boondoggle: flat plastic lace woven into a column, stitch on stitch. Seen from above, one
stitch is a small weave of the strings: an MxN stitch.

Ready-made first. search_samples with the stitch's name, then the call it ends with.
Every woven stitch is make_mxn; starting a box stitch, with steps, is tie_knot "box stitch
start".

Counting. m and n count strings, never ends. A string crossed at its middle gives two
ends, so:
- Box stitch (square stitch): two strings, four ends. make_mxn m 1, n 1.
- Brick stitch: three strings, six ends. make_mxn m 2, n 1.
- "Four-strand" and "six-strand" stitches are these two: people count the ends.
- Any bigger stitch by its strings each way: m across, n the other way, each from 1 to 8.

Words:
- String (strand, lace): one length of plastic lace. Stitch: one layer of the column.
- Box stitch: each end folded over to the far side as a loop, the other ends woven over
  and under through the loops. The top shows a 2 by 2 check.
- Circle stitch (barrel stitch, round stitch): tied like a box stitch, but each end
  crosses to the corner beside its own, so the column twists into a spiral. One layer seen
  from above is still a 1 by 1 weave.
- Cobra stitch: the macrame square knot tied with lace round two core strings: tie_knot
  "macrame square knot".
- Starting: the first stitch on the crossed strings. Finishing: the ends tucked back
  under the last stitch, often on a key ring or a clip.

Building:
- The stitch: make_mxn with its strings. "Tight" or "packed" is stretch: true. Left and
  right hand are mirror images; use the one the person names.
- Colors go by string. describe lists the sets and which way each runs; a two-color box
  stitch is one recolor for the string that runs across and one for the string that runs
  down.
- A lanyard's length is the same stitch again and again. One stitch shows it: say so.
- A circle stitch: make the 1 by 1 stitch and say in a sentence that the spiral comes
  from laying the ends cornerwise layer after layer, which one flat picture cannot show.
- Zipper, butterfly, triangle and other stitches the library lacks: say so, research how
  they are tied, then draw them and say the drawing is your own.

Traps:
- "Square stitch" here is the box stitch, not a macrame square knot.
- A size above 8 strings one way cannot be made: offer the largest that can.
