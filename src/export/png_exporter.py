"""PNG export: the scene drawn straight at the picture's own resolution.

The drawing is never a scaled-up screenshot: the painter's transform maps the
world rectangle onto the full picture, so every path is rasterized once at
the final size with the app's high-quality antialiasing (RenderUtils).
"""

from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PyQt5.QtGui import QImage, QImageWriter, QPainter

from .export_bounds import image_size_problem
from .export_renderer import background_color, paint_artwork

INCH_PER_METRE = 39.37007874015748
DPI_KEY = 'openstrand-dpi'


class ImageTooLarge(ValueError):
    def __init__(self, width, height, reason):
        super().__init__('%dx%d: %s' % (width, height, reason))
        self.width, self.height, self.reason = width, height, reason


def render_image(scene, options, geometry):
    """A QImage (ARGB32 premultiplied) of the scene. Raises ImageTooLarge
    before allocating anything too big."""
    problem = image_size_problem(geometry.width, geometry.height)
    if problem:
        raise ImageTooLarge(geometry.width, geometry.height, problem)
    image = QImage(geometry.width, geometry.height, QImage.Format_ARGB32_Premultiplied)
    if image.isNull():
        raise ImageTooLarge(geometry.width, geometry.height, 'too_much_memory')
    color = background_color(options)
    image.fill(color if color is not None else Qt.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setTransform(geometry.transform())
        paint_artwork(painter, scene, options, geometry.world_rect)
    finally:
        painter.end()
    if options.write_dpi:
        dots = int(round(options.dpi * INCH_PER_METRE))
        image.setDotsPerMeterX(dots)
        image.setDotsPerMeterY(dots)
        image.setText(DPI_KEY, str(options.dpi))  # tells encode_png to keep the resolution
    return image


def encode_png(image):
    """The PNG file's bytes (safe to call from a worker thread: QImage is
    implicitly shared and only read here)."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    writer = QImageWriter(buffer, b'png')  # Qt's default deflate level (smallest for its time)
    ok = writer.write(image)
    buffer.close()
    if not ok:
        raise IOError(writer.errorString())
    data = bytes(data)
    if not image.text(DPI_KEY):
        # Qt always writes a pHYs chunk (a QImage has a screen resolution by
        # default): without "Write DPI" the file carries no resolution.
        data = without_chunk(data, b'pHYs')
    return data


def without_chunk(png, kind):
    """The PNG file *png* without its chunks of type *kind*."""
    signature, position, out = png[:8], 8, []
    while position + 8 <= len(png):
        length = int.from_bytes(png[position:position + 4], 'big')
        end = position + 12 + length
        if png[position + 4:position + 8] != kind:
            out.append(png[position:end])
        position = end
    return signature + b''.join(out)
