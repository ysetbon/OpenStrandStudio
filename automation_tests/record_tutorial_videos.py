r"""Record beginner tutorial videos by driving the REAL app with mouse events.

Builds on test_menu_strand_flow.py: launches the actual application offscreen,
performs scripted interactions (drawing strands, attaching, masking, closing a
knot), and records every frame with a visible animated mouse cursor + numbered
step captions, then encodes the frames to mp4/mov with ffmpeg.

Usage (add --lang xx for fr, de, it, es, pt, he, ru, fi, sv, ja, zh; the
whole app and the captions then run in that language, default en):
    python automation_tests\record_tutorial_videos.py --scenario settings
    python automation_tests\record_tutorial_videos.py --scenario buttons
    python automation_tests\record_tutorial_videos.py --scenario mask
    python automation_tests\record_tutorial_videos.py --scenario knot
    python automation_tests\record_tutorial_videos.py --scenario agent
    python automation_tests\record_tutorial_videos.py --scenario mask --test
        (--test stops after the first two steps: quick clip to check the look)

On Linux (e.g. a CI container) the same five recordings are produced under a
virtual X server that has the capture machine's 1920x1080 screen:

    xvfb-run -a -s "-screen 0 1920x1080x24" \
        python3 automation_tests/record_tutorial_videos.py --scenario settings

The native Windows chrome is then taken from automation_tests/tutorial_chrome
(the caption strips of the reference recordings), fonts resolve through a
"Segoe UI" family (install Microsoft's metric-compatible open-source Selawik
under that family name) at the capture machine's 150 % DPI, and Qt's Fusion
style stands in for windowsvista. See _prepare_reference_look().

Scenario -> tutorial mapping: settings=1, buttons=2, mask=3, knot=4, agent=5.

The agent tutorial (5) pastes a made-up key into Settings > Models and sends
a request from the agent panel. The panel runs the real ``openstrand agent``
process with its real tools; only the model's answers are scripted, by a
stand-in for the Anthropic API on this computer (TutorialModelAPI, reached
through openstrand.providers.TEST_API), so a recording needs no key, no
network and costs nothing, and the demo key never goes anywhere.
Output goes to automation_tests\recordings\<lang>\<scenario>\ (frames + .mp4)
and a finished run is published to src/mp4/<lang>/ and src/mov/<lang>/.
record_all_tutorials.sh records every language and scenario.
"""
import os
import sys
import time
import math
import shutil
import argparse
import subprocess
import faulthandler

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_DIR = os.path.join(ROOT_DIR, "src")
for p in (SRC_DIR, os.path.dirname(os.path.abspath(__file__))):
    if p not in sys.path:
        sys.path.insert(0, p)

# The recorder uses the REAL Windows platform plugin (same fonts, style,
# popup positioning and DPI behavior as launching src/main.py) and keeps
# every window off the desktop with Qt.WA_DontShowOnScreen — see
# _install_headless_filter(). The old offscreen-platform approach rendered
# with a different font engine and a fake 800x600 screen, so dialogs,
# dropdown menus and font metrics did not match a real run.

# Sandbox APPDATA: recordings start from clean default settings (English,
# default theme), and the settings tutorial's OK button cannot overwrite the
# user's real OpenStrandStudio settings.
def _arg_lang():
    """--lang value, read before argparse because the sandbox below is
    created at import time (one sandbox per language lets several recorders
    run side by side)."""
    for i, a in enumerate(sys.argv):
        if a == "--lang" and i + 1 < len(sys.argv):
            return sys.argv[i + 1]
        if a.startswith("--lang="):
            return a.split("=", 1)[1]
    return "en"


LANG = _arg_lang()
_APPDATA_SANDBOX = os.path.join(ROOT_DIR, "automation_tests", "recordings",
                                "clean_profile_" + LANG)
shutil.rmtree(_APPDATA_SANDBOX, ignore_errors=True)
os.makedirs(_APPDATA_SANDBOX, exist_ok=True)
os.environ["APPDATA"] = _APPDATA_SANDBOX


def _install_clean_profile():
    """Route every writable app-data lookup to the tutorial sandbox.

    ``main.load_user_settings`` honours APPDATA, but several canvas/layer
    components use QStandardPaths.AppDataLocation instead. Qt obtains that
    location from the Windows shell and therefore ignores an APPDATA override.
    Patch just that one writable-location category before MainWindow is
    constructed so a reference run and a recording both start from the same
    genuinely clean profile without reading or writing the user's profile.
    """
    from PyQt5.QtCore import QStandardPaths

    if getattr(QStandardPaths, "_tutorial_profile_installed", False):
        return
    original = QStandardPaths.writableLocation

    def writable_location(location):
        if location == QStandardPaths.AppDataLocation:
            return _APPDATA_SANDBOX
        return original(location)

    QStandardPaths.writableLocation = staticmethod(writable_location)
    QStandardPaths._tutorial_profile_installed = True

from test_menu_strand_flow import _bootstrap_real_app, _strand_by_name

OUT_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings")

from tutorial_captions import CAPTIONS, LANGUAGES


# Captions shown at the top of the canvas (the agent chat covers the bottom).
TOP_CAPTIONS = ("a12", "a13", "a14", "a15", "a_end")

# Extra pixels a caption line may use before it wraps (see _draw_caption).
CAPTION_SLACK = 6


def cap(key):
    """Caption ``key`` in the recording language, with the control names
    filled in from the app's own translations (so a caption names a button
    exactly as the viewer sees it)."""
    from translations import translations
    ui = translations[LANG]
    names = {
        "new_strand": ui["add_new_strand"],
        "attach": ui["attach_mode"],
        "new_mask": ui["new_mask"],
        "masks": ui["layer_tab_masks"],
        "strands": ui["layer_tab_strands"],
        "close_knot": ui["close_the_knot"],
        "dark": ui["dark"],
        "ok": ui["ok"],
        "change_language": ui["change_language"],
    }
    # The agent's own controls (Settings > Models and the agent panel) are
    # named in src/agent_translations.py.
    from agent_panel import _tr as agent_tr
    import agent_settings
    names.update({
        "models": agent_tr(LANG, "agent_settings_category"),
        "anthropic": agent_settings.PROVIDERS["anthropic"].name
        if "anthropic" in agent_settings.PROVIDERS else "Anthropic",
        "save": agent_tr(LANG, "agent_save_key"),
        "send": agent_tr(LANG, "agent_send"),
    })
    return CAPTIONS[LANG][key].format(**names)

IS_WINDOWS = sys.platform == "win32"
# Real Windows 11 caption strips (active/inactive maximized main window and
# the Settings dialog) cut from the reference recordings. Non-Windows hosts
# composite these instead of asking DWM to paint a title bar.
CHROME_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "tutorial_chrome")
# The shipped tutorials were captured on a 150 % DPI Windows desktop, where
# Qt sizes point-based fonts (menus, dialog text, the step captions) against
# a 144 dpi logical screen. Pixel-based styles (toolbar buttons) are
# unaffected. Reproduce that scale on other hosts before Qt starts.
REFERENCE_FONT_DPI = 144
if not IS_WINDOWS:
    os.environ.setdefault("QT_FONT_DPI", str(REFERENCE_FONT_DPI))

FPS = 30
WINDOW_W, WINDOW_H = 1920, 1080
# Height of the native maximized title bar that sits above the app client in
# every frame. 31 is only a fallback: _ensure_main_title_h() replaces it with
# the height DWM actually paints on the capture machine (45 px on a 150% DPI
# Windows 11 desktop, for example). Every cursor, click and popup position in
# the video is offset by this value, so it must be measured, never assumed.
MAIN_TITLE_H = 31
_main_title_measured = False


def _ensure_main_title_h(window):
    """Measure the real native caption height once and make it the module-wide
    offset used by window placement, frame compositing and cursor drawing."""
    global MAIN_TITLE_H, _main_title_measured
    if not _main_title_measured:
        _bar, measured = _native_titlebar(window, WINDOW_W, maximized=True,
                                          active=True)
        MAIN_TITLE_H = int(measured)
        _main_title_measured = True
        print(f"[record] native title bar height: {MAIN_TITLE_H}px",
              flush=True)
    return MAIN_TITLE_H
PLAYBACK_SPEED = 1.25

_native_titlebar_cache = {}


def _native_titlebar(widget, outer_width, maximized=False, active=True):
    """Ask Windows to paint the real non-client title bar off-screen.

    WA_DontShowOnScreen intentionally removes native non-client chrome.  A
    short-lived helper window, mapped completely beyond the desktop, lets DWM
    paint the exact current Windows title bar (icon, font and caption buttons)
    without displaying anything to the user.  Only that native strip is kept;
    the real app/dialog client pixels are composited beneath it.
    """
    from PyQt5.QtCore import QRect, Qt
    from PyQt5.QtGui import QImage, QPixmap
    from PyQt5.QtWidgets import QApplication, QDialog, QMainWindow

    is_dialog = isinstance(widget, QDialog)
    key = ("dialog" if is_dialog else "main", widget.windowTitle(),
           int(outer_width), bool(maximized), bool(active),
           int(widget.windowFlags()))
    cached = _native_titlebar_cache.get(key)
    if cached is not None:
        return cached
    if not IS_WINDOWS:
        result = _reference_titlebar(widget, outer_width, active)
        _native_titlebar_cache[key] = result
        return result

    import ctypes
    import win32con
    import win32gui
    import win32ui

    helper_cls = QDialog if is_dialog else QMainWindow
    helper = helper_cls(None, widget.windowFlags())
    helper.setProperty("_tutorial_native_template", True)
    helper.setAttribute(Qt.WA_ShowWithoutActivating, True)
    helper.setWindowTitle(widget.windowTitle())
    helper.setWindowIcon(widget.windowIcon())

    # First mapping establishes the system's current frame margins.  Fixed
    # dialogs match Settings' close-only caption; the main helper remains
    # resizable and receives the native restore button when maximized=True.
    if is_dialog:
        helper.setFixedSize(max(1, outer_width - 2), 100)
    else:
        helper.resize(max(1, outer_width - 16), 100)
    screen = QApplication.primaryScreen().geometry()
    helper.move(screen.x() + screen.width() + 100, screen.y() + 80)
    helper.show()
    hwnd = int(helper.winId())
    win32gui.UpdateWindow(hwnd)

    if maximized:
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE,
                              style | win32con.WS_MAXIMIZE)
        win32gui.SetWindowPos(
            hwnd, 0, screen.x() + screen.width() + 100, screen.y() + 80,
            outer_width, 160,
            win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE |
            win32con.SWP_FRAMECHANGED)

    # Paint active/inactive caption state without moving keyboard focus.
    win32gui.SendMessage(hwnd, 0x0086, int(active), 0)  # WM_NCACTIVATE
    win32gui.UpdateWindow(hwnd)
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    frame_w, frame_h = right - left, bottom - top
    title_h = max(1, helper.windowHandle().frameMargins().top())

    window_dc = win32gui.GetWindowDC(hwnd)
    source_dc = win32ui.CreateDCFromHandle(window_dc)
    memory_dc = source_dc.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    bitmap.CreateCompatibleBitmap(source_dc, frame_w, frame_h)
    memory_dc.SelectObject(bitmap)
    ok = ctypes.windll.user32.PrintWindow(hwnd, memory_dc.GetSafeHdc(), 2)
    if not ok:
        raise RuntimeError("Windows PrintWindow failed for tutorial title bar")
    bits = bitmap.GetBitmapBits(True)
    image = QImage(bits, frame_w, frame_h, frame_w * 4,
                   QImage.Format_RGB32).copy()
    pixmap = QPixmap.fromImage(image).copy(QRect(0, 0, frame_w, title_h))

    win32gui.DeleteObject(bitmap.GetHandle())
    memory_dc.DeleteDC()
    source_dc.DeleteDC()
    win32gui.ReleaseDC(hwnd, window_dc)
    helper.close()
    helper.deleteLater()

    # DWM resize margins can make a helper a few pixels wider than requested.
    # Scale only the uniform caption width; its native 31 px height and every
    # font/control metric remain untouched.
    if pixmap.width() != outer_width:
        pixmap = pixmap.scaled(outer_width, title_h, Qt.IgnoreAspectRatio,
                               Qt.SmoothTransformation)
    result = (pixmap, title_h)
    _native_titlebar_cache[key] = result
    return result


def _reference_titlebar(widget, outer_width, active=True):
    """Compose a Windows caption from the reference strips (non-Windows hosts).

    The main window strip is used as recorded (its title never changes). A
    dialog strip keeps the real icon and close button; the recorded title
    text is kept for the English "Settings" caption and re-drawn in the
    caption font for any other dialog title (the language tutorial reopens
    Settings while the interface is in French). A dialog wider or narrower
    than the reference stretches only the plain background between the
    title text and the close button.
    """
    from PyQt5.QtCore import QRect, Qt
    from PyQt5.QtGui import QFont, QFontMetrics, QPainter, QPixmap
    from PyQt5.QtWidgets import QDialog

    is_dialog = isinstance(widget, QDialog)
    name = "dialog" if is_dialog else ("main_active" if active
                                       else "main_inactive")
    path = os.path.join(CHROME_DIR, f"caption_{name}.png")
    strip = QPixmap(path)
    if strip.isNull():
        raise RuntimeError(f"reference caption strip missing: {path}")
    title_h = strip.height()
    if not is_dialog:
        if strip.width() != outer_width:
            strip = strip.scaled(outer_width, title_h, Qt.IgnoreAspectRatio,
                                 Qt.SmoothTransformation)
        return strip, title_h

    # Reference dialog caption: icon at x 20..39, "Settings" text from x 52,
    # close button in the last 60 px (measured on the recorded strip).
    text_x = 52
    keep_right = 60
    title = widget.windowTitle()
    reference_title = "Settings"
    font = QFont("Segoe UI", 9)
    fm = QFontMetrics(font)
    left_w = 120
    if title != reference_title:
        left_w = max(left_w, text_x + fm.horizontalAdvance(title) + 8)
    left_w = min(left_w, strip.width() - keep_right - 1)
    out = QPixmap(outer_width, title_h)
    painter = QPainter(out)
    # Left part (icon + recorded title), stretched middle, right part (close).
    painter.drawPixmap(0, 0, strip, 0, 0, left_w, title_h)
    mid_src = QRect(strip.width() - keep_right - 2, 0, 1, title_h)
    mid_dst = QRect(left_w, 0, outer_width - left_w - keep_right, title_h)
    painter.drawPixmap(mid_dst, strip, mid_src)
    painter.drawPixmap(outer_width - keep_right, 0, strip,
                       strip.width() - keep_right, 0, keep_right, title_h)
    if title != reference_title:
        # Erase the recorded "Settings" text and draw the current title in
        # the caption font (black, baseline measured on the strip).
        painter.drawPixmap(QRect(text_x - 4, 0, left_w - text_x + 4, title_h),
                           strip, mid_src)
        painter.setFont(font)
        painter.setPen(Qt.black)
        painter.drawText(text_x, 28, title)
    painter.end()
    return out, title_h


_reference_app = None


def _prepare_reference_look():
    """Non-Windows hosts: create the QApplication with the capture machine's
    defaults before MainWindow exists.

    Windows gives Qt the "Segoe UI" 9 pt message font and the windowsvista
    style; a Linux host would otherwise start from its own sans-serif font
    and Fusion's blue highlight, which changes every text width, the layer
    panel width and the Settings dialog size. Selawik (Microsoft's open
    Segoe UI replacement) installed under the "Segoe UI" family name gives
    the same metrics; the palette highlight becomes the Windows accent.
    """
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QColor, QFont, QFontDatabase, QFontInfo, QPalette
    from PyQt5.QtWidgets import QApplication

    global _reference_app
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, False)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    # Keep the wrapper alive: a collected PyQt QApplication wrapper destroys
    # the C++ application, and _bootstrap_real_app would then create a new
    # one with the host's default font.
    _reference_app = app
    font = QFont("Segoe UI", 9)
    if QFontInfo(font).family() != "Segoe UI":
        raise RuntimeError(
            "no 'Segoe UI' font family is installed; install Selawik "
            "(github.com/microsoft/Selawik) under that family name so text "
            "metrics match the reference recordings")
    app.setStyle("Fusion")
    app.setFont(font)
    palette = app.palette()
    palette.setColor(QPalette.Highlight, QColor(0, 120, 215))
    palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)
    # windowsvista paints a selected row of an unfocused item view light
    # grey (the Settings categories list while its combobox has focus);
    # Fusion keeps the highlight colour. MainWindow.apply_theme replaces the
    # application stylesheet, so append the rule after every theme change,
    # and only for the default theme (the dark theme styles the list itself).
    from main_window import MainWindow
    unfocused_rule = ("\nQListView::item:selected:!active { background: "
                      "#d0cfd4; color: black; }")
    original_apply_theme = MainWindow.apply_theme

    def apply_theme(self, theme_name, *args, **kwargs):
        result = original_apply_theme(self, theme_name, *args, **kwargs)
        if theme_name == "default":
            app.setStyleSheet(app.styleSheet() + unfocused_rule)
        return result

    MainWindow.apply_theme = apply_theme
    app.setStyleSheet(unfocused_rule)
    print(f"[record] reference look: font {QFontInfo(font).family()} "
          f"{QFontInfo(font).pixelSize()}px, style Fusion, "
          f"QT_FONT_DPI={os.environ.get('QT_FONT_DPI')}", flush=True)
    return app


# ---------------------------------------------------------------------------
# Headless-on-the-real-platform support
# ---------------------------------------------------------------------------

_headless_filter = None


def _install_headless_filter(app):
    """Keep every window (main window, dialogs, menus, combo popups,
    tooltips) off the real desktop while the app renders exactly as a
    normal run: sets Qt.WA_DontShowOnScreen on each widget before its
    platform window is mapped."""
    global _headless_filter
    from PyQt5.QtCore import QObject, QEvent, Qt
    from PyQt5.QtWidgets import QApplication, QDialog, QWidget

    class HeadlessFilter(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() in (QEvent.Polish, QEvent.WinIdChange, QEvent.Show) \
                    and isinstance(obj, QWidget) \
                    and not bool(obj.property("_tutorial_native_template")) \
                    and not obj.testAttribute(Qt.WA_DontShowOnScreen):
                obj.setAttribute(Qt.WA_DontShowOnScreen, True)
            if ev.type() == QEvent.Show and isinstance(obj, QWidget) \
                    and obj.isWindow() \
                    and not bool(obj.property("_tutorial_native_template")):
                # Place transient windows before their very first paint. If
                # this happened after a recorder wait, viewers would see the
                # window appear at Qt's never-mapped fallback position and
                # then jump to its final Windows position.
                if isinstance(obj, QDialog):
                    main_window = next(
                        (w for w in QApplication.topLevelWidgets()
                         if type(w).__name__ == "MainWindow"), None)
                    if main_window is not None:
                        g = main_window.geometry()
                        obj.setGeometry(
                            g.x() + (g.width() - obj.width()) // 2,
                            g.y() + (g.height() - obj.height()) // 2,
                            obj.width(), obj.height())
                elif obj.windowType() in (Qt.Popup, Qt.ToolTip, Qt.Tool):
                    screen = QApplication.primaryScreen().geometry()
                    g = obj.geometry()
                    x = min(max(g.x(), screen.x()),
                            screen.x() + screen.width() - g.width())
                    y = min(max(g.y(), screen.y()),
                            screen.y() + screen.height() - g.height())
                    if (x, y) != (g.x(), g.y()):
                        obj.move(x, y)
            return False

    _headless_filter = HeadlessFilter()
    app.installEventFilter(_headless_filter)


def _place_window(window):
    """Give the complete window (native title + client) a 1920x1080 footprint.

    The window is anchored to the screen's bottom-right corner so that
    Qt's popup clamping (menus, dropdowns) against the real screen edges
    happens at the window's own edges — the same places they would be on
    a true 1920x1080 monitor."""
    from PyQt5.QtWidgets import QApplication
    geo = QApplication.primaryScreen().geometry()
    # setGeometry pins the CLIENT rect (frame-independent), so a real
    # (framed) window and a headless (never-mapped, frameless) window put
    # their content at exactly the same global position.
    client_h = WINDOW_H - _ensure_main_title_h(window)
    window.setGeometry(geo.x() + geo.width() - WINDOW_W,
                       geo.y() + geo.height() - client_h,
                       WINDOW_W, client_h)


def _sync_native(w):
    """Sync a top-level widget's QWindow to its widget geometry. A
    never-mapped (headless) window keeps the stale position from its first
    show, which breaks mapToGlobal and popup placement."""
    wh = w.windowHandle()
    if wh is not None and wh.geometry() != w.geometry():
        wh.setGeometry(w.geometry())


# Native frame around a real window on this desktop: 1 px sides/bottom and
# the measured caption on top (verified against main.py: client (0,45,1920,
# 1035) sits in frame (-1,0,1922,1081); the Settings client (625,211,671,750)
# in frame (624,166,673,796)).
FRAME_SIDE = 1


def _center_dialog(window, dlg, lift=0):
    """Place a dialog exactly where MainWindow._show_settings_dialog puts it
    in a real run.

    The app centers ``dialog.frameGeometry()`` on ``self.frameGeometry()``
    and calls ``move()``. On Windows that point becomes the *frame* corner and
    the client lands (1, caption) further in. A never-mapped headless dialog
    has no frame, so replicate both the frame arithmetic and the offset. The
    real app also shows a quirk that viewers see: the first open computes with
    a frameless rectangle (the dialog has never been mapped) and therefore
    lands lower than every later open, which uses the real frame size.

    ``lift`` raises the dialog by that many pixels (a user may drag it
    anywhere): the twelve-language dropdown otherwise reaches down behind
    the bottom caption.
    """
    from PyQt5.QtCore import QRect
    from PyQt5.QtWidgets import QApplication
    title_h = _ensure_main_title_h(window)
    g = window.geometry()
    main_frame = QRect(g.x() - FRAME_SIDE, g.y() - title_h,
                       g.width() + 2 * FRAME_SIDE,
                       g.height() + title_h + FRAME_SIDE)
    if bool(dlg.property("_tutorial_mapped_before")):
        frame = QRect(0, 0, dlg.width() + 2 * FRAME_SIDE,
                      dlg.height() + title_h + FRAME_SIDE)
    else:
        frame = QRect(0, 0, dlg.width(), dlg.height())
    frame.moveCenter(main_frame.center())
    frame.translate(0, -lift)
    screen = QApplication.desktop().availableGeometry(window)
    x = max(screen.left(),
            min(frame.left(), screen.right() - frame.width() + 1))
    y = max(screen.top(),
            min(frame.top(), screen.bottom() - frame.height() + 1))
    dlg.setGeometry(x + FRAME_SIDE, y + title_h, dlg.width(), dlg.height())
    dlg.setProperty("_tutorial_mapped_before", True)
    _sync_native(dlg)


def _place_combo_popup(combo):
    """Put a just-opened combo list exactly under its box.

    A headless dialog keeps a stale native position, so QComboBox.showPopup
    measures the box from the wrong place and opens the list some tens of
    pixels beside it; a later sync then snaps it into place mid-video. Move
    the list by the difference between where the box really is (its dialog's
    geometry) and where Qt thinks it is, before any frame sees it."""
    from PyQt5.QtCore import QPoint
    dlg = combo.window()
    really = dlg.geometry().topLeft() + combo.mapTo(dlg, QPoint(0, 0))
    shift = really - combo.mapToGlobal(QPoint(0, 0))
    popup = combo.view().window()
    if shift != QPoint(0, 0) and popup is not dlg:
        popup.move(popup.pos() + shift)
    _sync_native(popup)


def _normalize_popup(w):
    """Clamp a popup window to the screen exactly like Qt does for a mapped
    popup — a never-mapped popup skips the clamping — and sync its QWindow.
    Identical (idempotent) for a real visible run."""
    from PyQt5.QtWidgets import QApplication
    scr = QApplication.primaryScreen().geometry()
    g = w.geometry()
    x = min(max(g.x(), scr.x()), scr.x() + scr.width() - g.width())
    y = min(max(g.y(), scr.y()), scr.y() + scr.height() - g.height())
    if (x, y) != (g.x(), g.y()):
        w.move(x, y)
    _sync_native(w)


def _composite_frame(window, use_backing_store=False):
    """Capture complete Windows chrome plus every visible client/popup."""
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtGui import QPainter, QPixmap
    from PyQt5.QtWidgets import QApplication, QMenu, QDialog

    def render_widget(widget):
        if use_backing_store:
            # The visible main.py verification run deliberately reads the
            # actual Windows/Qt backing store. Headless recordings cannot rely
            # on that store because their windows are never mapped.
            return widget.grab()
        # QWidget.grab() normally reads Qt's backing store. While a QMenu is
        # running its nested modal event loop, a never-mapped Windows backing
        # store can briefly be invalid and return large black regions on
        # alternating frames. Render the widget tree directly instead: this is
        # the same client-area paint path, but has no native backing-store race.
        rendered = QPixmap(widget.size())
        rendered.fill(Qt.transparent)
        widget.render(rendered)
        return rendered

    # Build a 1080p screen-recording frame: native Windows caption first, then
    # the real app client immediately below it.  The main helper uses the
    # restore glyph because main.py normally runs maximized.
    main_active = not any(isinstance(w, QDialog) and w.isVisible()
                          for w in QApplication.topLevelWidgets())
    main_bar, main_title_h = _native_titlebar(
        window, WINDOW_W, maximized=True, active=main_active)
    assert main_title_h == MAIN_TITLE_H, (
        f"title bar {main_title_h}px but client placed for {MAIN_TITLE_H}px")
    pm = QPixmap(WINDOW_W, WINDOW_H)
    pm.fill(Qt.black)
    painter = QPainter(pm)
    painter.drawPixmap(QPoint(0, 0), main_bar)
    painter.drawPixmap(QPoint(0, main_title_h), render_widget(window))
    win_origin = window.mapToGlobal(QPoint(0, 0))
    overlays = []
    for w in QApplication.topLevelWidgets():
        if w is window or not w.isVisible():
            continue
        if isinstance(w, (QMenu, QDialog)) or \
                w.windowType() in (Qt.Popup, Qt.ToolTip, Qt.Tool, Qt.Sheet):
            # QApplication.topLevelWidgets() does not promise stacking order.
            # Draw owned dialogs first and transient popups/tooltips last, as
            # the Windows compositor does. Without this, a combo popup can be
            # hidden behind its dialog in an otherwise pixel-identical grab.
            if isinstance(w, QDialog):
                priority = 0
            elif w.windowType() in (Qt.Popup, Qt.ToolTip) or \
                    isinstance(w, QMenu):
                priority = 2
            else:
                priority = 1
            overlays.append((priority, w))
    for _priority, w in sorted(overlays, key=lambda item: item[0]):
        try:
            client_off = w.mapToGlobal(QPoint(0, 0)) - win_origin + \
                QPoint(0, main_title_h)
            if isinstance(w, QDialog):
                dialog_bar, dialog_title_h = _native_titlebar(
                    w, w.width() + 2, maximized=False, active=True)
                outer_off = client_off - QPoint(1, dialog_title_h)
                painter.drawPixmap(outer_off, dialog_bar)
                # Preserve the native one-pixel left/right frame beneath the
                # title bar while drawing the dialog's actual client pixels.
                painter.fillRect(outer_off.x(), client_off.y(), 1, w.height(),
                                 dialog_bar.toImage().pixelColor(0,
                                                                 dialog_title_h - 1))
                painter.fillRect(client_off.x() + w.width(), client_off.y(),
                                 1, w.height(),
                                 dialog_bar.toImage().pixelColor(
                                     dialog_bar.width() - 1,
                                     dialog_title_h - 1))
            painter.drawPixmap(client_off, render_widget(w))
        except Exception:
            pass
    painter.end()
    return pm


# ---------------------------------------------------------------------------
# Recorder: timer-driven frame capture with cursor + caption overlay
# ---------------------------------------------------------------------------

class Recorder:
    def __init__(self, window, out_dir, fps=FPS):
        from PyQt5.QtCore import QTimer, QPoint
        self.window = window
        self.fps = fps
        self.frames_dir = os.path.join(out_dir, "frames")
        if os.path.isdir(self.frames_dir):
            shutil.rmtree(self.frames_dir)
        os.makedirs(self.frames_dir, exist_ok=True)
        self.n = 0
        self.cursor = QPoint(window.width() // 2, window.height() // 2)
        self.click_frames_left = 0
        self.caption_text = ""
        self.caption_low = False
        self.caption_top = False
        # Height of the clip's tallest caption box (set before the scenario
        # runs): dialogs are kept above the caption row.
        self.tallest_caption = 80
        # One point size for every caption of the clip (see
        # common_caption_size); None fits each caption on its own.
        self.caption_pt = None
        self._wrapped_warned = set()
        self.t0 = None
        self.elapsed = 0.0
        self.timer = QTimer()
        self.timer.setInterval(int(1000 / fps))
        self.timer.timeout.connect(self._capture)
        from concurrent.futures import ThreadPoolExecutor
        self._save_pool = ThreadPoolExecutor(max_workers=2)

    # -- lifecycle ---------------------------------------------------------
    def start(self):
        self.t0 = time.time()
        self.timer.start()

    def stop(self):
        self.timer.stop()
        self.elapsed = time.time() - self.t0
        self._save_pool.shutdown(wait=True)

    # -- state used by the overlay ------------------------------------------
    def set_cursor(self, x, y):
        from PyQt5.QtCore import QPoint
        self.cursor = QPoint(int(x), int(y))

    def click_effect(self):
        """Show a click ripple around the cursor for ~0.4s."""
        self.click_frames_left = int(self.fps * 0.4)

    def caption(self, text, low=False, top=False):
        """Set the step caption (centered at the bottom of the picture).

        ``low=True`` sits it a little closer to the bottom edge. The steps
        that open the twelve-language dropdown use it to keep the caption
        clear of the list, which reaches down into the caption row.
        ``top=True`` puts it at the top of the canvas instead: the agent
        panel floats over the bottom of the canvas, where the caption would
        hide the chat box and its Send button."""
        self.caption_text = text
        self.caption_low = low
        self.caption_top = top

    # -- frame capture -------------------------------------------------------
    def _capture(self):
        from PyQt5.QtGui import QPainter

        pm = _composite_frame(self.window)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.Antialiasing)
        self._draw_caption(painter, pm.width(), pm.height())
        self._draw_cursor(painter)
        painter.end()

        self._save_jpeg(pm, os.path.join(self.frames_dir, f"{self.n:05d}.jpg"))
        self.n += 1
        if self.click_frames_left > 0:
            self.click_frames_left -= 1

    def _save_jpeg(self, pm, path):
        # This PyQt5 build has no JPEG image plugin; encode via PIL instead
        # (PNG saving is too slow for continuous capture). The encode runs on
        # a worker thread so the capture tick only pays for grab + convert.
        from PyQt5.QtGui import QImage
        img = pm.toImage().convertToFormat(QImage.Format_RGB888)
        ptr = img.constBits()
        ptr.setsize(img.byteCount())
        data = bytes(ptr)
        w, h, stride = img.width(), img.height(), img.bytesPerLine()

        def _encode():
            from PIL import Image
            Image.frombytes("RGB", (w, h), data, "raw", "RGB", stride, 1) \
                .save(path, quality=90)

        self._save_pool.submit(_encode)

    def _draw_cursor(self, painter):
        from PyQt5.QtCore import QPointF
        from PyQt5.QtGui import QPolygonF, QPen, QColor, QBrush

        # Cursor positions are tracked in main-client coordinates; the video
        # frame also contains the native Windows title bar above that client
        # (its measured height, see _ensure_main_title_h).
        x, y = self.cursor.x(), self.cursor.y() + MAIN_TITLE_H

        # Click ripple (behind the arrow)
        if self.click_frames_left > 0:
            total = int(self.fps * 0.4)
            progress = 1.0 - self.click_frames_left / total
            radius = 10 + 22 * progress
            alpha = int(230 * (1.0 - progress))
            pen = QPen(QColor(255, 140, 0, alpha), 4)
            painter.setPen(pen)
            painter.setBrush(QBrush())
            painter.drawEllipse(QPointF(x, y), radius, radius)

        # Arrow pointer, ~1.8x normal size: white fill, black outline
        s = 1.8
        pts = [(0, 0), (0, 16.5), (4.2, 12.8), (7.2, 19.5),
               (10.2, 18.2), (7.2, 11.5), (12.5, 11.5)]
        poly = QPolygonF([QPointF(x + px * s, y + py * s) for px, py in pts])
        painter.setPen(QPen(QColor(0, 0, 0), 2.4))
        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.drawPolygon(poly)

    def _caption_span(self, w=WINDOW_W):
        """Horizontal range a caption may use: inside the canvas, so it never
        covers the layer panel buttons (New Strand, Delete Strand, ...) that
        the tutorial is asking the viewer to look at."""
        from PyQt5.QtCore import QPoint
        span_l, span_r = 40, w - 40
        canvas = getattr(self.window, "canvas", None)
        if canvas is not None and canvas.isVisible():
            origin = self.window.mapToGlobal(QPoint(0, 0))
            left = canvas.mapToGlobal(QPoint(0, 0)).x() - origin.x()
            span_l = left + 20
            span_r = left + canvas.width() - 20
        return span_l, span_r

    def _top_span(self, w=WINDOW_W):
        """Range a top caption may use: centred on the frame like the bottom
        captions, and kept symmetric about the frame centre and inside the
        canvas, so a long one wraps instead of being pushed aside."""
        span_l, span_r = self._caption_span(w)
        half = min(w / 2 - span_l, span_r - w / 2)
        return w / 2 - half, w / 2 + half

    def common_caption_size(self, texts, largest=22, smallest=18,
                            top_texts=()):
        """Largest point size at which every caption of the clip fits on one
        line, so all the steps of a video are set in the same size (a long
        translation no longer shrinks only its own steps). ``top_texts`` are
        captions shown at the top, which have less room. A caption still
        too long at the smallest size wraps onto a second line."""
        from PyQt5.QtGui import QFont, QFontMetrics
        span_l, span_r = self._caption_span()
        top_l, top_r = self._top_span()
        for pt in range(largest, smallest, -1):
            fm = QFontMetrics(QFont("Segoe UI", pt, QFont.DemiBold))
            if (all(fm.horizontalAdvance(t) + 2 * 34 <= span_r - span_l
                    for t in texts)
                    and all(fm.horizontalAdvance(t) + 2 * 34 <= top_r - top_l
                            for t in top_texts)):
                return pt
        return smallest

    def caption_box_height(self, text, w=WINDOW_W):
        """Height of the caption box for ``text`` (as _draw_caption sets it)."""
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QFont, QFontMetrics
        span_l, span_r = self._caption_span(w)
        pad_x, pad_y = 34, 16
        point_size = self.caption_pt or 22
        while True:
            fm = QFontMetrics(QFont("Segoe UI", point_size, QFont.DemiBold))
            text_w = fm.horizontalAdvance(text)
            if (self.caption_pt or text_w + 2 * pad_x <= span_r - span_l
                    or point_size <= 14):
                break
            point_size -= 1
        box_w = min(text_w + 2 * pad_x, span_r - span_l)
        rect = fm.boundingRect(0, 0, int(box_w - 2 * pad_x) + CAPTION_SLACK,
                               10000, Qt.AlignCenter | Qt.TextWordWrap, text)
        return rect.height() + 2 * pad_y

    def _draw_caption(self, painter, w, h):
        from PyQt5.QtCore import Qt, QRectF
        from PyQt5.QtGui import QFont, QColor, QPen, QBrush, QFontMetrics

        if not self.caption_text:
            return
        from PyQt5.QtCore import QPoint

        span_l, span_r = (self._top_span(w) if self.caption_top
                          else self._caption_span(w))
        pad_x, pad_y = 34, 16
        point_size = self.caption_pt or 22
        while True:
            font = QFont("Segoe UI", point_size, QFont.DemiBold)
            fm = QFontMetrics(font)
            text_w = fm.horizontalAdvance(self.caption_text)
            if (self.caption_pt or text_w + 2 * pad_x <= span_r - span_l
                    or point_size <= 14):
                break
            point_size -= 1
        painter.setFont(font)
        box_w = min(text_w + 2 * pad_x, span_r - span_l)
        # A long caption (some languages run much longer than English) wraps
        # onto a second line instead of running out of the box.
        # The wrap width gets a few pixels of slack: at exactly the text's
        # own advance, rounding can wrap a line that fits, and the box was
        # then drawn two lines tall around one line of text.
        text_rect = fm.boundingRect(0, 0, int(box_w - 2 * pad_x) + CAPTION_SLACK,
                                    10000, Qt.AlignCenter | Qt.TextWordWrap,
                                    self.caption_text)
        box_h = text_rect.height() + 2 * pad_y
        if (text_rect.height() > 1.5 * fm.lineSpacing()
                and self.caption_text not in self._wrapped_warned):
            self._wrapped_warned.add(self.caption_text)
            print(f"[record] caption wraps onto two lines (text "
                  f"{text_w}px, room {span_r - span_l - 2 * pad_x:.0f}px): "
                  f"{self.caption_text}", flush=True)
        x = (w - box_w) / 2
        x = max(span_l, min(x, span_r - box_w))
        canvas = getattr(self.window, "canvas", None)
        y = h - box_h - (12 if self.caption_low else 36)
        if self.caption_top and canvas is not None:
            canvas_top = canvas.mapTo(self.window, QPoint(0, 0)).y()
            y = MAIN_TITLE_H + canvas_top + 24
        rect = QRectF(x, y, box_w, box_h)

        painter.setPen(QPen(QColor(255, 255, 255, 50), 1))
        painter.setBrush(QBrush(QColor(20, 20, 25, 215)))
        painter.drawRoundedRect(rect, 14, 14)
        painter.setPen(QPen(QColor(255, 255, 255)))
        inset = pad_x - CAPTION_SLACK / 2
        painter.drawText(rect.adjusted(inset, 0, -inset, 0),
                         Qt.AlignCenter | Qt.TextWordWrap, self.caption_text)


# ---------------------------------------------------------------------------
# Virtual mouse: animates the drawn cursor and sends real Qt mouse events
# ---------------------------------------------------------------------------

def _set_widget_hover(widget, pos, previous_pos=None):
    """Apply the same Qt hover state a native mouse move gives a widget.

    DontShowOnScreen windows cannot receive Windows hit-test/mouse messages,
    so QCursor movement alone never sets WA_UnderMouse. Send the corresponding
    enter, hover and mouse-move events in-process; Qt's normal stylesheets and
    widget handlers then render their real hover state.
    """
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QHoverEvent, QMouseEvent
    from PyQt5.QtWidgets import QApplication

    if hasattr(pos, "x"):
        px, py = pos.x(), pos.y()
    else:
        px, py = pos[0], pos[1]
    p = QPointF(float(px), float(py))
    entering = previous_pos is None
    if entering:
        widget.setAttribute(Qt.WA_UnderMouse, True)
        QApplication.sendEvent(widget, QEvent(QEvent.Enter))
        if widget.testAttribute(Qt.WA_Hover):
            QApplication.sendEvent(
                widget, QHoverEvent(QEvent.HoverEnter, p, QPointF(-1, -1)))
        old_p = QPointF(-1, -1)
    elif hasattr(previous_pos, "x"):
        old_p = QPointF(previous_pos)
    else:
        old_p = QPointF(float(previous_pos[0]), float(previous_pos[1]))
    QApplication.sendEvent(
        widget, QMouseEvent(QEvent.MouseMove, p, Qt.NoButton, Qt.NoButton,
                            Qt.NoModifier))
    if widget.testAttribute(Qt.WA_Hover):
        QApplication.sendEvent(widget, QHoverEvent(QEvent.HoverMove, p, old_p))
    # A QMenu row is a QWidgetAction label that ignores mouse moves, so Qt
    # would propagate the native move up to the menu, which then marks the
    # row active. sendEvent() does not propagate; forward it explicitly.
    from PyQt5.QtCore import QPoint
    from PyQt5.QtWidgets import QMenu
    menu = widget.window()
    if isinstance(menu, QMenu) and menu is not widget:
        mp = menu.mapFromGlobal(widget.mapToGlobal(QPoint(int(px), int(py))))
        QApplication.sendEvent(
            menu, QMouseEvent(QEvent.MouseMove, QPointF(mp), Qt.NoButton,
                              Qt.NoButton, Qt.NoModifier))
    widget.update()


def _widget_is_deleted(widget):
    """True when the C++ side of a Qt wrapper is already gone.

    The app deleteLater()s every layer-button context menu once it closes
    (1.110 leak fix), so a widget the virtual mouse hovered a moment ago can
    vanish between two recorder ticks.
    """
    try:
        import sip
    except ImportError:
        from PyQt5 import sip
    return sip.isdeleted(widget)


def _clear_widget_hover(widget, pos=None):
    if widget is None or _widget_is_deleted(widget):
        return
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QHoverEvent
    from PyQt5.QtWidgets import QApplication

    if pos is None:
        pos = widget.rect().center()
        p = QPointF(pos)
    elif hasattr(pos, "x"):
        p = QPointF(pos)
    else:
        p = QPointF(float(pos[0]), float(pos[1]))
    if widget.testAttribute(Qt.WA_Hover):
        QApplication.sendEvent(
            widget, QHoverEvent(QEvent.HoverLeave, QPointF(-1, -1), p))
    widget.setAttribute(Qt.WA_UnderMouse, False)
    QApplication.sendEvent(widget, QEvent(QEvent.Leave))
    widget.update()


def _combo_arrow_pos(combo):
    """Return the center of the combobox's real styled arrow subcontrol."""
    from PyQt5.QtWidgets import QStyle, QStyleOptionComboBox

    option = QStyleOptionComboBox()
    option.initFrom(combo)
    option.editable = combo.isEditable()
    option.frame = combo.hasFrame()
    option.currentText = combo.currentText()
    option.currentIcon = combo.itemIcon(combo.currentIndex())
    option.iconSize = combo.iconSize()
    rect = combo.style().subControlRect(
        QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxArrow, combo)
    return rect.center()

class Mouse:
    def __init__(self, recorder, window):
        self.rec = recorder
        self.window = window
        self._hovered_widget = None
        self._hovered_pos = None

    def _wait(self, ms):
        from PyQt5.QtTest import QTest
        QTest.qWait(int(ms))

    def _widget_to_window(self, widget, pos):
        # Map via global coordinates: works for widgets in other top-level
        # windows (dialogs, popups), which mapTo() cannot handle.
        from PyQt5.QtCore import QPoint
        gp = widget.mapToGlobal(QPoint(int(pos[0]), int(pos[1])))
        return gp - self.window.mapToGlobal(QPoint(0, 0))

    def _clear_hover(self):
        _clear_widget_hover(self._hovered_widget, self._hovered_pos)
        self._hovered_widget = None
        self._hovered_pos = None

    def _widget_at_window_pos(self, wx, wy):
        """Return the real topmost Qt hover receiver under a virtual cursor.

        Native Windows hit testing cannot see WA_DontShowOnScreen widgets, so
        reproduce it from each visible top-level widget's global geometry.
        Popups/menus win over dialogs, which win over the main client.  The
        returned local point is suitable for the widget's real mouseMoveEvent.
        """
        from PyQt5.QtCore import QPoint, Qt
        from PyQt5.QtWidgets import (QAbstractButton, QAbstractItemView,
                                     QApplication, QComboBox, QDialog, QMenu)

        global_pos = self.window.mapToGlobal(QPoint(int(wx), int(wy)))
        candidates = []
        for top in QApplication.topLevelWidgets():
            if not top.isVisible() or \
                    bool(top.property("_tutorial_native_template")) or \
                    top.testAttribute(Qt.WA_TransparentForMouseEvents):
                continue
            if top is self.window:
                priority = 0
            elif isinstance(top, QMenu) or top.windowType() in \
                    (Qt.Popup, Qt.ToolTip):
                priority = 3
            elif isinstance(top, QDialog):
                priority = 2
            elif bool(top.property("_tutorial_browser")):
                priority = 2.5  # the tutorial's browser, over the dialog
            else:
                priority = 1
            local = top.mapFromGlobal(global_pos)
            if top.rect().contains(local):
                candidates.append((priority, top, local))

        if not candidates:
            return None, None
        _priority, top, top_pos = max(candidates, key=lambda item: item[0])
        if isinstance(top, QMenu):
            # The app's menu rows are QWidgetAction widgets (HoverLabel):
            # their own enter/leave events paint the highlighted row, exactly
            # as a native pointer crossing them would.
            child = top.childAt(top_pos)
            if child is not None:
                return child, child.mapFromGlobal(global_pos)
            return top, top_pos

        target = top.childAt(top_pos) or top
        current = target
        while current is not None:
            if isinstance(current, (QAbstractButton, QComboBox)):
                target = current
                break
            if isinstance(current, QAbstractItemView):
                target = current.viewport()
                break
            if current is top:
                break
            current = current.parentWidget()
        return target, target.mapFromGlobal(global_pos)

    def _update_hover_at_window_pos(self, wx, wy):
        target, pos = self._widget_at_window_pos(wx, wy)
        if self._hovered_widget is not None and                 _widget_is_deleted(self._hovered_widget):
            self._hovered_widget = None
            self._hovered_pos = None
        if target is self._hovered_widget:
            if target is not None:
                _set_widget_hover(target, pos, self._hovered_pos)
                self._hovered_pos = (pos.x(), pos.y())
            return
        self._clear_hover()
        if target is not None:
            local = (pos.x(), pos.y())
            _set_widget_hover(target, local)
            self._hovered_widget = target
            self._hovered_pos = local

    def glide_to_window_pos(self, wx, wy, dur_ms=650, clear_hover=True):
        """Animate the cursor and update hover at the exact boundary crossing."""
        from PyQt5.QtCore import QPoint
        start = QPoint(self.rec.cursor)
        steps = max(2, int(dur_ms / (1000 / self.rec.fps)))
        for i in range(1, steps + 1):
            t = i / steps
            e = t * t * (3 - 2 * t)  # smoothstep for a natural glide
            x = start.x() + (wx - start.x()) * e
            y = start.y() + (wy - start.y()) * e
            self.rec.set_cursor(x, y)
            self._update_hover_at_window_pos(x, y)
            self._wait(1000 / self.rec.fps)

    def glide_to_widget(self, widget, pos=None, dur_ms=650):
        if pos is None:
            c = widget.rect().center()
            pos = (c.x(), c.y())
        elif hasattr(pos, "x"):
            pos = (pos.x(), pos.y())
        wp = self._widget_to_window(widget, pos)
        self.glide_to_window_pos(wp.x(), wp.y(), dur_ms, clear_hover=False)
        self._update_hover_at_window_pos(wp.x(), wp.y())
        self._wait(1000 / self.rec.fps)
        return pos

    def _check_cursor_on(self, widget):
        """Warn when the drawn cursor is not over the widget about to be
        clicked (e.g. a dialog, popup or layout change moved the target after
        its position was computed)."""
        from PyQt5.QtWidgets import QWidget
        under, _pos = self._widget_at_window_pos(self.rec.cursor.x(),
                                                 self.rec.cursor.y())
        w = under
        while isinstance(w, QWidget):
            if w is widget:
                return True
            w = w.parentWidget()
        w = widget
        while isinstance(w, QWidget):
            if w is under:
                return True
            w = w.parentWidget()
        print(f"[record] WARNING: cursor rests on "
              f"{type(under).__name__ if under else None}, expected "
              f"{type(widget).__name__} {widget.objectName()!r}", flush=True)
        return False

    def click_widget(self, widget, pos=None, dur_ms=650):
        """Glide to a widget and left-click it (real QTest event)."""
        from PyQt5.QtCore import QPoint, Qt
        from PyQt5.QtTest import QTest
        pos = self.glide_to_widget(widget, pos, dur_ms)
        self._check_cursor_on(widget)
        self._wait(150)
        self.rec.click_effect()
        QTest.mouseClick(widget, Qt.LeftButton,
                         pos=QPoint(int(pos[0]), int(pos[1])))
        self._wait(450)

    def canvas_press(self, canvas, x, y):
        from PyQt5.QtCore import QPoint, Qt
        from PyQt5.QtTest import QTest
        self.glide_to_widget(canvas, (x, y))
        self._check_cursor_on(canvas)
        self._wait(150)
        self.rec.click_effect()
        QTest.mousePress(canvas, Qt.LeftButton, pos=QPoint(int(x), int(y)))
        self._wait(300)

    def _move_held(self, canvas, x, y):
        from PyQt5.QtCore import QPointF, QEvent, Qt
        from PyQt5.QtGui import QMouseEvent
        from PyQt5.QtWidgets import QApplication
        ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y),
                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        QApplication.sendEvent(canvas, ev)

    def canvas_drag(self, canvas, start_xy, end_xy, dur_ms=1400):
        """Press at start, drag to end in steps, release (real events)."""
        from PyQt5.QtCore import QPoint, Qt
        from PyQt5.QtTest import QTest
        self.canvas_press(canvas, *start_xy)
        steps = max(2, int(dur_ms / (1000 / self.rec.fps)))
        for i in range(1, steps + 1):
            t = i / steps
            e = t * t * (3 - 2 * t)
            x = start_xy[0] + (end_xy[0] - start_xy[0]) * e
            y = start_xy[1] + (end_xy[1] - start_xy[1]) * e
            self._move_held(canvas, x, y)
            wp = self._widget_to_window(canvas, (x, y))
            self.rec.set_cursor(wp.x(), wp.y())
            self._wait(1000 / self.rec.fps)
        self._wait(250)
        QTest.mouseRelease(canvas, Qt.LeftButton,
                           pos=QPoint(int(end_xy[0]), int(end_xy[1])))
        self._wait(500)

    def canvas_click(self, canvas, x, y):
        from PyQt5.QtCore import QPoint, Qt
        from PyQt5.QtTest import QTest
        self.glide_to_widget(canvas, (x, y))
        self._check_cursor_on(canvas)
        self._wait(150)
        self.rec.click_effect()
        # Some press handlers (mask creation) pump the event loop while they
        # run, which would let the capture timer record a half-finished
        # state that a real screen never shows for more than a few
        # milliseconds. Dispatch the click with capture paused; the ripple
        # and the final state are recorded on the following frames.
        _settle_without_capture(
            self.rec,
            lambda: QTest.mouseClick(canvas, Qt.LeftButton,
                                     pos=QPoint(int(x), int(y))),
            30)
        self._wait(450)


# ---------------------------------------------------------------------------
# Shared scenario helpers
# ---------------------------------------------------------------------------

def _layer_button(window, name):
    for btn in window.layer_panel.layer_buttons:
        if btn and btn.text() == name:
            return btn
    return None


def _point_along(strand, t):
    """A point at fraction t along a (straight) strand segment."""
    x = strand.start.x() + (strand.end.x() - strand.start.x()) * t
    y = strand.start.y() + (strand.end.y() - strand.start.y()) * t
    return (int(x), int(y))


def _hold(ms):
    from PyQt5.QtTest import QTest
    QTest.qWait(int(ms))


def _settle_without_capture(rec, action, settle_ms):
    """Run a transient-window transition without recording an invalid paint."""
    started = time.time()
    was_recording = rec.timer.isActive()
    if was_recording:
        rec.timer.stop()
    try:
        action()
        _hold(settle_ms)
    finally:
        if was_recording:
            rec.t0 += time.time() - started
            rec.timer.start()


def _draw_first_strand(window, mouse, rec, start, end, step_label):
    """Click the real 'New Strand' button, then drag on the canvas."""
    rec.caption(step_label)
    mouse.click_widget(window.layer_panel.add_new_strand_button)
    _hold(400)
    mouse.canvas_drag(window.canvas, start, end)
    _hold(600)


def _attach_strand(window, mouse, rec, from_xy, to_xy, step_label,
                   click_attach=False):
    """Drag a strand from an end. Drawing a strand already switches the app
    to Attach mode, so the button is clicked only when asked."""
    rec.caption(step_label)
    if click_attach:
        mouse.click_widget(window.attach_button)
        _hold(400)
    mouse.canvas_drag(window.canvas, from_xy, to_xy)
    _hold(600)


def _combo_select(window, mouse, rec, combo, match_data):
    """Open a QComboBox dropdown for real, glide to the matching item and
    click it — the popup opens exactly where it would in a normal run."""
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtTest import QTest
    idx = None
    for i in range(combo.count()):
        if str(combo.itemData(i)).lower() == match_data.lower():
            idx = i
            break
    if idx is None:
        for i in range(combo.count()):
            if match_data.lower() in combo.itemText(i).lower():
                idx = i
                break
    assert idx is not None, f"combo item matching {match_data!r} not found"

    # The app deliberately places its dropdown subcontrol on the left. Move to
    # the styled subcontrol itself, not the combobox center, and keep its real
    # hover feedback visible before the list opens.
    arrow = _combo_arrow_pos(combo)
    mouse.glide_to_widget(combo, pos=arrow, dur_ms=700)
    _hold(150)
    rec.click_effect()
    _hold(180)

    # Opening a never-mapped native popup enters Qt's nested popup event loop.
    # A capture timer firing inside that transition can observe a partially
    # painted widget tree (large black backing-store holes). Preserve the
    # visible hover and click-ripple frames, but omit only the unpainted
    # transition and resume with the list already in its final position.
    def _open_list():
        combo.showPopup()
        _place_combo_popup(combo)

    _settle_without_capture(rec, _open_list, 220)
    _hold(700)
    view = combo.view()
    popup = view.window()
    _normalize_popup(popup)
    mi = view.model().index(idx, 0)
    view.scrollTo(mi)
    _hold(200)
    r = view.visualRect(mi)
    mouse.glide_to_widget(view.viewport(), pos=r.center(), dur_ms=700)
    _hold(300)
    rec.click_effect()
    _hold(120)
    _settle_without_capture(
        rec,
        lambda: QTest.mouseClick(view.viewport(), Qt.LeftButton,
                                 pos=r.center()),
        220)
    _hold(500)
    if combo.currentIndex() != idx:  # safety net, should not trigger
        print(f"[record] WARNING: popup click missed, selecting {idx} "
              "programmatically", flush=True)
        combo.hidePopup()
        combo.setCurrentIndex(idx)
        _hold(400)


def _click_list_row(window, mouse, rec, list_widget, row):
    """Glide to and click a QListWidget row (real viewport click)."""
    item = list_widget.item(row)
    r = list_widget.visualItemRect(item)
    mouse.click_widget(list_widget.viewport(), pos=(r.center().x(),
                                                    r.center().y()))


def _right_click_hold(mouse, rec, widget, hold_ms=2000):
    """Press-and-hold right-click on a widget (tooltips show while held)."""
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtTest import QTest
    c = widget.rect().center()
    mouse.glide_to_widget(widget)
    mouse._check_cursor_on(widget)
    _hold(200)
    rec.click_effect()
    QTest.mousePress(widget, Qt.RightButton, pos=QPoint(c.x(), c.y()))
    _hold(hold_ms)
    QTest.mouseRelease(widget, Qt.RightButton, pos=QPoint(c.x(), c.y()))
    _hold(400)


# ---------------------------------------------------------------------------
# Scenario: tutorial_1 — settings: themes and language
# ---------------------------------------------------------------------------

def _open_settings(window, mouse, rec):
    """Click the gear button and show the dialog centered across the window
    (same place Qt's own parent-centering puts it, but frame-independent),
    between the title bar and the captions (_fit_dialog_above_caption)."""
    import time
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication

    # Settings' layout briefly reports its large minimum-size hint before its
    # stacked page settles to the final dialog size.  A screen recorder would
    # otherwise catch the dialog at that fallback position and then see it
    # jump.  Keep the click/ripple, pause only frame capture while Qt settles,
    # and resume with the first dialog frame already in its final location.
    pos = mouse.glide_to_widget(window.settings_button, dur_ms=650)
    _hold(150)
    rec.click_effect()
    _hold(120)
    was_recording = rec.timer.isActive()
    settle_started = time.time()
    if was_recording:
        rec.timer.stop()
    QTest.mouseClick(window.settings_button, Qt.LeftButton,
                     pos=QPoint(int(pos[0]), int(pos[1])))
    _hold(900)
    dlg = window._settings_dialog
    assert dlg is not None and dlg.isVisible(), "settings dialog not shown"
    _fit_dialog_above_caption(window, dlg, rec)
    QApplication.setActiveWindow(dlg)
    _hold(150)
    if was_recording:
        # Exclude the intentionally unrecorded settle interval from the
        # encoded timeline so the rest of the tutorial retains real speed.
        rec.t0 += time.time() - settle_started
        rec.timer.start()
    _hold(300)
    return dlg


# Settings opens as tall as its tallest page (Models, since 2.0), capped to
# the screen: on a 1080p desktop that is nearly the whole height, and the step
# caption at the bottom of the picture would hide its lower part, OK button
# included. The tutorials show it the way a person who once dragged it to
# another size and place sees it (the app keeps a size the person chose): its
# top just under the window's title bar, its bottom just above the tallest
# caption of the clip. A page taller than that scrolls (_scroll_to_widget).
SETTINGS_TOP_GAP = 14     # px between the window's title bar and the dialog
SETTINGS_CAPTION_GAP = 14  # px between the dialog and the caption box


def _fit_dialog_above_caption(window, dlg, rec):
    """Size and place Settings between the title bar and the caption row."""
    from PyQt5.QtCore import QPoint
    _bar, title_h = _native_titlebar(dlg, dlg.width() + 2, maximized=False,
                                     active=True)
    caption_top = WINDOW_H - 36 - rec.tallest_caption  # in the video frame
    client_top = MAIN_TITLE_H + SETTINGS_TOP_GAP + title_h  # in the frame
    height = caption_top - SETTINGS_CAPTION_GAP - FRAME_SIDE - client_top
    if dlg.height() > height:
        dlg.resize(dlg.width(), height)
    _center_dialog(window, dlg)
    # Client geometry, as _center_dialog sets it: the same on a mapped
    # (framed) and a never-mapped dialog.
    g = dlg.geometry()
    window_top = window.mapToGlobal(QPoint(0, 0)).y()
    dlg.setGeometry(g.x(), window_top + client_top - MAIN_TITLE_H,
                    g.width(), g.height())
    _sync_native(dlg)


def _scroll_to_widget(mouse, rec, scroll_area, widget, dur_ms=900):
    """Rest the cursor on the page and scroll it, like a mouse wheel, until
    ``widget`` is in view (with a margin), before the cursor moves to it."""
    from PyQt5.QtCore import QPoint
    bar = scroll_area.verticalScrollBar()
    viewport = scroll_area.viewport()
    top = widget.mapTo(scroll_area.widget(), QPoint(0, 0)).y()
    margin = 24
    target = bar.value()
    if top + widget.height() + margin > bar.value() + viewport.height():
        target = top + widget.height() + margin - viewport.height()
    elif top - margin < bar.value():
        target = top - margin
    target = max(bar.minimum(), min(bar.maximum(), target))
    if target == bar.value():
        return
    mouse.glide_to_widget(viewport, pos=(viewport.width() // 2,
                                         viewport.height() * 2 // 3),
                          dur_ms=600)
    _hold(150)
    start = bar.value()
    steps = max(2, int(dur_ms / (1000 / rec.fps)))
    for i in range(1, steps + 1):
        t = i / steps
        e = t * t * (3 - 2 * t)
        bar.setValue(int(round(start + (target - start) * e)))
        _hold(1000 / rec.fps)
    _hold(250)


def scenario_settings(window, app, rec, mouse, test_only=False):
    rec.caption(cap("s_title"))
    _hold(2200)

    # Step 1: open the settings dialog with the gear button
    rec.caption(cap("s1"))
    dlg = _open_settings(window, mouse, rec)
    _hold(400)

    # Step 2: pick the dark theme
    rec.caption(cap("s2"))
    _combo_select(window, mouse, rec, dlg.theme_combobox, "dark")
    _hold(400)

    if test_only:
        rec.caption("Test clip: cursor + captions check")
        _hold(1500)
        return

    # Step 3: apply — OK closes the dialog and the whole app switches theme
    rec.caption(cap("s3"))
    _scroll_to_widget(mouse, rec, dlg.pages_scroll, dlg.apply_button)
    mouse.click_widget(dlg.apply_button)
    _hold(2000)

    # Step 4: reopen settings, go to the language category (row 3)
    rec.caption(cap("s4"))
    dlg = _open_settings(window, mouse, rec)
    _click_list_row(window, mouse, rec, dlg.categories_list, 3)
    _hold(800)

    # Step 5: switch to French and apply
    # The twelve-language dropdown reaches into the bottom caption area, so
    # steps 5 and 6 show their caption between the toolbar and the dialog.
    # The language shown is any language but the recording's own, so the
    # whole interface visibly changes (French, or English for the French cut).
    other = "fr" if LANG != "fr" else "en"
    rec.caption(cap("s5"))
    _combo_select(window, mouse, rec, dlg.language_combobox, other)
    _scroll_to_widget(mouse, rec, dlg.pages_scroll, dlg.language_ok_button)
    mouse.click_widget(dlg.language_ok_button)
    _hold(2400)

    # Step 6: switch back to English the same way
    rec.caption(cap("s6"))
    dlg = _open_settings(window, mouse, rec)
    _combo_select(window, mouse, rec, dlg.language_combobox, LANG)
    _scroll_to_widget(mouse, rec, dlg.pages_scroll, dlg.language_ok_button)
    mouse.click_widget(dlg.language_ok_button)
    _hold(1600)

    rec.caption(cap("s_end"))
    _hold(2200)


# ---------------------------------------------------------------------------
# Scenario: tutorial_2 — right-click layer panel buttons for descriptions
# ---------------------------------------------------------------------------

def scenario_buttons(window, app, rec, mouse, test_only=False):
    panel = window.layer_panel

    rec.caption(cap("b_title"))
    _hold(2200)

    rec.caption(cap("b1"))
    _right_click_hold(mouse, rec, panel.reset_states_button, hold_ms=2400)

    rec.caption(cap("b2"))
    _right_click_hold(mouse, rec, panel.zoom_in_button, hold_ms=2200)

    if test_only:
        rec.caption("Test clip: cursor + captions check")
        _hold(1500)
        return

    _right_click_hold(mouse, rec, panel.zoom_out_button, hold_ms=2000)

    rec.caption(cap("b3"))
    _right_click_hold(mouse, rec, panel.pan_button, hold_ms=2200)

    rec.caption(cap("b4"))
    _right_click_hold(mouse, rec, panel.refresh_button, hold_ms=2200)

    rec.caption(cap("b5"))
    _right_click_hold(mouse, rec, panel.center_strands_button, hold_ms=2200)

    rec.caption(cap("b_end"))
    _hold(2400)


# ---------------------------------------------------------------------------
# Scenario: tutorial_3 — first strands + mask (2_2 goes under 1_1)
# ---------------------------------------------------------------------------

def scenario_mask(window, app, rec, mouse, test_only=False):
    canvas = window.canvas
    panel = window.layer_panel

    rec.caption(cap("m_title"))
    _hold(2200)

    # Step 1: strand 1_1
    _draw_first_strand(window, mouse, rec, (520, 300), (980, 300), cap("m1"))
    s11 = _strand_by_name(canvas, "1_1")
    assert s11 is not None, "1_1 missing"

    # Step 2: attach 1_2 to the end of 1_1
    end11 = (int(s11.end.x()), int(s11.end.y()))
    _attach_strand(window, mouse, rec, end11, (end11[0], end11[1] + 300),
                   cap("m2"))
    assert _strand_by_name(canvas, "1_2") is not None, "1_2 missing"

    if test_only:
        rec.caption("Test clip: cursor + captions check")
        _hold(1500)
        return

    # Step 3: new set - strand 2_1 (below 1_1, pointing up toward it)
    _draw_first_strand(window, mouse, rec, (560, 640), (660, 480), cap("m3"))
    s21 = _strand_by_name(canvas, "2_1")
    assert s21 is not None, "2_1 missing"

    # Step 4: attach 2_2 so it crosses over 1_1
    end21 = (int(s21.end.x()), int(s21.end.y()))
    _attach_strand(window, mouse, rec, end21, (end21[0] + 220, 140),
                   cap("m4"))
    s22 = _strand_by_name(canvas, "2_2")
    assert s22 is not None, "2_2 missing"
    _hold(800)

    # Step 5: since 1.112 the Mask button is gone from the toolbar. Masks
    # live on their own tab of the layer list, with their own New Mask button.
    rec.caption(cap("m5"))
    mouse.click_widget(panel.masks_tab_button)
    _hold(700)
    assert panel.layer_tab == "masks", "Masks tab did not open"
    mouse.click_widget(panel.new_mask_button)
    _hold(600)

    # Step 6+7: click 1_1 (stays on top), then 2_2 (goes under)
    rec.caption(cap("m6"))
    mouse.canvas_click(canvas, *_point_along(_strand_by_name(canvas, "1_1"), 0.25))
    _hold(900)

    rec.caption(cap("m7"))
    mouse.canvas_click(canvas, *_point_along(_strand_by_name(canvas, "2_2"), 0.75))
    _hold(1000)

    masked = _strand_by_name(canvas, "1_1_2_2")
    assert masked is not None, "mask 1_1_2_2 missing"

    # Step 8: the new mask layer sits in the Masks list
    rec.caption(cap("m8"))
    btn = _layer_button(window, "1_1_2_2")
    assert btn is not None and not btn.isHidden(), "mask layer button hidden"
    mouse.glide_to_widget(btn, dur_ms=900)
    _hold(2200)

    # Step 9: switch between the two tabs to show each list
    rec.caption(cap("m9"))
    mouse.click_widget(panel.strands_tab_button)
    _hold(1600)
    mouse.click_widget(panel.masks_tab_button)
    _hold(1800)

    rec.caption(cap("m_end"))
    _hold(2200)


# ---------------------------------------------------------------------------
# Scenario: tutorial_4 — closed knot
# ---------------------------------------------------------------------------

def scenario_knot(window, app, rec, mouse, test_only=False):
    from PyQt5.QtCore import QTimer, QPoint, Qt
    from PyQt5.QtTest import QTest
    canvas = window.canvas

    rec.caption(cap("k_title"))
    _hold(2200)

    # Step 1: strand 1_1
    _draw_first_strand(window, mouse, rec, (620, 300), (980, 300),
                       cap("k1"))
    s11 = _strand_by_name(canvas, "1_1")
    assert s11 is not None, "1_1 missing"

    # Step 2: attach 1_2 from the end, angling down-left
    end11 = (int(s11.end.x()), int(s11.end.y()))
    _attach_strand(window, mouse, rec, end11, (end11[0] - 80, end11[1] + 320),
                   cap("k2"))
    s12 = _strand_by_name(canvas, "1_2")
    assert s12 is not None, "1_2 missing"

    if test_only:
        rec.caption("Test clip: cursor + captions check")
        _hold(1500)
        return

    # Step 3: attach 1_3 from the start, angling down-right, so the two
    # free ends point toward each other
    start11 = (int(s11.start.x()), int(s11.start.y()))
    _attach_strand(window, mouse, rec, start11,
                   (start11[0] + 80, start11[1] + 320),
                   cap("k3"))
    s13 = _strand_by_name(canvas, "1_3")
    assert s13 is not None, "1_3 missing"
    _hold(800)

    # Step 4: right-click layer 1_2 -> "Close the Knot"
    rec.caption(cap("k4"))
    btn = _layer_button(window, "1_2")
    assert btn is not None, "layer button 1_2 missing"
    mouse.glide_to_widget(btn, dur_ms=900)
    _hold(300)
    rec.click_effect()

    def _click_menu_item():
        from PyQt5.QtWidgets import QApplication, QMenu
        menu = None
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QMenu) and w.isVisible():
                menu = w
                break
        if menu is None:
            print("[record] WARNING: context menu not found", flush=True)
            return
        _normalize_popup(menu)
        from PyQt5.QtWidgets import QWidgetAction
        def _act_text(act):
            if isinstance(act, QWidgetAction) and act.defaultWidget() is not None:
                w = act.defaultWidget()
                if hasattr(w, "text"):
                    return w.text()
            return act.text()

        from translations import translations
        knot_text = translations[LANG]["close_the_knot"].lower()
        target = None
        for act in menu.actions():
            if knot_text in _act_text(act).lower():
                target = act
                break
        if target is None:
            print("[record] WARNING: knot action not found:",
                  [_act_text(a) for a in menu.actions()], flush=True)
            menu.close()
            return
        r = menu.actionGeometry(target)
        mouse.glide_to_widget(menu, pos=r.center(), dur_ms=800)
        row = menu.childAt(r.center())
        mouse._check_cursor_on(row if row is not None else menu)
        _hold(500)
        rec.click_effect()
        # Menu items are QWidgetActions whose labels swallow mouse events, so
        # trigger the action directly after the cursor lands on it. The app
        # deleteLater()s the menu once exec_() returns, so release the virtual
        # mouse's hover on it first and never touch the menu afterwards.
        mouse._clear_hover()
        target.trigger()
        _hold(200)
        if not _widget_is_deleted(menu) and menu.isVisible():
            menu.close()

    # show_context_menu blocks in menu.exec_(), so schedule the item click
    QTimer.singleShot(900, _click_menu_item)
    btn.customContextMenuRequested.emit(btn.rect().center())
    _hold(800)

    # Verify the knot closed (both ends connected)
    s12 = _strand_by_name(canvas, "1_2")
    knot_ok = bool(getattr(s12, "knot_connections", None)) or \
        bool(getattr(s12, "closed_connections", [False, False])[1])
    assert knot_ok, "knot did not close"

    rec.caption(cap("k5"))
    s12 = _strand_by_name(canvas, "1_2")
    mouse.glide_to_widget(canvas, pos=(int(s12.end.x()), int(s12.end.y())),
                          dur_ms=900)
    _hold(2600)


# ---------------------------------------------------------------------------
# Scenario: tutorial_5 — an Anthropic API key, then a request to the agent
# ---------------------------------------------------------------------------

# What the video types in the key field: shaped like an Anthropic key, shown
# only as dots, and never a working key. Nothing in the recording reaches
# Anthropic: the agent asks the stand-in below.
# As long as a real key (the Console shows it on two lines), and plainly not one.
DEMO_KEY = ("sk-ant-usr-OpenStrandStudioTutorial_DemoKey_NotARealKey_00"
            "00_MadeUpForTheVideo_OpensNothing_0000000000_DemoAA")
# Seconds the stand-in "thinks" before each answer, so the viewer sees the
# agent's steps arrive one after another as they do with a real model.
AGENT_THINK_S = 1.6


class TutorialModelAPI:
    """A stand-in for the Anthropic Messages API on this computer.

    The app's agent panel runs the real ``openstrand agent`` process with its
    real tools; only the model's side of the conversation is scripted here
    (providers.TEST_API sends every request to this local server instead of
    api.anthropic.com). Each request with tools gets the next scripted turn;
    the agent's small calls without tools (its guess at the next message)
    get the suggestion."""

    def __init__(self, turns, suggestion):
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        api = self
        self.turns = turns
        self.asked = 0
        lock = threading.Lock()

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(
                    int(self.headers["Content-Length"])))
                if "tools" not in body:
                    reply = {"content": [{"type": "text", "text": suggestion}],
                             "stop_reason": "end_turn"}
                else:
                    time.sleep(AGENT_THINK_S)
                    with lock:
                        n = api.asked
                        api.asked += 1
                    reply = api.turns[min(n, len(api.turns) - 1)]
                out = json.dumps({
                    "id": f"msg_tutorial_{api.asked}", "type": "message",
                    "role": "assistant", "model": body["model"],
                    "stop_sequence": None,
                    "usage": {"input_tokens": 9000, "output_tokens": 300,
                              "cache_creation_input_tokens": 0,
                              "cache_read_input_tokens": 0},
                    **reply}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            def do_GET(self):  # Refresh models: nothing to add
                self.send_response(404)
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()


def _agent_turns():
    """The model's side of the demo request: make the knot, look at it,
    answer in the recording's language."""
    def use(id_, name, **args):
        return {"content": [{"type": "tool_use", "id": id_, "name": name,
                             "input": args}], "stop_reason": "tool_use"}
    return [
        use("toolu_1", "make_turks_head", leads=3, bights=5, color="#c0392b"),
        use("toolu_2", "check_masks"),
        use("toolu_3", "render"),
        {"content": [{"type": "text", "text": CAPTIONS[LANG]["a_reply"]}],
         "stop_reason": "end_turn"},
    ]


def _use_tutorial_model_api():
    """Point the agent at the stand-in, keep the demo key out of the system
    password store, and return the stand-in (close it when done)."""
    api = TutorialModelAPI(_agent_turns(), CAPTIONS[LANG]["a_suggest"])
    os.environ["OPENSTRAND_TEST_API"] = api.url
    os.environ["OPENSTRAND_KEYCHAIN"] = "off"
    for name in ("NO_PROXY", "no_proxy"):
        os.environ[name] = ",".join(
            p for p in (os.environ.get(name, ""), "127.0.0.1", "localhost") if p)
    # A real key in the environment would make the key field look unneeded.
    os.environ.pop("ANTHROPIC_API_KEY", None)
    return api


def _close_dialog_by_title_bar(window, mouse, rec, dlg):
    """Glide to the X of the dialog's title bar and close it. The caption
    strip is drawn into the picture (it is not a Qt widget), so the click is
    shown there and the dialog is closed the way that X closes it."""
    from PyQt5.QtCore import QPoint
    _bar, title_h = _native_titlebar(dlg, dlg.width() + 2, maximized=False,
                                     active=True)
    client = dlg.mapToGlobal(QPoint(0, 0)) - window.mapToGlobal(QPoint(0, 0))
    x = client.x() + dlg.width() + 1 - 28
    y = client.y() - title_h // 2
    mouse._clear_hover()
    mouse.glide_to_window_pos(x, y, 700)
    _hold(250)
    rec.click_effect()
    _hold(150)
    dlg.close()
    _hold(600)


def _paste_text(widget, text):
    """Ctrl+V into a field, as a person pastes a key they copied."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication
    QApplication.clipboard().setText(text)
    QTest.keyClick(widget, Qt.Key_V, Qt.ControlModifier)
    QApplication.clipboard().clear()


def _type_text(widget, text, per_char_ms=45):
    """Type ``text`` one character at a time. Key events that carry the
    character itself: QTest.keyClicks aborts on a character outside Latin-1
    (Hebrew, Russian, Japanese, Chinese prompts)."""
    from PyQt5.QtCore import QEvent, Qt
    from PyQt5.QtGui import QKeyEvent
    from PyQt5.QtWidgets import QApplication
    key_for = {" ": Qt.Key_Space}
    for ch in text:
        key = key_for.get(ch, 0)
        QApplication.sendEvent(widget, QKeyEvent(QEvent.KeyPress, key,
                                                 Qt.NoModifier, ch))
        QApplication.sendEvent(widget, QKeyEvent(QEvent.KeyRelease, key,
                                                 Qt.NoModifier, ch))
        _hold(per_char_ms)


# The page behind the link in Settings > Models. The link names
# console.anthropic.com/settings/keys, which now forwards to the Claude
# Console's API keys page (platform.claude.com/keys/api-keys). The page's
# names follow Anthropic's guide (platform.claude.com/docs/en/manage-claude/
# api-keys): "Create key", and the dialog's Expires, Linked account and
# Scope; the table shows each key's expiry.
CONSOLE_LINK_HOST = "console.anthropic.com"
CONSOLE_LINK_PATH = "/settings/keys"
CONSOLE_HOST = "platform.claude.com"
CONSOLE_KEYS_PATH = "/keys/api-keys"
BROWSER_TAB_H = 44
BROWSER_BAR_H = 48


def _build_browser():
    """A browser window for the tutorial, drawn by Qt: a tab strip, an
    address bar and the Claude Console's API keys page, rebuilt from the
    real page (December 2026): the Keys sidebar, the filters and columns,
    and the three dialogs that making a key goes through - "Connect to the
    Claude API" (choose "Somewhere else"), "Create API key" and "Save your
    API key". The account in it is a stand-in ("Your name") with no keys
    yet, and the recording has no network: the page is an illustration of
    the Console's steps, not a capture of it. Its buttons and fields are
    real Qt widgets, so the virtual mouse hovers and clicks them like the
    app's own."""
    from PyQt5.QtCore import QDateTime, QLocale, QRectF, QSize, Qt, QTimer
    from PyQt5.QtGui import (QColor, QFont, QIcon, QPainter, QPainterPath,
                             QPen, QPixmap)
    from PyQt5.QtWidgets import (QApplication, QFrame, QGridLayout,
                                 QHBoxLayout, QLabel, QLineEdit, QPushButton,
                                 QVBoxLayout, QWidget)

    def font(px, bold=False, family="Segoe UI"):
        f = QFont(family)
        f.setPixelSize(px)
        f.setBold(bold)
        return f

    english = QLocale(QLocale.English)
    now = QDateTime.currentDateTime()
    expires = now.addDays(30)  # the dialog's default: 30 days
    created_on = english.toString(now.date(), "MMM d, yyyy")
    expires_on = english.toString(expires.date(), "MMM d, yyyy")
    hours = expires.offsetFromUtc() / 3600
    expires_at = english.toString(expires, "ddd, MMM d, yyyy, h:mm AP") + \
        (" UTC" if not hours else " GMT%+g" % hours)
    serif = "'Liberation Serif', Georgia, 'Times New Roman', serif"
    mono = "Consolas, 'DejaVu Sans Mono', monospace"

    def label(text, name, parent, wrap=False):
        w = QLabel(text, parent)
        w.setObjectName(name)
        w.setWordWrap(wrap)
        return w

    def draw_icon(p, kind, s, color="#f5f4ef", width=2.0):
        """A line icon in an s x s box."""
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if kind == "laptop":
            p.drawRoundedRect(QRectF(s * .2, s * .2, s * .6, s * .42), 3, 3)
            p.drawRoundedRect(QRectF(s * .08, s * .7, s * .84, s * .12), 2, 2)
        elif kind == "cloud":
            path = QPainterPath()
            path.moveTo(s * .28, s * .78)
            path.cubicTo(s * .02, s * .78, s * .02, s * .46, s * .26, s * .46)
            path.cubicTo(s * .3, s * .14, s * .7, s * .14, s * .73, s * .46)
            path.cubicTo(s * .98, s * .46, s * .98, s * .78, s * .72, s * .78)
            path.closeSubpath()
            p.drawPath(path)
        elif kind == "branch":
            r = s * .1
            for cx, cy in ((.28, .2), (.28, .8), (.74, .28)):
                p.drawEllipse(QRectF(s * cx - r, s * cy - r, 2 * r, 2 * r))
            p.drawLine(int(s * .28), int(s * .3), int(s * .28), int(s * .7))
            path = QPainterPath()
            path.moveTo(s * .74, s * .38)
            path.cubicTo(s * .74, s * .58, s * .28, s * .5, s * .28, s * .68)
            p.drawPath(path)
        elif kind == "key":
            p.drawEllipse(QRectF(s * .44, s * .14, s * .4, s * .4))
            p.drawLine(int(s * .5), int(s * .5), int(s * .16), int(s * .84))
            p.drawLine(int(s * .3), int(s * .7), int(s * .4), int(s * .8))
        elif kind == "copy":
            p.drawRoundedRect(QRectF(s * .12, s * .12, s * .5, s * .5), 2, 2)
            p.drawRoundedRect(QRectF(s * .38, s * .38, s * .5, s * .5), 2, 2)
        elif kind == "search":
            p.drawEllipse(QRectF(s * .15, s * .15, s * .5, s * .5))
            p.drawLine(int(s * .6), int(s * .6), int(s * .85), int(s * .85))
        elif kind == "org":
            p.drawRect(QRectF(s * .2, s * .18, s * .36, s * .64))
            p.drawRect(QRectF(s * .56, s * .44, s * .24, s * .38))
            p.drawLine(int(s * .32), int(s * .36), int(s * .44), int(s * .36))
            p.drawLine(int(s * .32), int(s * .54), int(s * .44), int(s * .54))

    class Icon(QWidget):
        def __init__(self, kind, parent, size=30, color="#f5f4ef"):
            super().__init__(parent)
            self.kind, self.color = kind, color
            self.setFixedSize(size, size)

        def paintEvent(self, _event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            draw_icon(p, self.kind, self.width(), self.color)

    class Scrim(QWidget):
        def paintEvent(self, _event):
            QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 150))

    class Header(QWidget):
        """The Console's top bar: the name, the search box, Documentation
        and the account's balance."""
        def paintEvent(self, _event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            w, h = self.width(), self.height()
            p.fillRect(self.rect(), QColor("#1a1918"))
            p.setPen(QColor("#d97757"))
            p.setFont(font(30))
            p.drawText(QRectF(14, 0, 30, h), Qt.AlignCenter, "✳")
            p.setPen(QColor("#f5f4ef"))
            p.setFont(font(27, family="Liberation Serif"))
            p.drawText(QRectF(46, 0, 300, h), Qt.AlignVCenter, "Claude Console")
            box = QRectF(w / 2 - 300, 6, 600, h - 12)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#262624"))
            p.drawRoundedRect(box, 9, 9)
            p.save()
            p.translate(box.x() + 12, box.center().y() - 10)
            draw_icon(p, "search", 20, "#a3a29c", 1.8)
            p.restore()
            p.setPen(QColor("#a3a29c"))
            p.setFont(font(16))
            p.drawText(QRectF(box.x() + 44, box.y(), 300, box.height()),
                       Qt.AlignVCenter, "Search Console...")
            p.setFont(font(12))
            for i, cap_ in enumerate(("Ctrl", "K")):
                r = QRectF(box.right() - 78 + i * 42, box.y() + 7,
                           36 if i == 0 else 22, box.height() - 14)
                p.setPen(QColor("#4a4946"))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, 4, 4)
                p.setPen(QColor("#a3a29c"))
                p.drawText(r, Qt.AlignCenter, cap_)
            chip = QRectF(w - 112, 7, 98, h - 14)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#30302e"))
            p.drawRoundedRect(chip, 8, 8)
            p.setPen(QColor("#f5f4ef"))
            p.setFont(font(17))
            p.drawText(chip, Qt.AlignCenter, "$5.00")
            # a bell, then Documentation with its book
            bx, by = w - 160, h / 2
            bell = QPainterPath()
            bell.moveTo(bx - 8, by + 5)
            bell.cubicTo(bx - 6, by + 2, bx - 7, by - 9, bx, by - 9)
            bell.cubicTo(bx + 7, by - 9, bx + 6, by + 2, bx + 8, by + 5)
            bell.closeSubpath()
            p.setPen(QPen(QColor("#e8e6dc"), 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawPath(bell)
            p.drawLine(int(bx - 2), int(by + 8), int(bx + 2), int(by + 8))
            p.drawRect(QRectF(w - 372, by - 8, 18, 15))
            p.drawLine(int(w - 363), int(by - 8), int(w - 363), int(by + 7))
            p.setPen(QColor("#f5f4ef"))
            p.setFont(font(18))
            p.drawText(QRectF(w - 346, 0, 160, h), Qt.AlignVCenter,
                       "Documentation")

    class SearchBox(QWidget):
        def paintEvent(self, _event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#30302e"))
            p.drawRoundedRect(QRectF(self.rect()), 8, 8)
            p.save()
            p.translate(14, self.height() / 2 - 10)
            draw_icon(p, "search", 20, "#a3a29c", 1.8)
            p.restore()
            p.setPen(QColor("#a3a29c"))
            p.setFont(font(17))
            p.drawText(QRectF(46, 0, 300, self.height()), Qt.AlignVCenter,
                       "Search keys")

    class Square(QWidget):
        def __init__(self, color, parent):
            super().__init__(parent)
            self.color = QColor(color)
            self.setFixedSize(16, 16)

        def paintEvent(self, _event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(self.color)
            p.drawRoundedRect(QRectF(1, 1, 14, 14), 3, 3)

    class Option(QPushButton):
        """One of the four ways to connect in "Connect to the Claude API"."""
        def __init__(self, kind, title, text, chip, parent):
            super().__init__(parent)
            self.setObjectName("option")
            self.setFixedSize(292, 214)
            lay = QVBoxLayout(self)
            lay.setContentsMargins(20, 22, 20, 18)
            lay.setSpacing(10)
            lay.addWidget(Icon(kind, self))
            lay.addSpacing(4)
            lay.addWidget(label(title, "optTitle", self))
            lay.addWidget(label(text, "optText", self, wrap=True))
            if chip:
                line = QHBoxLayout()
                line.addWidget(label(chip, "chip", self))
                line.addStretch(1)
                lay.addLayout(line)
            lay.addStretch(1)
            for child in self.findChildren(QWidget):
                child.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    COLUMNS = (("", 44), ("Key", 360), ("Linked account", 260),
               ("Scope", 250), ("Expires", 150), ("Created", 230),
               ("Cost", 60), ("", 40))

    class Browser(QWidget):
        def __init__(self):
            super().__init__(None, Qt.Tool | Qt.FramelessWindowHint)
            self.setProperty("_tutorial_browser", True)
            self.host, self.path = CONSOLE_LINK_HOST, CONSOLE_LINK_PATH
            self.tab_title = CONSOLE_LINK_HOST
            self.progress = None
            self.setStyleSheet(f"""
                QWidget {{ font-family: 'Segoe UI'; color: #f5f4ef;
                           background: transparent; }}
                #page {{ background: #262624; }}
                #side {{ background: #1f1e1d; }}
                #sideTitle {{ font-size: 19px; }}
                #back {{ font-size: 22px; }}
                #item {{ font-size: 18px; color: #c2c0b6; padding: 9px 10px; }}
                #itemOn {{ font-size: 18px; padding: 9px 10px; background: #3a3937;
                           border-radius: 8px; }}
                #beta {{ font-size: 14px; color: #e59d5c; background: #3d2c1e;
                         border-radius: 6px; padding: 2px 7px; }}
                #h1 {{ font-family: {serif}; font-size: 34px; }}
                #count {{ font-size: 14px; background: #3a3937; border-radius: 11px;
                          padding: 2px 8px; }}
                #muted {{ font-size: 17px; color: #c2c0b6; }}
                #filter {{ font-size: 17px; background: #30302e; border-radius: 8px;
                           padding: 8px 12px; }}
                #th {{ font-size: 16px; color: #c2c0b6; }}
                #cell {{ font-size: 17px; }}
                #dim {{ font-size: 17px; color: #a3a29c; }}
                #mono {{ font-family: {mono}; font-size: 16px; color: #a3a29c; }}
                #link {{ font-size: 17px; text-decoration: underline; }}
                #avatar {{ font-size: 12px; color: #c2c0b6; background: #4a4946;
                           border-radius: 11px; }}
                #check {{ border: 1.5px solid #6b6a65; border-radius: 4px; }}
                #rowLine {{ background: #3a3937; }}
                #org {{ font-size: 17px; }}
                #orgSub {{ font-size: 14px; color: #a3a29c; }}
                #card {{ background: #30302e; border-radius: 18px; }}
                #h2 {{ font-size: 27px; font-weight: 600; }}
                #x {{ font-size: 22px; }}
                #sub {{ font-size: 18px; color: #c2c0b6; }}
                #field {{ font-size: 18px; }}
                #help {{ font-size: 16px; color: #c2c0b6; }}
                #select {{ background: #3d3d3a; border-radius: 8px; }}
                #selectText {{ font-size: 18px; }}
                #selectDim {{ font-size: 18px; color: #c2c0b6; }}
                QLineEdit {{ font-size: 18px; padding: 8px 14px; color: #f5f4ef;
                             background: #262624; border: 1px solid #4a4946;
                             border-radius: 8px; }}
                QLineEdit:focus {{ border: 2px solid #4a7fd6; padding: 7px 13px; }}
                #keybox {{ font-family: {mono}; font-size: 17px; background: #3d3d3a;
                           border-radius: 10px; padding: 16px 16px; }}
                QPushButton {{ font-size: 18px; padding: 8px 14px; border-radius: 8px; }}
                #primary {{ background: #faf9f5; color: #141413; border: none; }}
                #primary:hover {{ background: #e8e6dc; }}
                #primary:disabled {{ background: #3d3d3a; color: #a3a29c; }}
                #secondary {{ background: #4a4946; color: #f5f4ef; border: none; }}
                #secondary:hover {{ background: #5a5955; }}
                #option {{ background: #383836; border: none; border-radius: 12px;
                           padding: 0; }}
                #option:hover {{ background: #454542; }}
                #optTitle {{ font-size: 18px; font-weight: 600; }}
                #optText {{ font-size: 17px; color: #c2c0b6; }}
                #chip {{ font-size: 15px; color: #c2c0b6; background: #2b2a28;
                         border-radius: 12px; padding: 3px 10px; }}
                #closeTab {{ background: transparent; border: none; border-radius: 0;
                             font-size: 18px; padding: 0; color: #e8eaed; }}
                #closeTab:hover {{ background: #e81123; color: #ffffff; }}
            """)
            self.close_button = QPushButton("✕", self)
            self.close_button.setObjectName("closeTab")
            self.close_button.clicked.connect(self.hide)

            self.page = QWidget(self)
            self.page.setObjectName("page")
            self.page.setAttribute(Qt.WA_StyledBackground, True)
            outer = QVBoxLayout(self.page)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(0)
            header = Header(self.page)
            header.setFixedHeight(54)
            outer.addWidget(header)
            row = QHBoxLayout()
            row.setSpacing(0)
            outer.addLayout(row, 1)

            side = QFrame(self.page)
            side.setObjectName("side")
            side.setAttribute(Qt.WA_StyledBackground, True)
            side.setFixedWidth(300)
            col = QVBoxLayout(side)
            col.setContentsMargins(10, 16, 10, 12)
            col.setSpacing(4)
            top = QHBoxLayout()
            top.addWidget(label("←", "back", side))
            top.addStretch(1)
            top.addWidget(label("Keys", "sideTitle", side))
            top.addStretch(1)
            top.addSpacing(24)
            col.addLayout(top)
            col.addSpacing(10)
            for text, beta in (("API keys", False), ("Service accounts", False),
                               ("Workload identity", False),
                               ("App integrations", True), ("Admin keys", False),
                               ("Linked platforms", True)):
                if not beta:
                    col.addWidget(label(text, "itemOn" if text == "API keys"
                                        else "item", side))
                    continue
                line = QHBoxLayout()
                line.setSpacing(8)
                line.addWidget(label(text, "item", side))
                line.addWidget(label("Beta", "beta", side))
                line.addStretch(1)
                col.addLayout(line)
            col.addStretch(1)
            org = QHBoxLayout()
            org.setSpacing(12)
            org.addWidget(Icon("org", side, 30, "#c2c0b6"))
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(label("Your organization", "org", side))
            names.addWidget(label("Your name", "orgSub", side))
            org.addLayout(names, 1)
            org.addWidget(label("⌄", "item", side))
            col.addLayout(org)
            row.addWidget(side)

            main = QWidget(self.page)
            self.main = main
            body = QVBoxLayout(main)
            body.setContentsMargins(36, 26, 36, 20)
            body.setSpacing(12)
            head = QHBoxLayout()
            head.setSpacing(12)
            head.addWidget(label("API keys", "h1", main))
            self.count = label("1", "count", main)
            self.count.hide()  # no keys yet
            head.addWidget(self.count)
            head.addStretch(1)
            self.create_button = QPushButton("+  Create key", main)
            self.create_button.setObjectName("primary")
            self.create_button.clicked.connect(self.show_connect)
            head.addWidget(self.create_button)
            body.addLayout(head)
            body.addWidget(label(
                "A key acts as the user or service account it was created for."
                " A workspace key belongs to a workspace and stays active after"
                " its creator leaves", "muted", main))
            body.addSpacing(8)
            filters = QHBoxLayout()
            filters.setSpacing(10)
            search = SearchBox(main)
            search.setFixedSize(420, 40)
            filters.addWidget(search)
            for name, value in (("Created by", "Anyone"),
                                ("Linked account", "All"), ("Status", "All"),
                                ("Workspace", "All")):
                lab = QLabel(f"<span style='color:#c2c0b6'>{name}</span>"
                             f"&nbsp; {value} &nbsp;⌄", main)
                lab.setObjectName("filter")
                filters.addWidget(lab)
            filters.addStretch(1)
            body.addLayout(filters)
            body.addSpacing(14)
            self.table = QVBoxLayout()
            self.table.setSpacing(0)
            body.addLayout(self.table)
            self.table.addWidget(self._row([label(c, "th", main)
                                            for c, _w in COLUMNS[1:-1]], main,
                                           header=True))
            self.table.addWidget(self._line(main))
            body.addStretch(1)
            row.addWidget(main, 1)

            self.scrim = Scrim(self.page)
            self.scrim.hide()

            # 1. Connect to the Claude API: where does your code run?
            self.connect_card = self._card(680, "Connect to the Claude API")
            lay = self.connect_card.layout()
            lay.addWidget(label("Where does your code run?", "sub",
                                self.connect_card))
            lay.addSpacing(18)
            grid = QGridLayout()
            grid.setSpacing(20)
            options = (
                ("laptop", "Your own machine", "Sign in with the ant CLI.",
                 "No key needed"),
                ("cloud", "Cloud or Kubernetes",
                 "Connect AWS, Google Cloud, Azure, or Kubernetes.",
                 "No key needed"),
                ("branch", "CI pipeline", "Run in CI with no stored secrets.",
                 "No key needed"),
                ("key", "Somewhere else",
                 "Use an API key, including with tools that require one.", ""))
            for i, args in enumerate(options):
                option = Option(*args, self.connect_card)
                grid.addWidget(option, i // 2, i % 2)
            self.somewhere_button = option
            self.somewhere_button.clicked.connect(self.show_create)
            lay.addLayout(grid)

            # 2. Create API key
            self.create_card = self._card(680, "Create API key")
            card = self.create_card
            lay = card.layout()
            lay.addSpacing(6)
            lay.addWidget(label("Name", "field", card))
            self.name_edit = QLineEdit(card)
            self.name_edit.setPlaceholderText("my-dev-key")
            lay.addWidget(self.name_edit)
            lay.addSpacing(10)
            lay.addWidget(label("Expires", "field", card))
            lay.addWidget(self._select(
                card, "30 days <span style='color:#c2c0b6'>"
                f"({expires_on})</span>"))
            lay.addSpacing(10)
            lay.addWidget(label("Linked account", "field", card))
            lay.addWidget(self._select(card, "Your name", avatar=True))
            lay.addWidget(label(
                "Requests with this key act as you. The key is deactivated if"
                " you leave the organization.", "help", card, wrap=True))
            lay.addSpacing(10)
            lay.addWidget(label("Scope", "field", card))
            lay.addWidget(self._select(card, "Default workspace", square=True))
            lay.addWidget(label(
                "This key only works in the <span style='color:#f5f4ef'>"
                "<b>Default</b></span> workspace and can’t use the Admin"
                " API. To use the Admin API, choose Organization.", "help",
                card, wrap=True))
            buttons = QHBoxLayout()
            buttons.addStretch(1)
            self.confirm_button = QPushButton("Create key", card)
            self.confirm_button.setObjectName("primary")
            self.confirm_button.setEnabled(False)  # until the key has a name
            self.name_edit.textChanged.connect(
                lambda text: self.confirm_button.setEnabled(bool(text.strip())))
            self.confirm_button.clicked.connect(self.show_key)
            buttons.addWidget(self.confirm_button)
            lay.addSpacing(18)
            lay.addLayout(buttons)

            # 3. Save your API key
            self.key_card = self._card(690, "Save your API key", close=False)
            card = self.key_card
            lay = card.layout()
            lay.addSpacing(16)
            white = "<span style='color:#f5f4ef'>"
            lay.addWidget(label(f"This key expires on {white}{expires_at}"
                                "</span>.", "sub", card))
            lay.addSpacing(14)
            lay.addWidget(label(
                f"Keep a record of the key below. {white}You won’t be able"
                " to view it again.</span>", "sub", card, wrap=True))
            lay.addSpacing(8)
            half = (len(DEMO_KEY) + 1) // 2
            lay.addWidget(label(DEMO_KEY[:half] + "\n" + DEMO_KEY[half:],
                                "keybox", card))
            buttons = QHBoxLayout()
            buttons.setSpacing(12)
            buttons.addStretch(1)
            self.copy_button = QPushButton(" Copy key", card)
            self.copy_button.setObjectName("secondary")
            pm = QPixmap(22, 22)
            pm.fill(Qt.transparent)
            painter = QPainter(pm)
            painter.setRenderHint(QPainter.Antialiasing)
            draw_icon(painter, "copy", 22, "#f5f4ef", 1.8)
            painter.end()
            self.copy_button.setIcon(QIcon(pm))
            self.copy_button.setIconSize(QSize(22, 22))
            self.copy_button.clicked.connect(self.copy_key)
            buttons.addWidget(self.copy_button)
            self.done_button = QPushButton("Done", card)
            self.done_button.setObjectName("primary")
            self.done_button.clicked.connect(self.scrim.hide)
            buttons.addWidget(self.done_button)
            lay.addSpacing(18)
            lay.addLayout(buttons)
            self.page.hide()

        def _line(self, parent):
            line = QFrame(parent)
            line.setObjectName("rowLine")
            line.setAttribute(Qt.WA_StyledBackground, True)
            line.setFixedHeight(1)
            return line

        def _avatar(self, parent):
            a = label("Y", "avatar", parent)
            a.setFixedSize(22, 22)
            a.setAlignment(Qt.AlignCenter)
            return a

        def _select(self, parent, text, avatar=False, square=False):
            """A dropdown box of the Create API key dialog, closed."""
            box = QFrame(parent)
            box.setObjectName("select")
            box.setAttribute(Qt.WA_StyledBackground, True)
            lay = QHBoxLayout(box)
            lay.setContentsMargins(12, 7, 14, 7)
            lay.setSpacing(12)
            if avatar:
                lay.addWidget(self._avatar(box))
            if square:
                lay.addWidget(Square("#8b7fd4", box))
            lay.addWidget(label(text, "selectText", box), 1)
            lay.addWidget(label("⌄", "selectText", box))
            return box

        def _row(self, cells, parent, header=False):
            w = QWidget(parent)
            lay = QHBoxLayout(w)
            lay.setContentsMargins(0, 8 if header else 12, 0,
                                   8 if header else 12)
            lay.setSpacing(0)
            check = QFrame(w)
            check.setObjectName("check")
            check.setFixedSize(22, 22)
            box = QWidget(w)
            box.setFixedWidth(COLUMNS[0][1])
            QHBoxLayout(box).addWidget(check)
            box.layout().setContentsMargins(0, 0, 0, 0)
            lay.addWidget(box)
            for cell, (_name, width) in zip(cells, COLUMNS[1:-1]):
                cell.setFixedWidth(width)
                lay.addWidget(cell)
            dots = label("" if header else "•••", "cell", w)
            dots.setFixedWidth(COLUMNS[-1][1])
            lay.addWidget(dots)
            lay.addStretch(1)
            return w

        def _stack(self, parent, top, bottom, bottom_name="dim", avatar=False):
            w = QWidget(parent)
            outer = QHBoxLayout(w)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(10)
            if avatar:
                outer.addWidget(self._avatar(w))
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(label(top, "cell", w))
            col.addWidget(label(bottom, bottom_name, w))
            outer.addLayout(col, 1)
            return w

        def _add_key(self, name, key, expires_text, created):
            parent = self.main
            scope = QWidget(parent)
            s = QHBoxLayout(scope)
            s.setContentsMargins(0, 0, 0, 0)
            s.setSpacing(10)
            s.addWidget(Square("#8b7fd4", scope))
            s.addWidget(label("Default", "link", scope))
            s.addWidget(label("ⓘ", "dim", scope))
            s.addStretch(1)
            cells = [self._stack(parent, name, key, bottom_name="mono"),
                     self._stack(parent, "Your name", "you@example.com (you)",
                                 avatar=True),
                     scope, label(expires_text, "dim", parent),
                     self._stack(parent, "Your name", created, avatar=True),
                     label("—", "dim", parent)]
            self.table.addWidget(self._row(cells, parent))
            self.table.addWidget(self._line(parent))

        def _card(self, width, title, close=True):
            card = QFrame(self.scrim)
            card.setObjectName("card")
            card.setAttribute(Qt.WA_StyledBackground, True)
            card.setFixedWidth(width)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(34, 30, 34, 30)
            lay.setSpacing(8)
            head = QHBoxLayout()
            head.addWidget(label(title, "h2", card), 1)
            if close:
                head.addWidget(label("✕", "x", card))
            lay.addLayout(head)
            card.hide()
            return card

        def _show_card(self, card):
            for other in (self.connect_card, self.create_card, self.key_card):
                other.setVisible(other is card)
            self.scrim.setGeometry(self.page.rect())
            self.scrim.show()
            self.scrim.raise_()
            self._center_cards()

        def _center_cards(self):
            for card in (self.connect_card, self.create_card, self.key_card):
                card.adjustSize()
                card.move((self.scrim.width() - card.width()) // 2,
                          max(24, (self.scrim.height() - card.height()) // 3))

        def resizeEvent(self, _event):
            top = BROWSER_TAB_H + BROWSER_BAR_H
            self.close_button.setGeometry(self.width() - 47, 1, 46,
                                          BROWSER_TAB_H - 10)
            self.page.setGeometry(1, top, self.width() - 2,
                                  self.height() - top - 1)
            self.scrim.setGeometry(self.page.rect())
            self._center_cards()

        def load(self):
            """Show the window and load the keys page: the link's address
            first, then the Console it forwards to."""
            self.show()
            self.raise_()
            self.progress = 0.0
            self.timer = QTimer(self)

            def tick():
                self.progress = min(1.0, self.progress + 0.04)
                if self.progress >= 0.45 and self.host != CONSOLE_HOST:
                    self.host, self.path = CONSOLE_HOST, CONSOLE_KEYS_PATH
                    self.tab_title = "API keys - Claude Console"
                if self.progress >= 1.0:
                    self.timer.stop()
                    self.progress = None
                    self.page.show()
                self.update()
            self.timer.timeout.connect(tick)
            self.timer.start(40)

        def show_connect(self):
            self._show_card(self.connect_card)

        def show_create(self):
            self._show_card(self.create_card)
            self.name_edit.setFocus()

        def show_key(self):
            self._add_key(self.name_edit.text().strip(),
                          DEMO_KEY[:14] + "..." + DEMO_KEY[-4:], expires_on,
                          created_on)
            self.count.show()
            self._show_card(self.key_card)

        def copy_key(self):
            QApplication.clipboard().setText(DEMO_KEY)

        def paintEvent(self, _event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            w = self.width()
            tab_h, bar_h = BROWSER_TAB_H, BROWSER_BAR_H
            p.fillRect(0, 0, w, tab_h, QColor("#202124"))
            # The open tab: rounded on top, joined to the address bar.
            tab = QPainterPath()
            tab.addRoundedRect(QRectF(10, 8, 290, tab_h), 10, 10)
            p.fillPath(tab, QColor("#35363a"))
            p.setPen(QColor("#d97757"))
            p.setFont(font(17))
            p.drawText(QRectF(22, 8, 22, tab_h - 8), Qt.AlignCenter, "✳")
            p.setPen(QColor("#e8eaed"))
            p.setFont(font(13))
            p.drawText(QRectF(50, 8, 214, tab_h - 8), Qt.AlignVCenter,
                       p.fontMetrics().elidedText(self.tab_title,
                                                  Qt.ElideRight, 214))
            p.setPen(QColor("#9aa0a6"))
            p.setFont(font(15))
            p.drawText(QRectF(270, 8, 24, tab_h - 8), Qt.AlignCenter, "×")
            p.setFont(font(22))
            p.drawText(QRectF(308, 6, 32, tab_h - 6), Qt.AlignCenter, "+")
            p.setPen(QColor("#e8eaed"))
            p.setFont(font(16))
            for i, glyph in enumerate(("–", "▢")):
                p.drawText(QRectF(w - 139 + 46 * i, 1, 46, tab_h - 10),
                           Qt.AlignCenter, glyph)
            # Address bar: back, forward, reload, the address, the profile.
            p.fillRect(0, tab_h, w, bar_h, QColor("#35363a"))
            p.setPen(QColor("#9aa0a6"))
            p.setFont(font(19))
            for x, glyph in ((14, "←"), (50, "→"), (86, "↻")):
                p.drawText(QRectF(x, tab_h, 30, bar_h), Qt.AlignCenter, glyph)
            pill = QRectF(128, tab_h + 7, w - 128 - 64, bar_h - 14)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#202124"))
            p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
            lx, ly = pill.x() + 18, pill.center().y()
            p.setPen(QPen(QColor("#9aa0a6"), 1.8))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(lx + 2.5, ly - 9, 7, 9), 0, 180 * 16)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#9aa0a6"))
            p.drawRoundedRect(QRectF(lx, ly - 4.5, 12, 9), 2, 2)
            p.setFont(font(15))
            host_w = p.fontMetrics().horizontalAdvance(self.host)
            p.setPen(QColor("#e8eaed"))
            p.drawText(QRectF(lx + 26, pill.y(), host_w + 2, pill.height()),
                       Qt.AlignVCenter, self.host)
            p.setPen(QColor("#9aa0a6"))
            p.drawText(QRectF(lx + 26 + host_w, pill.y(), 400, pill.height()),
                       Qt.AlignVCenter, self.path)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#5f6368"))
            p.drawEllipse(QRectF(w - 46, tab_h + 11, 26, 26))
            if self.progress is not None:
                p.fillRect(QRectF(0, tab_h + bar_h - 3, w * self.progress, 3),
                           QColor("#8ab4f8"))
            else:
                p.fillRect(0, tab_h + bar_h - 1, w, 1, QColor("#202124"))
            p.setPen(QColor("#5f6368"))
            p.setBrush(Qt.NoBrush)
            p.drawRect(0, 0, w - 1, self.height() - 1)

    return Browser()


def _place_browser(window, rec, browser):
    """Put the browser over the app, above the caption row."""
    from PyQt5.QtCore import QPoint
    top = MAIN_TITLE_H + 12
    bottom = WINDOW_H - 36 - rec.tallest_caption - 14
    left = 120
    origin = window.mapToGlobal(QPoint(0, 0))
    browser.setGeometry(origin.x() + left, origin.y() + top - MAIN_TITLE_H,
                        WINDOW_W - 2 * left, bottom - top)
    _sync_native(browser)


def _link_pos(label):
    """The point on a rich-text QLabel where its link is: found the way a
    pointer finds it, by moving along the label until the link is hovered."""
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QMouseEvent
    from PyQt5.QtWidgets import QApplication
    hovered = []
    label.linkHovered.connect(hovered.append)
    y = label.height() // 2
    xs = []
    try:
        for x in range(1, label.width(), 2):
            QApplication.sendEvent(label, QMouseEvent(
                QEvent.MouseMove, QPointF(x, y), Qt.NoButton, Qt.NoButton,
                Qt.NoModifier))
            if hovered and hovered[-1]:
                xs.append(x)
    finally:
        label.linkHovered.disconnect(hovered.append)
        QApplication.sendEvent(label, QMouseEvent(
            QEvent.MouseMove, QPointF(-5, -5), Qt.NoButton, Qt.NoButton,
            Qt.NoModifier))
    assert xs, "no link found in the label"
    return (xs[0] + xs[-1]) // 2, y


def _catch_url_opens(on_open):
    """Send the https links the app opens to ``on_open`` instead of the
    system browser (there is none while recording). Returns the handler;
    pass it to _release_url_opens when done."""
    from PyQt5.QtCore import QObject, QUrl, pyqtSlot
    from PyQt5.QtGui import QDesktopServices

    class Catcher(QObject):
        urls = []

        @pyqtSlot(QUrl)
        def open(self, url):
            self.urls.append(url.toString())
            on_open(url)

    catcher = Catcher()
    QDesktopServices.setUrlHandler("https", catcher, "open")
    return catcher


def _release_url_opens():
    from PyQt5.QtGui import QDesktopServices
    QDesktopServices.unsetUrlHandler("https")


def scenario_agent(window, app, rec, mouse, test_only=False):
    from PyQt5.QtWidgets import QApplication
    from agent_panel import _tr as agent_tr
    api = _use_tutorial_model_api()
    try:
        _scenario_agent(window, app, rec, mouse, test_only, agent_tr)
    finally:
        api.close()


def _scenario_agent(window, app, rec, mouse, test_only, agent_tr):
    from PyQt5.QtWidgets import QApplication
    rec.caption(cap("a_title"))
    _hold(2200)

    # Step 1: Settings
    rec.caption(cap("a1"))
    dlg = _open_settings(window, mouse, rec)
    _hold(400)

    # Step 2: the Models category
    rec.caption(cap("a2"))
    models_name = agent_tr(LANG, "agent_settings_category")
    rows = [i for i in range(dlg.categories_list.count())
            if dlg.categories_list.item(i).text() == models_name]
    assert rows, f"no {models_name!r} category in Settings"
    _click_list_row(window, mouse, rec, dlg.categories_list, rows[0])
    _hold(900)
    page = dlg.agent_settings_page
    assert page.isVisible(), "Models page not shown"

    if test_only:
        rec.caption("Test clip: cursor + captions check")
        _hold(1500)
        return

    # Step 3: the provider (Anthropic is first), then the link to the
    # Console's API keys page. The link opens the tutorial's browser.
    rec.caption(cap("a3"))
    if page.provider_combo.currentData() != "anthropic":
        _combo_select(window, mouse, rec, page.provider_combo, "anthropic")
    else:
        mouse.glide_to_widget(page.provider_combo, dur_ms=800)
        _hold(900)
    _scroll_to_widget(mouse, rec, dlg.pages_scroll, page.get_key)
    browser = _build_browser()
    _place_browser(window, rec, browser)
    catcher = _catch_url_opens(lambda _url: browser.load())
    try:
        mouse.click_widget(page.get_key, pos=_link_pos(page.get_key))
        _hold(300)
    finally:
        _release_url_opens()
    assert catcher.urls and CONSOLE_LINK_HOST in catcher.urls[0], \
        f"the key link opened {catcher.urls}"
    assert browser.isVisible(), "the browser did not open"
    _hold(1900)

    # Step 4: the Console's API keys page - Create key
    rec.caption(cap("a4"))
    _hold(1200)
    mouse.click_widget(browser.create_button)
    _hold(900)

    # Step 5: "Connect to the Claude API" - an API key is "Somewhere else"
    rec.caption(cap("a5"))
    _hold(900)
    mouse.click_widget(browser.somewhere_button)
    _hold(900)

    # Step 6: name the key and create it
    rec.caption(cap("a6"))
    mouse.click_widget(browser.name_edit)
    _hold(250)
    _type_text(browser.name_edit, "OpenStrand Studio", per_char_ms=55)
    _hold(600)
    mouse.click_widget(browser.confirm_button)
    _hold(1500)

    # Step 7: copy it - the Console shows the whole key only this once
    rec.caption(cap("a7"))
    _hold(700)
    mouse.click_widget(browser.copy_button)
    assert QApplication.clipboard().text() == DEMO_KEY, "the key was not copied"
    _hold(1300)
    mouse.click_widget(browser.done_button)
    _hold(1500)

    # Step 8: close the browser, paste the key into the key field
    rec.caption(cap("a8"))
    mouse.click_widget(browser.close_button)
    _hold(500)
    assert not browser.isVisible(), "the browser did not close"
    _scroll_to_widget(mouse, rec, dlg.pages_scroll, page.key_edit)
    mouse.click_widget(page.key_edit)
    _hold(400)
    _paste_text(page.key_edit, DEMO_KEY)
    _hold(1400)

    # Step 9: Save - the field empties and says the key is kept
    rec.caption(cap("a9"))
    mouse.click_widget(page.save_button)
    _hold(2200)
    import agent_settings
    assert agent_settings.load()["keys"].get("anthropic") == DEMO_KEY, \
        "the key was not saved"

    # Step 10: the model. Its list holds every provider's models (a popup
    # as tall as the screen), so the video points at the box, set to the
    # default Claude model, rather than scrolling through it.
    rec.caption(cap("a10"))
    _scroll_to_widget(mouse, rec, dlg.pages_scroll, page.model_combo)
    assert page.model_combo.currentData() == agent_settings.DEFAULT_MODEL
    mouse.glide_to_widget(page.model_combo, dur_ms=800)
    _hold(2400)

    # Step 11: close Settings, open the agent
    rec.caption(cap("a11"))
    _close_dialog_by_title_bar(window, mouse, rec, dlg)
    QApplication.setActiveWindow(window)
    assert window.agent_button.isVisible(), "agent button hidden"
    mouse.click_widget(window.agent_button)
    _hold(900)
    panel = window.agent_panel
    assert panel.is_open(), "agent panel did not open"

    # Step 12: the request (the panel covers the canvas bottom: caption on top)
    rec.caption(cap("a12"), top=True)
    mouse.click_widget(panel.prompt_edit)
    _hold(300)
    _type_text(panel.prompt_edit, CAPTIONS[LANG]["a_prompt"])
    _hold(700)
    mouse.click_widget(panel.send_button)
    _hold(300)
    assert panel.running(), "the agent did not start"

    # Step 13: the agent's steps arrive one by one
    rec.caption(cap("a13"), top=True)
    deadline = time.time() + 180
    while panel.running() and time.time() < deadline:
        _hold(100)
    assert not panel.running(), "the agent did not finish"
    _hold(1500)
    shown = panel.transcript.toPlainText()
    assert CAPTIONS[LANG]["a_reply"][:20] in shown, shown[-600:]

    # Step 14: the design is on the canvas, in a new tab. The chat floats
    # over the bottom of the canvas: the agent button hides it, to see the
    # whole design, and shows it again.
    rec.caption(cap("a14"), top=True)
    assert [s for s in window.canvas.strands if hasattr(s, "start")], \
        "the agent's design did not open"
    _hold(1200)
    mouse.click_widget(window.agent_button)
    assert not panel.is_open(), "agent panel did not hide"
    _hold(2600)
    mouse.click_widget(window.agent_button)
    assert panel.is_open(), "agent panel did not show again"
    _hold(1200)

    # Step 15: the suggested next message waits in the chat box
    rec.caption(cap("a15"), top=True)
    mouse.glide_to_widget(panel.prompt_edit, pos=(160, panel.prompt_edit.height() // 2),
                          dur_ms=900)
    _hold(2600)

    rec.caption(cap("a_end"), top=True)
    _hold(3200)


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------

def encode(frames_dir, n_frames, elapsed_s, out_base, scenario=None):
    """Encode H.264 MP4/MOV at the requested tutorial playback speed.

    The recording runs in real time (every hold and glide is a wall-clock
    wait), so the clip lasts elapsed / PLAYBACK_SPEED whatever frame rate the
    capture machine managed."""
    real_fps = max(5.0, n_frames / max(elapsed_s, 0.001))
    fps = real_fps * PLAYBACK_SPEED
    for ext in (".mp4", ".mov"):
        out = out_base + ext
        cmd = ["ffmpeg", "-y", "-framerate", f"{fps:.3f}",
               "-i", os.path.join(frames_dir, "%05d.jpg"),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
               "-movflags", "+faststart", out]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(res.stderr[-2000:], flush=True)
            raise RuntimeError(f"ffmpeg failed for {out}")
        print(f"[record] wrote {out} ({os.path.getsize(out)} bytes, "
              f"{n_frames} frames @ {fps:.1f} fps, "
              f"{PLAYBACK_SPEED:.2f}x playback)", flush=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

SCENARIOS = {"settings": scenario_settings, "buttons": scenario_buttons,
             "mask": scenario_mask, "knot": scenario_knot,
             "agent": scenario_agent}
TUTORIAL_NUMBERS = {"settings": 1, "buttons": 2, "mask": 3, "knot": 4,
                    "agent": 5}


def _publish_tutorial(out_base, scenario):
    """Copy a completed recording into the app's shipped media folders:
    src/mp4/<lang>/tutorial_N.mp4 (Windows) and src/mov/<lang>/tutorial_N.mov
    (macOS). The Settings > Tutorial page plays the one for its language."""
    number = TUTORIAL_NUMBERS[scenario]
    for ext in ("mp4", "mov"):
        source = out_base + "." + ext
        target_dir = os.path.join(SRC_DIR, ext, LANG)
        os.makedirs(target_dir, exist_ok=True)
        target = os.path.join(target_dir, f"tutorial_{number}.{ext}")
        shutil.copy2(source, target)
        print(f"[record] published {target} ({os.path.getsize(target)} bytes)",
              flush=True)


def _launch(headless):
    """Bootstrap the real app exactly like src/main.py and show it as a
    1920x1080 window. With headless=True nothing appears on the desktop."""
    faulthandler.enable(all_threads=True)
    _install_clean_profile()
    # A real user has the chosen language saved; the Settings dialog is built
    # from that file when the main window starts, so it must exist before.
    settings_dir = os.path.join(_APPDATA_SANDBOX, "OpenStrandStudio")
    os.makedirs(settings_dir, exist_ok=True)
    with open(os.path.join(settings_dir, "user_settings.txt"), "w",
              encoding="utf-8") as f:
        f.write(f"Theme: default\nLanguage: {LANG}\n")
    if not IS_WINDOWS:
        _prepare_reference_look()
    app, window = _bootstrap_real_app()
    if headless:
        _install_headless_filter(app)

    # Canonical look for tutorials regardless of the user's saved settings
    window.set_language(LANG)
    window.apply_theme("default")

    # showEvent's first-show hook re-applies the full screen geometry and
    # maximizes; pre-set its guard flag so the exact 1080p footprint sticks.
    window._initial_show_completed = True
    _place_window(window)
    window.show()
    window.raise_()
    window.activateWindow()
    if headless:
        from PyQt5.QtWidgets import QApplication
        # Unmapped windows never become natively active; activate in-process
        # so focus-dependent styling matches a real (visible) run.
        QApplication.setActiveWindow(window)
        # The canvas skips its supersampled buffer blit when the top-level
        # window is not exposed (strand_drawing_canvas blit guard), which
        # changes antialiasing. A DontShowOnScreen window is never exposed,
        # so report exposure to render exactly like a real run. Patch the
        # class (an instance patch dies when sip garbage-collects the
        # windowHandle() wrapper between calls).
        from PyQt5.QtGui import QWindow
        QWindow.isExposed = lambda self: True
    _sync_native(window)
    _place_window(window)
    from PyQt5.QtTest import QTest
    QTest.qWait(300)
    if hasattr(window, "set_initial_splitter_sizes"):
        window.set_initial_splitter_sizes()
    # main.py's startup placement resizes the window again after the splitter
    # is set, which re-derives the toolbar gaps from the toolbar's final
    # width. A headless window gets no further resize, so its gaps would stay
    # at the value computed while the toolbar was still narrow.
    if hasattr(window, "_apply_toolbar_spacing"):
        window._apply_toolbar_spacing()
    QTest.qWait(300)
    print(f"[record] window size: {window.width()}x{window.height()}"
          f" at {window.x()},{window.y()} headless={headless}", flush=True)
    return app, window


# ---------------------------------------------------------------------------
# Verification: prove the headless run is pixel-identical to a real run
# ---------------------------------------------------------------------------

VERIFY_ROOT = os.path.join(OUT_ROOT, "verify")


def _verify_states(window, app, out_dir, compensate_headless=False):
    """Walk the app through reference states (dialog, dropdown, context
    menu, tooltip) and save a composite screenshot of each."""
    from PyQt5.QtCore import QPoint, Qt, QTimer
    from PyQt5.QtTest import QTest
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    canvas = window.canvas

    def shot(name):
        from PyQt5.QtWidgets import QApplication
        _composite_frame(window, use_backing_store=not compensate_headless) \
            .save(os.path.join(out_dir, name + ".png"))
        tops = []
        for w in QApplication.topLevelWidgets():
            if w is not window and w.isVisible():
                tops.append(f"{type(w).__name__}@{w.geometry().getRect()}")
        print(f"[verify] captured {name} win={window.geometry().getRect()} "
              f"tops={tops}", flush=True)

    QTest.qWait(600)
    shot("01_main_window")

    # Draw 1_1 and attach 1_2 with fixed coordinates
    canvas.start_new_strand_mode(1)
    QTest.qWait(300)
    QTest.mousePress(canvas, Qt.LeftButton, pos=QPoint(520, 300))
    QTest.qWait(200)
    from test_menu_strand_flow import _strand_by_name
    ev_steps = 6
    for i in range(1, ev_steps + 1):
        x = 520 + (980 - 520) * i / ev_steps
        from PyQt5.QtCore import QPointF, QEvent
        from PyQt5.QtGui import QMouseEvent
        from PyQt5.QtWidgets import QApplication
        QApplication.sendEvent(canvas, QMouseEvent(
            QEvent.MouseMove, QPointF(x, 300), Qt.LeftButton, Qt.LeftButton,
            Qt.NoModifier))
        QTest.qWait(40)
    QTest.mouseRelease(canvas, Qt.LeftButton, pos=QPoint(980, 300))
    QTest.qWait(500)
    s11 = _strand_by_name(canvas, "1_1")
    assert s11 is not None, "verify: 1_1 missing"
    window.set_attach_mode()
    QTest.qWait(200)
    end11 = QPoint(int(s11.end.x()), int(s11.end.y()))
    QTest.mousePress(canvas, Qt.LeftButton, pos=end11)
    QTest.qWait(200)
    QTest.mouseRelease(canvas, Qt.LeftButton,
                       pos=QPoint(end11.x(), end11.y() + 280))
    QTest.qWait(600)
    shot("02_strands")

    # Settings dialog
    QTest.mouseClick(window.settings_button, Qt.LeftButton)
    QTest.qWait(900)
    dlg = window._settings_dialog
    assert dlg is not None and dlg.isVisible(), "verify: settings not shown"
    if compensate_headless:
        _center_dialog(window, dlg)
        from PyQt5.QtWidgets import QApplication
        QApplication.setActiveWindow(dlg)
    QTest.qWait(400)
    print(f"[verify] frames: main client={window.geometry().getRect()} "
          f"main frame={window.frameGeometry().getRect()} "
          f"dialog client={dlg.geometry().getRect()} "
          f"dialog frame={dlg.frameGeometry().getRect()}", flush=True)
    shot("03_settings_dialog")

    # Theme dropdown open
    if compensate_headless:
        from PyQt5.QtWidgets import QApplication
        QApplication.setActiveWindow(dlg)
    dlg.theme_combobox.setFocus(Qt.MouseFocusReason)
    dlg.theme_combobox.showPopup()
    QTest.qWait(800)
    if compensate_headless:
        _normalize_popup(dlg.theme_combobox.view().window())
        QTest.qWait(200)
    shot("04_theme_dropdown")
    dlg.theme_combobox.hidePopup()
    QTest.qWait(300)

    # Language page + dropdown open
    item = dlg.categories_list.item(3)
    r = dlg.categories_list.visualItemRect(item)
    QTest.mouseClick(dlg.categories_list.viewport(), Qt.LeftButton,
                     pos=r.center())
    QTest.qWait(500)
    dlg.language_combobox.setFocus(Qt.MouseFocusReason)
    dlg.language_combobox.showPopup()
    QTest.qWait(800)
    if compensate_headless:
        _normalize_popup(dlg.language_combobox.view().window())
        QTest.qWait(200)
    shot("05_language_dropdown")
    dlg.language_combobox.hidePopup()
    QTest.qWait(300)
    dlg.close()
    QTest.qWait(500)

    # Layer button context menu (blocking exec_ -> grab from a timer)
    btn = _layer_button(window, "1_2")
    assert btn is not None, "verify: layer button 1_2 missing"

    def _menu_shot():
        from PyQt5.QtWidgets import QApplication, QMenu
        menu = next((w for w in QApplication.topLevelWidgets()
                     if isinstance(w, QMenu) and w.isVisible()), None)
        if menu is None:
            print("[verify] WARNING: menu not open", flush=True)
            return
        if compensate_headless:
            _normalize_popup(menu)
        QTest.qWait(300)
        shot("06_context_menu")
        menu.close()

    QTimer.singleShot(900, _menu_shot)
    btn.customContextMenuRequested.emit(btn.rect().center())
    QTest.qWait(500)

    # Right-click tooltip on a layer panel round button
    tb = window.layer_panel.reset_states_button
    c = tb.rect().center()
    QTest.mousePress(tb, Qt.RightButton, pos=QPoint(c.x(), c.y()))
    QTest.qWait(600)
    shot("07_button_tooltip")
    QTest.mouseRelease(tb, Qt.RightButton, pos=QPoint(c.x(), c.y()))
    QTest.qWait(300)

    # Native hover on a styled layer-panel button. A real main.py window gets
    # this from Windows mouse tracking; the headless recorder must reproduce
    # the same Qt state with in-process enter/move events.
    hover_button = window.layer_panel.zoom_in_button
    hover_pos = hover_button.rect().center()
    _set_widget_hover(hover_button, hover_pos)
    QTest.qWait(500)
    shot("08_button_hover")
    _clear_widget_hover(hover_button, hover_pos)

    # Hover the app's left-side combobox arrow, then a non-current popup row.
    # These states protect both cursor targeting and QSS subcontrol/item hover.
    QTest.mouseClick(window.settings_button, Qt.LeftButton)
    QTest.qWait(900)
    dlg = window._settings_dialog
    assert dlg is not None and dlg.isVisible(), "verify: settings not shown"
    if compensate_headless:
        _center_dialog(window, dlg)
        QApplication.setActiveWindow(dlg)
    dlg.categories_list.setCurrentRow(0)
    QTest.qWait(300)
    arrow_pos = _combo_arrow_pos(dlg.theme_combobox)
    _set_widget_hover(dlg.theme_combobox, arrow_pos)
    QTest.qWait(500)
    shot("09_combo_arrow_hover")
    _clear_widget_hover(dlg.theme_combobox, arrow_pos)

    dlg.theme_combobox.showPopup()
    QTest.qWait(600)
    view = dlg.theme_combobox.view()
    if compensate_headless:
        _normalize_popup(view.window())
    row = view.visualRect(view.model().index(1, 0)).center()
    _set_widget_hover(view.viewport(), row)
    QTest.qWait(500)
    shot("10_combo_item_hover")
    _clear_widget_hover(view.viewport(), row)
    dlg.theme_combobox.hidePopup()
    dlg.close()
    QTest.qWait(300)

    # Mask tutorial states: a second set crossing 1_1, then mask mode with a
    # hover, the first selection, a hover on the second strand and the
    # finished mask. The real run hovers with the genuine Windows pointer;
    # the recorder reproduces it with its in-process hover events.
    def canvas_hover(pt):
        if compensate_headless:
            _set_widget_hover(canvas, pt)
        else:
            from PyQt5.QtGui import QCursor
            QCursor.setPos(canvas.mapToGlobal(QPoint(pt[0], pt[1])))
        QTest.qWait(400)

    def canvas_drag(start, end):
        from PyQt5.QtCore import QPointF, QEvent
        from PyQt5.QtGui import QMouseEvent
        from PyQt5.QtWidgets import QApplication
        QTest.mousePress(canvas, Qt.LeftButton, pos=QPoint(*start))
        QTest.qWait(150)
        for i in range(1, 7):
            x = start[0] + (end[0] - start[0]) * i / 6
            y = start[1] + (end[1] - start[1]) * i / 6
            QApplication.sendEvent(canvas, QMouseEvent(
                QEvent.MouseMove, QPointF(x, y), Qt.LeftButton, Qt.LeftButton,
                Qt.NoModifier))
            QTest.qWait(40)
        QTest.mouseRelease(canvas, Qt.LeftButton, pos=QPoint(*end))
        QTest.qWait(500)

    QTest.mouseClick(window.layer_panel.add_new_strand_button, Qt.LeftButton)
    QTest.qWait(300)
    canvas_drag((620, 640), (700, 480))
    s21 = _strand_by_name(canvas, "2_1")
    assert s21 is not None, "verify: 2_1 missing"
    QTest.mouseClick(window.attach_button, Qt.LeftButton)
    QTest.qWait(300)
    end21 = (int(s21.end.x()), int(s21.end.y()))
    canvas_drag(end21, (end21[0] + 60, 140))
    assert _strand_by_name(canvas, "2_2") is not None, "verify: 2_2 missing"

    QTest.mouseClick(window.mask_button, Qt.LeftButton)
    QTest.qWait(400)
    p1 = _point_along(_strand_by_name(canvas, "1_1"), 0.25)
    canvas_hover(p1)
    shot("11_mask_hover_first")
    QTest.mouseClick(canvas, Qt.LeftButton, pos=QPoint(*p1))
    QTest.qWait(500)
    shot("12_mask_first_selected")
    p2 = _point_along(_strand_by_name(canvas, "2_2"), 0.75)
    canvas_hover(p2)
    shot("13_mask_hover_second")
    QTest.mouseClick(canvas, Qt.LeftButton, pos=QPoint(*p2))
    QTest.qWait(800)
    assert _strand_by_name(canvas, "1_1_2_2") is not None, "verify: mask missing"
    shot("14_mask_created")


def _run_verify_capture(mode):
    """Subprocess body for the recorder's headless reference states."""
    assert mode == "headless"
    app, window = _launch(headless=True)
    out_dir = os.path.join(VERIFY_ROOT, mode)
    from PyQt5.QtCore import QTimer

    def run():
        try:
            _verify_states(window, app, out_dir, compensate_headless=True)
            print("[verify] capture complete", flush=True)
        except Exception:
            import traceback
            traceback.print_exc()
        finally:
            faulthandler.cancel_dump_traceback_later()
            QTimer.singleShot(0, app.quit)

    QTimer.singleShot(900, run)
    app.exec_()
    os._exit(0)


def _run_main_reference_capture():
    """Execute src/main.py itself and capture the canonical UI states.

    This deliberately does not use ``_bootstrap_real_app`` or any recorder
    dialog/popup compensation. The only intervention after normal startup is
    the acceptance-test setup action: put the real client in a normal
    1920x1080 geometry and reset the splitter for that size.
    """
    import runpy
    from PyQt5.QtCore import QTimer, Qt
    from PyQt5.QtGui import QCursor
    from PyQt5.QtWidgets import QApplication

    _install_clean_profile()
    original_exec = QApplication.exec_

    def reference_exec(app):
        def capture():
            try:
                window = next(
                    (w for w in QApplication.topLevelWidgets()
                     if type(w).__name__ == "MainWindow"), None)
                assert window is not None, "main.py did not create MainWindow"

                # Equivalent to a user restoring the real window and sizing
                # its client to the canonical tutorial capture dimensions.
                window.setWindowState(Qt.WindowNoState)
                window.showNormal()
                window._initial_show_completed = True
                _place_window(window)
                app.processEvents()
                _place_window(window)
                if hasattr(window, "set_initial_splitter_sizes"):
                    window.set_initial_splitter_sizes()
                window.raise_()
                window.activateWindow()
                QCursor.setPos(10, 540)
                from PyQt5.QtTest import QTest
                QTest.qWait(500)
                print(f"[verify] main.py reference window "
                      f"{window.width()}x{window.height()} "
                      f"at {window.x()},{window.y()}", flush=True)
                _verify_states(window, app,
                               os.path.join(VERIFY_ROOT, "main"),
                               compensate_headless=False)
                print("[verify] capture complete", flush=True)
            except Exception:
                import traceback
                traceback.print_exc()
            finally:
                faulthandler.cancel_dump_traceback_later()
                QTimer.singleShot(0, app.quit)

        # main.py has startup placement timers through 500 ms. Run only
        # after those settle so the capture represents its normal end state.
        QTimer.singleShot(1400, capture)
        return original_exec()

    QApplication.exec_ = reference_exec
    sys.argv = [os.path.join(SRC_DIR, "main.py")]
    runpy.run_path(sys.argv[0], run_name="__main__")


def _compare_verify_runs():
    """Pixel-diff a real src/main.py run against the headless recorder."""
    for mode in ("main", "headless"):
        print(f"[verify] running {mode} capture...", flush=True)
        res = subprocess.run([sys.executable, os.path.abspath(__file__),
                              "--verify-run", mode],
                             capture_output=True, text=True)
        tail = "\n".join(res.stdout.splitlines()[-8:])
        print(tail, flush=True)
        if "capture complete" not in res.stdout:
            print(res.stderr[-1500:], flush=True)
            raise RuntimeError(f"{mode} capture failed")

    from PIL import Image, ImageChops
    vis_dir = os.path.join(VERIFY_ROOT, "main")
    hl_dir = os.path.join(VERIFY_ROOT, "headless")
    names = sorted(f for f in os.listdir(vis_dir) if f.endswith(".png"))
    headless_names = sorted(f for f in os.listdir(hl_dir)
                            if f.endswith(".png"))
    if names != headless_names:
        print(f"[verify] CAPTURE SET MISMATCH: {names} vs {headless_names}",
              flush=True)
        return False
    all_ok = True
    for name in names:
        a = Image.open(os.path.join(vis_dir, name)).convert("RGB")
        b = Image.open(os.path.join(hl_dir, name)).convert("RGB")
        if a.size != b.size:
            print(f"[verify] {name}: SIZE MISMATCH {a.size} vs {b.size}",
                  flush=True)
            all_ok = False
            continue
        diff = ImageChops.difference(a, b)
        bbox = diff.getbbox()
        if bbox is None:
            print(f"[verify] {name}: identical (diff=0)", flush=True)
        else:
            n_diff = sum(pixel != (0, 0, 0) for pixel in diff.getdata())
            extrema = diff.getextrema()
            max_delta = max(high for _low, high in extrema)
            print(f"[verify] {name}: DIFFERS - {n_diff} px, "
                  f"max_delta={max_delta}, bbox={bbox}",
                  flush=True)
            diff.save(os.path.join(VERIFY_ROOT, "diff_" + name))
            all_ok = False
    print(f"[verify] RESULT: {'PASS - pixel diff=0' if all_ok else 'FAIL'}",
          flush=True)
    return all_ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=sorted(SCENARIOS))
    parser.add_argument("--lang", choices=LANGUAGES, default="en",
                        help="interface and caption language of the clip")
    parser.add_argument("--test", action="store_true",
                        help="record only the first two steps (style check)")
    parser.add_argument("--verify", action="store_true",
                        help="compare src/main.py against the headless "
                             "recorder pixel by pixel")
    parser.add_argument("--verify-run", choices=("main", "headless"),
                        help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.verify_run:
        if args.verify_run == "main":
            _run_main_reference_capture()
        else:
            _run_verify_capture(args.verify_run)
        return
    if args.verify:
        ok = _compare_verify_runs()
        sys.exit(0 if ok else 1)
    if not args.scenario:
        parser.error("--scenario is required unless --verify is given")

    # Settings > OK also writes a copy of the settings to user_settings.txt in
    # the repository's root (SettingsDialog.save_settings_to_file). The
    # settings tutorial presses OK with the dark theme picked: put the file
    # back as it was once the clip is recorded.
    root_settings = os.path.join(ROOT_DIR, "user_settings.txt")
    try:
        with open(root_settings, "rb") as f:
            root_settings_before = f.read()
    except OSError:
        root_settings_before = None

    def restore_root_settings():
        try:
            if root_settings_before is None:
                if os.path.exists(root_settings):
                    os.remove(root_settings)
            else:
                with open(root_settings, "wb") as f:
                    f.write(root_settings_before)
        except OSError as e:
            print(f"[record] WARNING: could not restore {root_settings}: {e}",
                  flush=True)

    app, window = _launch(headless=True)

    out_dir = os.path.join(OUT_ROOT, LANG,
                           args.scenario + ("_test" if args.test else ""))
    os.makedirs(out_dir, exist_ok=True)
    rec = Recorder(window, out_dir)
    mouse = Mouse(rec, window)

    def run():
        ok = False
        try:
            prefix = {"settings": "s", "buttons": "b", "mask": "m",
                      "knot": "k", "agent": "a"}[args.scenario]
            # a_prompt, a_reply and a_suggest are what is typed and what
            # the model answers, not captions
            rec.caption_pt = rec.common_caption_size(
                [cap(k) for k in CAPTIONS[LANG] if k[0] == prefix
                 and k not in ("a_prompt", "a_reply", "a_suggest")],
                top_texts=[cap(k) for k in TOP_CAPTIONS
                           if k[0] == prefix])
            rec.tallest_caption = max(rec.caption_box_height(cap(k))
                                      for k in CAPTIONS[LANG] if k[0] == prefix
                                      and k not in ("a_prompt", "a_reply", "a_suggest"))
            print(f"[record] caption size {rec.caption_pt} pt, tallest box "
                  f"{rec.tallest_caption}px", flush=True)
            rec.start()
            SCENARIOS[args.scenario](window, app, rec, mouse, test_only=args.test)
            ok = True
        except Exception:
            import traceback
            traceback.print_exc()
        finally:
            rec.stop()
            faulthandler.cancel_dump_traceback_later()
            try:
                if rec.n > 0:
                    out_base = os.path.join(out_dir, args.scenario)
                    encode(rec.frames_dir, rec.n, rec.elapsed,
                           out_base,
                           scenario=None if args.test else args.scenario)
                    # A scenario that raised still gets encoded for
                    # inspection, but only a complete run replaces the
                    # shipped tutorial.
                    if ok and not args.test:
                        _publish_tutorial(out_base, args.scenario)
            except Exception:
                import traceback
                traceback.print_exc()
                ok = False
            restore_root_settings()
            print(f"[record] {'DONE' if ok else 'FAILED'}", flush=True)
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, app.quit)

    from PyQt5.QtCore import QTimer
    QTimer.singleShot(900, run)
    app.exec_()
    os._exit(0)


if __name__ == "__main__":
    main()
