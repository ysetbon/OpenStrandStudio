---
name: knitting
kind: craft
description: Knitting. The knit and purl stitches move by move, casting on and binding off, stockinette, garter and ribbing, how to draw stitches on needles and a patch of knitted fabric with the right over and under. Read it for any knitting stitch, tutorial or fabric.
words: knitting, knit, knitted, purl, cast on, casting on, bind off, cast off, stockinette, stocking stitch, garter stitch, ribbing
---
Knitting: rows of loops on two needles, each new loop pulled through a loop of the row
below.

Ready-made: the knit stitch, step by step, and the magic knot that joins two yarns
(search_samples, then the call it ends with). The rest you draw: say in one sentence that
it is your own drawing.

Words:
- The left needle holds the stitches waiting to be worked; the right needle makes the new
  ones. Working yarn: the yarn from the ball. Tail: its short end.
- A stitch is a loop over the needle, its right leg in front of the needle.
- Cast on: the first row of loops, begun with a slip knot. Bind off (cast off): knit two,
  lift the first over the second, knit one more, lift again, to the end.
- Knit stitch: yarn at the back. Right needle into the stitch from left to right, yarn
  round the right needle, the new loop pulled through to the front, the old stitch slid
  off the left needle.
- Purl stitch: yarn at the front. Right needle into the stitch from right to left, yarn
  round the needle, the new loop pushed through to the back, the old stitch slid off.
- Stockinette (stocking stitch): knit one row, purl the next. The front shows columns of
  Vs, the back rows of bumps. Garter stitch: knit every row; ridges on both sides.
  Ribbing: knit and purl stitches side by side (k1 p1, k2 p2), in columns.
- Yarn over (yo): the yarn laid over the needle, which makes a hole and one more stitch.
  k2tog: two stitches knitted as one. English and continental knitting hold the yarn in
  the right or the left hand; the stitch that comes out is the same.

Drawing a stitch being made (draw_steps; it waits for the skills drawing and
step-tutorials):
- The needles are tools ({"tool": "needle", ...}). Three or four stitches on the left
  needle are enough. One yarn, labelled, drawn again in each step where it moved.
- Each loop on a needle has one leg over the needle and one under it: give the legs and
  the needle heights (legs 10 and 30 round a needle at 20).
- One move per picture: needle in, yarn round, loop through, old stitch off.

Drawing knitted fabric (draw_design):
- One cord per row, each a line of loops; three or four stitches wide and three rows high
  shows the structure. Say that it repeats.
- Over and under is what makes it knit or purl, so give heights to every point. On the
  knit side the two legs of each loop lie on top: legs 20, the arc at the top of a loop
  and the arcs between loops at the bottom 0. On the purl side it is the other way round:
  the arcs 20, the legs 0. Stockinette is the knit side on every row; garter stitch
  changes side with each row; ribbing changes side from column to column.
- Never leave fabric to the alternating weave: it would not be knitting.

Traps:
- List the needles before the yarn in "cords". With the yarn first, a mask meant to lay
  the yarn over a needle can paint nothing, and check_masks still finds no problem.
- The magic knot is the fisherman's knot: tie_knot it, never draw it.
- Real fabric is far denser than a readable drawing. Draw it loose and say so.
