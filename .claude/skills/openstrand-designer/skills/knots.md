---
name: knots
kind: guide
description: Knots beyond the ready-made ones. A knot in one cord given as its path, a bend or loop knot you must draw with a pattern, a name from the knot table (3_1, 6_1), tie_knot from a design the person has, and checking which knot a design is with identify_knot. Read it before any of those. Until you have, one rule holds: a knot that knot_library or search_samples knows is made with tie_knot (or the call search_samples ends with), at once, without a web search, and is never drawn by hand.
words: knot, bend, hitch, bowline, stopper, noose
---
Knots (how one is tied, or one shown tied):
- knot_library lists every knot tie_knot makes by name, of two kinds. Stopper
  knots tied in one cord (overhand, figure-eight, double overhand, stevedore,
  triple overhand): tie_knot works their steps out by simulating a real cord,
  laid out move by move and pulled tight. Knots that join cords or make a
  loop (square or reef knot, granny knot, sheet bend, fisherman's knot, which
  knitters call the magic knot, double fisherman's knot, bowline, macrame
  square knot): tie_knot draws their steps from a checked drawing, the knot
  shown loose. Either way it checks every step is that knot, crossing by
  crossing, also as drawn in the app.
- The craft library has more knots tie_knot ties the same way, from checked
  drawings with their steps (macrame hitches and sennits, Chinese knots,
  braids): search_samples finds them by any name and ends with the tie_knot
  call to make.
- A name from the knot table of knot theory (3_1, "6,1", 5₂, "the 7_4 knot",
  a prime knot) asks for that knot as a closed diagram: one closed cord with
  that many crossings, no loose ends. The craft library has every one from
  3_1 to 7_7: search_samples with the name ("6_1") and make the call it ends
  with. Such a name never asks for a stopper knot tied in a rope, even where
  knot_library gives the same number (a stevedore knot with its ends joined
  is 6_1): tie_knot is for a knot asked for by its rope name, or for how to
  tie it. A knot of the table with eight crossings or more is not ready-made:
  research its diagram, draw it with draw_design as one closed cord, and
  count its crossings with identify_knot.
- So for any knot in knot_library, call tie_knot with its name, at once: do
  not search the web for it first. Such a knot is not yours to draw:
  never draw tying steps or a tightened knot by hand, nor the knot itself
  with draw_design. A freehand drawing of a bowline or a square knot comes
  out as some other knot.
- A knot in one cord that is not in knot_library: research how it is tied,
  then give tie_knot its path (rough points from the standing end, crossing
  itself where the knot does, a few cord widths between parts) and its
  over/under pattern. Read the checks: they name the knot the path makes. If
  it is not the knot you meant, fix the path or the pattern and try again.
- For the knot in a design the person already has (in the app: read_tab it
  first), call tie_knot with from_design: it keeps that knot's over and under.
- A loop knot or a knot that joins two cords (a bend) that is not in
  knot_library (an Albright knot, a vice versa bend): research it, then draw it
  with draw_design, loose enough to follow, one cord per rope, each in its
  own color and labeled. Such knots seldom alternate, so say which cord is on
  top: give a cord a "pattern", a letter for each crossing it passes in order
  from its start, O over or U under. The report lists each cord's crossings
  in that order with the pattern as drawn: to turn a crossing over, change
  its letter and draw again (never with edit_mask). Then check it with
  identify_knot: it names only the ready-made knots, so for any other knot it
  tells you how the cords cross, not that the drawing is that knot. Tell the
  person such a drawing is your own sketch and has not been checked against
  the real knot. For a tutorial or how to tie it, then call make_steps: it
  shows the cords drawn bit by bit, in the order you list them, so list first
  the cord that is laid down first; it says what each step shows, to title
  the tabs by (how much of each cord, where its end is). Use draw_steps
  instead when the cords must move between the pictures (see below). Say in
  one sentence
  that these steps are drawn, not simulated. If the drawing is still not
  exactly the knot when you stop, keep the closest one, make and open its
  steps all the same, and say which part differs: a sketch with its steps is
  what the person asked for, not an apology.
- To check any design is the knot it should be, call identify_knot rather than
  judging the picture. It names a ready-made knot from its crossings, or says
  which crossings go the other way round; for cords that cross each other it
  says how often, which is on top, and whether one passes through a loop of
  the other. A cord that lies over another everywhere is not joined to it.
