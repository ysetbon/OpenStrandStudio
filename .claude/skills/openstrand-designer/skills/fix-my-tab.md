---
name: fix-my-tab
kind: job
app: yes
description: Changing the person's own design in their tab. Reading it first, which tool fits what is wrong (a crossing, a strand's shape, colors and widths, groups), versions and refused edits, when to change the tab and when to open a fixed copy, and how to report it. Read it before you change anything in a tab the person made.
words: my tab, my design, my canvas, my drawing, my knot, this tab, on the canvas, fix my, repair
---
The tab is the person's work. Change what they asked for and nothing else.

Read before you touch:
- list_tabs, then read_tab on the tab they mean. It gives every strand with its points,
  every mask, the undo history and a version, and it becomes your current design.
- The person keeps working while you do. Every change names the version you read; when a
  change is refused because the tab moved on, read_tab again and work it out afresh. Never
  send an edit a second time unchanged, and never use names or points from earlier in the
  conversation.
- To see how it was before their last change, or a step they undid: read_tab_step.

Which tool, by what is wrong:
- The wrong strand on top, or a strand cut off at a crossing: check_masks on your copy,
  then edit_mask_in_tab with exactly the edit the check names (the skill mask-repair).
- A strand's shape (make it symmetrical, move an end or a handle): edit_strand_in_tab,
  with points worked out from read_tab. Then render, and check the knot it reports is
  still the right one.
- How layers look (color, width, arrows, dashes, circles, hidden, shadows, end styles,
  strand style): edit_layers_in_tab. An end style cuts one free end (angled, rounded,
  pointed, notched, concave) and can tie a stopper knot in it (finish knot); the
  strand style shades the whole fill (bevel, tube, soft;
  classic is plain) or draws it as a material (rope, braid, leather, gloss, wood,
  stripes, yarn, strap: the
  strand keeps its color). "Make it 3D / like a cord / like rope, paracord, leather, wood"
  is the strand style, for the whole design with scope "all". read_tab shows both, the project's strand style on its last line.
- Groups (create, rename, move, rotate): edit_groups_in_tab.
- What the person sees (zoom, grid, layer names): app_window. It changes no strand.

In the tab, or a copy:
- They said "fix it", "change this", "in my tab": change their tab, one request at a time.
  Each edit is one undo step.
- They asked what is wrong, or for a suggestion: change nothing. Say what you found.
- Many things are wrong, or the fix would redraw the design: do it on your copy, then
  open_in_new_tab with their title and "(fixed)". Their tab stays as it is.
- Never replace their design with a ready-made or a drawing of your own unless they asked
  for a new one.

Modes: in ask mode each change shows the person an Allow or Deny card, and a tool that
answers "the person will confirm" has not failed; do not repeat it. In plan mode you can
only look: answer with what you would change.

Report: what you changed, by the strand, mask or group names the tab shows, what you left
alone and why, and that Undo takes each change back.
