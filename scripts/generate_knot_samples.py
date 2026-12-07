"""Build the knot and link samples in knot_samples/ with the application's own serializer.

Run from any directory: python scripts/generate_knot_samples.py [--only NAME ...] [--no-preview]

Every design is a closed centerline (or several) fitted into attached strands by
the same code as the creative samples, then woven so each cord alternates over
and under along its whole length. Alternating diagrams of these curves are the
classical knots and links named after them.

Outputs, per category folder (knots, turks_heads, links):
    knot_samples/<category>/json/<name>.json     OpenStrandStudio project
    knot_samples/<category>/images/<name>.png    capture of the real canvas, with shadows
"""
import argparse
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

if not getattr(sys, 'frozen', False):  # an installed app has its modules inside
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_creative_samples as g
from generate_creative_samples import (ROOT, Scene, QApplication, serialize_project_state,
                                       validate, AppPreview, woven, MaskedStrand)
from sample_geometry import parametric, resample, spline

OUT = ROOT / 'knot_samples'
CENTRE = (600, 400)

TEAL, GOLD, ROSE, VIOLET, JADE, COPPER = '#257d98', '#e5a13b', '#d56272', '#6554a4', '#399780', '#b76c40'
INK, CRIMSON, SKY = '#2b3a67', '#c83e4d', '#4aa3df'


def turks_head(leads, bights, r_in, r_out, centre=CENTRE):
    """A rosette ring: r = mean + swing * cos(bights * theta / leads), leads turns around.

    leads and bights must be coprime. The curve is a single closed cord with
    bights * (leads - 1) crossings; woven alternately it is the Turk's head
    with that many leads and bights (2 x 3 is the trefoil, 3 x 2 the
    figure-eight, 3 x 4 the Carrick mat).
    """
    assert math.gcd(leads, bights) == 1
    mean, swing = (r_out + r_in) / 2, (r_out - r_in) / 2

    def point(t):
        r = mean + swing * math.cos(bights * t / leads)
        return centre[0] + r * math.sin(t), centre[1] - r * math.cos(t)
    return parametric(point, 0, math.tau * leads, closed=True, steps=9000)


def circle(centre, radius):
    return parametric(lambda t: (centre[0] + radius * math.cos(t), centre[1] + radius * math.sin(t)),
                      0, math.tau, closed=True, steps=2400)


def superellipse(centre, a, b, power=2.6, tilt=0.0):
    def point(t):
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / power), c)
        y = b * math.copysign(abs(s) ** (2 / power), s)
        return (centre[0] + x * math.cos(tilt) - y * math.sin(tilt),
                centre[1] + x * math.sin(tilt) + y * math.cos(tilt))
    return parametric(point, 0, math.tau, closed=True, steps=3600)


def rounded_polygon(centre, sides, reach, rounding, turn=0.0):
    """A regular polygon with rounded corners; reach is the distance to the farthest point."""
    inner = reach - rounding
    pts = []
    for k in range(sides):
        vertex = turn + math.tau * k / sides
        cx, cy = centre[0] + inner * math.cos(vertex), centre[1] + inner * math.sin(vertex)
        a0, a1 = vertex - math.pi / sides, vertex + math.pi / sides
        for j in range(61):
            a = a0 + (a1 - a0) * j / 60
            pts.append((cx + rounding * math.cos(a), cy + rounding * math.sin(a)))
    pts.append(pts[0])
    return resample(pts, 2.0)


def mirrored(half):
    """A closed curve symmetric about the canvas's vertical axis, from the half
    between its two points on the axis (the first and last)."""
    return half + [(2 * CENTRE[0] - x, y) for x, y in reversed(half[1:-1])]


def half_turned(half):
    """A closed curve that a half turn about the canvas centre maps onto
    itself, from the half that starts at the centre."""
    return half + [(2 * CENTRE[0] - x, 2 * CENTRE[1] - y) for x, y in reversed(half[1:])]


# The rest of the knot table up to seven crossings, as control points of a
# smooth closed curve (spline). Most are traced from the usual (Rolfsen) table
# pictures, then evened out so the crossings are far apart and close to square.
# All of these knots are alternating, so the curve woven over and under is the
# knot. 7_3 is drawn as a band of four twists arched over a column of three
# (Conway 4 3), symmetric about the vertical axis; 7_4 keeps the half-turn
# symmetry of its table picture.
THREE_TWIST_5_2 = [
    (555, 202), (659, 204), (764, 226), (839, 282), (882, 366), (889, 461), (871, 533), (814, 616),
    (720, 665), (634, 690), (584, 661), (559, 613), (564, 569), (588, 524), (614, 465), (631, 397),
    (607, 337), (572, 286), (537, 230), (536, 167), (578, 125), (645, 111), (701, 147), (718, 202),
    (693, 261), (633, 301), (563, 353), (541, 408), (560, 455), (601, 475), (643, 485), (674, 524),
    (666, 577), (559, 652), (477, 652), (409, 633), (342, 557), (311, 463), (324, 373), (356, 297),
    (402, 244), (469, 208)]
STEVEDORE_6_1 = [
    (415, 292), (363, 312), (321, 352), (312, 410), (370, 468), (455, 479), (546, 479), (631, 488),
    (691, 514), (734, 576), (726, 641), (675, 679), (599, 682), (521, 666), (469, 627), (435, 544),
    (421, 456), (409, 378), (399, 302), (402, 231), (449, 175), (538, 129), (645, 113), (713, 145),
    (752, 212), (784, 291), (817, 369), (850, 451), (877, 527), (884, 595), (852, 666), (789, 688),
    (736, 673), (694, 639), (661, 600), (644, 551), (658, 497), (720, 434), (781, 385), (850, 326),
    (888, 273), (875, 196), (808, 163), (731, 180), (657, 204), (581, 227), (503, 255)]
KNOT_6_2 = [
    (616, 168), (696, 215), (769, 258), (839, 309), (887, 380), (882, 452), (832, 515), (762, 561),
    (695, 592), (611, 607), (531, 594), (434, 570), (366, 534), (316, 470), (317, 386), (366, 321),
    (423, 275), (504, 224), (572, 178), (614, 139), (671, 113), (748, 118), (791, 164), (787, 228),
    (731, 278), (683, 312), (623, 359), (566, 407), (508, 465), (449, 513), (405, 571), (410, 626),
    (453, 669), (527, 681), (602, 688), (689, 686), (761, 647), (784, 592), (757, 520), (704, 473),
    (610, 426), (535, 383), (457, 335), (377, 282), (348, 213), (370, 158), (451, 129), (533, 130)]
KNOT_6_3 = [
    (613, 160), (523, 154), (440, 172), (363, 231), (322, 296), (337, 386), (413, 438), (503, 444),
    (587, 427), (675, 408), (762, 374), (841, 322), (888, 251), (874, 164), (805, 112), (724, 130),
    (674, 207), (660, 300), (654, 379), (671, 472), (657, 560), (605, 626), (532, 674), (452, 688),
    (370, 636), (325, 589), (310, 511), (326, 431), (364, 368), (432, 335), (494, 365), (538, 435),
    (579, 515), (642, 578), (718, 607), (804, 574), (841, 501), (850, 412), (821, 345), (763, 258),
    (698, 196)]
KNOT_7_2 = [
    (393, 215), (327, 247), (316, 327), (387, 393), (481, 423), (560, 449), (636, 495), (668, 567),
    (663, 654), (603, 690), (525, 656), (469, 565), (442, 483), (431, 399), (424, 322), (419, 241),
    (429, 159), (475, 118), (535, 110), (594, 121), (656, 176), (710, 222), (760, 265), (821, 292),
    (873, 334), (888, 410), (866, 477), (807, 501), (735, 498), (667, 491), (605, 516), (582, 579),
    (613, 630), (670, 653), (725, 652), (770, 635), (798, 578), (815, 504), (811, 438), (807, 375),
    (802, 313), (802, 251), (780, 190), (731, 146), (665, 131), (580, 170), (491, 200)]
KNOT_7_3 = [
    (600, 135), (648, 169), (674, 224), (721, 251), (782, 249), (832, 284), (870, 331), (890, 388),
    (887, 449), (871, 508), (844, 563), (805, 610), (758, 649), (699, 665), (639, 654), (588, 622),
    (563, 571), (606, 528), (639, 480), (599, 435), (551, 398), (503, 359), (463, 313), (441, 257),
    (445, 196), (493, 166), (548, 192), (600, 224)]
KNOT_7_4 = [
    (600, 400), (658, 317), (718, 230), (763, 166), (826, 138), (877, 169), (890, 237), (879, 310),
    (842, 381), (793, 442), (745, 520), (702, 578), (649, 626), (580, 650), (514, 643), (459, 604),
    (422, 535), (396, 452), (359, 374), (325, 293), (330, 220), (375, 175), (435, 180), (487, 234),
    (553, 335)]
KNOT_7_5 = [
    (431, 303), (504, 323), (580, 342), (642, 368), (665, 406), (642, 453), (593, 487), (527, 525),
    (477, 558), (457, 617), (497, 669), (575, 689), (660, 682), (719, 643), (667, 564), (623, 519),
    (587, 453), (565, 404), (575, 362), (621, 308), (678, 266), (724, 221), (762, 172), (755, 128),
    (702, 110), (638, 123), (591, 148), (546, 189), (493, 228), (423, 273), (368, 338), (334, 419),
    (332, 495), (380, 555), (425, 580), (486, 590), (555, 590), (635, 575), (708, 550), (779, 522),
    (845, 457), (872, 380), (850, 310), (801, 251), (754, 225), (698, 198), (633, 185), (554, 150),
    (495, 142), (419, 147), (374, 178), (357, 228), (378, 270)]
KNOT_7_6 = [
    (396, 366), (455, 382), (515, 376), (570, 362), (618, 348), (675, 342), (725, 348), (777, 359),
    (814, 355), (856, 322), (880, 271), (865, 214), (813, 181), (757, 180), (708, 202), (672, 253),
    (653, 329), (657, 395), (681, 456), (715, 525), (737, 602), (722, 661), (673, 689), (619, 677),
    (578, 621), (557, 547), (548, 477), (537, 412), (506, 350), (459, 304), (396, 294), (342, 334),
    (320, 405), (332, 478), (363, 545), (412, 597), (479, 621), (552, 618), (627, 605), (700, 590),
    (762, 563), (805, 510), (828, 435), (831, 361), (813, 299), (795, 238), (774, 170), (720, 125),
    (631, 111), (539, 114), (447, 127), (365, 161), (322, 233), (340, 315)]
KNOT_7_7 = [
    (450, 209), (483, 170), (559, 119), (631, 113), (700, 141), (745, 198), (774, 269), (787, 322),
    (812, 410), (826, 480), (831, 550), (821, 618), (780, 671), (715, 688), (650, 645), (605, 581),
    (576, 516), (551, 448), (531, 387), (509, 326), (477, 261), (420, 222), (354, 238), (313, 300),
    (321, 384), (362, 426), (435, 438), (501, 435), (579, 428), (653, 422), (723, 410), (796, 389),
    (861, 339), (890, 265), (868, 192), (798, 152), (711, 172), (675, 212), (664, 279), (670, 352),
    (669, 421), (665, 490), (645, 569), (583, 619), (516, 645), (448, 627), (402, 565), (388, 494),
    (392, 412), (398, 342), (415, 274)]

CATEGORIES = {'knots': 'Single knots', 'turks_heads': "Turk's heads", 'links': 'Links and chains'}


def scenes(only=None):
    def wanted(name):
        return only is None or name in only

    def ring_scene(name, category, leads, bights, r_in, r_out, color, width):
        s = Scene(name)
        s.category = category
        s.cord(turks_head(leads, bights, r_in, r_out), color, 'Knot', width, closed=True)
        s.interlace(woven())
        return s

    # --- single knots: the first rows of the knot table -------------------
    for name, leads, bights, r_in, r_out, color, width in [
            ('trefoil_3_1', 2, 3, 135, 290, TEAL, 30),
            ('figure_eight_4_1', 3, 2, 50, 290, ROSE, 28),
            ('cinquefoil_5_1', 2, 5, 175, 290, VIOLET, 26),
            ('septafoil_7_1', 2, 7, 205, 290, JADE, 22)]:
        if wanted(name):
            yield ring_scene(name, 'knots', leads, bights, r_in, r_out, color, width)

    for name, points, color, width in [
            ('three_twist_5_2', THREE_TWIST_5_2, COPPER, 28),
            ('stevedore_6_1', STEVEDORE_6_1, INK, 26),
            ('knot_6_2', KNOT_6_2, GOLD, 26),
            ('knot_6_3', KNOT_6_3, CRIMSON, 26),
            ('knot_7_2', KNOT_7_2, SKY, 24),
            ('knot_7_3', mirrored(KNOT_7_3), TEAL, 24),
            ('knot_7_4', half_turned(KNOT_7_4), ROSE, 24),
            ('knot_7_5', KNOT_7_5, VIOLET, 24),
            ('knot_7_6', KNOT_7_6, JADE, 24),
            ('knot_7_7', KNOT_7_7, COPPER, 24)]:
        if wanted(name):
            s = Scene(name)
            s.category = 'knots'
            s.cord(spline(points, closed=True), color, 'Knot', width, closed=True)
            s.interlace(woven())
            yield s

    # --- Turk's heads: the ring knots sailors weave -----------------------
    for name, leads, bights, r_in, r_out, color, width in [
            ('carrick_mat_3x4', 3, 4, 125, 290, COPPER, 26),
            ('turks_head_3x5', 3, 5, 135, 290, TEAL, 22),
            ('turks_head_4x3', 4, 3, 110, 290, GOLD, 26),
            ('turks_head_4x5', 4, 5, 150, 300, INK, 20)]:
        if wanted(name):
            yield ring_scene(name, 'turks_heads', leads, bights, r_in, r_out, color, width)

    # --- links: several closed cords, each alternating ---------------------
    if wanted('hopf_link'):
        s = Scene('hopf_link')
        s.category = 'links'
        cx, cy = CENTRE
        s.cord(circle((cx - 115, cy), 205), TEAL, 'Ring A', 30, closed=True)
        s.cord(circle((cx + 115, cy), 205), GOLD, 'Ring B', 30, closed=True)
        s.interlace(woven())
        yield s

    if wanted('solomons_knot'):
        s = Scene('solomons_knot')
        s.category = 'links'
        s.cord(superellipse(CENTRE, 300, 175), VIOLET, 'Loop A', 30, closed=True)
        s.cord(superellipse(CENTRE, 175, 300), GOLD, 'Loop B', 30, closed=True)
        s.interlace(woven())
        yield s

    if wanted('borromean_rings'):
        s = Scene('borromean_rings')
        s.category = 'links'
        for k, color in enumerate([CRIMSON, SKY, GOLD]):
            a = math.radians(-90 + 120 * k)
            s.cord(circle((CENTRE[0] + 120 * math.cos(a), CENTRE[1] + 120 * math.sin(a) + 20), 205),
                   color, f'Ring {k + 1}', 28, closed=True)
        s.interlace(woven())
        yield s

    if wanted('interlaced_triangles'):
        s = Scene('interlaced_triangles')
        s.category = 'links'
        s.cord(rounded_polygon(CENTRE, 3, 300, 55, turn=-math.pi / 2), INK, 'Triangle up', 28, closed=True)
        s.cord(rounded_polygon(CENTRE, 3, 300, 55, turn=math.pi / 2), GOLD, 'Triangle down', 28, closed=True)
        s.interlace(woven())
        yield s

    if wanted('five_ring_chain'):
        s = Scene('five_ring_chain')
        s.category = 'links'
        for k, color in enumerate([SKY, GOLD, CRIMSON, JADE, VIOLET]):
            s.cord(circle((CENTRE[0] + (k - 2) * 155, CENTRE[1] + (35 if k % 2 else -35)), 108),
                   color, f'Ring {k + 1}', 24, closed=True)
        s.interlace(woven())
        yield s

    if wanted('six_link_necklace'):
        s = Scene('six_link_necklace')
        s.category = 'links'
        colors = [TEAL, GOLD, ROSE, VIOLET, JADE, COPPER]
        for k in range(6):
            a = math.radians(-90 + 60 * k)
            s.cord(circle((CENTRE[0] + 215 * math.cos(a), CENTRE[1] + 215 * math.sin(a)), 135),
                   colors[k], f'Link {k + 1}', 24, closed=True)
        s.interlace(woven())
        yield s

    if wanted('triquetra'):
        s = Scene('triquetra')
        s.category = 'knots'
        s.cord(turks_head(2, 3, 110, 300), JADE, 'Trefoil', 28, closed=True)
        s.cord(circle(CENTRE, 252), GOLD, 'Ring', 24, closed=True)
        s.interlace(woven())
        yield s


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='*')
    parser.add_argument('--no-preview', action='store_true')
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    canvas = SimpleNamespace(selected_strand=None, shadow_enabled=True, show_control_points=False)
    preview = None
    for scene in scenes(args.only):
        data = serialize_project_state(scene.strands, scene.groups, canvas)
        assert len(data['strands']) == len(scene.strands)
        folder = args.out / scene.category
        (folder / 'json').mkdir(parents=True, exist_ok=True)
        path = folder / 'json' / (scene.name + '.json')
        path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
        loaded = validate(json.loads(path.read_text(encoding='utf-8')))
        if not args.no_preview:
            (folder / 'images').mkdir(exist_ok=True)
            preview = preview or AppPreview()
            preview.capture(json.loads(path.read_text(encoding='utf-8')), folder / 'images' / (scene.name + '.png'))
        for warning in scene.warnings:
            print('  WARNING', *warning)
        print(f'{scene.name}: {len(loaded)} layers, {sum(isinstance(s, MaskedStrand) for s in loaded)} masks, '
              f'{len(scene.groups)} groups, weave conflicts {getattr(scene, "woven_conflicts", "?")}', flush=True)
    if preview:
        preview.close()


if __name__ == '__main__':
    main()
