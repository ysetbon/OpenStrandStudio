"""Scenes for the materials of Strand Style (Rope, Braid, Leather, Gloss, Wood,
Stripes, Yarn, Strap): one small picture per situation a strand can be in.

A scene is built for a material, on the stand-in canvas of test_strand_style
with the app's own Strand, AttachedStrand and MaskedStrand, so it paints with
the code the app paints with. Two things read the scenes:

* tests/test_strand_texture_scenes.py checks every scene with every material
  (the pattern shows, it stays inside the fill, nothing fails while painting,
  a kept pattern is never stale).
* tests/strand_texture_gallery.py paints them into a page a person looks
  through.

A scene that is about a change (a drag, hiding a layer, folding a start edge)
returns the change as a third value. ``Scene.make`` paints the scene once
before it applies the change, as the app has painted the strand before a
person drags it; with ``warm=False`` the change is applied to strands that
were never painted, which is what the result must look like.
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
TESTS_DIR = Path(__file__).resolve().parent
for folder in (SRC_DIR, TESTS_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from PyQt5.QtCore import QPointF
from PyQt5.QtGui import QColor, QImage, QPainter

import strand_style
from attached_strand import AttachedStrand
from masked_strand import MaskedStrand
from test_strand_style import FILL, FILL2, StyleCanvas, make_strand

MATERIALS = ('rope', 'braid', 'leather', 'gloss', 'wood', 'stripes', 'yarn', 'strap')
SIZE = (420, 260)
CLEAR = QColor(0, 0, 0, 0)

# A material that is not the one a scene is built for (a mask's own look, a strand's own look)
OTHER = {'rope': 'wood', 'braid': 'stripes', 'leather': 'rope', 'gloss': 'yarn', 'wood': 'braid',
         'stripes': 'leather', 'yarn': 'strap', 'strap': 'gloss'}


class Scene:
    def __init__(self, key, group, title, look_for, build, plain=False, tinted=True, zoom=1.0):
        self.key = key
        self.group = group
        self.title = title
        self.look_for = look_for  # what a person looking at the picture checks
        self.build = build
        self.plain = plain        # the pattern must not show at all
        self.tinted = tinted      # every fill is a colour, not a grey (the fill can be told from strokes)
        self.zoom = zoom

    def make(self, material, warm=True):
        """(canvas, layers) of the scene. A scene about a change is painted
        once before the change when ``warm``."""
        built = self.build(material)
        canvas, layers = built[0], list(built[1])
        if len(built) > 2:
            if warm:
                paint(self, layers)
            changed = built[2]()
            if changed is not None:
                layers = list(changed)
        return canvas, layers


SCENES = []


def scene(key, group, title, look_for, **options):
    def register(build):
        SCENES.append(Scene(key, group, title, look_for, build, **options))
        return build
    return register


def paint(scene_, layers, scale=1, size=SIZE):
    """The scene's layers on white, at the scene's zoom about the middle,
    ``scale`` device pixels to the pixel."""
    image = QImage(size[0] * scale, size[1] * scale, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor('white'))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(scale, scale)
    if scene_.zoom != 1.0:
        painter.translate(size[0] / 2.0, size[1] / 2.0)
        painter.scale(scene_.zoom, scene_.zoom)
        painter.translate(-size[0] / 2.0, -size[1] / 2.0)
    for layer in layers:
        layer.draw(painter)
    painter.end()
    return image


# ----------------------------------------------------------------------------
# Building blocks
# ----------------------------------------------------------------------------
def canvas_for(material, **values):
    """A canvas whose project look is the material (``values`` change the record)."""
    canvas = StyleCanvas(default=material)
    if values:
        canvas.default_strand_style = strand_style.normalize_style(dict(canvas.default_strand_style, **values))
    return canvas


def own(material, **values):
    """A record of a strand's own."""
    return strand_style.normalize_style(dict(strand_style.preset_style(material), **values))


def add(canvas, start, end, cp1=None, cp2=None, width=40, name="1_1", color=FILL, stroke_width=3):
    strand = make_strand(start=start, end=end, cp1=cp1 or start, cp2=cp2 or end, width=width,
                         stroke_width=stroke_width, layer_name=name, color=color)
    canvas.add(strand)
    return strand


def attach(canvas, parent, side, to, name, folded=True, width=None):
    """A strand attached to ``parent`` at its end (side 1) or start (side 0).
    ``folded``: the start edge of the new strand is folded over (the joint
    shows its rounded outline); unfolded, the two run into one another."""
    child = AttachedStrand(parent, parent.end if side == 1 else parent.start, side)
    child.update(QPointF(*to))
    child.layer_name = name
    child.shadow_only = False
    if width is not None:
        child.width = width
    circles = list(parent.has_circles)
    circles[side] = True
    parent.has_circles = circles
    child.has_circles = [True, False]
    if child not in parent.attached_strands:
        parent.attached_strands.append(child)
    canvas.add(child)
    if not folded:
        child.start_circle_stroke_color = QColor(CLEAR)
    for strand in (parent, child):
        strand.update_shape()
    return child


def chain(canvas, points, name="1", folded=False, width=40, color=FILL):
    """Strands attached end to start through ``points``."""
    strands = [add(canvas, points[0], points[1], width=width, name=f"{name}_1", color=color)]
    for index, point in enumerate(points[2:]):
        strands.append(attach(canvas, strands[-1], 1, point, f"{name}_{index + 2}", folded=folded))
    return strands


def crossing(canvas, top_first=True):
    """A lying strand 1_1, a standing strand 2_1 and the mask that puts one
    of them on top where they cross."""
    lying = add(canvas, (40, 130), (380, 130), (150, 95), (270, 165), name="1_1")
    standing = add(canvas, (210, 20), (210, 240), (245, 90), (175, 170), name="2_1", color=FILL2)
    mask = MaskedStrand(lying, standing) if top_first else MaskedStrand(standing, lying)
    canvas.add(mask)
    return lying, standing, mask


def reshape(*strands):
    for strand in strands:
        strand.update_shape()
        if hasattr(strand, 'update_side_line'):
            strand.update_side_line()


# ----------------------------------------------------------------------------
# One strand
# ----------------------------------------------------------------------------
@scene('single', 'One strand', 'A curved strand',
       'The pattern follows the curve from one end to the other, with no gap and nothing outside the strand.')
def _single(material):
    canvas = canvas_for(material)
    return canvas, [add(canvas, (40, 180), (380, 80), (150, 0), (270, 260))]


@scene('hairpin', 'One strand', 'A hairpin turn',
       'The pattern goes round the tight turn. On the inside of the turn it may thin out, but it must not '
       'spill outside the strand or leave a bare stretch on the straight parts.')
def _hairpin(material):
    canvas = canvas_for(material)
    return canvas, [add(canvas, (150, 240), (270, 240), (120, -45), (300, -45), width=36)]


@scene('self_crossing', 'One strand', 'A strand that crosses itself',
       'Both passes of the loop carry the pattern; the upper pass covers the lower one cleanly.')
def _self_crossing(material):
    canvas = canvas_for(material)
    return canvas, [add(canvas, (60, 225), (360, 225), (540, -30), (-120, -30), width=34)]


@scene('widths', 'One strand', 'Thin, medium and thick',
       'The pattern grows with the strand: the same look on a 10 px, a 30 px and a 70 px strand.')
def _widths(material):
    canvas = canvas_for(material)
    return canvas, [add(canvas, (30, 35), (390, 35), (150, 20), (270, 50), width=10, stroke_width=2, name="1_1"),
                    add(canvas, (30, 95), (390, 95), (150, 80), (270, 110), width=30, name="2_1"),
                    add(canvas, (30, 190), (390, 190), (150, 170), (270, 210), width=70, stroke_width=4, name="3_1")]


@scene('colours', 'One strand', 'Black, white, dark and pale strands',
       'The pattern shows on every colour: lighter marks on the black strand, darker ones on the white strand. '
       'Each strand keeps its own colour.', tinted=False)
def _colours(material):
    canvas = canvas_for(material)
    colours = ('#000000', '#FFFFFF', '#1B2A49', '#FFF3B0')
    return canvas, [add(canvas, (30, 38 + 61 * row), (390, 38 + 61 * row), (150, 28 + 61 * row), (270, 48 + 61 * row),
                        width=34, name=f"{row + 1}_1", color=QColor(colour))
                    for row, colour in enumerate(colours)]


@scene('see_through', 'One strand', 'A see-through strand',
       'A strand whose colour is see-through stays plain: no pattern and no shading on it.', plain=True)
def _see_through(material):
    canvas = canvas_for(material)
    return canvas, [add(canvas, (40, 180), (380, 80), (150, 0), (270, 260), color=QColor(200, 170, 230, 120))]


@scene('short', 'One strand', 'Very short strands',
       'A strand shorter than its own width still shows a piece of the pattern and nothing spills out.')
def _short(material):
    canvas = canvas_for(material)
    return canvas, [add(canvas, (60, 130), (78, 130), name="1_1"), add(canvas, (160, 130), (205, 130), name="2_1"),
                    add(canvas, (290, 130), (370, 130), name="3_1")]


# ----------------------------------------------------------------------------
# Attached strands
# ----------------------------------------------------------------------------
@scene('attached_folded', 'Attached strands', 'Attached at the end, start edge folded over',
       'The second strand starts with a rounded edge lying over the first. The pattern runs up to that edge '
       'on the first strand and goes on from it on the second.')
def _attached_folded(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    return canvas, [parent, attach(canvas, parent, 1, (370, 60), "1_2", folded=True)]


@scene('attached_unfolded', 'Attached strands', 'Attached at the end, start edge unfolded',
       'The two strands run into one another like one strand with a bend: the pattern carries on round the '
       'bend without a visible seam or a bare wedge.')
def _attached_unfolded(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    return canvas, [parent, attach(canvas, parent, 1, (370, 60), "1_2", folded=False)]


@scene('attached_start', 'Attached strands', 'Attached at the start of a strand',
       'A strand attached to the START of another: the pattern still reads as one cord through the joint '
       '(the lean of a rope or a stripe does not flip at the joint).')
def _attached_start(material):
    canvas = canvas_for(material)
    parent = add(canvas, (210, 170), (380, 170))
    return canvas, [parent, attach(canvas, parent, 0, (50, 60), "1_2", folded=False)]


@scene('chain', 'Attached strands', 'A chain of five strands',
       'Five strands attached one after another look like one cord: the pattern is unbroken through all '
       'four joints.')
def _chain(material):
    canvas = canvas_for(material)
    return canvas, chain(canvas, [(25, 60), (120, 60), (205, 130), (290, 60), (380, 110), (300, 215)], width=34)


LONG = 230      # more strands than any walk up a chain was once cut off at (200)


def long_chain(material, count=LONG):
    """``count`` strands attached end to start: rows of seventeen in a line,
    each row joined to the next by one strand down, the rows running to and
    fro (laid out for a view at half size). Returns (canvas, strands)."""
    canvas = canvas_for(material)
    points = []
    row = 0
    while len(points) < count + 1:
        across = [-181 + 46 * column for column in range(18)]
        points.extend((x, -110 + 40 * row) for x in (across if row % 2 == 0 else reversed(across)))
        row += 1
    points = points[:count + 1]
    strands = [add(canvas, points[0], points[1], width=16, name="1_1")]
    for index, point in enumerate(points[2:]):
        strands.append(attach(canvas, strands[-1], 1, point, f"1_{index + 2}", folded=False))
    return canvas, strands


@scene('long_chain', 'Attached strands', 'A chain of 230 strands',
       'One cord running to and fro in rows of seventeen strands, seen at half size. The pattern runs on through '
       'every joint to the last strand; it does not start again anywhere, also not in the twelfth row, where the '
       '200th strand is.', zoom=0.5)
def _long_chain(material):
    return long_chain(material)


@scene('three_on_joint', 'Attached strands', 'Two strands attached at the same end',
       'Both branches carry the pattern on from the first strand; the joint has no hole and no patch of plain '
       'colour.')
def _three_on_joint(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 130), (210, 130))
    return canvas, [parent, attach(canvas, parent, 1, (375, 45), "1_2", folded=False),
                    attach(canvas, parent, 1, (375, 215), "1_3", folded=False)]


@scene('u_turn', 'Attached strands', 'A joint that turns back',
       'The second strand turns back along the first. Its folded start edge is a clean round cap; the '
       'pattern of the first strand ends under it.')
def _u_turn(material):
    canvas = canvas_for(material)
    parent = add(canvas, (60, 95), (310, 95))
    return canvas, [parent, attach(canvas, parent, 1, (80, 185), "1_2", folded=True)]


@scene('joint_widths', 'Attached strands', 'A thinner strand attached to a thicker one',
       'Each strand shows the pattern at its own size; the thin strand starts cleanly on the thick one.')
def _joint_widths(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170), width=46)
    return canvas, [parent, attach(canvas, parent, 1, (370, 60), "1_2", folded=True, width=22)]


# ----------------------------------------------------------------------------
# Dragging: the scene is painted, then changed as a drag changes it
# ----------------------------------------------------------------------------
@scene('drag_end', 'Dragging', 'After dragging an end',
       'The end was dragged down and to the right after the strand had been painted. The pattern is laid '
       'out along the new shape, with no leftover of the old one.')
def _drag_end(material):
    canvas = canvas_for(material)
    strand = add(canvas, (40, 110), (330, 110), (140, 60), (240, 160))

    def drag():
        strand.end = QPointF(380, 215)
        reshape(strand)
    return canvas, [strand], drag


@scene('drag_handles', 'Dragging', 'After dragging both control points',
       'Both handles were dragged after the strand had been painted: the pattern follows the new curve.')
def _drag_handles(material):
    canvas = canvas_for(material)
    strand = add(canvas, (40, 130), (380, 130), (150, 130), (270, 130))

    def drag():
        strand.control_point1 = QPointF(120, -20)
        strand.control_point2 = QPointF(300, 280)
        reshape(strand)
    return canvas, [strand], drag


@scene('drag_joint', 'Dragging', 'After dragging a joint',
       'The joint of two attached strands was dragged: both strands follow and the pattern still runs '
       'through the joint.')
def _drag_joint(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 200), (200, 200))
    child = attach(canvas, parent, 1, (380, 200), "1_2", folded=False)

    def drag():
        parent.end = QPointF(210, 70)
        child.start = QPointF(210, 70)
        reshape(parent, child)
    return canvas, [parent, child], drag


@scene('drag_far_end', 'Dragging', 'After dragging the far end of the first strand',
       'The first strand got longer, so the pattern on the attached strand moved along with it: it still '
       'carries on from the first strand, not from where it was.')
def _drag_far_end(material):
    canvas = canvas_for(material)
    parent = add(canvas, (120, 170), (230, 170))
    child = attach(canvas, parent, 1, (380, 70), "1_2", folded=False)

    def drag():
        parent.start = QPointF(30, 215)
        parent.control_point1 = QPointF(30, 215)
        reshape(parent, child)
    return canvas, [parent, child], drag


@scene('attach_later', 'Dragging', 'A strand attached after the first was painted',
       'The first strand was painted on its own, then a strand was attached to its end: the new strand '
       'carries the pattern on and the first strand shows no leftover end.')
def _attach_later(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    layers = [parent]

    def attach_now():
        return [parent, attach(canvas, parent, 1, (370, 60), "1_2", folded=False)]
    return canvas, layers, attach_now


@scene('attached_removed', 'Dragging', 'After deleting the attached strand',
       'The attached strand was deleted: the first strand is a plain strand again, its pattern running to a '
       'square end.')
def _attached_removed(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (300, 100), (130, 170), (220, 100))
    child = attach(canvas, parent, 1, (380, 210), "1_2", folded=False)

    def remove():
        canvas.strands.remove(child)
        parent.attached_strands.remove(child)
        parent.has_circles = [False, False]
        reshape(parent)
        return [parent]
    return canvas, [parent, child], remove


# ----------------------------------------------------------------------------
# Masks
# ----------------------------------------------------------------------------
@scene('mask', 'Masks', 'A crossing with a mask',
       'The lying strand is on top at the crossing. Its pattern runs straight through the crossing, lined '
       'up with the pattern on both sides.')
def _mask(material):
    canvas = canvas_for(material)
    return canvas, list(crossing(canvas))


@scene('mask_swapped', 'Masks', 'The mask the other way round',
       'The standing strand is on top at the crossing: its pattern runs through, lined up above and below.')
def _mask_swapped(material):
    canvas = canvas_for(material)
    return canvas, list(crossing(canvas, top_first=False))


@scene('mask_erased', 'Masks', 'A mask with part of it erased',
       'The left half of the mask is erased: there the standing strand shows on top with its own pattern, '
       'and the lying strand is on top only in the right half.')
def _mask_erased(material):
    canvas = canvas_for(material)
    lying, standing, mask = crossing(canvas)
    mask.deletion_rectangles = [{'top_left': (170, 90), 'top_right': (210, 90), 'bottom_right': (210, 175),
                                 'bottom_left': (170, 175)}]
    if hasattr(mask, 'force_shadow_update'):
        mask.force_shadow_update()
    return canvas, [lying, standing, mask]


@scene('mask_own_style', 'Masks', 'A mask with a look of its own',
       'The mask was given another material than its strand: inside the crossing the other material shows, '
       'outside it the strand keeps the project material.')
def _mask_own_style(material):
    canvas = canvas_for(material)
    lying, standing, mask = crossing(canvas)
    mask.strand_style = own(OTHER[material])
    return canvas, [lying, standing, mask]


@scene('mask_drag', 'Masks', 'After dragging the strand under a mask',
       'The top strand was bent after the crossing had been painted. The mask follows it and the pattern '
       'inside the crossing lines up with the strand again.')
def _mask_drag(material):
    canvas = canvas_for(material)
    lying, standing, mask = crossing(canvas)

    def drag():
        lying.control_point1 = QPointF(150, 30)
        lying.control_point2 = QPointF(270, 230)
        reshape(lying)
        if hasattr(mask, 'force_shadow_update'):
            mask.force_shadow_update()
    return canvas, [lying, standing, mask], drag


@scene('mask_on_attached', 'Masks', 'A mask on an attached strand',
       'The strand on top at the crossing is the second strand of a chain. The pattern in the crossing '
       'belongs to that chain: it lines up with the strand on both sides.')
def _mask_on_attached(material):
    canvas = canvas_for(material)
    parent = add(canvas, (30, 60), (130, 130))
    child = attach(canvas, parent, 1, (390, 130), "1_2", folded=False)
    standing = add(canvas, (260, 20), (260, 240), (290, 90), (230, 170), name="2_1", color=FILL2)
    mask = MaskedStrand(child, standing)
    canvas.add(mask)
    return canvas, [parent, child, standing, mask]


# ----------------------------------------------------------------------------
# Ends
# ----------------------------------------------------------------------------
END_SHAPES = ({'shape': 'angled', 'tilt': 30}, {'shape': 'rounded', 'depth': 0.6}, {'shape': 'pointed', 'depth': 0.8},
              {'shape': 'notched', 'depth': 0.6}, {'shape': 'concave', 'depth': 0.6})


@scene('end_shapes', 'Ends', 'Styled ends: angled, rounded, pointed, notched, concave',
       'Top to bottom: angled, rounded, pointed, notched and concave ends on both sides. The pattern fills '
       'each end shape to its tip and never sticks out past the outline.')
def _end_shapes(material):
    canvas = canvas_for(material)
    layers = []
    for row, shape in enumerate(END_SHAPES):
        strand = add(canvas, (70, 30 + 50 * row), (350, 30 + 50 * row), width=30, name=f"{row + 1}_1")
        strand.set_end_style(0, dict(shape))
        strand.set_end_style(1, dict(shape))
        layers.append(strand)
    return canvas, layers


@scene('end_offsets', 'Ends', 'Ends moved out and in',
       'Top: a pointed end pushed 40 px out and a straight start pulled 30 px in. Bottom: a notched end '
       'pushed out. The pattern reaches exactly as far as the strand does.')
def _end_offsets(material):
    canvas = canvas_for(material)
    first = add(canvas, (90, 85), (300, 85), name="1_1")
    first.set_end_style(1, {'shape': 'pointed', 'depth': 0.8, 'offset': 40})
    first.set_end_style(0, {'shape': 'straight', 'offset': -30})
    second = add(canvas, (60, 180), (300, 180), name="2_1")
    second.set_end_style(1, {'shape': 'notched', 'depth': 0.7, 'offset': 35})
    return canvas, [first, second]


@scene('end_after_drag', 'Ends', 'A styled end after dragging it',
       'The pointed end was dragged after the strand had been painted: the point and the pattern in it '
       'moved with the end.')
def _end_after_drag(material):
    canvas = canvas_for(material)
    strand = add(canvas, (50, 90), (300, 90))
    strand.set_end_style(1, {'shape': 'pointed', 'depth': 0.8})

    def drag():
        strand.end = QPointF(350, 200)
        strand.control_point2 = QPointF(300, 110)
        reshape(strand)
    return canvas, [strand], drag


# ----------------------------------------------------------------------------
# Hiding and folding
# ----------------------------------------------------------------------------
@scene('hidden_middle', 'Hide and fold', 'The middle strand of a chain hidden',
       'The middle strand was hidden after the chain had been painted. The two strands left end cleanly '
       'where it was, each with its own pattern, and nothing of the hidden strand is painted.')
def _hidden_middle(material):
    canvas = canvas_for(material)
    strands = chain(canvas, [(30, 190), (150, 190), (270, 70), (390, 70)])

    def hide():
        strands[1].is_hidden = True
        reshape(*strands)
    return canvas, strands, hide


@scene('hidden_first', 'Hide and fold', 'The first strand of a pair hidden',
       'The first strand was hidden: the attached strand stands alone and its start is whole, not cut by '
       'the hidden strand.')
def _hidden_first(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    child = attach(canvas, parent, 1, (370, 60), "1_2", folded=False)

    def hide():
        parent.is_hidden = True
        reshape(parent, child)
    return canvas, [parent, child], hide


@scene('shown_again', 'Hide and fold', 'A hidden strand shown again',
       'The middle strand was hidden and then shown again: the chain looks exactly as it did before, one '
       'unbroken pattern.')
def _shown_again(material):
    canvas = canvas_for(material)
    strands = chain(canvas, [(30, 190), (150, 190), (270, 70), (390, 70)])
    strands[1].is_hidden = True
    reshape(*strands)

    def show():
        strands[1].is_hidden = False
        reshape(*strands)
    return canvas, strands, show


@scene('shadow_only', 'Hide and fold', 'The first strand set to Shadow Only',
       'The first strand is Shadow Only, so it is not painted: no pattern where it was, and the attached '
       'strand starts whole.')
def _shadow_only(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    child = attach(canvas, parent, 1, (370, 60), "1_2", folded=False)

    def only_shadow():
        parent.shadow_only = True
        reshape(parent, child)
    return canvas, [parent, child], only_shadow


@scene('fold', 'Hide and fold', 'Fold Over Start Edge',
       'The start edge of the second strand was folded over after the pair had been painted unfolded: the '
       'joint now shows a rounded edge and the pattern stops under it.')
def _fold(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    child = attach(canvas, parent, 1, (370, 60), "1_2", folded=False)

    def fold():
        child.start_circle_stroke_color = QColor(0, 0, 0, 255)
        reshape(parent, child)
    return canvas, [parent, child], fold


@scene('unfold', 'Hide and fold', 'Unfold Start Edge',
       'The start edge of the second strand was unfolded after the pair had been painted folded: the '
       'rounded edge is gone and the pattern runs through the joint.')
def _unfold(material):
    canvas = canvas_for(material)
    parent = add(canvas, (40, 170), (210, 170))
    child = attach(canvas, parent, 1, (370, 60), "1_2", folded=True)

    def unfold():
        child.start_circle_stroke_color = QColor(CLEAR)
        reshape(parent, child)
    return canvas, [parent, child], unfold


# ----------------------------------------------------------------------------
# What else the layer menu sets
# ----------------------------------------------------------------------------
@scene('no_side_lines', 'Layer menu', 'Start and end lines hidden',
       'The lines across both ends are switched off. The pattern still stops at the ends of the strand.')
def _no_side_lines(material):
    canvas = canvas_for(material)
    strand = add(canvas, (60, 170), (360, 90), (160, 30), (260, 230))
    strand.start_line_visible = False
    strand.end_line_visible = False
    reshape(strand)
    return canvas, [strand]


@scene('arrow_and_dash', 'Layer menu', 'An arrow at the start and a dashed extension at the end',
       'The arrow and the dashes are drawn as always; the pattern is only on the strand itself.')
def _arrow_and_dash(material):
    canvas = canvas_for(material)
    strand = add(canvas, (110, 150), (310, 110), (180, 60), (240, 200))
    strand.start_arrow_visible = True
    strand.end_extension_visible = True
    reshape(strand)
    return canvas, [strand]


@scene('recoloured', 'Layer menu', 'After changing the colour',
       'The strand was recoloured after it had been painted: the pattern is mixed from the new colour, with '
       'no trace of the old one.')
def _recoloured(material):
    canvas = canvas_for(material)
    strand = add(canvas, (40, 180), (380, 80), (150, 0), (270, 260))

    def recolour():
        strand.color = QColor('#E0763A')
        reshape(strand)
    return canvas, [strand], recolour


@scene('rewidened', 'Layer menu', 'After changing the width',
       'The strand was made thinner after it had been painted: the pattern is sized for the new width.')
def _rewidened(material):
    canvas = canvas_for(material)
    strand = add(canvas, (40, 180), (380, 80), (150, 0), (270, 260), width=56)

    def narrow():
        strand.width = 24
        reshape(strand)
    return canvas, [strand], narrow


# ----------------------------------------------------------------------------
# The view
# ----------------------------------------------------------------------------
@scene('zoomed_out', 'View', 'Zoomed out to 50 %',
       'The same joint and crossing seen at half size: the pattern shrinks with the strands.', zoom=0.5)
def _zoomed_out(material):
    return _zoom_scene(material)


@scene('zoomed_in', 'View', 'Zoomed in to 250 %',
       'A joint seen at 250 %: the pattern grows with the strands and stays sharp.', zoom=2.5)
def _zoomed_in(material):
    canvas = canvas_for(material)
    parent = add(canvas, (130, 150), (210, 150), width=36)
    return canvas, [parent, attach(canvas, parent, 1, (290, 95), "1_2", folded=False)]


def _zoom_scene(material):
    canvas = canvas_for(material)
    lying, standing, mask = crossing(canvas)
    child = attach(canvas, lying, 1, (300, 30), "1_2", folded=False)
    return canvas, [lying, child, standing, mask]


@scene('shadows', 'View', 'With shadows on',
       'Shadows are on: the top strand casts its shadow on the strand below as always, and the pattern is '
       'under the shadow, not over it.')
def _shadows(material):
    canvas = canvas_for(material)
    canvas.shadow_enabled = True
    canvas.default_shadow_color = QColor(0, 0, 0, 150)
    return canvas, list(crossing(canvas))


# ----------------------------------------------------------------------------
# The values of the look
# ----------------------------------------------------------------------------
@scene('pattern_strength', 'Values', 'Pattern 15 %, 60 % and 100 %',
       'Top to bottom the pattern gets stronger: faint, the usual strength, and full.')
def _pattern_strength(material):
    canvas = canvas_for(material)
    layers = []
    for row, strength in enumerate((15, 60, 100)):
        strand = add(canvas, (30, 45 + 85 * row), (390, 45 + 85 * row), (150, 30 + 85 * row), (270, 60 + 85 * row),
                     name=f"{row + 1}_1")
        strand.strand_style = own(material, pattern=strength)
        layers.append(strand)
    return canvas, layers


@scene('pattern_size', 'Values', 'Pattern size 40 %, 100 % and 250 %',
       'Top to bottom the pattern gets bigger: fine, its own size, and coarse.')
def _pattern_size(material):
    canvas = canvas_for(material)
    layers = []
    for row, size in enumerate((40, 100, 250)):
        strand = add(canvas, (30, 45 + 85 * row), (390, 45 + 85 * row), (150, 30 + 85 * row), (270, 60 + 85 * row),
                     name=f"{row + 1}_1")
        strand.strand_style = own(material, scale=size)
        layers.append(strand)
    return canvas, layers


@scene('light', 'Values', 'Light from the right, from above, from the lower left',
       'Top to bottom the light comes from the right (0°), from above (90°) and from the lower left (225°): '
       'the lighter edge is on the side the light comes from.')
def _light(material):
    canvas = canvas_for(material)
    layers = []
    for row, angle in enumerate((0, 90, 225)):
        strand = add(canvas, (30, 45 + 85 * row), (390, 45 + 85 * row), (150, 30 + 85 * row), (270, 60 + 85 * row),
                     name=f"{row + 1}_1")
        strand.strand_style = own(material, light=angle)
        layers.append(strand)
    return canvas, layers


@scene('pattern_only', 'Values', 'The pattern without the shading, and the shading without the pattern',
       'Top: edge width 0, so only the pattern is drawn. Bottom: pattern 0 %, so only the lit and shaded '
       'edges are drawn.')
def _pattern_only(material):
    canvas = canvas_for(material)
    first = add(canvas, (30, 80), (390, 80), (150, 60), (270, 100), name="1_1")
    first.strand_style = own(material, edge=0)
    second = add(canvas, (30, 180), (390, 180), (150, 160), (270, 200), name="2_1")
    second.strand_style = own(material, pattern=0)
    return canvas, [first, second]


@scene('mixed', 'Values', 'Strands with looks of their own',
       'Top: this material (the project look). Middle: a strand with another material of its own. Bottom: '
       'a strand set to Classic, which stays plain.')
def _mixed(material):
    canvas = canvas_for(material)
    first = add(canvas, (30, 45), (390, 45), (150, 30), (270, 60), name="1_1")
    second = add(canvas, (30, 130), (390, 130), (150, 115), (270, 145), name="2_1", color=FILL2)
    second.strand_style = own(OTHER[material])
    third = add(canvas, (30, 215), (390, 215), (150, 200), (270, 230), name="3_1")
    third.strand_style = strand_style.preset_style('classic')
    return canvas, [first, second, third]


@scene('switched_material', 'Values', 'After switching from another material',
       'The strands were painted with another material, then the project look was switched to this one: '
       'only this material shows, on the strands and in the crossing.')
def _switched_material(material):
    canvas = canvas_for(OTHER[material])
    layers = list(crossing(canvas))

    def switch():
        canvas.default_strand_style = strand_style.preset_style(material)
    return canvas, layers, switch


@scene('project_off', 'Values', 'Strand style switched off for the project',
       'The project switch is off: every strand is plain, whatever material is set.', plain=True)
def _project_off(material):
    canvas = canvas_for(material)
    layers = list(crossing(canvas))

    def off():
        canvas.strand_style_enabled = False
    return canvas, layers, off


BY_KEY = {one.key: one for one in SCENES}
