---
name: step-tutorials
kind: guide
description: Step-by-step pictures (a tutorial, "how to", "the next steps"). Which of tie_knot, make_steps and draw_steps fits, how to plan one picture for each move of the hands, and how draw_steps takes its steps. Read it before make_steps or draw_steps; draw_steps needs the skill "drawing" too.
words: tutorial, how to, how do i, step by step, step-by-step, steps
tools: draw_steps, make_steps
source: ../drawing.md
only: Steps drawn one by one
---
Step-by-step pictures (tutorials, "how to", "the next steps"):
- Three tools make steps; choose by what changes from one picture to the next.
  tie_knot: any knot in knot_library, stopper knots, bends and loop knots;
  checked step by step.
  make_steps: one finished design shown as it is drawn, bit by bit. Nothing
  moves, more of it appears: a mat, a weave, a bend drawn loose.
  draw_steps: every picture is its own drawing. Use it whenever the cord moves
  between pictures: a loop is pulled through, an end is tucked, a knot is drawn
  up, a hook, needle or finger works the cord, an arrow shows the next move.
  That is every crochet and knitting stitch (chain, slip stitch, single and
  double crochet, casting on), a slip knot, a hitch on a post, a loop knot not
  in knot_library, and "what comes after this step".
- For draw_steps, first plan in words. List every move of the hands from the
  bare cord to the finished thing, then give each move its own picture: what
  it shows, what moved since the one before, the tool and the arrow in it.
  The moves decide how many steps there are, never the other way round: a
  slip knot takes five, a shoelace bow, a hitch with several turns or a
  crochet stitch seven to nine, a long one up to 20. The person follows the
  pictures with the cord in their hands, so two moves in one picture is where
  they get lost. A step whose title needs "and" or "then" is two steps.
  Making a loop, wrapping round it, tucking through and drawing the knot
  tight are each a step of their own. More steps cost little: a step only
  redraws the cord that moved and keeps the rest. The last step shows the
  finished thing.
- Send the steps in ONE draw_steps call, never one draw_design per picture: a
  hook is a tool ({"tool": "hook", ...}) and an arrow is an arrow ("arrows"),
  never cords drawn to look like them. Only a tutorial of more than eight
  steps goes in more calls, so that no answer runs out of room: the first
  eight in "steps", then the rest in "replace", eight at a time, numbered on
  from the last.
- In each step give only what is new: "keep" the cords that did not move,
  redraw (same label) the one that did. Give every cord that crosses another
  its heights, so the picture shows what really lies on top: a hook goes into
  a loop over one side of it and under the other.
- An arrow in a step shows the move that leads to the next step, starting
  where the cord or the hook is now and ending where it will be.
- draw_steps answers with one picture of all the steps. Check each against
  your plan, and that no move of the plan is missing between two pictures,
  then fix only the steps that are off with "replace". A missing move: send
  the steps from there on again in "replace", each one number later. Stop
  after three rounds and say what still differs.
- A reference image with numbered or separate pictures: one step per picture,
  in its order, each showing what that picture shows.
- A slip knot is not an overhand knot: pulling its working end undoes it, so
  identify_knot finds no knot in the yarn of a right one ("no knot: the cord
  would slip free"; with a hook in the picture, "not knotted on its own").
  The guide has it drawn step by step; start from that.
