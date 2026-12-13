"""Running an export: one design (or one PDF page) at a time.

The app's drawing code works with canvas widgets, so drawing has to happen
on the GUI thread. ``ExportJob`` draws one unit per turn of the event loop
(the dialog stays responsive, the progress bar moves, Cancel works) and
hands the finished bytes of each PNG and SVG to a worker thread, which
encodes and writes them; at most a few pictures wait in memory at once.

Every file is written under a temporary name in its folder and renamed into
place when complete. On cancel, the files already finished stay, the PDF in
progress and any temporary file are removed, and nothing else changes: the
app's tabs, canvas, selection, undo history and project files are never
touched (the designs are drawn from isolated copies, see export_scene).
"""

import os
import time
from dataclasses import dataclass, field

from PyQt5.QtCore import QObject, QRectF, QRunnable, QThreadPool, QTimer, pyqtSignal

from .export_bounds import artwork_bounds, pixel_geometry, world_rect_for
from .export_scene import ProjectError
from .export_settings import AREA_ARTWORK, AREA_SHARED, FORMAT_PDF, FORMAT_PNG, FORMAT_SVG
from .filenames import atomic_write_bytes, expand_template, resolve_target

MAX_PENDING_WRITES = 3


@dataclass
class ExportSummary:
    written: list = field(default_factory=list)     # paths
    skipped: list = field(default_factory=list)     # (title, reason)
    errors: list = field(default_factory=list)      # (title, message)
    warnings: set = field(default_factory=set)      # names; ('caption_too_long', step) for a cut caption
    cancelled: bool = False
    folder: str = ''
    seconds: float = 0.0


class _Writer(QRunnable):
    """Encodes (PNG) and writes one file off the GUI thread."""

    def __init__(self, job, path, payload, kind):
        super().__init__()
        self.setAutoDelete(True)
        self.job, self.path, self.payload, self.kind = job, path, payload, kind

    def run(self):
        try:
            if self.kind == 'png':
                from .png_exporter import encode_png
                data = encode_png(self.payload)
            else:
                data = self.payload.encode('utf-8')
            self.payload = None
            atomic_write_bytes(self.path, data)
            self.job._write_done(self.path, None)
        except Exception as error:  # reported in the summary
            self.job._write_done(self.path, '%s: %s' % (error.__class__.__name__, error))


def shared_bounds_of(bounds_list):
    rect = QRectF()
    for bounds in bounds_list:
        if bounds is None or bounds.isNull() or bounds.isEmpty():
            continue
        rect = QRectF(bounds) if rect.isNull() else rect.united(bounds)
    return rect


def output_extension(options):
    return {FORMAT_PNG: '.png', FORMAT_SVG: '.svg', FORMAT_PDF: '.pdf'}[options.format]


def pdf_groups(items, options):
    """The items of each PDF file: all in one, or one file per project (a
    session file's tabs stay together; every open tab is its own)."""
    if not options.separate_pdfs:
        return [list(range(len(items)))]
    groups, by_source = [], {}
    for index, item in enumerate(items):
        if item.source_path:
            if item.source_path not in by_source:
                by_source[item.source_path] = len(groups)
                groups.append([])
            groups[by_source[item.source_path]].append(index)
        else:
            groups.append([index])
    return groups


class ExportJob(QObject):
    """See the module docstring. ``ask_overwrite(path)`` answers the
    overwrite question (see filenames.resolve_target)."""

    progress = pyqtSignal(int, int, str)   # done, total, what is being done
    finished = pyqtSignal(object)          # ExportSummary
    _written = pyqtSignal(str, object)

    def __init__(self, items, options, context, viewport_rect=None, ask_overwrite=None, parent=None):
        super().__init__(parent)
        self.items = [i for i in items if i.included]
        self.options = options.copy()
        self.context = context
        self.viewport_rect = viewport_rect
        self.ask_overwrite = ask_overwrite
        self.summary = ExportSummary(folder=options.output_folder)
        self.policy = options.overwrite
        self._cancel = False
        self._steps = []
        self._done = 0
        self._pending = 0
        self._pool = QThreadPool()
        self._pool.setMaxThreadCount(2)
        self._bounds = {}
        self._used_names = set()
        self._pdf = None
        self._started = 0.0
        self._finished = False
        self._written.connect(self._on_written)

    # ---------------------------------------------------------- planning
    def _plan(self):
        o = self.options
        needs_bounds = o.area == AREA_SHARED
        steps = []
        # Numbers ({index}) count the designs that are exported: a file that
        # cannot be read does not leave a gap in the numbering.
        self._rank = {}
        for i, item in enumerate(self.items):
            if item.ok:
                self._rank[i] = len(self._rank)
        if needs_bounds:
            steps += [('measure', i) for i, item in enumerate(self.items) if item.ok]
        for i, item in enumerate(self.items):
            if not item.ok:
                self.summary.errors.append((item.title, item.error))
        if o.format == FORMAT_PDF:
            ok = [i for i, item in enumerate(self.items) if item.ok]
            if o.area == AREA_ARTWORK:
                steps += [('measure', i) for i in ok]
            for group in pdf_groups([self.items[i] for i in ok], o):
                indices = [ok[g] for g in group]
                pages = max((len(indices) + o.per_page() - 1) // o.per_page(), 1)
                steps.append(('pdf_open', indices))
                steps += [('pdf_page', indices)] * pages
                steps.append(('pdf_close', indices))
        else:
            for n, item in enumerate(self.items):
                if item.ok:
                    steps.append(('render', n))
        return steps

    @property
    def total(self):
        return len(self._steps)

    def start(self):
        self._started = time.time()
        self._steps = self._plan()
        try:
            os.makedirs(self.options.output_folder or '.', exist_ok=True)
        except OSError as error:
            # The folder cannot be made (its name is a file's, no permission):
            # the job ends at once, with the reason, like any other job.
            self._steps = []
            self.summary.errors.append((self.options.output_folder, '%s: %s' % (error.__class__.__name__,
                                                                               error.strerror or error)))
        QTimer.singleShot(0, self._tick)

    def cancel(self):
        self._cancel = True

    # ------------------------------------------------------------ steps
    def _tick(self):
        if self._finished:
            return
        if self._cancel:
            self._abort()
            return
        if self._done >= len(self._steps):
            self._finish()
            return
        if self._pending >= MAX_PENDING_WRITES:
            QTimer.singleShot(15, self._tick)  # let the writers catch up
            return
        kind, argument = self._steps[self._done]
        try:
            self._run_step(kind, argument)
        except _Cancelled:
            self._abort()
            return
        except Exception as error:  # one design's failure is reported, the rest go on
            title = self._title_of(kind, argument)
            self.summary.errors.append((title, '%s: %s' % (error.__class__.__name__, error)))
            if kind.startswith('pdf') and self._pdf is not None:
                self._pdf.abort()
                self._pdf = None
                # skip the rest of this PDF
                while self._done + 1 < len(self._steps) and self._steps[self._done + 1][0] in ('pdf_page',
                                                                                              'pdf_close'):
                    self._done += 1
        self._done += 1
        self.progress.emit(self._done, len(self._steps), self._title_of(kind, argument))
        QTimer.singleShot(0, self._tick)

    def _title_of(self, kind, argument):
        if isinstance(argument, int):
            return self.items[argument].title
        if isinstance(argument, list) and argument:
            return self.items[argument[0]].title
        return ''

    def _run_step(self, kind, argument):
        if kind == 'measure':
            self._measure(argument)
        elif kind == 'render':
            self._render(argument)
        elif kind == 'pdf_open':
            self._pdf_open(argument)
        elif kind == 'pdf_page':
            if self._pdf is not None:
                self._pdf.paint_next_page(self._scene_for)
        elif kind == 'pdf_close':
            if self._pdf is not None:
                self._pdf.finish()
                self.summary.written.append(self._pdf.path)
                self.summary.warnings.update(self._pdf.warnings)
                self._pdf = None

    def _measure(self, index):
        if index in self._bounds:
            return
        scene = self.context.load(self.items[index], self.options)
        self._bounds[index] = artwork_bounds(scene, self.options)

    def _shared(self):
        if self.options.area != AREA_SHARED:
            return None
        return shared_bounds_of(self._bounds.values())

    def world_rect(self, index, scene=None):
        own = self._bounds.get(index)
        if own is None and self.options.area == AREA_ARTWORK and scene is not None:
            own = artwork_bounds(scene, self.options)
            self._bounds[index] = own
        return world_rect_for(self.options, own_bounds=own, shared_bounds=self._shared(),
                              viewport_rect=self.viewport_rect)

    def _target(self, stem):
        """The final path for a file name stem, after the overwrite policy
        (None: skip it)."""
        o = self.options
        extension = output_extension(o)
        candidate, n = stem, 2
        # A name is taken by an earlier design of this export under its
        # template name, or under the name the overwrite policy gave it
        # ("a" renamed to "a_2" while its file is still being written).
        while candidate.casefold() in self._used_names:
            candidate = '%s_%d' % (stem, n)
            n += 1
        self._used_names.add(candidate.casefold())
        path = os.path.join(o.output_folder, candidate + extension)
        target, self.policy, cancelled = resolve_target(path, self.policy, self.ask_overwrite,
                                                        taken=self._used_names)
        if cancelled:
            raise _Cancelled()
        if target is not None:
            self._used_names.add(os.path.splitext(os.path.basename(target))[0].casefold())
        return target

    def _render(self, index):
        from .png_exporter import render_image
        from .svg_exporter import build_svg
        o = self.options
        item = self.items[index]
        scene = self.context.load(item, o)
        world = self.world_rect(index, scene)
        if o.format == FORMAT_PNG:
            geometry = pixel_geometry(o, world)
        else:
            geometry = pixel_geometry(o.__class__.from_dict(dict(o.to_dict(), size_mode='scale', scale=1.0)),
                                      world)
        stem = expand_template(o.filename_template, project=item.project_name, tab=item.title,
                               index=o.start_index + self._rank.get(index, index), width=geometry.width, height=geometry.height)
        path = self._target(stem)
        if path is None:
            self.summary.skipped.append((item.title, 'exists'))
            return
        if o.format == FORMAT_PNG:
            payload = render_image(scene, o, geometry)
            kind = 'png'
        else:
            payload, warnings = build_svg(scene, o, geometry, title=item.title)
            self.summary.warnings.update(warnings)
            kind = 'svg'
        self._pending += 1
        self._pool.start(_Writer(self, path, payload, kind))

    def _pdf_open(self, indices):
        from .pdf_exporter import PdfDocument
        o = self.options
        first = self.items[indices[0]]
        stem = expand_template(o.filename_template, project=first.project_name, tab=first.title,
                               index=o.start_index + self._rank.get(indices[0], 0), width=0, height=0)
        path = self._target(stem)
        if path is None:
            self.summary.skipped.append((first.title, 'exists'))
            # skip this PDF's pages
            while self._done + 1 < len(self._steps) and self._steps[self._done + 1][0] in ('pdf_page', 'pdf_close'):
                self._done += 1
            return
        items = [self.items[i] for i in indices]
        rects = [self.world_rect(i) for i in indices]
        self._pdf_indices = indices
        self._pdf = PdfDocument(path, o, items, rects, title=o.title or first.project_name)

    def _scene_for(self, local_index):
        index = self._pdf_indices[local_index]
        try:
            return self.context.load(self.items[index], self.options)
        except ProjectError as error:
            self.summary.errors.append((self.items[index].title, str(error)))
            return None

    # ----------------------------------------------------------- writes
    def _write_done(self, path, error):
        # from a worker thread: hand over to the GUI thread
        self._written.emit(path, error)

    def _on_written(self, path, error):
        self._pending -= 1
        if error:
            self.summary.errors.append((os.path.basename(path), error))
        else:
            self.summary.written.append(path)
        if self._finished_waiting and self._pending == 0:
            self._emit_finished()

    _finished_waiting = False

    # --------------------------------------------------------- the end
    def _abort(self):
        self.summary.cancelled = True
        if self._pdf is not None:
            self._pdf.abort()
            self._pdf = None
        self._finish()

    def _finish(self):
        if self._finished:
            return
        self._finished = True
        self.context.close()
        if self._pending:
            self._finished_waiting = True
        else:
            self._emit_finished()

    def _emit_finished(self):
        self.summary.seconds = time.time() - self._started
        self.summary.written.sort()
        self.finished.emit(self.summary)

    def run_blocking(self, timeout=600):
        """Run the whole job now (tests and scripts)."""
        from PyQt5.QtCore import QCoreApplication, QEventLoop
        result = []
        self.finished.connect(result.append)
        self.start()
        deadline = time.time() + timeout
        while not result and time.time() < deadline:
            QCoreApplication.processEvents(QEventLoop.AllEvents, 50)
            self._pool.waitForDone(5)
        return result[0] if result else None


class _Cancelled(Exception):
    pass
