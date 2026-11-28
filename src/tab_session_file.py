"""The file Save writes when several tabs are open: all of them in one JSON.

    {
      "type": "OpenStrandStudioSession",
      "version": 1,
      "active_index": 1,
      "tabs": [
        {"title": "woven_heart", "project": { ...a single-tab project file... }},
        ...
      ]
    }

Each "project" is exactly what Save writes for one tab on its own (the undo
history with the drawing settings, or a plain snapshot), so one tab can be
lifted out of a session file and opened as an ordinary project, and old
single-tab files are untouched by any of this.
"""

import json
import os
import tempfile

from project_settings import PROJECT_SETTINGS_KEY, read_project_settings
from save_load_manager import SafeJSONEncoder

SESSION_TYPE = "OpenStrandStudioSession"
SESSION_VERSION = 1


def is_session_file(data):
    """True for the parsed JSON of a session file (see the module docstring)."""
    return (isinstance(data, dict) and data.get("type") == SESSION_TYPE
            and isinstance(data.get("tabs"), list))


def tab_project_data(history_payload, project_state, project_settings):
    """What Save writes for one tab, from the tab's in-memory snapshot.

    The undo history when the tab has one (the file then reopens with its
    undo / redo steps), else the plain snapshot; None for a tab with nothing
    captured. The drawing settings sit at the top level, as in a file saved
    from the canvas."""
    if isinstance(history_payload, dict) and history_payload.get("states"):
        data = dict(history_payload)
    elif isinstance(project_state, dict):
        data = dict(project_state)
    else:
        return None
    if project_settings is not None:
        data[PROJECT_SETTINGS_KEY] = project_settings
    return data


def empty_project_data(project_settings=None):
    """The project file of a tab with nothing on it and nothing captured (a
    tab whose entry in a session file could not be read, say): it saves, and
    opens again, as an empty design."""
    data = {
        "strands": [],
        "groups": {},
        "strand_colors": {},
        "selected_strand_name": None,
        "locked_layers": [],
        "lock_mode": False,
        "show_control_points": False,
        "shadow_overrides": {},
    }
    if project_settings is not None:
        data[PROJECT_SETTINGS_KEY] = project_settings
    return data


def same_file(path_a, path_b):
    """True when two paths name the same file (neither has to exist)."""
    if not path_a or not path_b:
        return False
    def normal(path):
        # realpath, not abspath: a file reached through a symlinked folder
        # and through the real folder is one file
        return os.path.normcase(os.path.realpath(path))
    return normal(path_a) == normal(path_b)


def split_project_data(project):
    """The reverse of tab_project_data: (history_payload, project_state,
    project_settings) for one tab of a session file. Anything unreadable comes
    back as None, which opens as an empty tab."""
    if not isinstance(project, dict):
        return None, None, None
    settings = read_project_settings(project)
    if project.get("states"):
        return project, None, settings
    if "strands" in project:
        return None, project, settings
    return None, None, settings


def build_session(tabs, active_index=0):
    """The session file for ``tabs``, a list of (title, project data) pairs in
    tab order."""
    count = len(tabs)
    return {
        "type": SESSION_TYPE,
        "version": SESSION_VERSION,
        "active_index": max(0, min(int(active_index), count - 1)) if count else 0,
        "tabs": [{"title": title, "project": project} for title, project in tabs],
    }


def layer_count(history_payload, project_state):
    """How many layers a tab holds, from its snapshot; None when unknown."""
    if isinstance(project_state, dict) and isinstance(project_state.get("strands"), list):
        return len(project_state["strands"])
    if isinstance(history_payload, dict):
        current = history_payload.get("current_step")
        for entry in history_payload.get("states") or []:
            if isinstance(entry, dict) and entry.get("step") == current:
                strands = (entry.get("data") or {}).get("strands")
                if isinstance(strands, list):
                    return len(strands)
    return None


def write_then_replace(path, write):
    """Save to ``path`` without ever leaving it half-written.

    ``write(temporary_path)`` writes the whole file to a temporary path beside
    ``path`` and returns True when it did; only then does that file take the
    place of ``path``. A save that fails (returns False or raises) leaves the
    file that was there untouched and no temporary file behind. Writing
    straight into the file would empty it first, so a full disk in the middle
    of a save would destroy the last good copy of everything in it.

    Returns True only when ``path`` now holds the new file."""
    temporary = None
    try:
        folder = os.path.dirname(os.path.abspath(path))
        handle, temporary = tempfile.mkstemp(prefix='.' + os.path.basename(path) + '.', suffix='.tmp', dir=folder)
        os.close(handle)
        if not write(temporary):
            raise OSError("the file was not written")
        # mkstemp makes the file private to the user; give it the permissions
        # an ordinary save would have (the old file's, when there is one).
        try:
            mode = os.stat(path).st_mode & 0o777
        except OSError:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
        try:
            os.chmod(temporary, mode)
        except OSError:
            pass
        os.replace(temporary, path)
        return True
    except Exception:
        if temporary is not None:
            try:
                os.remove(temporary)
            except OSError:
                pass
        return False


def write_json(path, data):
    """Write ``data`` to ``path`` as JSON; True on success. A failed save
    leaves the file that was there untouched (see write_then_replace)."""
    try:
        text = json.dumps(data, indent=2, cls=SafeJSONEncoder)
    except Exception:
        return False

    def write(temporary):
        with open(temporary, "w", encoding="utf-8") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        return True
    return write_then_replace(path, write)
