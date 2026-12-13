"""Instructional PDF export: steps laid out on pages, drawn as vectors.

Pages are painted with QPdfWriter and the app's own drawing code
(export_renderer.paint_into), so strands, outlines, masks and shadows stay
vector paths in the PDF, with their clips and transparency. Text is real
PDF text in an embedded font, laid out by Qt (word wrap, Unicode bidi), so
Hebrew is shaped and set right to left, also mixed with English.

The raster mode draws each step as a picture at 150, 300 or 600 DPI
instead (the text stays text): for printers or viewers that mishandle
transparency. Vector is the default and nothing is rasterized in it.

The same ``paint_page`` draws the dialog's preview of a page.

Layout of a page (all in millimetres, see ``layout_page``):

    margin
    [logo]  title / subtitle / author (first page)      header text
    cells: rows x columns, spacing between them; in each cell the artwork
           (aspect kept, centred) above its caption ("3. caption")
    footer text                                          page n / N
    margin
"""

import math
import os
import unicodedata
from dataclasses import dataclass, field

from PyQt5.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PyQt5.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter,
                         QPdfWriter, QPen)

from .export_renderer import GuardedPainter, paint_into
from .export_settings import PDF_RASTER

PDF_RESOLUTION = 1200  # device units per inch of the PDF painter (vector: no pixels)
MM_PER_INCH = 25.4
TITLE_SCALE = 1.8
SUBTITLE_SCALE = 1.25
SMALL_SCALE = 0.85
CAPTION_MAX_SHARE = 0.4  # at most this share of a cell for its caption
MIN_CELL_MM = 5.0        # a cell is never narrower or lower than this
TITLE_MAX_SHARE = 0.35   # of the page's height inside the margins, for the title block
HEADER_MAX_SHARE = 0.15  # the same for the header, and for the footer


def is_rtl(text):
    """True when the first strong character of *text* is right-to-left."""
    for char in text or '':
        kind = unicodedata.bidirectional(char)
        if kind in ('R', 'AL'):
            return True
        if kind == 'L':
            return False
    return False


@dataclass
class CellLayout:
    item_index: int
    cell: QRectF           # mm
    art: QRectF            # mm (the room for the artwork)
    caption_rect: QRectF   # mm
    caption: str
    caption_fits: bool = True


@dataclass
class PageLayout:
    number: int
    total: int
    size_mm: QSizeF
    cells: list = field(default_factory=list)
    title_rect: QRectF = None
    header_rect: QRectF = None
    footer_rect: QRectF = None
    logo_rect: QRectF = None
    warnings: list = field(default_factory=list)


def page_groups(count, options):
    """The item indices on each page."""
    per_page = max(options.per_page(), 1)
    return [list(range(start, min(start + per_page, count))) for start in range(0, count, per_page)] or [[]]


def _font(options, scale=1.0, bold=False):
    font = QFont(options.font_family) if options.font_family else QFont()
    font.setPointSizeF(max(options.font_size * scale, 1.0))
    font.setBold(bold)
    return font


def _text_height_mm(text, font, width_mm, flags=Qt.TextWordWrap):
    """The height in mm *text* needs when wrapped to *width_mm*."""
    if not text:
        return 0.0
    # Measure at 1200 units per inch, the PDF's own resolution.
    image = QImage(4, 4, QImage.Format_ARGB32)
    dpm = int(round(PDF_RESOLUTION / 0.0254))
    image.setDotsPerMeterX(dpm)
    image.setDotsPerMeterY(dpm)
    metrics = QFontMetricsF(font, image)
    units = PDF_RESOLUTION / MM_PER_INCH
    rect = metrics.boundingRect(QRectF(0, 0, width_mm * units, 1e7), int(flags), text)
    return rect.height() / units


def caption_text(options, item, step_number):
    caption = options.captions.get(item.key)
    if caption is None:
        caption = item.title if options.captions_from_tabs else ''
    caption = caption.strip()
    if options.step_numbers:
        caption = ('%d. %s' % (step_number, caption)) if caption else str(step_number)
    return caption


def layout_page(options, page_number, total_pages, indices, items, step_offset, art_aspect):
    """The PageLayout of one page (see the module docstring)."""
    w, h = options.paper_size_mm(art_aspect)
    page = PageLayout(number=page_number, total=total_pages, size_mm=QSizeF(w, h))
    m = options.margin_mm
    top, bottom = m, h - m
    left, right = m, w - m
    if right - left < 10 or bottom - top < 10:
        page.warnings.append('margins_too_large')
        left, right, top, bottom = 2.0, w - 2.0, 2.0, h - 2.0
    body_font = _font(options)
    small = _font(options, SMALL_SCALE)
    # The text round the steps never takes the page: each block has a share
    # of the page's height at most (longer text is cut with an ellipsis and
    # reported), which leaves the steps a fifth of it at the very least.
    inner = bottom - top
    gap = min(options.font_size * 0.35, inner * 0.03)  # mm between blocks: about half a line

    def capped(height, share):
        if height > inner * share:
            if 'text_too_long' not in page.warnings:
                page.warnings.append('text_too_long')
            return inner * share
        return height

    # Header: logo and header text on every page, the title block on page 1.
    header_h = 0.0
    if options.header_text.strip():
        header_h = capped(_text_height_mm(options.header_text, small, right - left), HEADER_MAX_SHARE)
    logo_h = 0.0
    if options.logo_path and os.path.isfile(options.logo_path):
        logo_h = min(14.0, (bottom - top) * 0.1)
        page.logo_rect = QRectF(right - logo_h * 3, top, logo_h * 3, logo_h)
    header_block = max(header_h, logo_h)
    if header_block:
        page.header_rect = QRectF(left, top, right - left - (logo_h * 3 + 2 if logo_h else 0), header_block)
        top += header_block + gap
    if page_number == 1:
        title_h = 0.0
        if options.title.strip():
            title_h += _text_height_mm(options.title, _font(options, TITLE_SCALE, True), right - left)
        if options.subtitle.strip():
            title_h += _text_height_mm(options.subtitle, _font(options, SUBTITLE_SCALE), right - left)
        if options.author.strip():
            title_h += _text_height_mm(options.author, body_font, right - left)
        if title_h:
            title_h = capped(title_h, TITLE_MAX_SHARE)
            page.title_rect = QRectF(left, top, right - left, title_h)
            top += title_h + gap * 2

    # Footer: footer text and the page number.
    footer_h = 0.0
    if options.footer_text.strip() or options.page_numbers:
        footer_h = max(capped(_text_height_mm(options.footer_text or '0', small, (right - left) * 0.75),
                              HEADER_MAX_SHARE),
                       min(_text_height_mm('0', small, right - left), inner * HEADER_MAX_SHARE))
        page.footer_rect = QRectF(left, bottom - footer_h, right - left, footer_h)
        bottom -= footer_h + gap

    rows, cols = options.rows, options.columns
    sh, sv = options.spacing_h_mm, options.spacing_v_mm
    cell_w = (right - left - sh * (cols - 1)) / cols
    cell_h = (bottom - top - sv * (rows - 1)) / rows
    if cell_w < MIN_CELL_MM or cell_h < MIN_CELL_MM:
        # The spacing asked for leaves no room for the cells: give the
        # spacing up (never the page), so every cell stays on the page.
        page.warnings.append('cells_too_small')
        if cell_w < MIN_CELL_MM:
            cell_w = min(MIN_CELL_MM, (right - left) / cols)
            sh = (right - left - cell_w * cols) / (cols - 1) if cols > 1 else 0.0
        if cell_h < MIN_CELL_MM:
            cell_h = min(MIN_CELL_MM, max(bottom - top, 1.0) / rows)
            sv = (max(bottom - top, 1.0) - cell_h * rows) / (rows - 1) if rows > 1 else 0.0

    captions = [caption_text(options, items[i], step_offset + n + 1) for n, i in enumerate(indices)]
    needed = max([_text_height_mm(c, body_font, cell_w) for c in captions] or [0.0])
    limit = cell_h * CAPTION_MAX_SHARE
    caption_h = min(needed, limit)
    # the gap over a caption gives way in a low cell: the artwork always
    # keeps half the cell or more
    cell_gap = min(gap, cell_h * 0.1) if caption_h else 0.0
    for n, index in enumerate(indices):
        row, col = divmod(n, cols)
        x = left + col * (cell_w + sh)
        y = top + row * (cell_h + sv)
        cell = QRectF(x, y, cell_w, cell_h)
        art = QRectF(x, y, cell_w, cell_h - caption_h - cell_gap)
        caption_rect = QRectF(x, art.bottom() + cell_gap, cell_w, caption_h)
        fits = _text_height_mm(captions[n], body_font, cell_w) <= caption_h + 1e-6
        if not fits:
            page.warnings.append(('caption_too_long', step_offset + n + 1))
        page.cells.append(CellLayout(item_index=index, cell=cell, art=art, caption_rect=caption_rect,
                                     caption=captions[n], caption_fits=fits))
    return page


def fit_rect(world_rect, room):
    """The largest rect of *world_rect*'s aspect in *room*, centred."""
    if world_rect.isEmpty() or room.isEmpty():
        return QRectF(room)
    scale = min(room.width() / world_rect.width(), room.height() / world_rect.height())
    w, h = world_rect.width() * scale, world_rect.height() * scale
    return QRectF(room.center().x() - w / 2, room.center().y() - h / 2, w, h)


def _draw_text(painter, rect, text, font, color, align=Qt.AlignHCenter | Qt.AlignTop, elide=False):
    if not text:
        return
    painter.save()
    try:
        painter.setFont(font)
        painter.setPen(QPen(color))
        painter.setLayoutDirection(Qt.RightToLeft if is_rtl(text) else Qt.LeftToRight)
        flags = int(align) | Qt.TextWordWrap
        if elide:
            # keep what fits, cut at a line, with an ellipsis
            metrics = QFontMetricsF(font, painter.device())
            needed = metrics.boundingRect(QRectF(0, 0, rect.width(), 1e7), flags, text).height()
            if needed > rect.height() + 0.5:
                words = text.split()
                while words and metrics.boundingRect(QRectF(0, 0, rect.width(), 1e7), flags,
                                                     ' '.join(words) + ' …').height() > rect.height() + 0.5:
                    words.pop()
                text = ' '.join(words) + ' …' if words else '…'
        painter.setClipRect(rect, Qt.IntersectClip)
        painter.drawText(rect, flags, text)
    finally:
        painter.restore()


def paint_page(painter, page, options, items, world_rects, scene_for, units_per_mm, logo=None):
    """Draw *page* with *painter* (whose units are units_per_mm per mm).

    ``world_rects[i]`` is the world rectangle of item i, ``scene_for(i)``
    loads its scene (or returns None for a step that cannot be drawn)."""
    u = units_per_mm

    def r(rect):
        return QRectF(rect.left() * u, rect.top() * u, rect.width() * u, rect.height() * u)
    text_color = QColor(options.text_color)
    if not text_color.isValid():
        text_color = QColor(Qt.black)
    if page.title_rect is not None:
        y = page.title_rect.top()
        width = page.title_rect.width()
        for text, font in ((options.title, _font(options, TITLE_SCALE, True)),
                           (options.subtitle, _font(options, SUBTITLE_SCALE)),
                           (options.author, _font(options))):
            room = page.title_rect.bottom() - y
            if text.strip() and room > 0:
                h = min(_text_height_mm(text, font, width), room)  # cut where the block ends
                _draw_text(painter, r(QRectF(page.title_rect.left(), y, width, h + 0.5)), text, font, text_color,
                           elide=True)
                y += h
    if page.header_rect is not None and options.header_text.strip():
        _draw_text(painter, r(page.header_rect), options.header_text, _font(options, SMALL_SCALE), text_color,
                   Qt.AlignLeft | Qt.AlignTop if not is_rtl(options.header_text) else Qt.AlignRight | Qt.AlignTop,
                   elide=True)
    if page.logo_rect is not None and logo is not None:
        logo.draw(painter, r(page.logo_rect))
    if page.footer_rect is not None:
        small = _font(options, SMALL_SCALE)
        if options.footer_text.strip():
            # in the three quarters of the line it was measured for: the
            # page number has the rest
            rtl = is_rtl(options.footer_text)
            room = QRectF(page.footer_rect)
            room.setWidth(page.footer_rect.width() * 0.75)
            if rtl:
                room.moveRight(page.footer_rect.right())
            _draw_text(painter, r(room), options.footer_text, small, text_color,
                       (Qt.AlignRight if rtl else Qt.AlignLeft) | Qt.AlignVCenter, elide=True)
        if options.page_numbers:
            number = '%d / %d' % (page.number, page.total)
            align = Qt.AlignRight if not is_rtl(options.footer_text) else Qt.AlignLeft
            _draw_text(painter, r(page.footer_rect), number, small, text_color, align | Qt.AlignVCenter)

    body = _font(options)
    for cell in page.cells:
        world = world_rects[cell.item_index]
        target = fit_rect(world, cell.art)
        scene = scene_for(cell.item_index)
        if scene is not None and not target.isEmpty():
            if options.pdf_mode == PDF_RASTER:
                _paint_raster(painter, scene, options, world, r(target), target)
            else:
                paint_into(painter, scene, options, world, r(target))
        if options.cell_borders:
            painter.save()
            pen = QPen(QColor(150, 150, 150))
            pen.setWidthF(0.25 * u)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r(cell.cell))
            painter.restore()
        if cell.caption and cell.caption_rect.height() > 0:
            _draw_text(painter, r(cell.caption_rect), cell.caption, body, text_color,
                       Qt.AlignHCenter | Qt.AlignTop, elide=not cell.caption_fits)


def _paint_raster(painter, scene, options, world, target_units, target_mm):
    """One step as a picture at the raster DPI, drawn into its cell."""
    from .png_exporter import render_image
    from .export_bounds import ExportGeometry
    dpi = options.raster_dpi
    w = max(int(math.ceil(target_mm.width() / MM_PER_INCH * dpi)), 1)
    h = max(int(math.ceil(target_mm.height() / MM_PER_INCH * dpi)), 1)
    image = render_image(scene, options, ExportGeometry(world, w, h))
    painter.save()
    try:
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.drawImage(target_units, image)
    finally:
        painter.restore()


class Logo:
    """A logo file drawn as vectors (SVG) or as its picture."""

    def __init__(self, path):
        self.svg = None
        self.image = None
        if path.lower().endswith('.svg'):
            from PyQt5.QtSvg import QSvgRenderer
            renderer = QSvgRenderer(path)
            if renderer.isValid():
                self.svg = renderer
        else:
            image = QImage(path)
            if not image.isNull():
                self.image = image

    @property
    def ok(self):
        return self.svg is not None or self.image is not None

    def size(self):
        if self.svg is not None:
            return QSizeF(self.svg.defaultSize())
        if self.image is not None:
            return QSizeF(self.image.size())
        return QSizeF()

    def draw(self, painter, rect):
        if not self.ok:  # an empty or damaged logo file: no logo, the export goes on
            return
        size = self.size()
        if size.isEmpty():
            return
        target = fit_rect(QRectF(QPointF(0, 0), size), rect)
        target.moveRight(rect.right())
        if self.svg is not None:
            self.svg.render(painter, target)
        else:
            painter.save()
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            painter.drawImage(target, self.image)
            painter.restore()


def art_aspect(world_rects):
    rects = [w for w in world_rects if w is not None and not w.isEmpty()]
    if not rects:
        return 1.0
    return rects[0].width() / rects[0].height()


class PdfDocument:
    """One PDF being written: open it, paint its pages one by one (so a
    long export can be spread over the event loop), then finish or abort.
    It is written to a temporary file next to its final name and only moved
    there by finish(), so a cancelled export leaves no broken PDF."""

    def __init__(self, path, options, items, world_rects, title=''):
        from .filenames import temp_path_for
        self.path = path
        self.options = options
        self.items = items
        self.world_rects = world_rects
        self.temp = temp_path_for(path)
        self.writer = QPdfWriter(self.temp)
        self.writer.setResolution(PDF_RESOLUTION)
        self.writer.setCreator('OpenStrand Studio')
        self.writer.setTitle(title or options.title or '')
        self.aspect = art_aspect(world_rects)
        self.groups = page_groups(len(items), options)
        self.painter = None
        self.logo = Logo(options.logo_path) if options.logo_path and os.path.isfile(options.logo_path) else None
        self.warnings = []
        self.pages_done = 0
        self._set_page(0)

    def _page_layout(self, index):
        step_offset = sum(len(g) for g in self.groups[:index])
        return layout_page(self.options, index + 1, len(self.groups), self.groups[index], self.items,
                           step_offset, self.aspect)

    def _set_page(self, index):
        w, h = self.options.paper_size_mm(self.aspect)
        layout = QPageLayout(QPageSize(QSizeF(w, h), QPageSize.Millimeter, '', QPageSize.ExactMatch),
                             QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        self.writer.setPageLayout(layout)

    @property
    def page_count(self):
        return len(self.groups)

    def paint_next_page(self, scene_for):
        index = self.pages_done
        page = self._page_layout(index)
        self.warnings.extend(page.warnings)
        if self.painter is None:
            self.painter = GuardedPainter(self.writer)
        elif index > 0:
            self.writer.newPage()
        units = PDF_RESOLUTION / MM_PER_INCH
        paint_page(self.painter, page, self.options, self.items, self.world_rects, scene_for, units, self.logo)
        self.pages_done += 1
        return self.pages_done >= self.page_count

    def finish(self):
        from .filenames import commit
        if self.painter is not None:
            self.painter.end()
            self.painter = None
        else:
            # nothing painted (no page): an empty PDF page still makes a valid file
            painter = QPainter(self.writer)
            painter.end()
        self.writer = None
        commit(self.temp, self.path)

    def abort(self):
        from .filenames import discard
        if self.painter is not None:
            try:
                self.painter.end()
            except Exception:
                pass
            self.painter = None
        self.writer = None
        discard(self.temp)


def preview_page_image(page, options, items, world_rects, scene_for, width_px, logo=None):
    """A picture of *page* *width_px* wide, for the preview (white paper)."""
    w_mm, h_mm = page.size_mm.width(), page.size_mm.height()
    units = width_px / w_mm
    image = QImage(int(width_px), max(int(round(h_mm * units)), 1), QImage.Format_ARGB32_Premultiplied)
    dpm = int(round(units * 1000))  # units per mm -> per metre
    image.setDotsPerMeterX(dpm)
    image.setDotsPerMeterY(dpm)
    image.fill(Qt.white)
    painter = GuardedPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        paint_page(painter, page, options, items, world_rects, scene_for, units, logo)
    finally:
        painter.end()
    return image
