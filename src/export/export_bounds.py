"""Where the export looks: artwork bounds, shared bounds, output size.

The bounds of a design are measured from what its drawing actually paints:
the scene is drawn once on a RecordingPainter and the area of every recorded
fill and stroke is united, each stroke grown by its own pen (its width, its
joins and caps) and cut by its clips. So the strand thickness, the real
extent of every Bézier curve, outlines, end caps, attached strands, masks,
the blur of the shadows, arrow heads, extension lines and strand names are
all in, and nothing is guessed from start and end points.

With shared bounds every design of the export is measured and the union is
used for all of them, with one transform and one output size: a point that
does not move in the drawing does not move in the pictures.
"""

import math
from dataclasses import dataclass

from PyQt5.QtCore import QRectF

from .export_renderer import paint_artwork, world_to_output
from .export_settings import AREA_CUSTOM, AREA_SHARED, AREA_VIEWPORT, SIZE_CUSTOM
from .recording_painter import RecordingPainter, recorded_bounds

EMPTY_RECT = QRectF(0, 0, 400, 300)  # what an empty design exports as

# QImage and the raster engine: keep well inside what they can hold.
MAX_SIDE = 32767
MAX_BYTES_DEFAULT = 1 << 30  # 1 GiB for one picture


def artwork_bounds(scene, options):
    """The world rectangle the scene paints (null when it paints nothing)."""
    painter = RecordingPainter()
    try:
        paint_artwork(painter, scene, options, world_rect=None, with_grid=False)
    finally:
        painter.end()
    return recorded_bounds(painter.ops)


def padded(rect, padding):
    return QRectF(rect).adjusted(-padding, -padding, padding, padding)


@dataclass
class ExportGeometry:
    """The world rectangle shown and the picture it is drawn on."""
    world_rect: QRectF
    width: int
    height: int

    def transform(self):
        return world_to_output(self.world_rect, self.width, self.height)

    def same_as(self, other):
        return (self.width == other.width and self.height == other.height
                and abs(self.world_rect.left() - other.world_rect.left()) < 1e-9
                and abs(self.world_rect.top() - other.world_rect.top()) < 1e-9
                and abs(self.world_rect.width() - other.world_rect.width()) < 1e-9
                and abs(self.world_rect.height() - other.world_rect.height()) < 1e-9)


def world_rect_for(options, own_bounds=None, shared_bounds=None, viewport_rect=None):
    """The world rectangle of one design for the export area of *options*."""
    if options.area == AREA_VIEWPORT and viewport_rect is not None and not viewport_rect.isEmpty():
        return QRectF(viewport_rect)
    if options.area == AREA_CUSTOM:
        x, y, w, h = options.custom_rect
        return QRectF(x, y, w, h)
    bounds = shared_bounds if options.area == AREA_SHARED else own_bounds
    if bounds is None or bounds.isNull() or bounds.isEmpty():
        bounds = QRectF(EMPTY_RECT)
    return padded(bounds, options.padding)


def pixel_geometry(options, world_rect):
    """The PNG picture for *world_rect*: scaled, or of a custom size (which,
    with the aspect ratio kept, widens the world rectangle evenly round its
    centre to fill the picture rather than stretching the drawing).

    The scale is the same in x and y, and the world rectangle is widened by
    the rounding to whole pixels, so equal world rectangles always give
    equal transforms."""
    world = QRectF(world_rect)
    if options.size_mode == SIZE_CUSTOM:
        width, height = int(options.custom_width), int(options.custom_height)
        if options.keep_aspect:
            scale = min(width / world.width(), height / world.height())
            new_w, new_h = width / scale, height / scale
            center = world.center()
            world = QRectF(center.x() - new_w / 2, center.y() - new_h / 2, new_w, new_h)
        return ExportGeometry(world, max(width, 1), max(height, 1))
    scale = float(options.scale)
    width = max(int(math.ceil(world.width() * scale - 1e-6)), 1)
    height = max(int(math.ceil(world.height() * scale - 1e-6)), 1)
    world = QRectF(world.left(), world.top(), width / scale, height / scale)
    return ExportGeometry(world, width, height)


def aspect_size(options, world_rect, keep_aspect_from_width=True):
    """For the dialog's aspect lock: the height that keeps the aspect for a
    width (or the reverse)."""
    if world_rect.isEmpty():
        return None
    ratio = world_rect.height() / world_rect.width()
    if keep_aspect_from_width:
        return max(int(round(options.custom_width * ratio)), 1)
    return max(int(round(options.custom_height / ratio)), 1)


def available_memory():
    """Bytes of memory free now, or None when the system does not say."""
    try:
        import os
        if hasattr(os, 'sysconf') and 'SC_AVPHYS_PAGES' in os.sysconf_names:
            return os.sysconf('SC_AVPHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')
    except (ValueError, OSError):
        pass
    try:
        import ctypes
        import sys
        if sys.platform.startswith('win'):
            class Status(ctypes.Structure):
                _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                            ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                            ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                            ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                            ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
            status = Status()
            status.dwLength = ctypes.sizeof(Status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullAvailPhys)
    except Exception:
        pass
    return None


def image_size_problem(width, height):
    """None when a width x height RGBA picture can be made safely, else the
    reason ('too_large_side' or 'too_much_memory')."""
    if width > MAX_SIDE or height > MAX_SIDE:
        return 'too_large_side'
    needed = width * height * 4
    limit = MAX_BYTES_DEFAULT
    free = available_memory()
    if free is not None:
        limit = min(limit, int(free * 0.6))
    if needed > limit:
        return 'too_much_memory'
    return None
