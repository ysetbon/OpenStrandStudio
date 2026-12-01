# Knot and link samples

Twenty-five classical knots and links as editable OpenStrandStudio projects, each with a picture of it on the real canvas (shadows included). They have nothing to do with the MxN stitches; each design is a smooth closed cord, or several, woven so that every cord alternates over and under along its whole length.

```
knot_samples/
├── knots/         single knots (15)
├── turks_heads/   ring knots (4)
├── links/         several linked rings (6)
└── celtic/        Celtic and Norse knotwork (3), see celtic/README.md
```

Each folder has a `json/` folder with the projects and an `images/` folder with the pictures, same file names.

## Knots (`knots/`)

| File | Knot | Crossings |
| --- | --- | --- |
| `trefoil_3_1` | Trefoil, 3₁ | 3 |
| `figure_eight_4_1` | Figure-eight, 4₁ | 4 |
| `cinquefoil_5_1` | Cinquefoil, 5₁ | 5 |
| `septafoil_7_1` | Septafoil, 7₁ | 7 |
| `three_twist_5_2` | Three-twist, 5₂ | 5 |
| `stevedore_6_1` | Stevedore, 6₁ | 6 |
| `knot_6_2` | 6₂ | 6 |
| `knot_6_3` | 6₃ | 6 |
| `knot_7_2` | 7₂ | 7 |
| `knot_7_3` | 7₃ | 7 |
| `knot_7_4` | 7₄ | 7 |
| `knot_7_5` | 7₅ | 7 |
| `knot_7_6` | 7₆ | 7 |
| `knot_7_7` | 7₇ | 7 |
| `triquetra` | Celtic triquetra: a trefoil threaded by a ring | 9 |

## Turk's heads (`turks_heads/`)

Ring knots woven in a round. Leads are the turns a cord makes around the ring and bights are the loops on its rim. A knot with *L* leads and *B* bights has *B × (L − 1)* crossings, which gives the trefoil (2 × 3) and the figure-eight (3 × 2) above as well.

| File | Knot | Crossings |
| --- | --- | --- |
| `carrick_mat_3x4` | Carrick mat, 3 leads × 4 bights | 8 |
| `turks_head_3x5` | 3 leads × 5 bights | 10 |
| `turks_head_4x3` | 4 leads × 3 bights | 9 |
| `turks_head_4x5` | 4 leads × 5 bights | 15 |

## Links (`links/`)

| File | Link | Crossings |
| --- | --- | --- |
| `hopf_link` | Hopf link, two rings | 2 |
| `solomons_knot` | Solomon's knot, two loops linked twice | 4 |
| `borromean_rings` | Borromean rings: no two are linked, yet the three cannot be separated | 6 |
| `interlaced_triangles` | Two interlaced triangles (a hexagram) | 6 |
| `five_ring_chain` | A chain of five rings | 8 |
| `six_link_necklace` | Six rings closed into a necklace | 12 |

## How they are built

`scripts/generate_knot_samples.py` draws each design as a dense centerline and fits it into the fewest attached strands, using the same fitting and weave solver as `scripts/generate_creative_samples.py`. Each project is reloaded and validated, then captured in an offscreen MainWindow. Regenerate everything from the repository root with:

```sh
python scripts/generate_knot_samples.py
```

The rosette knots follow `r = mean + swing · cos(B·θ / L)` for `L` turns, which is why a single formula covers the trefoil, cinquefoil, septafoil, figure-eight and the Turk's heads. The other ten knots of the table, 5₂ to 7₇, are smooth curves through control points traced from the usual (Rolfsen) table pictures and then evened out so the crossings are far apart and close to square; all ten are alternating knots, so the curve woven over and under is the knot. 7₃ is redrawn as a band of four twists arched over a column of three, and 7₄ keeps the half-turn symmetry of its picture. The weave solver reported no conflicts for any of the twenty-five designs. The triquetra has one minor warning, a short overlap between its ring and a lobe that is not a crossing.
