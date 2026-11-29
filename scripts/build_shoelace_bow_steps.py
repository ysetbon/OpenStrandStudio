"""Make the craft library's shoelace bow, and the granny bow and slipped reef knot, step by step.

Run from any directory:
    python scripts/build_shoelace_bow_steps.py [--knot NAME] [--spec-only] [--out DIR]

The standard shoelace knot (bow knot), drawn after Wikipedia's diagram of it,
File:Shoelace_knot.svg (https://commons.wikimedia.org/wiki/File:Shoelace_knot.svg):
the left lace comes in from the left, the right lace from the right, two loops
stand up and the two ends hang down. Its twelve pictures:

1-4. The laces cross, the left one is tucked under the right one and up, and
     both ends are pulled: the first half knot.
5.   The right lace is folded into a loop.
6-7. The left lace goes up in front of the loop's legs, over the top and down
     behind the loop where it leaves the knot.
8-9. A loop of the left lace is pushed back across the knot, under the turn it
     just made, and drawn out.
10-12. Both loops are pulled until the knot is the one in the diagram.

The last step is the diagram's two paths exactly (the two parallel lines in
the middle, closer together there than a lace is wide, moved apart). Who lies
on top at each of its 13 crossings is read off the diagram, which draws those
parts again on top; each earlier step is the same pieces of lace before they
were made, so a crossing never turns over from one step to the next. With both
loops pulled out straight the knot is a square knot, not a granny
(tests/test_craft_library.py checks it with identify).

Two knots Wikipedia's articles on the shoelace knot and the reef knot describe
beside it are made from the same diagram:

- The granny bow: the left lace goes round the loop the other way, behind it
  first and then in front. That is the second half knot turned over: every
  crossing above the first half knot (the part of the diagram from just above
  its bottom crossings up) is the other way round, so with both loops pulled out
  it is a granny knot. It sits crooked and comes undone; shown to tell it apart.
- The slipped reef knot (half bow): only the right lace makes a loop. Once
  the left lace has gone round it and out to the left over the knot (step 7 of
  the bow) it is already a square knot with one end slipped; the bow's last
  move, a loop of the left lace pushed through the hole, is left out.
"""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'craft_library' / 'knots'
COLORS = {'Left lace': '#e8a33d', 'Right lace': '#2e7d1f'}
WIDTH = 20


def poly(d, step=4.0):
    """An SVG path (absolute M, H, L and C only) as points about step apart."""
    toks = re.findall(r'[MHLC]|-?[\d.]+', d)
    pts, i, cur, cmd = [], 0, None, None
    while i < len(toks):
        if toks[i] in 'MHLC':
            cmd = toks[i]
            i += 1
        if cmd == 'M':
            cur = (float(toks[i]), float(toks[i + 1]))
            i += 2
            pts.append(cur)
            cmd = 'L'
        elif cmd in 'HL':
            if cmd == 'H':
                nxt = (float(toks[i]), cur[1])
                i += 1
            else:
                nxt = (float(toks[i]), float(toks[i + 1]))
                i += 2
            n = max(1, int(math.dist(cur, nxt) / step))
            pts += [(cur[0] + (nxt[0] - cur[0]) * k / n, cur[1] + (nxt[1] - cur[1]) * k / n) for k in range(1, n + 1)]
            cur = nxt
        elif cmd == 'C':
            c = [float(t) for t in toks[i:i + 6]]
            i += 6
            p0, p1, p2, p3 = cur, (c[0], c[1]), (c[2], c[3]), (c[4], c[5])
            n = max(2, int((math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3)) / step))
            for k in range(1, n + 1):
                t = k / n
                u = 1 - t
                pts.append(tuple(u ** 3 * p0[j] + 3 * u * u * t * p1[j] + 3 * u * t * t * p2[j] + t ** 3 * p3[j]
                                 for j in range(2)))
            cur = p3
    return pts


def smooth(pts, step=4.0):
    """Points along a Catmull-Rom curve through pts: the pieces written by hand."""
    out = [pts[0]]
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        n = max(2, int(math.dist(p1, p2) / step))
        for k in range(1, n + 1):
            t = k / n
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in range(2)))
    return out


def cut(pts, upto=None, start=None):
    """The piece up to (or from) its point nearest a place."""
    k = min(range(len(pts)), key=lambda i: math.dist(pts[i], upto if upto is not None else start))
    return pts[:k + 1] if upto is not None else pts[k:]


# The diagram's two paths, in its own units (y up), cut into the pieces the steps are made of.
# The rings cross each other at X1 (893.9, 243.9) and X2 (893.9, 456.1), each inside a ring piece.
Y_STAND = poly('M66.6,273.2 H823.2')
Y_RING_BOT = poly('M823.2,273.2 C849.7,273.2,875.2,262.7,893.9,243.9 C922.1,215.8,960.2,200,1000,200 '
                  'C1082.8,200,1150,267.2,1150,350')
Y_RING_TOP = poly('M1150,350 C1150,432.8,1082.8,500,1000,500 C960.2,500,922.1,484.2,893.9,456.1 '
                  'C875.2,437.3,849.7,426.8,823.2,426.8')
Y_LEG_A = poly('M823.2,426.8 H752.5 C726,426.8,700.6,437.3,681.8,456.1 L461.4,676.5')
Y_LOOP = poly('M461.4,676.5 C423.9,714,373,735.1,320,735.1 C209.5,735.1,120,645.5,120,535.1 '
              'C120,424.6,209.5,335.1,320,335.1')
Y_LEG_B = poly('M320,335.1 H1250')
Y_TAIL = poly('M1250,335.1 C1276.5,335.1,1301.9,324.5,1320.7,305.8 L1490.7,135.8')
G_STAND = poly('M1721.3,273.2 H964.6')
G_RING_BOT = poly('M964.6,273.2 C938.1,273.2,912.7,262.7,893.9,243.9 C865.8,215.8,827.7,200,787.9,200 '
                  'C705,200,637.9,267.2,637.9,350')
G_RING_TOP = poly('M637.9,350 C637.9,432.8,705,500,787.9,500 C827.7,500,865.8,484.2,893.9,456.1 '
                  'C912.7,437.3,938.1,426.8,964.6,426.8')
G_LEG_A = poly('M964.6,426.8 H1035.4 C1061.9,426.8,1087.3,437.3,1106.1,456.1 L1340.4,690.4')
G_LOOP = poly('M1340.4,690.4 C1376,726,1424.4,746.1,1474.8,746.1 C1579.7,746.1,1664.8,661,1664.8,556.1 '
              'C1664.8,451.1,1579.7,366.1,1474.8,366.1')
G_LEG_B = poly('M1474.8,366.1 H544.8')
G_TAIL = poly('M544.8,366.1 C518.2,366.1,492.8,355.5,474.1,336.8 L284.1,146.8')

# Which piece is on top where two pieces cross: the diagram's 13 crossings (and the
# crossings of the earlier steps, which are some of them).
OVER = {frozenset(['Ystand', 'Gring']): 'Ystand', frozenset(['Yring', 'Gring']): 'Gring',
        frozenset(['Yring', 'Gstand']): 'Yring', frozenset(['Yring', 'GlegA']): 'Yring',
        frozenset(['Yring', 'GlegB']): 'Yring', frozenset(['Yring', 'YlegB']): 'Yring',
        frozenset(['YlegA', 'Gring']): 'YlegA', frozenset(['YlegB', 'Gring']): 'YlegB',
        frozenset(['GlegB', 'Gring']): 'GlegB', frozenset(['Ytail', 'Gstand']): 'Ytail',
        frozenset(['Gtail', 'YlegB']): 'Gtail', frozenset(['Gtail', 'Ystand']): 'Gtail',
        frozenset(['Yloop', 'Gtail']): 'Gtail', frozenset(['Ycross', 'Gcross']): 'Ycross'}
HALF_KNOT = {'Ycross', 'Gcross', 'Yend', 'Gend'}  # pieces of the steps before the first half knot is done
SECOND_HALF_FROM = 300  # the diagram's y above which everything belongs to the second half knot


def granny(raw, pa, pb):
    """The granny bow turns over every crossing of the second half knot and its loops."""
    return raw[1] > SECOND_HALF_FROM and not {pa, pb} & HALF_KNOT


# ---- from the diagram's units to the canvas ----
CENTRE = (893.9, 350.0)


def loosen(p, s, r0=260.0, r1=560.0):
    """The knot drawn looser: points near its centre pushed out by s, far ones left where they are.
    The map never folds the plane over, so what crosses what stays as it was."""
    r = math.dist(p, CENTRE)
    if s == 1 or r == 0 or r >= r1:
        return p
    f = s * r if r <= r0 else s * r0 + (r - r0) * (r1 - s * r0) / (r1 - r0)
    return (CENTRE[0] + (p[0] - CENTRE[0]) * f / r, CENTRE[1] + (p[1] - CENTRE[1]) * f / r)


def spread(y):
    """The diagram's two middle lines, 31 units apart, moved apart smoothly: two laces 20 px wide
    there would overlap."""
    d = y - 350
    return 350 + d + 28 * math.tanh(d / 22)


def canvas(p, s=1.0):
    x, y = loosen(p, s)
    return (round(40 + 0.7 * x, 1), round(40 + 0.7 * (820 - spread(y)), 1))


def crossing(a, b, c, d):
    r = (b[0] - a[0], b[1] - a[1])
    q = (d[0] - c[0], d[1] - c[1])
    den = r[0] * q[1] - r[1] * q[0]
    if abs(den) < 1e-9:
        return None
    t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    return (t, u) if 0 <= t < 1 and 0 <= u < 1 else None


def cords(laces, s=1.0, step=11.0, flip=None):
    """laces: {label: [(piece, points), ...]} in the diagram's units -> draw cords, every
    crossing given heights from OVER, turned the other way round where flip(place in the
    diagram, piece, piece) says so. Returns (cords, count of crossings)."""
    flat, where = {}, {}
    for label, pieces in laces.items():
        pts, names, raws = [], [], []
        for name, raw in pieces:
            q = [canvas(p, s) for p in raw]
            r = list(raw)
            if pts and math.dist(pts[-1], q[0]) < 1e-6:
                q, r = q[1:], r[1:]
            pts += q
            raws += r
            names += [name] * len(q)
        keep, run = [0], 0.0
        for i in range(1, len(pts)):
            run += math.dist(pts[i - 1], pts[i])
            if run >= step or i == len(pts) - 1:
                keep.append(i)
                run = 0.0
        flat[label] = ([pts[i] for i in keep], [names[i] for i in keep])
        where[label] = [raws[i] for i in keep]
    heights = {label: [0] * len(flat[label][0]) for label in flat}
    count = 0
    labels = list(flat)
    for i, l1 in enumerate(labels):
        for l2 in labels[i:]:
            (A, nA), (B, nB) = flat[l1], flat[l2]
            for a in range(len(A) - 1):
                for b in range(len(B) - 1):
                    if l1 == l2 and b <= a + 2:
                        continue
                    hit = crossing(A[a], A[a + 1], B[b], B[b + 1])
                    if not hit:
                        continue
                    pa, pb = nA[a + (hit[0] > 0.5)], nB[b + (hit[1] > 0.5)]
                    top = OVER.get(frozenset([pa, pb]))
                    if top is None:
                        raise SystemExit(f'no rule for {pa} crossing {pb} at {A[a]}')
                    if flip and flip(where[l1][a], pa, pb):
                        top = pb if top == pa else pa if top == pb else top
                    count += 1
                    for label, at, h in ((l1, a, 20 if pa == top else -20), (l2, b, 20 if pb == top else -20)):
                        for k in range(max(0, at - 1), min(len(heights[label]), at + 3)):
                            heights[label][k] = h
    made = [{'label': label, 'color': COLORS[label], 'width': WIDTH, 'points': [list(p) for p in flat[label][0]],
             'heights': heights[label]} for label in labels]
    return made, count


# ---- the steps ----
Y_END_HALF = smooth([(1150, 350), (1145, 440), (1190, 540), (1235, 650)])  # after the first half knot
G_END_HALF = smooth([(637.9, 350), (643, 440), (598, 540), (553, 650)])
Y_END_UP = smooth([(1150, 350), (1145, 440), (1168, 560), (1195, 690)])  # lying up across the new loop
Y_END_TOP = smooth([(1000, 500), (935, 535), (905, 640)])  # over the top, not yet behind
LEG_A_TO = (560, 577.9)
Y_END_LEFT = cut(Y_LEG_A, upto=LEG_A_TO) + smooth([LEG_A_TO, (500, 638)])[1:]
SMALL_LOOP = smooth([LEG_A_TO, (490, 625), (420, 590), (385, 500), (395, 400), (430, 350), (480, 335.1), (520, 335.1)])
SHORT_TAIL = smooth([(1250, 335.1), (1290, 322), (1318, 305)])

FINISHED = {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', Y_RING_TOP), ('YlegA', Y_LEG_A),
                          ('Yloop', Y_LOOP), ('YlegB', Y_LEG_B), ('Ytail', Y_TAIL)],
            'Right lace': [('Gstand', G_STAND), ('Gring', G_RING_BOT), ('Gring', G_RING_TOP), ('GlegA', G_LEG_A),
                           ('Gloop', G_LOOP), ('GlegB', G_LEG_B), ('Gtail', G_TAIL)]}
LOOPED = FINISHED['Right lace']
HALF = {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yend', Y_END_HALF)],
        'Right lace': [('Gstand', G_STAND), ('Gring', G_RING_BOT), ('Gend', G_END_HALF)]}
PULL = [[(200, 640), (130, 700), (60, 760)], [(1590, 700), (1660, 760), (1730, 820)]]

# (title, laces, how loose the knot is drawn, arrows in the diagram's units)
BOW = [
    ('Hold one lace in each hand',
     {'Left lace': [('Ycross', smooth([(66.6, 273.2), (500, 273.2), (700, 300), (800, 380), (830, 480)]))],
      'Right lace': [('Gcross', smooth([(1721.3, 273.2), (1288, 273.2), (1088, 300), (988, 380), (958, 480)]))]},
     1.0, [[(840, 500), (930, 560), (1030, 520), (1090, 450)]]),
    ('Cross the left lace over the right',
     {'Left lace': [('Ycross', smooth([(66.6, 273.2), (600, 273.2), (780, 320), (960, 420), (1080, 520)]))],
      'Right lace': [('Gcross', smooth([(1721.3, 273.2), (1188, 273.2), (1008, 320), (828, 420), (708, 520)]))]},
     1.0, [[(1095, 525), (1150, 400), (1060, 250), (930, 215), (870, 300)]]),
    ('Tuck it under the right lace and up', HALF, 1.6,
     [[(1240, 660), (1300, 760), (1360, 850)], [(548, 660), (488, 760), (428, 850)]]),
    ('Pull both ends: the first half knot', HALF, 1.0, []),
    ('Fold the right lace into a loop',
     {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', Y_END_UP)], 'Right lace': LOOPED},
     1.0, [[(1200, 700), (1150, 610), (1060, 545), (990, 530)]]),
    ('Bring the left lace up in front of the loop',
     {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', cut(Y_RING_TOP, upto=(1000, 500))),
                    ('Yring', Y_END_TOP)], 'Right lace': LOOPED},
     1.0, [[(900, 655), (860, 540), (840, 455), (780, 430)]]),
    ('Take it round behind the loop',
     {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', Y_RING_TOP), ('YlegA', Y_END_LEFT)],
      'Right lace': LOOPED},
     1.0, [[(470, 610), (410, 470), (470, 375), (700, 360), (1000, 360), (1200, 345)]]),
    ('Push a loop of it through the hole',
     {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', Y_RING_TOP),
                    ('YlegA', cut(Y_LEG_A, upto=LEG_A_TO)), ('Yloop', SMALL_LOOP),
                    ('YlegB', cut(Y_LEG_B, start=(520, 335.1))), ('Ytail', SHORT_TAIL)],
      'Right lace': LOOPED},
     1.0, [[(400, 560), (320, 650), (240, 720)]]),
    ('Draw the new loop out', FINISHED, 1.35, PULL),
    ('Pull both loops: the knot closes', FINISHED, 1.22, PULL),
    ('Keep pulling: the knot comes down', FINISHED, 1.1, PULL),
    ('Pull tight: the finished bow', FINISHED, 1.0, []),
]

# The slipped reef knot: after going round the loop the left lace's end runs out to the left over
# the knot (step 7 of the bow), which is already the square knot's second half; it is drawn out
# and pulled tight with the right lace's loop. Only that lace is slipped.
SLIP_END = cut(Y_LEG_A, upto=(752.5, 426.8)) + smooth([(752.5, 426.8), (600, 426.8), (460, 418), (330, 398)])[1:]
SLIPPED = {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', Y_RING_TOP), ('YlegA', SLIP_END)],
           'Right lace': LOOPED}
PULL_ONE = [[(320, 396), (220, 378), (120, 360)], [(1590, 700), (1660, 760), (1730, 820)]]
SLIPPED_REEF = BOW[:6] + [
    ('Round behind the loop, out to the left',) + BOW[6][1:3]
    + ([[(495, 630), (430, 540), (390, 450), (290, 420)]],),
    ('Draw the end out to the left', SLIPPED, 1.3, PULL_ONE),
    ('Pull the loop and the end: the half bow', SLIPPED, 1.0, []),
]

# The granny bow: the same pictures with the second half turned over, so the wrap goes the other way.
GRANNY = [(title, laces, s, arrows) for title, laces, s, arrows in BOW]
GRANNY[5] = ('Bring the left lace up behind the loop',) + GRANNY[5][1:]
GRANNY[6] = ('Take it round in front of the loop',) + GRANNY[6][1:]
GRANNY[11] = ('Pull tight: the granny bow',) + GRANNY[11][1:]

KNOTS = {'shoelace_bow': ('Shoelace bow', BOW, None),
         'granny_bow': ('Granny bow', GRANNY, granny),
         'slipped_reef_knot': ('Slipped reef knot', SLIPPED_REEF, None)}


def design(name='shoelace_bow'):
    title, plan, flip = KNOTS[name]
    steps = []
    for k, (step_title, laces, s, arrows) in enumerate(plan):
        made, count = cords(laces, s, flip=flip)
        step = {'title': step_title, 'cords': made}
        if arrows:
            step['arrows'] = [{'points': [list(canvas(p, s)) for p in a]} for a in arrows]
        steps.append(step)
        print(f'  {name} step {k + 1}: {count} crossings')
    return {'name': title, 'steps': steps}


def core(name='shoelace_bow'):
    """The finished knot with its loops pulled out straight: a square knot, or for the granny
    bow a granny knot."""
    laces = {'Left lace': [('Ystand', Y_STAND), ('Yring', Y_RING_BOT), ('Yring', Y_RING_TOP),
                           ('YlegA', smooth([(823.2, 426.8), (620, 426.8), (420, 426.8)]))],
             'Right lace': [('Gstand', G_STAND), ('Gring', G_RING_BOT), ('Gring', G_RING_TOP),
                            ('GlegA', smooth([(964.6, 426.8), (1170, 426.8), (1370, 426.8)]))]}
    return {'name': f'{KNOTS[name][0]}, loops pulled out', 'cords': cords(laces, flip=KNOTS[name][2])[0]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--knot', choices=sorted(KNOTS), action='append', help='only this knot (may repeat)')
    parser.add_argument('--spec-only', action='store_true', help='write the designs, do not draw them')
    parser.add_argument('--out', help='folder for the drawn steps instead of the library (to try them)')
    args = parser.parse_args(argv)
    for name in args.knot or list(KNOTS):
        spec_path = FOLDER / 'spec' / f'{name}.json'
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(json.dumps(design(name)) + '\n', encoding='utf-8')
        if args.spec_only:
            continue
        out = Path(args.out) / name if args.out else FOLDER / 'steps' / name
        subprocess.run([sys.executable, '-m', 'openstrand', 'draw-steps', str(spec_path), '--out-dir', str(out)],
                       cwd=ROOT, check=True)
        if not args.out:
            for picture in out.glob('step_*.png'):
                picture.unlink()
            (FOLDER / 'images').mkdir(exist_ok=True)
            (out / 'steps.png').replace(FOLDER / 'images' / f'{name}_steps.png')


if __name__ == '__main__':
    main()
