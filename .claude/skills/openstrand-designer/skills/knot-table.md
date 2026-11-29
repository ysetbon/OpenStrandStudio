---
name: knot-table
kind: job
description: Knots of the knot table of knot theory, by number. What 3_1 or 8_19 means, which are ready-made, how to draw one with eight crossings or more as a closed cord (torus knots by formula, the rest from the table's diagram), mirror images, and what identify_knot can and cannot confirm. Read it for any knot asked for by its number, or as a prime, torus or twist knot.
words: knot table, knot theory, prime knot, torus knot, twist knot, rolfsen, alexander polynomial, crossing number
---
A name such as 6_1, "6,1" or 5₂ is a knot of the knot table: the first number is how many
crossings its simplest picture has, the second its place among the knots with that many.
It asks for that knot as a closed diagram: one closed cord, no loose ends. It never asks
for a stopper knot tied in a rope, even where the two are related.

Ready-made: every knot from 3_1 to 7_7. search_samples with the name ("6_1") and make the
call it ends with. Links are samples too: hopf_link, solomons_knot, borromean_rings.

Names people use: 3_1 trefoil; 4_1 figure-eight knot; 5_1 cinquefoil (Solomon's seal
knot); 5_2 three-twist knot; 6_1 stevedore knot; 7_1 septafoil. Two trefoils joined make
the granny knot (both the same hand) or the square knot (mirror images): composite knots,
not in the table of prime knots.

Eight crossings or more are not ready-made:
1. Research the knot's diagram: how the cord runs and where it crosses itself. The knot
   tables on the web (the Knot Atlas, KnotInfo) show each one.
2. Draw it with draw_design as one closed cord.
   - A torus knot with two strands, T(2, n) with n odd (3_1, 5_1, 7_1, 9_1, 11_1): a
     formula. With p = 2 and q = n:
     x = 600 + (200 + 80*cos(q*t))*cos(p*t), y = 400 + (200 + 80*cos(q*t))*sin(p*t),
     "t0": 0.3, "t1": "2*pi + 0.3", closed. It crosses itself n times, alternating.
     Keep that start: from t0 = 0 the n = 5 curve is refused.
   - Any other knot: 10 to 20 points the cord passes through, crossing itself where the
     diagram does, crossings two cord widths apart or more.
3. Over and under. An alternating knot (every prime knot up to seven crossings, and
   8_1 to 8_18) is the default weave. A knot that does not alternate (8_19, 8_20, 8_21
   and many with more crossings) needs a pattern on the cord: O or U at each crossing it
   passes, read from the diagram.
4. Check with identify_knot. It counts the crossings and names the knot when it knows it.
   For a knot it does not name, the crossing count and the cord's pattern as drawn are
   what you compare with the table's diagram. Say then that the drawing is your own, made
   from the table's diagram, and has not been checked to be that knot.

Mirror images: swapping every over and under gives the mirror image, which for most knots
is a different knot (a left-handed and a right-handed trefoil). "weave":
"alternate_under_first" draws the mirror image of an alternating knot. When the person
names a hand, draw that one and say which you drew.

Traps:
- More crossings in your drawing than the name says: the drawing is not the simplest
  picture of the knot. Draw it again; do not explain it away.
- A request for "the 7_4 knot" is never the seventh sample in a list: search by the name.
