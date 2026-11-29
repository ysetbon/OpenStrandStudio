---
name: mask-repair
kind: guide
description: Masks in tight and crowded designs. What goes wrong where cords touch (a knot pulled tight, a stretched stitch, cords close together) and how to fix each place check_masks lists with edit_mask. Read it after tie_knot or anything crowded, and before the first edit_mask.
words: mask
tools: edit_mask
---
Masks (which strand is on top at a crossing) in tight and crowded designs:
- A tight knot's parts touch and its joints sit inside crossings, so a mask
  can paint over a strand beside its crossing, or a crossing can show half one
  way, half the other. tie_knot already fixes what is safe and lists what is
  left per step ("masks fixed", "masks left"). The same happens in any crowded
  design: stretched MxN stitches, Turk's heads with a small inner radius,
  designs whose cords lie close together.
- After tie_knot (and after drawing or loading anything crowded), call
  check_masks. For each problem it lists, call the edit_mask it names, with
  preview: true first when unsure; use its coordinates and names, never guess
  them. Prefer covers (uncover a strand) and around (one crossing) over a box:
  the tool shapes those along the strand's outline. Then render and look
  closely at each place you changed. Stop when check_masks finds nothing, or
  say what is left and why (some places need the strands moved apart).
  Not needed for a knot tie_knot drew loose from a checked drawing (a bend, a
  loop knot): its result says every mask is right. Render that one and look.
- Where a problem says neither the design nor a mask says which strand goes
  over, the check reads it from what most of the crossing shows: compare with
  the render and with what the person asked before you change it.
