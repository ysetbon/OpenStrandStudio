"""Native SVG export, written from the app's own drawing operations.

The scene is painted once on a RecordingPainter (see recording_painter.py):
every fill and stroke the app's draw code makes, with its clips, becomes an
SVG element. Nothing is rasterized; no screenshot is embedded.

* Paths keep their cubic Bézier segments (QPainterPath stores quadratic
  curves as the equal cubic), mapped exactly into the picture's coordinates.
* Over-under crossings: OpenStrand Studio draws a mask by painting the upper
  strand's piece of the crossing again, above the lower strand, kept off any
  strand that lies above both with clip paths. The SVG has the same pieces in
  the same order with the same <clipPath>s, so each crossing is exactly the
  app's, on any background, with no white cut-outs.
* Shadows are the app's own: a translucent fill and the stepped strokes of
  its blur, each clipped to where the shadow falls.

Two modes:

``editable``  one <g> per strand and per mask (ids like strand_1_1 and
              mask_1_1_2_1, the layer name kept in data-layer-name and an
              inkscape:label), strokes kept as strokes, clips as <clipPath>,
              and optionally a hidden group with each strand's centre line.
``compatible`` every stroke turned into its filled outline and every clip
              applied to the geometry (QPainterPath boolean operations), so
              the file is plain filled paths that every editor and browser
              draws the same way. Clipped curves come out as fine polylines,
              which is how Qt computes the intersection.

The only raster parts the app can draw are bitmaps and pixmap brushes (some
arrow shaft patterns); in the editable mode a pattern tile is kept as an
embedded <pattern> (never an external file), in the compatible mode it
becomes its average colour, and both are reported in the warnings.
"""

import base64
import re
from xml.sax.saxutils import escape, quoteattr

from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, QPointF, Qt
from PyQt5.QtGui import (QColor, QGradient, QImage, QPainter, QPainterPath,
                         QPainterPathStroker, QTransform)

from .export_renderer import background_color, paint_artwork
from .export_settings import SVG_COMPATIBLE
from .recording_painter import RecordingPainter

SVG_NS = 'http://www.w3.org/2000/svg'
INKSCAPE_NS = 'http://www.inkscape.org/namespaces/inkscape'
XLINK_NS = 'http://www.w3.org/1999/xlink'


# --------------------------------------------------------------- numbers
def num(value):
    """A number as short as it can be without losing 1/1000 px."""
    text = '%.3f' % value
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    if text in ('-0', ''):
        text = '0'
    return text


def color_hex(color):
    return '#%02x%02x%02x' % (color.red(), color.green(), color.blue())


_XML_ILLEGAL = re.compile('[^\\x09\\x0A\\x0D\\x20-\\uD7FF\\uE000-\\uFFFD\\U00010000-\\U0010FFFF]')


def xml_text(text):
    """The text without the characters XML 1.0 cannot hold at all (control
    characters such as U+001F): escaping does not help those, a parser
    rejects the file. Tabs, line breaks and every other character stay."""
    return _XML_ILLEGAL.sub('', str(text))


def safe_id(text):
    """An XML id made of the text's letters, digits, '_', '-' and '.'."""
    text = re.sub(r'[^A-Za-z0-9_.-]', '_', str(text))
    if not text or not (text[0].isalpha() or text[0] == '_'):
        text = '_' + text
    return text


# ------------------------------------------------------------ path data
def path_data(path, transform=None):
    """SVG path data of a QPainterPath, mapped by *transform*. Cubic
    segments stay cubic; a subpath that ends where it began is closed with
    Z (Qt strokes such a subpath as closed too)."""
    out = []
    count = path.elementCount()
    i = 0
    start = None
    last = None
    t = transform or QTransform()

    def mapped(element):
        return t.map(QPointF(element.x, element.y))

    def close_if_needed():
        if start is not None and last is not None and len(out) > 0 and out[-1] != 'Z' \
                and abs(last.x() - start.x()) < 1e-6 and abs(last.y() - start.y()) < 1e-6 \
                and not out[-1].startswith('M'):
            out.append('Z')

    while i < count:
        element = path.elementAt(i)
        if element.isMoveTo():
            close_if_needed()
            point = mapped(element)
            out.append('M%s %s' % (num(point.x()), num(point.y())))
            start = last = point
            i += 1
        elif element.isLineTo():
            point = mapped(element)
            out.append('L%s %s' % (num(point.x()), num(point.y())))
            last = point
            i += 1
        elif element.isCurveTo():
            c1 = mapped(element)
            c2 = mapped(path.elementAt(i + 1))
            end = mapped(path.elementAt(i + 2))
            out.append('C%s %s %s %s %s %s' % (num(c1.x()), num(c1.y()), num(c2.x()), num(c2.y()),
                                              num(end.x()), num(end.y())))
            last = end
            i += 3
        else:  # stray CurveToData
            i += 1
    close_if_needed()
    return ''.join(out)


def fill_rule(path):
    return 'evenodd' if path.fillRule() == Qt.OddEvenFill else 'nonzero'


def is_similarity(t):
    """True when the transform scales x and y alike (no shear): a stroke
    width then maps to one width."""
    return abs(t.m11() - t.m22()) < 1e-9 and abs(t.m12() + t.m21()) < 1e-9 \
        or abs(t.m11() + t.m22()) < 1e-9 and abs(t.m12() - t.m21()) < 1e-9


def transform_scale(t):
    return abs(t.m11() * t.m22() - t.m12() * t.m21()) ** 0.5


def stroke_outline(path, pen):
    """The filled outline of a stroke, as QPainter strokes it."""
    stroker = QPainterPathStroker()
    stroker.setWidth(pen.widthF() if pen.widthF() > 0 else 1.0)
    stroker.setCapStyle(pen.capStyle())
    stroker.setJoinStyle(pen.joinStyle())
    stroker.setMiterLimit(pen.miterLimit())
    if pen.style() not in (Qt.SolidLine, Qt.NoPen):
        if pen.style() == Qt.CustomDashLine:
            stroker.setDashPattern(pen.dashPattern())
        else:
            stroker.setDashPattern(pen.style())
        stroker.setDashOffset(pen.dashOffset())
    outline = stroker.createStroke(path)
    outline.setFillRule(Qt.WindingFill)
    return outline


_CAPS = {Qt.FlatCap: 'butt', Qt.SquareCap: 'square', Qt.RoundCap: 'round'}
_JOINS = {Qt.MiterJoin: 'miter', Qt.SvgMiterJoin: 'miter', Qt.BevelJoin: 'bevel', Qt.RoundJoin: 'round'}


def brush_average_color(brush):
    """One colour standing for a brush (a pattern tile, a gradient)."""
    style = brush.style()
    if style == Qt.SolidPattern:
        return QColor(brush.color())
    gradient = brush.gradient()
    if gradient is not None and gradient.stops():
        stops = gradient.stops()
        r = sum(c.red() for _, c in stops) / len(stops)
        g = sum(c.green() for _, c in stops) / len(stops)
        b = sum(c.blue() for _, c in stops) / len(stops)
        a = sum(c.alpha() for _, c in stops) / len(stops)
        return QColor(int(r), int(g), int(b), int(a))
    if style == Qt.TexturePattern:
        image = brush.textureImage()
        if image.isNull():
            image = brush.texture().toImage()
        image = image.convertToFormat(QImage.Format_ARGB32)
        if image.width() and image.height():
            total = [0, 0, 0, 0]
            for y in range(image.height()):
                for x in range(image.width()):
                    c = QColor.fromRgba(image.pixel(x, y))
                    total[0] += c.red() * c.alpha()
                    total[1] += c.green() * c.alpha()
                    total[2] += c.blue() * c.alpha()
                    total[3] += c.alpha()
            n = image.width() * image.height()
            if total[3]:
                return QColor(int(total[0] / total[3]), int(total[1] / total[3]),
                              int(total[2] / total[3]), int(total[3] / n))
            return QColor(0, 0, 0, 0)
    color = QColor(brush.color())
    if Qt.Dense1Pattern <= style <= Qt.DiagCrossPattern:
        color.setAlpha(int(color.alpha() * 0.5))
    return color


def png_data_uri(image):
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, 'PNG')
    buffer.close()
    return 'data:image/png;base64,' + base64.b64encode(bytes(data)).decode('ascii')


def matrix(t):
    return 'matrix(%s %s %s %s %s %s)' % (num(t.m11()), num(t.m12()), num(t.m21()), num(t.m22()),
                                         num(t.dx()), num(t.dy()))


# ---------------------------------------------------------------- writer
class SvgWriter:
    """Turns recorded ops into an SVG document."""

    def __init__(self, width, height, mode='editable', title='', description=''):
        self.width = width
        self.height = height
        self.compatible = mode == SVG_COMPATIBLE
        self.title = title
        self.description = description
        self.defs = []
        self._clip_ids = {}
        self._paint_ids = {}
        self._used_ids = set()
        self.warnings = set()

    # ------------------------------------------------------------ ids
    def unique_id(self, base):
        base = safe_id(base)
        candidate = base
        n = 2
        while candidate in self._used_ids:
            candidate = '%s_%d' % (base, n)
            n += 1
        self._used_ids.add(candidate)
        return candidate

    def clip_id(self, clip_path):
        data = path_data(clip_path)
        key = (data, fill_rule(clip_path))
        if key not in self._clip_ids:
            cid = self.unique_id('clip%d' % (len(self._clip_ids) + 1))
            self._clip_ids[key] = cid
            self.defs.append('<clipPath id="%s" clipPathUnits="userSpaceOnUse"><path d="%s" clip-rule="%s"/>'
                             '</clipPath>' % (cid, data or 'M0 0', key[1]))
        return self._clip_ids[key]

    # --------------------------------------------------------- paints
    def paint_for(self, brush, transform):
        """(fill value, fill-opacity) for a brush drawn under *transform*."""
        style = brush.style()
        if style == Qt.SolidPattern:
            color = brush.color()
            return color_hex(color), color.alphaF()
        gradient = brush.gradient()
        if gradient is not None and gradient.type() in (QGradient.LinearGradient, QGradient.RadialGradient) \
                and not self.compatible:
            return 'url(#%s)' % self._gradient(brush, gradient, transform), 1.0
        if style == Qt.TexturePattern and not self.compatible:
            return 'url(#%s)' % self._pattern(brush, transform), 1.0
        color = brush_average_color(brush)
        return color_hex(color), color.alphaF()

    def _gradient(self, brush, gradient, transform):
        if gradient.coordinateMode() != QGradient.LogicalMode:
            # Object-bounding gradients are not used by the drawing code;
            # draw them like the logical ones rather than drop them.
            self.warnings.add('gradient_mode')
        full = QTransform(brush.transform()) * transform
        stops = ''.join('<stop offset="%s" stop-color="%s" stop-opacity="%s"/>'
                        % (num(pos), color_hex(c), num(c.alphaF())) for pos, c in gradient.stops())
        spread = {QGradient.PadSpread: 'pad', QGradient.ReflectSpread: 'reflect',
                  QGradient.RepeatSpread: 'repeat'}.get(gradient.spread(), 'pad')
        gid = self.unique_id('gradient%d' % (len(self._paint_ids) + 1))
        self._paint_ids[gid] = True
        if gradient.type() == QGradient.LinearGradient:
            start, stop = gradient.start(), gradient.finalStop()
            self.defs.append('<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" '
                             'y2="%s" spreadMethod="%s" gradientTransform="%s">%s</linearGradient>'
                             % (gid, num(start.x()), num(start.y()), num(stop.x()), num(stop.y()),
                                spread, matrix(full), stops))
        else:
            center, focal = gradient.center(), gradient.focalPoint()
            self.defs.append('<radialGradient id="%s" gradientUnits="userSpaceOnUse" cx="%s" cy="%s" r="%s" '
                             'fx="%s" fy="%s" spreadMethod="%s" gradientTransform="%s">%s</radialGradient>'
                             % (gid, num(center.x()), num(center.y()), num(gradient.radius()),
                                num(focal.x()), num(focal.y()), spread, matrix(full), stops))
        return gid

    def _pattern(self, brush, transform):
        image = brush.textureImage()
        if image.isNull():
            image = brush.texture().toImage()
        uri = png_data_uri(image)
        key = (uri, matrix(QTransform(brush.transform()) * transform))
        if key in self._paint_ids:
            return self._paint_ids[key]
        pid = self.unique_id('pattern%d' % (len(self._paint_ids) + 1))
        self._paint_ids[key] = pid
        self.defs.append('<pattern id="%s" patternUnits="userSpaceOnUse" width="%d" height="%d" '
                         'patternTransform="%s"><image width="%d" height="%d" href="%s" xlink:href="%s"/>'
                         '</pattern>' % (pid, image.width(), image.height(), key[1], image.width(),
                                         image.height(), uri, uri))
        self.warnings.add('texture_kept')
        return pid

    # ------------------------------------------------------- elements
    def op_elements(self, op, role):
        """The SVG elements of one op (without its clips: see write)."""
        css_class = ' class="%s"' % role if role else ''
        if op.image is not None:
            return [self._image_element(op, css_class)]
        elements = []
        t = op.transform
        if self.compatible:
            # everything as filled outlines, clipped in geometry
            if op.brush is not None:
                shape = t.map(op.path)
                elements.append(self._fill_element(shape, op.brush, QTransform(), op, css_class))
            if op.pen is not None:
                if op.pen.isCosmetic():
                    pen = op.pen.__class__(op.pen)
                    shape = stroke_outline(t.map(op.path), pen)
                else:
                    shape = t.map(stroke_outline(op.path, op.pen))
                brush = op.pen.brush()
                elements.append(self._fill_element(shape, brush, QTransform(), op, css_class))
            return [e for e in elements if e]
        if op.brush is not None:
            elements.append(self._fill_element(t.map(op.path), op.brush, t, op, css_class, mapped=True))
        if op.pen is not None:
            elements.append(self._stroke_element(op, css_class))
        return [e for e in elements if e]

    def _clip_geometry(self, shape, op):
        """*shape* cut by the op's clips with QPainterPath boolean operations,
        checked against Qt's own clipping (the two rasterized small): those
        operations can lose or add whole areas on self-overlapping outlines,
        and then None is returned and the clips are kept as <clipPath>."""
        result = QPainterPath(shape)
        for clip in op.clips:
            result = result.intersected(clip.path)
            if result.isEmpty():
                break
        if _same_coverage(shape, op.clips, result):
            return result
        simple = shape.simplified()
        retry = simple
        for clip in op.clips:
            retry = retry.intersected(clip.path.simplified())
            if retry.isEmpty():
                break
        if _same_coverage(shape, op.clips, retry):
            return retry
        self.warnings.add('clip_kept')
        return None

    def _fill_element(self, shape, brush, paint_transform, op, css_class, mapped=False):
        kept_clips = None
        if self.compatible and op.clips:
            clipped = self._clip_geometry(shape, op)
            if clipped is None:
                kept_clips = op.clips
            else:
                shape = clipped
        data = path_data(shape)
        if not data:
            return ''
        fill, alpha = self.paint_for(brush, op.transform if mapped else paint_transform)
        alpha *= op.opacity
        if alpha <= 0:
            return ''
        attrs = ['d="%s"' % data, 'fill="%s"' % fill]
        if alpha < 0.9995:
            attrs.append('fill-opacity="%s"' % num(alpha))
        if shape.fillRule() == Qt.OddEvenFill:
            attrs.append('fill-rule="evenodd"')
        element = '<path%s %s/>' % (css_class, ' '.join(attrs))
        if kept_clips:
            for clip in reversed(kept_clips):
                element = '<g clip-path="url(#%s)">%s</g>' % (self.clip_id(clip.path), element)
        return element

    def _stroke_element(self, op, css_class):
        pen, t = op.pen, op.transform
        if not pen.isCosmetic() and not is_similarity(t):
            # a sheared or unevenly scaled stroke: its exact outline
            return self._fill_element(t.map(stroke_outline(op.path, pen)), pen.brush(), QTransform(),
                                      op, css_class)
        data = path_data(op.path, t)
        if not data:
            return ''
        if pen.isCosmetic():
            width = pen.widthF() or 1.0
        else:
            width = (pen.widthF() or 1.0) * transform_scale(t)
        stroke, alpha = self.paint_for(pen.brush(), t)
        alpha *= op.opacity
        if alpha <= 0:
            return ''
        attrs = ['d="%s"' % data, 'fill="none"', 'stroke="%s"' % stroke, 'stroke-width="%s"' % num(width),
                 'stroke-linecap="%s"' % _CAPS.get(pen.capStyle(), 'square'),
                 'stroke-linejoin="%s"' % _JOINS.get(pen.joinStyle(), 'bevel')]
        if pen.joinStyle() in (Qt.MiterJoin, Qt.SvgMiterJoin):
            attrs.append('stroke-miterlimit="%s"' % num(max(pen.miterLimit(), 1.0)))
        if alpha < 0.9995:
            attrs.append('stroke-opacity="%s"' % num(alpha))
        if pen.style() not in (Qt.SolidLine, Qt.NoPen):
            unit = width
            pattern = pen.dashPattern()
            if pattern:
                attrs.append('stroke-dasharray="%s"' % ' '.join(num(max(v, 0.0) * unit) for v in pattern))
                if pen.dashOffset():
                    attrs.append('stroke-dashoffset="%s"' % num(pen.dashOffset() * unit))
        return '<path%s %s/>' % (css_class, ' '.join(attrs))

    def _image_element(self, op, css_class):
        target = op.image_target
        attrs = 'x="%s" y="%s" width="%s" height="%s" transform="%s" preserveAspectRatio="none"' % (
            num(target.left()), num(target.top()), num(target.width()), num(target.height()), matrix(op.transform))
        if op.opacity < 0.9995:
            attrs += ' opacity="%s"' % num(op.opacity)
        uri = png_data_uri(op.image)
        self.warnings.add('raster_kept')
        return '<image%s %s href="%s" xlink:href="%s"/>' % (css_class, attrs, uri, uri)

    # ---------------------------------------------------------- write
    def wrap_clips(self, op, inner):
        """The op's elements inside one <g clip-path> per clip (editable)."""
        # (compatible: clips are already in the geometry, except a bitmap's)
        if not op.clips or (self.compatible and op.image is None):
            return inner
        text = inner
        for clip in reversed(op.clips):
            text = '<g clip-path="url(#%s)">%s</g>' % (self.clip_id(clip.path), text)
        return text


def _coverage(paint, rect, size=192):
    """A small mask of what *paint(painter)* covers inside *rect*."""
    import numpy
    scale = size / max(rect.width(), rect.height(), 1e-6)
    w, h = max(int(rect.width() * scale) + 2, 2), max(int(rect.height() * scale) + 2, 2)
    image = QImage(w, h, QImage.Format_Alpha8)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing, False)
    painter.scale(scale, scale)
    painter.translate(-rect.left(), -rect.top())
    paint(painter)
    painter.end()
    bits = image.constBits()
    bits.setsize(image.bytesPerLine() * h)
    return numpy.frombuffer(bits, numpy.uint8).reshape(h, image.bytesPerLine())[:, :w] > 127


def _same_coverage(shape, clips, result):
    """Whether *result* covers what *shape* clipped by *clips* covers (to
    within the edge pixels of a 192 px raster)."""
    rect = shape.boundingRect()
    if rect.isEmpty():
        return True

    def reference(painter):
        for clip in clips:
            painter.setClipPath(clip.path, Qt.IntersectClip)
        painter.fillPath(shape, Qt.black)

    def candidate(painter):
        painter.fillPath(result, Qt.black)
    a = _coverage(reference, rect)
    b = _coverage(candidate, rect)
    wrong = a != b
    if not wrong.any():
        return True
    # Only the pixels along the reference's outline may differ (the two
    # rasterizations round an edge differently). A pixel inside it, or away
    # from it, that differs is a lost or an added area, however small.
    import numpy
    padded = numpy.pad(a, 1)
    h, w = a.shape
    shifts = [padded[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
    grown = numpy.logical_or.reduce(shifts)
    shrunk = numpy.logical_and.reduce(shifts)
    if (wrong & ~(grown & ~shrunk)).any():
        return False
    return int(wrong.sum()) <= max(int(a.sum() ** 0.5 * 4), 24)


def _role(op, strand):
    """What a strand's op is: its shadow, outline, fill or a detail."""
    if strand is None:
        return ''
    brush = op.brush if op.brush is not None else (op.pen.brush() if op.pen is not None else None)
    if brush is None or brush.style() != Qt.SolidPattern:
        return 'detail'
    color = brush.color()
    shadow = getattr(getattr(strand, 'canvas', None), 'default_shadow_color', None) \
        or getattr(strand, 'shadow_color', None)

    def same(a, b, alpha=True):
        return b is not None and a.red() == b.red() and a.green() == b.green() and a.blue() == b.blue() \
            and (not alpha or a.alpha() == b.alpha())
    if shadow is not None and same(color, QColor(shadow), alpha=False) and op.pen is not None \
            and op.brush is None and color.alpha() < 255:
        return 'shadow'
    if shadow is not None and same(color, QColor(shadow)):
        return 'shadow'
    stroke = getattr(strand, 'stroke_color', None)
    fill = getattr(strand, 'color', None)
    first = getattr(strand, 'first_selected_strand', None)
    if first is not None:
        stroke = getattr(first, 'stroke_color', stroke)
        fill = getattr(first, 'color', fill)
    if stroke is not None and same(color, stroke):
        return 'outline'
    if fill is not None and same(color, fill):
        return 'fill'
    return 'detail'


def build_svg(scene, options, geometry, title=''):
    """The SVG document (a str) of *scene* for *geometry*, and the set of
    warnings about it."""
    transform = geometry.transform()
    painter = RecordingPainter(transform)
    try:
        paint_artwork(painter, scene, options, geometry.world_rect)
    finally:
        painter.end()
    title = xml_text(title)
    writer = SvgWriter(geometry.width, geometry.height, options.svg_mode, title=title)
    writer.warnings |= painter.warnings
    body = []
    background = background_color(options)
    if background is not None:
        body.append('<rect id="background" x="0" y="0" width="%s" height="%s" fill="%s"%s/>'
                    % (num(geometry.width), num(geometry.height), color_hex(background),
                       '' if background.alpha() == 255 else ' fill-opacity="%s"' % num(background.alphaF())))

    # Group the ops by what was being drawn: one run per strand, mask, label...
    runs = []
    for op in painter.ops:
        if runs and runs[-1][0] is op.tag:
            runs[-1][1].append(op)
        else:
            runs.append((op.tag, [op]))

    artwork = []
    for tag, ops in runs:
        kind, strand = tag if isinstance(tag, tuple) else (None, None)
        layer = xml_text(getattr(strand, 'layer_name', '')) if strand is not None else ''
        if kind in ('strand', 'mask'):
            gid = writer.unique_id('%s_%s' % (kind, layer or 'unnamed'))
            label = layer or kind
            attrs = ' id="%s" data-layer-name=%s inkscape:label=%s data-kind="%s"' % (
                gid, quoteattr(layer), quoteattr(label), kind)
            if kind == 'strand':
                attrs += ' data-set="%s"' % escape(xml_text(getattr(strand, 'set_number', '')), {'"': '&quot;'})
                if getattr(strand, 'is_hidden', False):
                    attrs += ' data-hidden="true"'
            heading = '<title>%s</title>' % escape(label)
        elif kind == 'grid':
            gid = writer.unique_id('grid')
            attrs = ' id="%s" inkscape:label="grid"' % gid
            heading = ''
        elif kind == 'label':
            gid = writer.unique_id('name_%s' % (layer or 'unnamed'))
            attrs = ' id="%s" inkscape:label=%s data-layer-name=%s' % (gid, quoteattr('name ' + layer),
                                                                       quoteattr(layer))
            heading = ''
        else:
            gid = writer.unique_id('artwork_part')
            attrs = ' id="%s"' % gid
            heading = ''
        parts = []
        for op in ops:
            role = _role(op, strand) if kind in ('strand', 'mask') else ''
            elements = ''.join(writer.op_elements(op, role))
            if elements:
                parts.append(writer.wrap_clips(op, elements))
        if parts:
            artwork.append('<g%s>%s%s</g>' % (attrs, heading, ''.join(parts)))

    body.append('<g id="artwork" inkscape:groupmode="layer" inkscape:label="Artwork">%s</g>'
                % ''.join(artwork))

    if options.svg_include_centerlines and not writer.compatible:
        lines = []
        from masked_strand import MaskedStrand
        for strand in scene.canvas.strands:
            if isinstance(strand, MaskedStrand) or getattr(strand, 'is_hidden', False):
                continue
            try:
                path = strand.get_path()
            except Exception:
                continue
            data = path_data(path, transform)
            if not data:
                continue
            layer = xml_text(getattr(strand, 'layer_name', ''))
            lines.append('<path id="%s" data-layer-name=%s inkscape:label=%s d="%s" fill="none" '
                         'stroke="%s" stroke-width="1"/>'
                         % (writer.unique_id('centerline_%s' % (layer or 'unnamed')), quoteattr(layer),
                            quoteattr('centre line ' + layer), data, color_hex(QColor(strand.stroke_color))))
        if lines:
            body.append('<g id="centerlines" inkscape:groupmode="layer" inkscape:label="Centre lines" '
                        'style="display:none">%s</g>' % ''.join(lines))

    head = ['<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
            '<svg xmlns="%s" xmlns:xlink="%s" xmlns:inkscape="%s" version="1.1" width="%spx" height="%spx" '
            'viewBox="0 0 %s %s">' % (SVG_NS, XLINK_NS, INKSCAPE_NS, num(geometry.width), num(geometry.height),
                                      num(geometry.width), num(geometry.height))]
    if title:
        head.append('<title>%s</title>' % escape(title))
    head.append('<desc>%s</desc>' % escape('OpenStrand Studio export (%s SVG)' % options.svg_mode))
    head.append('<metadata><openstrand:export xmlns:openstrand="https://github.com/ysetbon/OpenStrandStudio" '
                'project=%s mode="%s" world-rect="%s %s %s %s"/></metadata>'
                % (quoteattr(title or ''), options.svg_mode, num(geometry.world_rect.left()),
                   num(geometry.world_rect.top()), num(geometry.world_rect.width()),
                   num(geometry.world_rect.height())))
    defs = '<defs>%s</defs>' % ''.join(writer.defs) if writer.defs else ''
    document = '\n'.join(head) + '\n' + defs + '\n' + '\n'.join(body) + '\n</svg>\n'
    return document, writer.warnings


def write_svg(path, document):
    """Write *document* to *path* through a temporary file in the same
    folder (no half-written SVG is ever left under the final name)."""
    from .filenames import atomic_write_bytes
    atomic_write_bytes(path, document.encode('utf-8'))
