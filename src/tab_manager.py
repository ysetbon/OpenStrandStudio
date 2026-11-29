"""Tab session management for OpenStrand Studio.

MVP rule: there is only ONE live canvas. Each tab is, conceptually, a separate
OpenStrand session backed by its own project JSON. Switching tabs serializes the
current tab into memory (like a save) and restores the selected tab into the
existing canvas / layer panel (like a load).
"""

import copy
import os
from dataclasses import dataclass
from typing import Optional

from PyQt5.QtCore import QObject, pyqtSignal, Qt
from PyQt5.QtWidgets import QMessageBox

from dialog_lifetime import exec_and_free
from save_load_manager import serialize_project_state, apply_project_state
from project_settings import capture_project_settings, apply_project_settings
from tab_session_file import (build_session, empty_project_data, layer_count,
                              same_file, split_project_data, tab_project_data)
from translations import translations


@dataclass
class TabSession:
    id: str
    title: str
    file_path: Optional[str] = None
    dirty: bool = False
    project_state: Optional[dict] = None
    history_payload: Optional[dict] = None
    # The drawing settings (curvature, shadow, arrows, ...) this tab uses. None
    # for a tab never shown yet: it starts from the app's own settings.
    project_settings: Optional[dict] = None
    # When set, this is an unsaved "Untitled N" tab whose title is derived from
    # the current language (so it re-translates when the language changes). Tabs
    # with a file or a custom (renamed/duplicated) title leave this as None.
    untitled_index: Optional[int] = None
    # The undo manager's session id for this tab: its state files on disk are
    # named by it. Each tab keeps its own, so the files of every tab (not only
    # the one showing last) are still there for the History page after the
    # app closes. None for a tab never shown yet: it gets a new id.
    undo_session_id: Optional[str] = None
    # The session file (several tabs in one file) this tab was last saved in
    # or loaded from. Overwriting that file without this tab removes its saved
    # copy, and the tab is then unsaved again (see TabManager.file_written).
    session_path: Optional[str] = None


class TabManager(QObject):
    """Owns the list of TabSession objects and drives capture/restore against the
    single live canvas held by the main window."""

    # Emitted whenever the tab list or the active tab changes so the tab bar can
    # rebuild itself.
    changed = pyqtSignal()

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.tabs = []
        self.active_tab_id = None
        self._id_seq = 0
        self._untitled_counter = 0
        # Guards reentrancy: while capturing/restoring we ignore the undo
        # manager's state_saved signal so tab switches don't mark tabs dirty.
        self._busy = False

        # The first tab represents whatever is already on the canvas at startup.
        first = self._make_untitled_session()
        self.tabs.append(first)
        self.active_tab_id = first.id

    # ------------------------------------------------------------------ utils
    def _new_id(self):
        self._id_seq += 1
        return "tab-%d" % self._id_seq

    def _make_untitled_session(self):
        self._untitled_counter += 1
        idx = self._untitled_counter
        return TabSession(id=self._new_id(), title="", untitled_index=idx)

    def _tr(self, key, fallback=""):
        lang = getattr(self.main_window, 'language_code', 'en')
        return translations.get(lang, translations['en']).get(key, fallback)

    def title_for(self, session):
        """Resolve a tab's display title, translating "Untitled N" into the
        active language (file-backed/renamed tabs keep their stored title)."""
        if session.untitled_index is not None:
            return "%s %d" % (self._tr('untitled', 'Untitled'), session.untitled_index)
        return session.title

    def retranslate(self):
        """Called when the UI language changes so untitled tab titles refresh."""
        self.changed.emit()

    @property
    def canvas(self):
        return self.main_window.canvas

    @property
    def undo_mgr(self):
        lp = getattr(self.main_window, 'layer_panel', None)
        return getattr(lp, 'undo_redo_manager', None)

    @property
    def settings_dialog(self):
        return getattr(self.main_window, 'settings_dialog', None)

    def find(self, tab_id):
        for t in self.tabs:
            if t.id == tab_id:
                return t
        return None

    def get_active(self):
        return self.find(self.active_tab_id)

    # -------------------------------------------------------------- capturing
    def capture_active_session(self):
        """Serialize the current canvas into the active tab (in memory).

        Returns True on success. On failure, the corrupted snapshot is set to
        None (so a later restore degrades to an empty canvas instead of silently
        reverting to a *stale* snapshot) and False is returned so callers can
        refuse to switch away and warn the user.
        """
        active = self.get_active()
        if active is None:
            return True
        prev_busy = self._busy
        self._busy = True
        ok = True
        try:
            undo = self.undo_mgr
            if undo is not None:
                try:
                    payload = undo.export_history_payload()
                    if payload is None:
                        raise ValueError("export_history_payload returned None")
                    active.history_payload = payload
                    active.undo_session_id = undo.session_id
                except Exception:
                    active.history_payload = None
                    ok = False
            try:
                groups = {}
                glm = getattr(self.main_window, 'group_layer_manager', None)
                if glm is not None:
                    groups = glm.get_group_data()
                active.project_state = serialize_project_state(
                    self.canvas.strands, groups, self.canvas)
            except Exception:
                active.project_state = None
                ok = False
            try:
                active.project_settings = capture_project_settings(
                    self.canvas, self.settings_dialog)
            except Exception:
                pass  # the tab keeps the settings it had
        finally:
            self._busy = prev_busy
        return ok

    def open_undo_session_ids(self):
        """The undo session ids of the open tabs, the one showing included."""
        ids = {t.undo_session_id for t in self.tabs if t.undo_session_id}
        undo = self.undo_mgr
        if undo is not None and getattr(undo, 'session_id', None):
            ids.add(undo.session_id)
        return ids

    def _finish_mask_edit(self):
        """End a mask edit in progress, the way Escape does, before the canvas
        changes tabs. Otherwise its overlay and erase clicks would carry over
        to a strand that is not on the new tab. Erases already made stay."""
        panel = getattr(self.main_window, 'layer_panel', None)
        if panel is not None and getattr(panel, 'mask_editing', False):
            panel.exit_mask_edit_mode()
        canvas = self.canvas
        if canvas is not None and getattr(canvas, 'mask_edit_mode', False):
            canvas.exit_mask_edit_mode()

    def _capture_or_warn(self):
        """Capture the active tab; on failure warn the user and report False so
        the caller can abort (keeping the live canvas on the current tab)."""
        self._finish_mask_edit()
        if self.capture_active_session():
            return True
        QMessageBox.warning(
            self.main_window,
            self._tr('unsaved_tab_title', 'Unsaved changes'),
            self._tr('tab_capture_failed',
                     "This tab's contents could not be saved in memory, so "
                     "switching tabs was canceled to avoid losing work. Save "
                     "the project to a file first."))
        return False

    # -------------------------------------------------------------- restoring
    def _apply_session_settings(self, session):
        """Switch the drawing settings to the ones ``session`` uses, or to the
        app's own settings for a tab that has none yet. Done before the strands
        are loaded so they are built with the right curvature and shadow."""
        dialog = self.settings_dialog
        settings = session.project_settings if session is not None else None
        if settings is None and dialog is not None:
            settings = getattr(dialog, 'app_project_settings', None)
        if settings is None:
            return
        try:
            apply_project_settings(self.canvas, settings, dialog)
        except Exception:
            pass

    def _use_undo_session(self, session):
        """Point the undo manager at ``session``'s own state files (new ones for
        a tab never shown), leaving every other tab's files as they are."""
        undo = self.undo_mgr
        if undo is None or not hasattr(undo, 'use_session'):
            return
        session.undo_session_id = undo.use_session(session.undo_session_id)

    def restore_session(self, tab_id):
        """Load the given tab's serialized state back into the live canvas."""
        session = self.find(tab_id)
        if session is None:
            return
        prev_busy = self._busy
        self._busy = True
        try:
            self._apply_session_settings(session)
            self._use_undo_session(session)
            undo = self.undo_mgr
            payload = session.history_payload
            loaded = False
            if undo is not None and payload and payload.get("states"):
                try:
                    loaded = undo.import_history_payload(payload)
                except Exception:
                    loaded = False

            if loaded:
                self._post_restore_refresh()
            elif session.project_state and session.project_state.get("strands"):
                self._apply_project_state(session.project_state)
            else:
                self._load_empty_workspace()
        finally:
            self._busy = prev_busy

    def _post_restore_refresh(self):
        """Refresh layer panel and sync toolbar button state after a history
        payload restore (import_history_payload already loaded the canvas)."""
        mw = self.main_window
        canvas = self.canvas
        if hasattr(canvas, 'layer_panel') and canvas.layer_panel:
            canvas.layer_panel.refresh()
        self._sync_toolbar_buttons()
        canvas.update()

    def _apply_project_state(self, state):
        mw = self.main_window
        meta = apply_project_state(self.canvas, state)
        # Sync toolbar buttons from the loaded metadata
        if hasattr(mw, 'toggle_shadow_button'):
            mw.toggle_shadow_button.setChecked(meta.get("shadow_enabled", False))
        if hasattr(mw, 'toggle_control_points_button'):
            mw.toggle_control_points_button.setChecked(meta.get("show_control_points", False))
        # Restore layer lock state (the history-payload path does this via the
        # full state JSON; the project_state fallback must do it explicitly).
        lp = getattr(mw, 'layer_panel', None)
        if lp is not None:
            try:
                lp.apply_lock_state(meta.get("locked_layers", []) or [],
                                    meta.get("lock_mode", False))
            except Exception:
                pass
        if hasattr(self.canvas, 'layer_panel') and self.canvas.layer_panel:
            self.canvas.layer_panel.refresh()
        self.canvas.update()
        undo = self.undo_mgr
        if undo is not None:
            undo.clear_history(save_current=True)

    def _sync_toolbar_buttons(self):
        mw = self.main_window
        canvas = self.canvas
        if hasattr(mw, 'toggle_shadow_button'):
            mw.toggle_shadow_button.setChecked(getattr(canvas, 'shadow_enabled', False))
        if hasattr(mw, 'toggle_control_points_button'):
            mw.toggle_control_points_button.setChecked(getattr(canvas, 'show_control_points', False))

    def _load_empty_workspace(self):
        """Reset the live canvas / layer panel to a clean, empty session."""
        prev_busy = self._busy
        self._busy = True
        try:
            self._load_empty_workspace_impl()
        finally:
            self._busy = prev_busy

    def _load_empty_workspace_impl(self):
        mw = self.main_window
        canvas = self.canvas
        # Full canvas reset (clears strands/groups AND all transient interaction
        # state) so a new tab never inherits dangling references to the previous
        # tab's strands.
        if hasattr(canvas, 'reset_for_new_tab'):
            canvas.reset_for_new_tab()
        else:
            canvas.strands = []
            canvas.groups = {}
            if hasattr(canvas, 'strand_colors'):
                canvas.strand_colors.clear()
            canvas.selected_strand = None
            if hasattr(canvas, 'selected_strand_index'):
                canvas.selected_strand_index = None

        glm = getattr(mw, 'group_layer_manager', None)
        if glm is not None and hasattr(glm, 'group_panel'):
            try:
                glm.group_panel.clear_all()
                glm.group_panel.groups_loaded_from_json = False
            except Exception:
                pass

        lp = getattr(mw, 'layer_panel', None)
        if lp is not None:
            lp.set_counts = {}
            if hasattr(lp, 'set_colors'):
                lp.set_colors.clear()
            lp.current_set = 1
            if hasattr(lp, 'refresh'):
                lp.refresh()

        canvas.update()

        undo = self.undo_mgr
        if undo is not None:
            undo.clear_history(save_current=False)

    # ----------------------------------------------------------- tab actions
    def new_tab(self):
        if not self._capture_or_warn():
            return
        session = self._make_untitled_session()
        self.tabs.append(session)
        self.active_tab_id = session.id
        self._apply_session_settings(session)
        self._use_undo_session(session)
        self._load_empty_workspace()
        self.changed.emit()

    def duplicate_tab(self, tab_id):
        src = self.find(tab_id)
        if src is None:
            return
        if not self._capture_or_warn():
            return
        # Re-fetch the source after capture in case it was the active tab.
        src = self.find(tab_id)
        session = TabSession(
            id=self._new_id(),
            title="%s %s" % (self.title_for(src), self._tr('tab_copy_suffix', 'copy')),
            file_path=None,
            dirty=True,
            project_state=copy.deepcopy(src.project_state),
            history_payload=copy.deepcopy(src.history_payload),
            project_settings=copy.deepcopy(src.project_settings),
        )
        idx = self.tabs.index(src)
        self.tabs.insert(idx + 1, session)
        self.active_tab_id = session.id
        self.restore_session(session.id)
        session.dirty = True
        self.changed.emit()

    def switch_to_tab(self, tab_id):
        """Make ``tab_id`` the live tab. Returns True on success, False if the
        switch was refused (unknown tab, or capturing the current tab failed and
        the user was warned). Callers that go on to save/close rely on this."""
        if tab_id == self.active_tab_id:
            return True
        if self.find(tab_id) is None:
            return False
        if not self._capture_or_warn():
            return False
        self.active_tab_id = tab_id
        self.restore_session(tab_id)
        self.changed.emit()
        return True

    def close_tab(self, tab_id):
        """Close a tab, asking first about unsaved changes (unless the user turned
        that prompt off). Returns True when the tab is gone, False when it stays
        (unknown tab, Cancel, or a save that did not happen)."""
        session = self.find(tab_id)
        if session is None:
            return False

        # The tab the user is actually working on. Preserved across a save-switch
        # so closing a *background* tab returns them here instead of stranding
        # them on a neighbor of the closed tab.
        original_active_id = self.active_tab_id
        closing_active = (tab_id == original_active_id)
        if closing_active:
            # End a mask edit first: it records its erases (and marks the tab
            # unsaved) only when it ends, and the check below must see that.
            self._finish_mask_edit()

        # The user can opt out of the per-tab "unsaved changes" prompt in
        # Settings; when enabled, closing a dirty tab just discards it silently.
        skip_close_warning = getattr(self.canvas, 'skip_close_tab_warning', False)

        if session.dirty and not skip_close_warning:
            box = QMessageBox(self.main_window)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle(self._tr('unsaved_tab_title', 'Unsaved changes'))
            box.setText("%s\n\n%s" % (self.title_for(session),
                                      self._tr('unsaved_tab_title', 'Unsaved changes')))
            # Use app-translated button labels (Qt's standard Discard/Cancel
            # buttons ignore our translation table). Roles drive ordering and
            # make Esc map to Cancel.
            save_btn = box.addButton(self._tr('save', 'Save'), QMessageBox.AcceptRole)
            discard_btn = box.addButton(self._tr('discard', 'Discard'), QMessageBox.DestructiveRole)
            cancel_btn = box.addButton(self._tr('cancel', 'Cancel'), QMessageBox.RejectRole)
            box.setDefaultButton(save_btn)
            box.setEscapeButton(cancel_btn)
            # Mirror the button row for RTL languages (Hebrew).
            if getattr(self.main_window, 'language_code', 'en') == 'he':
                box.setLayoutDirection(Qt.RightToLeft)
            exec_and_free(box)
            clicked = box.clickedButton()
            if clicked is save_btn:
                # Make the tab being saved the live one, then save. If capturing
                # the current tab fails, switch_to_tab aborts (and warned the
                # user); we must NOT fall through to save_project(), which would
                # save the wrong (still-live) tab and then discard this tab's
                # unsaved work below.
                if tab_id != self.active_tab_id:
                    if not self.switch_to_tab(tab_id):
                        return False
                saved = False
                if hasattr(self.main_window, 'save_project'):
                    saved = self.main_window.save_project()
                # If the save dialog was canceled/failed, keep the tab and abort.
                if not saved:
                    return False
            elif clicked is not discard_btn:
                # Cancel, or the dialog dismissed without an explicit choice.
                return False

        idx = self.tabs.index(session)
        self.tabs.remove(session)

        if not self.tabs:
            # Never leave the user with no workspace.
            fresh = self._make_untitled_session()
            self.tabs.append(fresh)
            self.active_tab_id = fresh.id
            self._apply_session_settings(fresh)
            self._use_undo_session(fresh)
            self._load_empty_workspace()
        elif closing_active:
            # Closed the tab that was live: fall back to a neighbor.
            neighbor = self.tabs[min(idx, len(self.tabs) - 1)]
            self.active_tab_id = neighbor.id
            self.restore_session(neighbor.id)
        elif self.active_tab_id != original_active_id:
            # Closed a *background* tab, but a save-switch moved the live tab to
            # it; return the user to the tab they were originally working on.
            self.active_tab_id = original_active_id
            self.restore_session(original_active_id)

        self.changed.emit()
        return True

    def close_tabs(self, tab_ids, keep_id=None):
        """Close several tabs one by one through close_tab, so each one with unsaved
        changes still gets its own Save / Discard / Cancel prompt. Cancel (or a save
        that does not happen) stops the rest. When the active tab is among them, the
        user is first moved to *keep_id*. Returns how many tabs were closed."""
        ids = [tid for tid in tab_ids if self.find(tid) is not None]
        if keep_id is not None and self.active_tab_id in ids:
            if not self.switch_to_tab(keep_id):
                return 0
        closed = 0
        for tid in ids:
            if self.find(tid) is None:
                continue
            if not self.close_tab(tid):
                break
            closed += 1
        return closed

    def close_other_tabs(self, tab_id):
        """Close every tab but this one."""
        if self.find(tab_id) is None:
            return 0
        return self.close_tabs([t.id for t in self.tabs if t.id != tab_id], keep_id=tab_id)

    def close_tabs_after(self, tab_id):
        """Close the tabs after this one (to its right; to its left in RTL)."""
        session = self.find(tab_id)
        if session is None:
            return 0
        idx = self.tabs.index(session)
        return self.close_tabs([t.id for t in self.tabs[idx + 1:]], keep_id=tab_id)

    # ------------------------------------------------------------- tab order
    def move_tab(self, tab_id, new_index):
        """Put a tab at *new_index* (clamped); the others keep their order.
        Returns True when the order changed."""
        session = self.find(tab_id)
        if session is None:
            return False
        old = self.tabs.index(session)
        new_index = max(0, min(int(new_index), len(self.tabs) - 1))
        if old == new_index:
            return False
        self.tabs.insert(new_index, self.tabs.pop(old))
        self.changed.emit()
        return True

    def move_active_tab(self, step):
        """Move the active tab *step* places along the bar (Ctrl+Shift+PgUp/PgDn)."""
        session = self.get_active()
        if session is None:
            return False
        new_index = self.tabs.index(session) + step
        if not 0 <= new_index < len(self.tabs):
            return False
        return self.move_tab(session.id, new_index)

    def switch_relative(self, step):
        """Switch to the tab *step* places along the bar, wrapping (Ctrl+Tab)."""
        if len(self.tabs) < 2:
            return False
        session = self.get_active()
        idx = self.tabs.index(session) if session is not None else 0
        return self.switch_to_tab(self.tabs[(idx + step) % len(self.tabs)].id)

    # ---------------------------------------------------------- dirty tracking
    def mark_active_dirty(self, *args):
        if self._busy:
            return
        active = self.get_active()
        if active is not None and not active.dirty:
            active.dirty = True
            self.changed.emit()

    def mark_active_saved(self, file_path=None):
        self.mark_tab_saved(self.active_tab_id, file_path)

    def mark_tab_saved(self, tab_id, file_path=None):
        """The tab now matches a file on disk: clean, and named after it."""
        session = self.find(tab_id)
        if session is not None:
            session.dirty = False
            if file_path:
                session.session_path = None  # its saved copy is this file now
                session.file_path = file_path
                # Use the file name (without extension) as the tab title; it is no
                # longer an auto-translated "Untitled N" tab.
                session.title = os.path.splitext(os.path.basename(file_path))[0]
                session.untitled_index = None
            self.changed.emit()

    def mark_tabs_saved(self, tab_ids, session_path=None):
        """These tabs were written into the session file ``session_path``:
        clean, names kept."""
        if session_path:
            self.file_written(session_path, kept=tab_ids)
        changed = False
        for tab_id in tab_ids:
            session = self.find(tab_id)
            if session is None:
                continue
            if session_path:
                session.session_path = session_path
            if session.dirty:
                session.dirty = False
                changed = True
        if changed:
            self.changed.emit()

    def file_written(self, path, kept=()):
        """``path`` has just been overwritten. A tab whose saved copy was in
        that file, as part of a session, and which is not among the ``kept``
        tab ids written into it this time, has no saved copy any more: it is
        unsaved again, so closing it asks first. Returns those tabs.

        Without this, saving tabs A and C over the file that holds A, B and C
        would drop B from the file while B still looked saved."""
        kept = set(kept)
        lost = [t for t in self.tabs
                if t.id not in kept and same_file(t.session_path, path)]
        for session in lost:
            session.session_path = None
            session.dirty = True
        if lost:
            self.changed.emit()
        return lost

    # ------------------------------------------------- saving several tabs
    def capture_for_save(self):
        """Bring the active tab's in-memory snapshot up to date, so every tab
        can be written from memory. False (after a warning) when that failed."""
        return self._capture_or_warn()

    def tab_file_data(self, tab_id):
        """What Save writes for this tab alone, from its snapshot in memory
        (call capture_for_save first when the tab is the active one). A tab
        with nothing captured (never shown, and nothing readable behind it)
        is an empty design. None for an unknown tab."""
        session = self.find(tab_id)
        if session is None:
            return None
        data = tab_project_data(session.history_payload, session.project_state,
                                session.project_settings)
        if data is None:
            data = empty_project_data(session.project_settings)
        return data

    def tab_layer_count(self, tab_id):
        """How many layers the tab holds, or None when that is not known."""
        session = self.find(tab_id)
        if session is None:
            return None
        if tab_id == self.active_tab_id:
            return len(getattr(self.canvas, 'strands', []) or [])
        return layer_count(session.history_payload, session.project_state)

    def session_file_data(self, tab_ids):
        """One session file holding these tabs, in tab-bar order whatever the
        order of ``tab_ids``. The active tab stays the active one when it is
        among them."""
        wanted = set(tab_ids)
        chosen = [t for t in self.tabs if t.id in wanted]
        active_index = 0
        for index, session in enumerate(chosen):
            if session.id == self.active_tab_id:
                active_index = index
        return build_session(
            [(self.title_for(t), self.tab_file_data(t.id)) for t in chosen],
            active_index)

    def replace_with_session(self, data, session_path=None):
        """Close the open tabs and open the ones in a session file (the parsed
        JSON, read from ``session_path``), showing the tab that was active when
        it was saved. Returns False, changing nothing, when the file holds no
        tab.

        The caller asks about unsaved changes first: nothing is asked here."""
        entries = [e for e in data.get("tabs", []) if isinstance(e, dict)]
        if not entries:
            return False
        sessions = []
        for entry in entries:
            title = entry.get("title")
            title = title.strip() if isinstance(title, str) else ""
            if title:
                session = TabSession(id=self._new_id(), title=title)
            else:
                session = self._make_untitled_session()
            (session.history_payload, session.project_state,
             session.project_settings) = split_project_data(entry.get("project"))
            session.session_path = session_path
            sessions.append(session)
        try:
            index = int(data.get("active_index", 0))
        except (TypeError, ValueError):
            index = 0
        index = max(0, min(index, len(sessions) - 1))

        self._finish_mask_edit()
        self.tabs = sessions
        self.active_tab_id = sessions[index].id
        self.restore_session(self.active_tab_id)
        self.changed.emit()
        return True
