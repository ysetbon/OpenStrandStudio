---
name: crochet
kind: craft
description: Crochet. The stitches move by move (chain, slip stitch, single, half double, double and treble crochet, magic ring), US and UK names, how to draw a stitch being made with a hook, and the trap with hooks and masks. Read it for any crochet stitch, tutorial or piece.
words: crochet, crocheting, crocheted, amigurumi, granny square, chain stitch, single crochet, double crochet, treble crochet, slip stitch, magic ring, magic circle
---
Crochet: one yarn, one hook, each stitch a loop pulled through loops.

Ready-made: the slip knot every piece starts from, and the chain stitch, both step by step
(search_samples, then the call it ends with). Every other stitch you draw: say in one
sentence that it is your own drawing, then draw it.

US and UK use the same names for different stitches. When the person does not say which,
use the US names and say so.
  US single crochet (sc)       = UK double crochet (dc)
  US half double crochet (hdc) = UK half treble (htr)
  US double crochet (dc)       = UK treble (tr)
  US treble (tr)               = UK double treble (dtr)

The stitches, one move after another (each move is one picture of a tutorial):
- Yarn over (yo): the yarn laid over the hook from back to front.
- Chain (ch): yarn over, pull it through the loop on the hook.
- Slip stitch (sl st): hook into the stitch, yarn over, pull through the stitch and the
  loop on the hook in one go.
- Single crochet (US): hook into the stitch, yarn over, pull up a loop (two loops on the
  hook), yarn over, pull through both.
- Half double crochet (US): yarn over, hook into the stitch, yarn over, pull up a loop
  (three on the hook), yarn over, pull through all three.
- Double crochet (US): yarn over, hook into the stitch, yarn over, pull up a loop (three
  on the hook), yarn over, pull through two (two left), yarn over, pull through two.
- Treble (US): yarn over twice, hook into the stitch, yarn over, pull up a loop (four on
  the hook), then three times: yarn over, pull through two.
- Magic ring (magic circle): a loop of yarn the first round is worked into, pulled shut by
  its tail.
- Also: foundation chain (the first row of chains), turning chain (chains that lift the
  hook to the next row), the V (the two top strands of a stitch: front loop, back loop),
  working loop (the one on the hook).

Drawing a stitch being made (draw_steps; it waits for the skills drawing and
step-tutorials):
- One yarn, labelled "Yarn", drawn again in each step where it moved. The hook is a tool
  ({"tool": "hook", ...}), never a cord shaped like one. Stitches already made are kept.
- Start from the slip knot on a hook in the skill step-tutorials: keep its place and size,
  so the hook and the loop stay where the eye left them.
- Heights on everything. A loop on the hook has one leg over the hook and one under it:
  legs at 10 and 30 round a hook at 20.
- One move per picture: each yarn over and each pull through is its own step.

Drawing finished work:
- A row of chains is a looped line: the prolate cycloid under Strategies in the drawing
  guide. Draw four to six stitches and say that it repeats.
- Real crochet fabric is too dense to show every strand. Draw it loose, a few stitches
  wide, and say what you left out.

Traps:
- List the hook before the yarn in "cords". With the yarn first, a mask meant to lay the
  yarn over the hook can paint nothing, and check_masks still finds no problem; the only
  sign is a mask whose centre is "nothing painted".
- A slip knot is not an overhand knot. identify_knot must find no knot in its yarn.
- Left-handed crochet is the mirror image (hook from the left). Draw it only when asked.
