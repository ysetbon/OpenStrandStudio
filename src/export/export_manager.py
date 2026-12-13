"""The Advanced Export entry point of the main window.

``open_advanced_export(main_window)`` shows the dialog for the window's tabs
and frees it when it closes (dialog_lifetime.exec_and_free, like the app's
other dialogs). Nothing about the window changes: the active tab, its undo
history, its selection, zoom and pan, and its saved/unsaved state are as
they were.
"""


def open_advanced_export(main_window):
    from dialog_lifetime import exec_and_free
    from .export_dialog import ExportDialog
    language = getattr(main_window, 'language_code', 'en')
    theme = getattr(main_window, 'current_theme', 'default')
    dialog = ExportDialog(main_window, language, theme)
    exec_and_free(dialog)
    return dialog.last_summary
