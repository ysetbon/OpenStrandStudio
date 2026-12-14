"""A QPainter that records what the app's drawing code paints.

The strands, masks, shadows, arrows and textures of OpenStrand Studio are all
painted with QPainterPath fills and strokes, clipped with setClipPath, by the
app's own draw() methods. ``RecordingPainter`` is a real QPainter (on a tiny
image of its own, so every state query and every call into Qt works) whose
drawing calls are overridden: instead of rasterizing, each one is kept as an
``Op`` with the exact path, the world transform, pen, brush, opacity and the
whole stack of clip paths in effect.

The ops are what the SVG writer turns into <path> and <clipPath> elements and
what the export bounds are measured from: the geometry is the app's own,
computed by the app's own code, never redrawn by the exporter.

The only things that are not vector in the app's drawing are bitmaps drawn
with drawImage / drawPixmap and pixmap brushes (the 12 px tiles of some arrow
shaft patterns); they are recorded as such and reported in ``warnings``.
"""

from dataclasses import dataclass, field
from typing import Optional

from PyQt5.QtCore import QLineF, QPointF, QRect, QRectF, Qt
from PyQt5.QtGui import (QBrush, QColor, QFontMetricsF, QImage, QPainter, QPainterPath,
                         QPen, QPolygon, QPolygonF, QRegion, QTransform)

WARN_RASTER_IMAGE = 'raster_image'
WARN_TEXTURE = 'texture_brush'
WARN_COMPOSITION = 'composition_mode'
WARN_CONICAL = 'conical_gradient'
WARN_PATTERN_BRUSH = 'pattern_brush'


@dataclass
class ClipEntry:
    """One clip path, already in output (device) coordinates."""
    path: QPainterPath


@dataclass
class Op:
    """One drawing operation."""
    path: QPainterPath                   # logical coordinates
    transform: QTransform                # logical -> output
    pen: Optional[QPen]
    brush: Optional[QBrush]
    opacity: float
    clips: tuple                         # ClipEntry, all of them intersect
    tag: object                          # what was being drawn (see export_renderer)
    image: Optional[QImage] = None       # a bitmap op: the image ...
    image_target: Optional[QRectF] = None  # ... and where it goes (logical)
    _bounds: Optional[QRectF] = field(default=None, repr=False)

    def device_bounds(self):
        """The area the op paints, in output coordinates (stroke width and
        clips included)."""
        if self._bounds is None:
            self._bounds = _op_bounds(self)
        return self._bounds


def _pen_reach(pen):
    """How far a stroke can reach past its path, in the pen's own units."""
    width = pen.widthF() or 1.0
    reach = width / 2.0
    join = max(pen.miterLimit(), 1.0) if pen.joinStyle() in (Qt.MiterJoin, Qt.SvgMiterJoin) else 1.0
    cap = 1.4143 if pen.capStyle() == Qt.SquareCap else 1.0  # a square cap's corner, on a diagonal
    return reach * max(join, cap)


def _op_bounds(op):
    if op.image is not None:
        rect = op.transform.mapRect(op.image_target)
    else:
        rect = op.path.boundingRect()
        if op.pen is not None:
            if op.pen.isCosmetic():
                rect = op.transform.mapRect(rect)
                reach = _pen_reach(op.pen)
                rect = rect.adjusted(-reach, -reach, reach, reach)
            else:
                reach = _pen_reach(op.pen)
                rect = op.transform.mapRect(rect.adjusted(-reach, -reach, reach, reach))
        else:
            rect = op.transform.mapRect(rect)
    for clip in op.clips:
        rect = rect.intersected(clip.path.boundingRect())
    return rect


def _points(args):
    return [QPointF(a) for a in args if isinstance(a, (QPointF,)) or a.__class__.__name__ == 'QPoint']


class RecordingPainter(QPainter):
    """See the module docstring. ``tag`` is set by the caller to what is
    being drawn; every op keeps the tag current when it was painted."""

    # Drawing code that would composite a bitmap on a raster device (it
    # reports one here: the recorder paints on a QImage of its own) asks
    # this, and draws plain paths instead
    keeps_vectors = True

    def __init__(self, base_transform=None):
        self._device = QImage(8, 8, QImage.Format_ARGB32_Premultiplied)
        self._device.fill(0)
        super().__init__(self._device)
        self.setRenderHint(QPainter.Antialiasing, True)
        if base_transform is not None:
            super().setWorldTransform(base_transform)
        self.ops = []
        self.warnings = set()
        self.tag = None
        self._clips = ()
        self._clip_on = True
        self._stack = []

    # ------------------------------------------------------------- state
    def save(self):
        super().save()
        self._stack.append((self._clips, self._clip_on))

    def restore(self):
        super().restore()
        if self._stack:
            self._clips, self._clip_on = self._stack.pop()

    def _set_clip(self, device_path, operation):
        entry = ClipEntry(device_path)
        if operation == Qt.NoClip:
            self._clips = ()
        elif operation == Qt.IntersectClip and self._clips and self._clip_on:
            # (with clipping switched off, QPainter replaces: nothing to intersect with)
            self._clips = self._clips + (entry,)
        else:  # ReplaceClip, or intersecting with no clip
            self._clips = (entry,)
        self._clip_on = operation != Qt.NoClip

    def setClipPath(self, path, operation=Qt.ReplaceClip):
        super().setClipPath(path, operation)
        self._set_clip(self.worldTransform().map(QPainterPath(path)), operation)

    def setClipRect(self, *args):
        operation = Qt.ReplaceClip
        if len(args) in (2, 5):
            operation = args[-1]
            args = args[:-1]
        rect = QRectF(*args) if len(args) == 4 else QRectF(args[0])
        super().setClipRect(rect, operation)
        path = QPainterPath()
        path.addRect(rect)
        self._set_clip(self.worldTransform().map(path), operation)

    def setClipRegion(self, region, operation=Qt.ReplaceClip):
        super().setClipRegion(region, operation)
        path = QPainterPath()
        for rect in QRegion(region).rects():
            path.addRect(QRectF(rect))
        self._set_clip(self.worldTransform().map(path), operation)

    def setClipping(self, enable):
        super().setClipping(enable)
        self._clip_on = bool(enable)

    # --------------------------------------------------------- recording
    def _record(self, path, pen=None, brush=None, use_state=True):
        if use_state:
            pen = self.pen()
            brush = self.brush()
        if pen is not None and pen.style() == Qt.NoPen:
            pen = None
        if brush is not None and brush.style() == Qt.NoBrush:
            brush = None
        if pen is None and brush is None:
            return
        if self.compositionMode() != QPainter.CompositionMode_SourceOver:
            self.warnings.add(WARN_COMPOSITION)
        if brush is not None:
            style = brush.style()
            if style in (Qt.TexturePattern,):
                self.warnings.add(WARN_TEXTURE)
            elif style == Qt.ConicalGradientPattern:
                self.warnings.add(WARN_CONICAL)
            elif Qt.Dense1Pattern <= style <= Qt.DiagCrossPattern:
                self.warnings.add(WARN_PATTERN_BRUSH)
        self.ops.append(Op(path=QPainterPath(path), transform=QTransform(self.worldTransform()),
                           pen=QPen(pen) if pen is not None else None,
                           brush=QBrush(brush) if brush is not None else None,
                           opacity=self.opacity(),
                           clips=self._clips if self._clip_on else (),
                           tag=self.tag))

    def drawPath(self, path):
        self._record(path)

    def fillPath(self, path, brush):
        if isinstance(brush, (QColor, Qt.GlobalColor)):
            brush = QBrush(QColor(brush))
        self._record(path, pen=None, brush=QBrush(brush), use_state=False)

    def strokePath(self, path, pen):
        self._record(path, pen=QPen(pen), brush=None, use_state=False)

    def _polygon(self, args, closed):
        if not args:
            return None
        first = args[0]
        if isinstance(first, QPolygonF):
            poly = first
        elif isinstance(first, QPolygon):
            poly = QPolygonF(first)
        elif isinstance(first, (list, tuple)):
            poly = QPolygonF([QPointF(p) for p in first])
        else:
            poly = QPolygonF(_points(args))
        rule = Qt.OddEvenFill
        if len(args) > 1 and isinstance(args[1], int) and not isinstance(args[1], bool) \
                and isinstance(first, (QPolygonF, QPolygon)):
            rule = Qt.FillRule(args[1])
        path = QPainterPath()
        path.setFillRule(rule)
        path.addPolygon(poly)
        if closed and poly.count() > 2:
            path.closeSubpath()
        return path

    def drawPolygon(self, *args):
        path = self._polygon(args, True)
        if path is not None:
            self._record(path)

    def drawConvexPolygon(self, *args):
        self.drawPolygon(*args)

    def drawPolyline(self, *args):
        path = self._polygon(args, False)
        if path is not None:
            self._record(path, pen=self.pen(), brush=None, use_state=False)

    def drawEllipse(self, *args):
        path = QPainterPath()
        if len(args) == 1:
            path.addEllipse(QRectF(args[0]))
        elif len(args) == 3:
            path.addEllipse(QPointF(args[0]), float(args[1]), float(args[2]))
        else:
            path.addEllipse(QRectF(*[float(a) for a in args[:4]]))
        self._record(path)

    def _rect_of(self, args):
        if len(args) == 1:
            return QRectF(args[0])
        return QRectF(*[float(a) for a in args[:4]])

    def drawRect(self, *args):
        path = QPainterPath()
        path.addRect(self._rect_of(args))
        self._record(path)

    def drawRects(self, *args):
        rects = args[0] if len(args) == 1 and isinstance(args[0], (list, tuple)) else args
        for rect in rects:
            self.drawRect(rect)

    def drawRoundedRect(self, *args):
        if len(args) >= 3 and not isinstance(args[0], (int, float)):
            rect, xr, yr = QRectF(args[0]), float(args[1]), float(args[2])
            mode = args[3] if len(args) > 3 else Qt.AbsoluteSize
        else:
            rect, xr, yr = QRectF(*[float(a) for a in args[:4]]), float(args[4]), float(args[5])
            mode = args[6] if len(args) > 6 else Qt.AbsoluteSize
        path = QPainterPath()
        path.addRoundedRect(rect, xr, yr, mode)
        self._record(path)

    def fillRect(self, *args):
        brush = args[-1]
        rect = self._rect_of(args[:-1])
        if isinstance(brush, (QColor, Qt.GlobalColor, int)) and not isinstance(brush, QBrush):
            brush = QBrush(QColor(brush))
        path = QPainterPath()
        path.addRect(rect)
        self._record(path, pen=None, brush=QBrush(brush), use_state=False)

    def _line_path(self, lines):
        path = QPainterPath()
        for line in lines:
            path.moveTo(line.p1())
            path.lineTo(line.p2())
        return path

    def drawLine(self, *args):
        if len(args) == 1:
            line = QLineF(args[0])
        elif len(args) == 2:
            line = QLineF(QPointF(args[0]), QPointF(args[1]))
        else:
            line = QLineF(*[float(a) for a in args[:4]])
        self._record(self._line_path([line]), pen=self.pen(), brush=None, use_state=False)

    def drawLines(self, *args):
        items = args[0] if len(args) == 1 and isinstance(args[0], (list, tuple)) else args
        lines = []
        items = list(items)
        if items and isinstance(items[0], (QPointF,)) or (items and items[0].__class__.__name__ == 'QPoint'):
            for a, b in zip(items[0::2], items[1::2]):
                lines.append(QLineF(QPointF(a), QPointF(b)))
        else:
            lines = [QLineF(line) for line in items]
        self._record(self._line_path(lines), pen=self.pen(), brush=None, use_state=False)

    def drawPoint(self, *args):
        # A point is a dot as wide as the pen: round with a round cap, else a
        # square. (A zero-length line would record nothing: QPainterPath
        # drops a lineTo to the current point.)
        point = QPointF(args[0]) if len(args) == 1 else QPointF(float(args[0]), float(args[1]))
        pen = self.pen()
        if pen.style() == Qt.NoPen:
            return
        width = pen.widthF() or 1.0
        if pen.isCosmetic():  # a width in device pixels, whatever the transform
            t = self.worldTransform()
            scale = abs(t.m11() * t.m22() - t.m12() * t.m21()) ** 0.5
            width = width / scale if scale > 0 else width
        half = width / 2.0
        path = QPainterPath()
        if pen.capStyle() == Qt.RoundCap:
            path.addEllipse(point, half, half)
        else:
            path.addRect(QRectF(point.x() - half, point.y() - half, width, width))
        self._record(path, pen=None, brush=pen.brush(), use_state=False)

    def drawPoints(self, *args):
        points = args[0] if len(args) == 1 else args
        for point in points:
            self.drawPoint(point)

    def drawArc(self, *args):
        self._arc(args, 'arc')

    def drawChord(self, *args):
        self._arc(args, 'chord')

    def drawPie(self, *args):
        self._arc(args, 'pie')

    def _arc(self, args, kind):
        if len(args) == 3:
            rect, start, span = QRectF(args[0]), args[1], args[2]
        else:
            rect, start, span = QRectF(*[float(a) for a in args[:4]]), args[4], args[5]
        start, span = start / 16.0, span / 16.0
        path = QPainterPath()
        if kind == 'pie':
            path.moveTo(rect.center())
            path.arcTo(rect, start, span)
            path.closeSubpath()
            self._record(path)
        else:
            path.arcMoveTo(rect, start)
            path.arcTo(rect, start, span)
            if kind == 'chord':
                path.closeSubpath()
                self._record(path)
            else:
                self._record(path, pen=self.pen(), brush=None, use_state=False)

    def drawText(self, *args):
        """Text becomes outlines in the painter's font (exact glyph shapes)."""
        font = self.font()
        metrics = QFontMetricsF(font, self.device())
        path = QPainterPath()
        if len(args) == 2 and isinstance(args[1], str):
            path.addText(QPointF(args[0]), font, args[1])
        elif len(args) == 3 and isinstance(args[2], str) and not isinstance(args[0], (QRectF, QRect)):
            path.addText(QPointF(float(args[0]), float(args[1])), font, args[2])
        else:
            if isinstance(args[0], (QRectF, QRect)):
                rect, flags, text = QRectF(args[0]), int(args[1]), args[2]
            else:
                rect = QRectF(*[float(a) for a in args[:4]])
                flags, text = int(args[4]), args[5]
            lines = text.split('\n')
            height = metrics.height() * len(lines)
            if flags & Qt.AlignVCenter:
                y = rect.top() + (rect.height() - height) / 2
            elif flags & Qt.AlignBottom:
                y = rect.bottom() - height
            else:
                y = rect.top()
            for line in lines:
                width = metrics.horizontalAdvance(line)
                if flags & Qt.AlignHCenter:
                    x = rect.left() + (rect.width() - width) / 2
                elif flags & Qt.AlignRight:
                    x = rect.right() - width
                else:
                    x = rect.left()
                path.addText(QPointF(x, y + metrics.ascent()), font, line)
                y += metrics.height()
        pen = self.pen()
        color = pen.color() if pen.style() != Qt.NoPen else QColor(Qt.black)
        self._record(path, pen=None, brush=QBrush(color), use_state=False)

    def drawImage(self, *args):
        self._bitmap(args, QImage)

    def drawPixmap(self, *args):
        self._bitmap(args, None)

    def _bitmap(self, args, kind):
        """drawImage / drawPixmap(target, image[, source]) and (point, image)."""
        target, image, source, index = None, None, None, None
        for i, a in enumerate(args):
            if isinstance(a, QImage) or a.__class__.__name__ == 'QPixmap':
                image = a if isinstance(a, QImage) else a.toImage()
                index = i
                break
        if image is None:
            return
        before, after = args[:index], args[index + 1:]
        if after and isinstance(after[0], (QRectF, QRect)):
            source = QRectF(after[0])
        if len(before) == 1 and isinstance(before[0], (QRectF, QRect)):
            target = QRectF(before[0])
        elif len(before) == 1:
            target = QRectF(QPointF(before[0]), QPointF(before[0]) + QPointF(image.width(), image.height()))
        elif len(before) >= 2:
            target = QRectF(float(before[0]), float(before[1]), image.width(), image.height())
        if source is not None:
            image = image.copy(source.toAlignedRect())
            if len(before) != 1 or not isinstance(before[0], (QRectF, QRect)):
                target = QRectF(target.topLeft(), source.size())
        self.warnings.add(WARN_RASTER_IMAGE)
        self.ops.append(Op(path=QPainterPath(), transform=QTransform(self.worldTransform()), pen=None,
                           brush=None, opacity=self.opacity(),
                           clips=self._clips if self._clip_on else (), tag=self.tag,
                           image=QImage(image), image_target=target))


def recorded_bounds(ops):
    """The union of what *ops* paint, in output coordinates (a null rect when
    nothing is painted)."""
    rect = QRectF()
    for op in ops:
        bounds = op.device_bounds()
        if bounds.isEmpty():
            continue
        rect = bounds if rect.isNull() else rect.united(bounds)
    return rect
