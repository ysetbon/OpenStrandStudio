"""File names of an export: templates, safe names, overwriting, atomic writes.

Template fields: {project} {tab} {index} {index:03d} (any integer format)
{date} {width} {height}. ``{{`` and ``}}`` give literal braces. Anything
else in braces is kept as typed, so a typo never stops an export.
"""

import datetime
import os
import re
import tempfile

from .export_settings import OVERWRITE_ASK, OVERWRITE_RENAME, OVERWRITE_REPLACE, OVERWRITE_SKIP

_FIELD = re.compile(r'\{\{|\}\}|\{([a-z_]+)(?::([^{}]*))?\}')
INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {'CON', 'PRN', 'AUX', 'NUL'} | {'COM%d' % i for i in range(1, 10)} | {'LPT%d' % i for i in range(1, 10)}
MAX_NAME = 180


def safe_name(name):
    """A file name every system accepts: no characters Windows forbids, no
    trailing dots or spaces, no reserved device names."""
    name = INVALID_CHARS.sub('_', str(name)).strip().rstrip('. ')
    if not name:
        name = 'export'
    stem = name.split('.')[0]
    if stem.upper() in RESERVED:
        name = '_' + name
    return name[:MAX_NAME]


def expand_template(template, project='', tab='', index=1, width=0, height=0, date=None):
    """The file name (without extension) a template gives."""
    values = {'project': project, 'tab': tab, 'index': index, 'width': width, 'height': height,
              'date': (date or datetime.date.today()).isoformat()}

    def field(match):
        text = match.group(0)
        if text == '{{':
            return '{'
        if text == '}}':
            return '}'
        key, spec = match.group(1), match.group(2)
        if key not in values:
            return text
        value = values[key]
        if spec:
            try:
                return format(value, spec)
            except (ValueError, TypeError):
                return str(value)
        return str(value)
    return safe_name(_FIELD.sub(field, template or '{project}'))


def template_has_index(template):
    return bool(re.search(r'\{index(:[^{}]*)?\}', template or ''))


def unique_names(names):
    """The names with duplicates numbered: a, a_2, a_3 (case-insensitive,
    as Windows and macOS compare names)."""
    used = set()
    result = []
    for name in names:
        candidate, n = name, 2
        while candidate.casefold() in used:
            candidate = '%s_%d' % (name, n)
            n += 1
        used.add(candidate.casefold())
        result.append(candidate)
    return result


def free_name(folder, stem, extension, taken=()):
    """stem.ext, or stem_2.ext, stem_3.ext ... whichever is not taken: by a
    file on disk, or by a name in *taken* (the casefolded stems an export has
    already given out, whose files may not be written yet)."""
    name, n = stem, 2
    while os.path.exists(os.path.join(folder, name + extension)) or name.casefold() in taken:
        name = '%s_%d' % (stem, n)
        n += 1
    return os.path.join(folder, name + extension)


def resolve_target(path, policy, ask=None, taken=()):
    """Where to write *path* under an overwrite policy: the path, another
    free path, or None to skip it. ``ask(path)`` answers for OVERWRITE_ASK:
    'replace', 'skip', 'rename', 'replace_all', 'skip_all' or 'cancel'
    (None when nobody can be asked: then the file is skipped, never
    overwritten silently). Returns (path or None, new policy, cancelled)."""
    if not os.path.exists(path):
        return path, policy, False
    folder, name = os.path.split(path)
    stem, extension = os.path.splitext(name)
    if policy == OVERWRITE_REPLACE:
        return path, policy, False
    if policy == OVERWRITE_SKIP:
        return None, policy, False
    if policy == OVERWRITE_RENAME:
        return free_name(folder, stem, extension, taken), policy, False
    answer = ask(path) if ask is not None else 'skip'
    if answer == 'replace':
        return path, OVERWRITE_ASK, False
    if answer == 'replace_all':
        return path, OVERWRITE_REPLACE, False
    if answer == 'rename':
        return free_name(folder, stem, extension, taken), OVERWRITE_ASK, False
    if answer == 'skip_all':
        return None, OVERWRITE_SKIP, False
    if answer == 'cancel':
        return None, OVERWRITE_ASK, True
    return None, OVERWRITE_ASK, False


def temp_path_for(path):
    """A new temporary file next to *path* (same folder, so the final move
    is an atomic rename)."""
    folder = os.path.dirname(os.path.abspath(path)) or '.'
    os.makedirs(folder, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.' + os.path.basename(path) + '.', suffix='.part', dir=folder)
    os.close(fd)
    return temp


def _file_mode():
    """The permissions a new file gets here (the umask applied): a
    temporary file is made private, the finished file must not be."""
    if os.name == 'nt':
        return None
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


_MODE = _file_mode()


def commit(temp, path):
    """Move a finished temporary file onto its name."""
    if _MODE is not None:
        try:
            os.chmod(temp, _MODE)
        except OSError:
            pass
    os.replace(temp, path)


def discard(temp):
    try:
        if temp and os.path.exists(temp):
            os.remove(temp)
    except OSError:
        pass


def atomic_write_bytes(path, data):
    temp = temp_path_for(path)
    try:
        with open(temp, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        commit(temp, path)
    except BaseException:
        discard(temp)
        raise
