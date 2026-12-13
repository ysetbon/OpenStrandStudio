"""The export dialog's preview: a picture on a checkerboard, zoomable.

``PreviewView`` shows a QImage (the PNG as it will be, a PDF page, ...) at a
zoom of its own; transparent parts show the usual grey and white
checkerboard. "Fit" keeps the whole picture in view as the dialog is
resized.
"""

from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QPainter, QPalette, QPixmap
from PyQt5.QtWidgets import QScrollArea, QSizePolicy, QWidget

CHECKER = 10


def checker_brush():
    tile = QPixmap(CHECKER * 2, CHECKER * 2)
    tile.fill(QColor(255, 255, 255))
    painter = QPainter(tile)
    painter.fillRect(0, 0, CHECKER, CHECKER, QColor(204, 204, 204))
    painter.fillRect(CHECKER, CHECKER, CHECKER, CHECKER, QColor(204, 204, 204))
    painter.end()
    return QBrush(tile)


class _Canvas(QWidget):
    def __init__(self, view):
        super().__init__()
        self.view = view
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._checker = checker_brush()

    def sizeHint(self):
        image = self.view.image
        if image is None or image.isNull():
            return QSize(10, 10)
        zoom = self.view.effective_zoom()
        return QSize(max(int(image.width() * zoom / self.view.image_scale), 1),
                     max(int(image.height() * zoom / self.view.image_scale), 1))

    def paintEvent(self, event):
        image = self.view.image
        if image is None or image.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        target = QRectF(0, 0, self.width(), self.height())
        painter.fillRect(target, self._checker)
        painter.drawImage(target, image)
        painter.setPen(QColor(128, 128, 128))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(target.adjusted(0, 0, -1, -1))
        painter.end()


class PreviewView(QScrollArea):
    """See the module docstring. ``image_scale`` says how many image pixels
    stand for one output pixel (a preview is drawn smaller than the export),
    so a zoom of 100 % shows the export's true size."""

    zoom_changed = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = None
        self.image_scale = 1.0
        self.zoom = 1.0
        self.fit = True
        self.message = ''
        self._canvas = _Canvas(self)
        self.setWidget(self._canvas)
        self.setAlignment(Qt.AlignCenter)
        self.setWidgetResizable(False)
        self.setMinimumSize(220, 200)
        self.setBackgroundRole(QPalette.Dark)

    def set_image(self, image, image_scale=1.0, message=''):
        self.image = image
        self.image_scale = image_scale if image_scale > 0 else 1.0
        self.message = message
        self._relayout()

    def effective_zoom(self):
        if self.image is None or self.image.isNull():
            return 1.0
        if not self.fit:
            return self.zoom
        w = self.image.width() / self.image_scale
        h = self.image.height() / self.image_scale
        room = self.viewport().size()
        if w <= 0 or h <= 0:
            return 1.0
        return max(min((room.width() - 12) / w, (room.height() - 12) / h), 0.01)

    def set_zoom(self, zoom):
        self.fit = False
        self.zoom = min(max(zoom, 0.02), 16.0)
        self._relayout()

    def set_fit(self):
        self.fit = True
        self._relayout()

    def zoom_by(self, factor):
        self.set_zoom(self.effective_zoom() * factor)

    def _relayout(self):
        self._canvas.resize(self._canvas.sizeHint())
        self._canvas.update()
        self.viewport().update()
        self.zoom_changed.emit(self.effective_zoom())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fit:
            self._relayout()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            self.zoom_by(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
            event.accept()
            return
        super().wheelEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if (self.image is None or self.image.isNull()) and self.message:
            painter = QPainter(self.viewport())
            painter.setPen(self.palette().color(QPalette.WindowText))
            painter.drawText(self.viewport().rect(), Qt.AlignCenter | Qt.TextWordWrap, self.message)
            painter.end()
