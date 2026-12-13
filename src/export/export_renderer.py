"""Painting a loaded scene: the one routine every format draws with.

``paint_artwork`` draws a scene the way the canvas draws it in a repaint,
with the app's own Strand.draw / MaskedStrand.draw (one paint pass, so a
chain of attached strands works out its style pattern once), and none of the
canvas's editor overlays: no selection, control points, handles, hover
squares, mode drawings or the floating agent. The grid and the strand names
are drawn only when asked for.

PNG paints it on a QImage, PDF on a QPdfWriter page, SVG and the bounds on a
RecordingPainter: the same calls in every case.
"""

import math

from PyQt5.QtCore import QLineF, QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPen, QTransform

from .export_settings import BACKGROUND_CUSTOM, BACKGROUND_WHITE

GRID_COLOR = QColor(200, 200, 200)  # StrandDrawingCanvas.draw_grid at zoom 1
MAX_GRID_LINES = 20000              # a grid denser than this is not drawn


def _tag(painter, value):
    if hasattr(painter, 'tag'):
        painter.tag = value


def background_color(options):
    """The background as a QColor, or None for a transparent one."""
    if options.background == BACKGROUND_WHITE:
        return QColor(Qt.white)
    if options.background == BACKGROUND_CUSTOM:
        color = QColor(options.background_color)
        return color if color.isValid() else QColor(Qt.white)
    return None


def draw_grid(painter, canvas, world_rect):
    """The canvas's grid over *world_rect*: its lines and colour at zoom 1."""
    size = float(getattr(canvas, 'grid_size', 28) or 28)
    if size <= 0 or world_rect.isEmpty():
        return
    _tag(painter, ('grid', None))
    painter.save()
    try:
        painter.setPen(QPen(GRID_COLOR, 1))
        painter.setBrush(Qt.NoBrush)
        left, top, right, bottom = world_rect.left(), world_rect.top(), world_rect.right(), world_rect.bottom()
        # Lines by whole index (index * size), so a far-away rectangle cannot
        # stall a loop of float additions, and never more than MAX_GRID_LINES.
        first_x, last_x = math.ceil(left / size), math.floor(right / size)
        first_y, last_y = math.ceil(top / size), math.floor(bottom / size)
        count = max(last_x - first_x + 1, 0) + max(last_y - first_y + 1, 0)
        if count > MAX_GRID_LINES or not all(math.isfinite(v) for v in (left, top, right, bottom)):
            return
        for i in range(first_x, last_x + 1):
            painter.drawLine(QLineF(i * size, top, i * size, bottom))
        for i in range(first_y, last_y + 1):
            painter.drawLine(QLineF(left, i * size, right, i * size))
    finally:
        painter.restore()


def paint_artwork(painter, scene, options, world_rect=None, with_grid=True):
    """Draw *scene* with *painter* in world coordinates (the painter's
    transform maps them to the output)."""
    from masked_strand import MaskedStrand
    from render_utils import RenderUtils
    from strand_style import paint_pass
    canvas = scene.canvas
    # shader_utils keeps one paint's mask and shadow geometry on the painter,
    # keyed by id(strand) ("a painter lives for one paint"). One export
    # painter draws several designs (the cells of a PDF page), whose strands
    # can reuse the ids of the previous design's: start every design afresh.
    _reset_frame_cache(painter)
    # RenderUtils sets a painter up once and marks it. A painter that draws
    # several designs has its state restored after each (paint_into), which
    # takes the render hints away but leaves the mark: set up afresh.
    if hasattr(painter, '_renderutils_configured'):
        del painter._renderutils_configured
    RenderUtils.setup_painter(painter, enable_high_quality=True)
    if with_grid and options.include_grid and world_rect is not None:
        draw_grid(painter, canvas, world_rect)
    with paint_pass():
        for strand in canvas.strands:
            kind = 'mask' if isinstance(strand, MaskedStrand) else 'strand'
            _tag(painter, (kind, strand))
            painter.save()
            try:
                strand.draw(painter, skip_painter_setup=True)
            except Exception as error:  # the canvas also keeps drawing the others
                print('[export] cannot draw %s: %s' % (getattr(strand, 'layer_name', '?'), error))
            finally:
                painter.restore()
        if options.include_names:
            for strand in canvas.strands:
                if getattr(strand, 'is_hidden', False):
                    continue
                _tag(painter, ('label', strand))
                painter.save()
                try:
                    canvas.draw_strand_label(painter, strand)
                finally:
                    painter.restore()
    _tag(painter, None)
    _reset_frame_cache(painter)


def _reset_frame_cache(painter):
    try:
        painter._mask_shadow_cache = {}
    except Exception:
        pass


def world_to_output(world_rect, width, height):
    """The transform taking *world_rect* onto (0, 0, width, height)."""
    transform = QTransform()
    transform.scale(width / world_rect.width(), height / world_rect.height())
    transform.translate(-world_rect.left(), -world_rect.top())
    return transform


class GuardedPainter(QPainter):
    """A QPainter that keeps a clip of its own under everything drawn.

    The app's drawing code replaces the clip now and then (a shadow is
    clipped with setClipPath(path), which replaces); on a PDF page with
    several cells that would let a shadow reach into the next cell. Here a
    replacing clip is intersected with the guard clip instead."""

    guard = None  # QPainterPath in device coordinates, or None

    def set_guard(self, device_path):
        self.guard = device_path
        self._apply_guard(Qt.ReplaceClip if device_path is not None else Qt.NoClip)

    def _apply_guard(self, operation=Qt.IntersectClip):
        if self.guard is None:
            if operation == Qt.NoClip:
                super().setClipping(False)
            return
        inverse, ok = self.deviceTransform().inverted()
        if ok:
            super().setClipPath(inverse.map(self.guard), operation)

    def setClipPath(self, path, operation=Qt.ReplaceClip):
        if self.guard is not None and operation in (Qt.ReplaceClip, Qt.NoClip):
            self._apply_guard(Qt.ReplaceClip)
            if operation == Qt.NoClip:
                return
            operation = Qt.IntersectClip
        super().setClipPath(path, operation)

    def setClipRect(self, *args):
        operation = Qt.ReplaceClip
        if len(args) in (2, 5):
            operation = args[-1]
            args = args[:-1]
        rect = QRectF(*args) if len(args) == 4 else QRectF(args[0])
        if self.guard is not None and operation in (Qt.ReplaceClip, Qt.NoClip):
            self._apply_guard(Qt.ReplaceClip)
            if operation == Qt.NoClip:
                return
            operation = Qt.IntersectClip
        super().setClipRect(rect, operation)

    def setClipRegion(self, region, operation=Qt.ReplaceClip):
        if self.guard is not None and operation in (Qt.ReplaceClip, Qt.NoClip):
            self._apply_guard(Qt.ReplaceClip)
            if operation == Qt.NoClip:
                return
            operation = Qt.IntersectClip
        super().setClipRegion(region, operation)

    def setClipping(self, enable):
        if self.guard is not None and not enable:
            self._apply_guard(Qt.ReplaceClip)
            return
        super().setClipping(enable)


def paint_into(painter, scene, options, world_rect, target_rect, clip=True):
    """Draw the part *world_rect* of the scene into *target_rect* of the
    painter's current coordinates (a PDF cell, a preview tile), with the
    background. With a GuardedPainter the drawing never leaves the cell."""
    painter.save()
    previous_guard = getattr(painter, 'guard', None)
    try:
        if clip:
            if isinstance(painter, GuardedPainter):
                from PyQt5.QtGui import QPainterPath
                box = QPainterPath()
                box.addRect(target_rect)
                painter.set_guard(painter.deviceTransform().map(box))
            else:
                painter.setClipRect(target_rect, Qt.IntersectClip)
        color = background_color(options)
        if color is not None:
            painter.fillRect(target_rect, color)
        painter.translate(target_rect.left(), target_rect.top())
        painter.setTransform(world_to_output(world_rect, target_rect.width(), target_rect.height()), True)
        paint_artwork(painter, scene, options, world_rect)
    finally:
        if isinstance(painter, GuardedPainter):
            painter.guard = previous_guard
        painter.restore()
