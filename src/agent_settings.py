"""The model settings (Settings > Models): the user's API key for each provider
(Anthropic, OpenAI, xAI, Moonshot, DeepSeek, Alibaba Cloud), the model to use,
whether what the agent makes is shared with the developer, and what the requests
have cost in all on this computer.

Kept in claude.json in the OpenStrand Studio settings folder, on this computer
only, and never in project files or user_settings.txt. The API keys go in the
system's own password store when there is one (macOS Keychain, Windows
Credential Manager, the Secret Service on Linux, through the keyring package):
claude.json then only says which providers have a key there. Without one they
stay in claude.json, which is readable by the user alone on macOS and Linux.
"""
import datetime
import importlib.util
import json
import os
import sys
import tempfile
import time


def _providers():
    """openstrand/providers.py, the one list of models and providers the agent uses too:
    the agent's own module when it runs here, else loaded on its own (not the openstrand
    package, which puts scripts/ on the path)."""
    if 'openstrand.providers' in sys.modules:
        return sys.modules['openstrand.providers']
    if getattr(sys, 'frozen', False):  # an installed app: the package is inside it
        from openstrand import providers as module
        return module
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'openstrand', 'providers.py')
    spec = importlib.util.spec_from_file_location('openstrand_providers', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    providers = _providers()
except (OSError, ImportError, AttributeError):  # a build without the source folder: Claude only
    providers = None

if providers is not None:
    MODELS = [(m.id, m.label) for m in providers.MODELS.values()]  # (model id, its name)
    PROVIDERS = providers.PROVIDERS
else:
    MODELS = [('claude-sonnet-5-5', 'Claude Sonnet 5.5'), ('claude-haiku-5-5', 'Claude Haiku 5.5')]
    PROVIDERS = {}
DEFAULT_MODEL = MODELS[0][0]


def catalog():
    """What the last Refresh models found ({} before the first): see providers.use_catalog."""
    return read_catalog()[0]


def read_catalog():
    """(catalog, problem): catalog as catalog() gives it ({} when it cannot be read), problem
    what kept it from being read ('OSError: ...', 'ValueError: ...'), or None: no settings
    file yet is no problem (nothing was saved)."""
    problem = None
    for attempt in range(READ_TRIES):  # held, or half written, for a moment: as _read does
        try:
            with open(settings_path(), 'r', encoding='utf-8') as f:
                data = json.load(f)
            break
        except FileNotFoundError:
            return {}, None
        except (OSError, ValueError) as e:
            problem = f'{type(e).__name__}: {e}'
        if attempt < READ_TRIES - 1:
            time.sleep(0.03 * (attempt + 1))
    else:
        return {}, problem
    return _catalog_of(data)


def _catalog_of(data):
    """(catalog, problem) from what claude.json holds, as read_catalog gives them."""
    if not isinstance(data, dict):
        return {}, f'TypeError: the settings are a {type(data).__name__}, not an object'
    found = data.get('catalog')
    if found is None or isinstance(found, dict):
        return found or {}, None  # none saved yet: no problem
    return {}, f'TypeError: the saved model list is a {type(found).__name__}, not an object'


def models(data=None):
    """[(model id, name)] offered now: the built-in models, with what the last Refresh
    found (new ones added, ones a provider no longer offers hidden), less those of the
    providers based in China unless the person allowed them (data: claude.json's, read
    when not given)."""
    if providers is None:
        return list(MODELS)
    # The list in what was read already (load() reads the file once): a second read could
    # find the file held while the app writes it, and take every model Refresh found away.
    providers.use_catalog(_catalog_of(data)[0] if isinstance(data, dict) and 'catalog' in data else catalog())
    china = (_read() if data is None else data).get('allow_china') is True
    return [(m.id, m.label) for m in providers.MODELS.values() if china or not based_in_china(m.provider)]


def own_keys(current=None):
    """Every API key this app knows of, saved or set in the environment, whatever its shape:
    agent_sharing cuts each one out of anything shared (an answer may repeat a key)."""
    current = load() if current is None else current
    keys = set(current['keys'].values())
    keys.update(os.environ.get(spec.env, '').strip() for spec in PROVIDERS.values() if spec.env)
    return sorted(key for key in keys if key)


def _switched_on(data):
    """Whether claude.json's own data leaves the agent on: the one switch in Settings > Models
    (models_on). An earlier version had a second box that hid the agent (show_button); a
    person who had unticked it finds the agent off, until they tick the switch."""
    return data.get('models_on', True) is not False and data.get('show_button', True) is not False


def sharing_on():
    """Whether a share may go now: the person said yes and has not turned it (or the agent) off.
    Read from claude.json alone (no password store), so a background thread can ask it."""
    data = _read()
    return data.get('share') is True and _switched_on(data)


def based_in_china(provider):
    spec = PROVIDERS.get(provider)
    return getattr(spec, 'country', '') == 'CN'


def refusal(provider=None, data=None):
    """Why nothing may be sent to provider now, as Settings > Models says (a sentence), or
    None when it may. provider None: a share with the developer, refused only while the
    agent is off. providers.POLICY: every request asks this just before it leaves."""
    data = _read() if data is None else data
    if data.get(UNREADABLE) is True:
        return ('The OpenStrand agent is turned off: the OpenStrand Studio settings (claude.json) could not '
                'be read. Tick "Use the OpenStrand agent" in Settings > Models to turn it on again')
    if not _switched_on(data):
        return ('The OpenStrand agent is turned off in OpenStrand Studio (Settings > Models): nothing is '
                'sent to any AI model')
    if provider and based_in_china(provider) and data.get('allow_china') is not True:
        name = PROVIDERS[provider].name
        return (f'{name} is turned off in OpenStrand Studio (Settings > Models): models from companies based '
                'in China are only used once the person allows them')
    return None


if providers is not None:
    providers.POLICY = refusal  # the agent's own copy too, when it imports this module


def model_info(model):
    """The model's entry (new, retiring, estimated price), or None."""
    return providers.MODELS.get(model) if providers is not None else None


def fetch_catalog():
    """Ask each provider with a saved key (or its environment variable) which models it
    offers now. Network only, nothing changes: call it off the main thread, then hand
    the answer to apply_catalog."""
    keys = dict(load()['keys'])
    for key, spec in PROVIDERS.items():
        if not keys.get(key):
            keys[key] = os.environ.get(spec.env, '').strip()
    data = _read()  # only the providers Settings > Models allows are asked
    return providers.refresh({k: v for k, v in keys.items() if v and refusal(k, data) is None})


def refresh_due(hours=24):
    """Whether the automatic Refresh models should run: some provider has a key, and the
    last refresh (by hand or not) is older than hours, or there was none."""
    current = load()
    data = _read()
    keyed = any((current['keys'].get(k) or os.environ.get(spec.env, '').strip()) and refusal(k, data) is None
                for k, spec in PROVIDERS.items())
    if not keyed or providers is None:
        return False
    stamp = (current.get('catalog') or {}).get('refreshed') or ''
    try:
        last = datetime.datetime.strptime(stamp, '%Y-%m-%d %H:%M')
    except ValueError:
        return True
    return datetime.datetime.now() - last >= datetime.timedelta(hours=hours)


def apply_catalog(found):
    """Keep what fetch_catalog found and offer it; move off the saved model if it is no
    longer offered. A provider that failed this time keeps what it said last time.
    Returns {'hidden': ids, 'new': ids, 'retiring': ids, 'switched': id or None}."""
    current = load()
    before = (current.get('catalog') or {}).get('providers') or {}
    found = dict(found, providers=dict(found.get('providers') or {}))
    for provider, answer in list(found['providers'].items()):
        if answer.get('error') and isinstance((before.get(provider) or {}).get('models'), list):
            found['providers'][provider] = dict(before[provider], error=answer['error'])
    gone = (current.get('catalog') or {}).get('gone')
    if isinstance(gone, dict) and gone:  # a model a request found gone stays out, whatever is listed
        found['gone'] = dict(gone)
    provider = provider_of_any(current['model'])  # before it can leave the list
    hidden = providers.use_catalog(found)
    switched = _move_off(current, provider)
    current['catalog'] = found
    if not current.get(UNREADABLE):  # never over settings that could not be read
        _write(current)
    offered = providers.MODELS.values()
    return {'hidden': hidden, 'new': [m.id for m in offered if m.new],
            'retiring': [m.id for m in offered if m.retiring], 'switched': switched}


def _move_off(current, provider=None):
    """Put current (load's dict) on another model when its own is no longer offered: the
    first of the same provider (provider: its own, when known), else the first offered.
    Returns the new model, or None."""
    if current['model'] in providers.MODELS:
        return None
    provider = provider or provider_of_any(current['model'])
    same = [m.id for m in providers.MODELS.values() if m.provider == provider]
    current['model'] = (same or list(providers.MODELS) or [DEFAULT_MODEL])[0]
    return current['model']


def mark_gone(model, why=''):
    """A request found model is not served (any more): keep it out of the list from now on,
    and move the saved model off it. Returns {'saved': whether claude.json now says so,
    'switched': the model now saved, or None if unchanged}."""
    if providers is None or not model:
        return {'saved': False, 'switched': None}
    current = load()
    provider = provider_of_any(current['model'])  # before it leaves the list
    found = dict(current.get('catalog') or {})
    found['gone'] = dict(found.get('gone') or {})
    found['gone'][model] = f"{time.strftime('%Y-%m-%d')}: {why}".strip(': ')[:300]
    current['catalog'] = found
    providers.use_catalog(found)
    switched = _move_off(current, provider)
    if current.get(UNREADABLE):  # never over settings that could not be read
        return {'saved': False, 'switched': None}
    _write(current)
    return {'saved': True, 'switched': switched}


def provider_of_any(model, data=None):
    """The provider of a model, offered now or not: built in, listed in the saved catalog
    (data: claude.json's, when given), else by the look of its id ('gemini-...': Google)."""
    if providers is not None:
        for table in (providers.MODELS, providers.BUILTIN):
            if model in table:
                return table[model].provider
        listed = ((data or {}).get('catalog') or {}).get('providers') if isinstance(data, dict) else None
        for provider, answer in (listed if isinstance(listed, dict) else {}).items():
            rows = answer.get('models') if isinstance(answer, dict) else None
            if provider in PROVIDERS and any(isinstance(r, dict) and r.get('id') == model for r in rows or []):
                return provider
        found = providers.family_of(model)
        if found:
            return found
    return 'anthropic'


def provider_of(model):
    """The provider key of a model ('anthropic' when unknown)."""
    if providers is not None and model in providers.MODELS:
        return providers.MODELS[model].provider
    return 'anthropic'
DEFAULT_MAX_COST = 2.00     # USD one request may spend before it stops
MAX_COST_RANGE = (0.10, 20.00)
DEFAULT_SESSION_LIMIT = 10.00  # USD all requests may spend before the app is restarted
SESSION_LIMIT_RANGE = (0.50, 500.00)
EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max')  # how long the agent may think
DEFAULT_EFFORT = 'high'
MODES = ('ask', 'auto')  # ask before opening a design, or open it at once (plan mode is never kept)
DEFAULT_MODE = 'auto'
# The agent panel's size, as the person dragged it: the conversation's height and how far
# each side of the panel is pulled in from the canvas edges (its hidden top edge and corners).
DEFAULT_CONVERSATION_HEIGHT = 170
MIN_CONVERSATION_HEIGHT = 60
FILE_NAME = 'claude.json'
KEYCHAIN_SERVICE = 'OpenStrandStudio'  # the keys' entries in the password store: this, and the provider


# ------------------------------------------------------------ the password store
_found = []  # [the keyring backend to use, or None], once looked for
_cache = {}  # provider -> its key as read from (or written to) the store by this process
# Providers whose key the store would not give this process (locked, or access refused).
# Their keys are still there: nothing may take them off the store or out of claude.json's list.
_unreadable = set()


def keychain():
    """The system's password store, or None: keyring not installed, no secure store on this
    computer (keyring's 'fail' backend, or one that keeps its own files), or
    OPENSTRAND_KEYCHAIN=off (the tests, which must never touch the real one)."""
    if os.environ.get('OPENSTRAND_KEYCHAIN', '').strip().lower() in ('off', '0', 'no', 'false'):
        return None
    if not _found:
        _found.append(_find_keychain())
    return _found[0]


def _find_keychain():
    try:
        import keyring
        from keyring.backends import chainer, fail
        backend = keyring.get_keyring()
        first = backend
        if isinstance(backend, chainer.ChainerBackend):
            chained = list(backend.backends)
            first = chained[0] if chained else fail.Keyring()
        if isinstance(first, fail.Keyring) or float(getattr(first, 'priority', 0) or 0) < 1:
            return None
        if type(first).__module__.startswith('keyrings.alt'):  # plain files of its own: no better than ours
            return None
        return backend
    except Exception:  # noqa: BLE001 - no keyring, or a store that cannot be reached
        return None


def key_storage():
    """'keychain' when the keys go in the system's password store, else 'file'."""
    return 'keychain' if keychain() is not None else 'file'


def _stored_key(store, provider):
    """The provider's key from the store, '' when there is none or it cannot be read now
    (locked, or access refused: _unreadable, and asked again next time)."""
    if provider not in _cache:
        try:
            _cache[provider] = str(store.get_password(KEYCHAIN_SERVICE, provider) or '').strip()
        except Exception:  # noqa: BLE001
            _unreadable.add(provider)
            return ''
        _unreadable.discard(provider)
    return _cache[provider]


def _store_key(store, provider, key):
    """Put the key in the store (when it is not there already); False if that failed."""
    if _cache.get(provider) == key:
        return True
    try:
        store.set_password(KEYCHAIN_SERVICE, provider, key)
    except Exception:  # noqa: BLE001
        _cache.pop(provider, None)
        return False
    _cache[provider] = key
    _unreadable.discard(provider)
    return True


def _forget_key(store, provider):
    _cache.pop(provider, None)
    _unreadable.discard(provider)
    try:
        store.delete_password(KEYCHAIN_SERVICE, provider)
    except Exception:  # noqa: BLE001 - not there: nothing to remove
        pass


def settings_directory():
    """The OpenStrand Studio settings folder (as main.get_settings_directory)."""
    app_name = 'OpenStrandStudio'
    if sys.platform.startswith('darwin'):
        return os.path.join(os.path.expanduser('~/Library/Application Support'), app_name)
    appdata = os.environ.get('APPDATA', '')
    if appdata or sys.platform.startswith('win'):
        return os.path.join(appdata, app_name)
    return os.path.join(os.path.expanduser('~/.config'), app_name)


def settings_path():
    return os.path.join(settings_directory(), FILE_NAME)


def skills_directory():
    """The folder of the person's own skills for the agent (openstrand/skills.py): one
    Markdown file each. It is made, with an example in it, when they first open it."""
    return os.path.join(settings_directory(), 'skills')


def _names(value):
    """A saved list of names, cleaned: the skills switched off."""
    return sorted({str(name) for name in value if str(name).strip()}) if isinstance(value, list) else []


def _cost(value):
    return _range(value, MAX_COST_RANGE, DEFAULT_MAX_COST)


def _range(value, limits, default):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    if value != value:  # NaN
        return default
    return min(max(value, limits[0]), limits[1])


def _panel(value):
    """The panel's saved size, {'height', 'left', 'right'} in px, whole and in range; the
    defaults (170 px, full width) for anything missing or unreadable."""
    value = value if isinstance(value, dict) else {}

    def whole(key, low, high, default):
        try:
            number = int(value.get(key, default))
        except (TypeError, ValueError, OverflowError):
            return default
        return max(low, min(high, number))
    return {'height': whole('height', MIN_CONVERSATION_HEIGHT, 4000, DEFAULT_CONVERSATION_HEIGHT),
            'left': whole('left', 0, 10000, 0), 'right': whole('right', 0, 10000, 0)}


def _money(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    return value if value > 0 and value == value and value != float('inf') else 0.0


UNREADABLE = 'unreadable'  # in what _read gives when claude.json is there and cannot be read
READ_TRIES = 4  # another program may hold claude.json, or be writing it, for a moment


def _read():
    """What claude.json holds: {} while there is no file (nothing saved yet: the defaults).
    A file that is there and cannot be read (held or half written for a moment, or damaged)
    is asked for again a few times. If it still cannot be read, what comes back says AI
    models are off (and UNREADABLE): a switch the person turned off never turns itself on
    because its file could not be read. Ticking it again in Settings writes the file anew."""
    for attempt in range(READ_TRIES):
        try:
            with open(settings_path(), 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            pass
        if attempt < READ_TRIES - 1:
            time.sleep(0.03 * (attempt + 1))
    return {'models_on': False, UNREADABLE: True}


def agent_on(current=None):
    """Whether the agent is there at all: its button, Ctrl+J, its panel and the openstrand
    agent command. One switch in Settings > Models says so (models_on); off is off
    everywhere: no button, no panel, no agent command, nothing sent to any model."""
    current = load() if current is None else current
    return bool(current['models_on'])


def load():
    """{'api_key', 'keys', 'model', 'web', 'max_cost', 'spent', 'spent_since', 'models_on',
    'share', ...}; empty key when none is saved.

    spent is what every request has cost in all, in USD, since spent_since
    (an ISO date, empty before the first request). models_on is False when
    Settings > Models turns the agent off altogether. Its panel always starts closed.
    share: whether what the model makes goes to the developer (agent_sharing): None until
    the person is asked, then True or False. gallery: whether the developer may show their
    new designs in the public gallery, the same way (it only counts while share is on). Keys saved in claude.json by an earlier
    version move to the password store here, once there is one."""
    data = _read()
    model = data.get('model')
    offered = [m for m, _ in models(data)]
    if model not in offered:
        # No longer offered (old, retired, found gone): the first model of its own provider,
        # else the default. Its provider from the saved catalog too: it has left MODELS.
        provider = provider_of_any(model, data) if model else None
        same = [m for m in offered if providers is not None and provider_of(m) == provider]
        model = same[0] if same else DEFAULT_MODEL if DEFAULT_MODEL in offered else (offered or [DEFAULT_MODEL])[0]
    keys = {str(k): str(v).strip() for k, v in (data.get('api_keys') or {}).items()
            if isinstance(data.get('api_keys'), dict) and str(v or '').strip()}
    if str(data.get('api_key') or '').strip():
        keys['anthropic'] = str(data.get('api_key')).strip()
    in_file = bool(keys)
    stored = [str(p) for p in data.get('keychain') or [] if isinstance(data.get('keychain'), list)]
    store = keychain() if (stored or in_file) else None
    for provider in stored if store is not None else ():
        key = _stored_key(store, provider)
        if key:
            keys.setdefault(provider, key)
    current = {'api_key': keys.get('anthropic', ''), 'keys': keys, 'model': model,
               'catalog': data.get('catalog') if isinstance(data.get('catalog'), dict) else {},
               'web': data.get('web', True) is not False,
               'max_cost': _cost(data.get('max_cost', DEFAULT_MAX_COST)),
               'spent': _money(data.get('spent')), 'spent_since': str(data.get('spent_since') or ''),
               'effort': data.get('effort') if data.get('effort') in EFFORTS else DEFAULT_EFFORT,
               'session_limit': _range(data.get('session_limit', DEFAULT_SESSION_LIMIT), SESSION_LIMIT_RANGE,
                                       DEFAULT_SESSION_LIMIT),
               'mode': data.get('mode') if data.get('mode') in MODES else DEFAULT_MODE,
               'share': data.get('share') if data.get('share') in (True, False) else None,
               'gallery': data.get('gallery') if data.get('gallery') in (True, False) else None,
               'models_on': _switched_on(data),
               'allow_china': data.get('allow_china') is True,
               # The skills the person switched off: the agent is not told of them.
               'skills_off': _names(data.get('skills_off')),
               'panel': _panel(data.get('panel')),
               # Whether the panel has pointed to Settings > Button Guide for its keys (once, ever).
               'keys_hint': data.get('keys_hint') is True}
    if data.get(UNREADABLE) is True:  # not what is saved: nothing but the person's own save writes it back
        current[UNREADABLE] = True
    if in_file and store is not None:
        _write(current)  # keys an earlier version kept in claude.json: into the store
    return current


def save(api_key=None, model=None, web=None, max_cost=None, effort=None,
         session_limit=None, mode=None, provider_key=None, share=None,
         models_on=None, allow_china=None, gallery=None, panel=None, keys_hint=None, skills_off=None):
    """Update the saved settings given. api_key is Anthropic's; provider_key is
    (provider, key) for any provider. An empty key removes it. share, gallery (their new
    designs may be shown in the public gallery), models_on (False: the agent is off, and
    nothing is ever sent to a model) and allow_china (the providers based in China): True or False.
    panel: the agent panel's size, {'height', 'left', 'right'} in px (any of them).
    keys_hint: True once the panel has said where its keys are explained.
    skills_off: the names of the skills the agent may not read (all of them, not a change)."""
    current = load()
    if skills_off is not None:
        current['skills_off'] = _names(list(skills_off))
    if models_on is not None:
        current['models_on'] = bool(models_on)
    if allow_china is not None:
        current['allow_china'] = bool(allow_china)
        offered = [m for m, _ in models({'allow_china': current['allow_china']})]
        if current['model'] not in offered:  # its provider is no longer allowed
            current['model'] = DEFAULT_MODEL if DEFAULT_MODEL in offered else (offered or [DEFAULT_MODEL])[0]
    removed = set()  # keys the person removed: off the store too, even one it cannot read now
    if api_key is not None:
        provider_key = ('anthropic', api_key)
    if provider_key is not None:
        provider, key = provider_key
        key = (key or '').strip()
        if key:
            current['keys'][provider] = key
        else:
            current['keys'].pop(provider, None)
            removed.add(provider)
        current['api_key'] = current['keys'].get('anthropic', '')
    if model is not None:
        if model not in [m for m, _ in models({'allow_china': current['allow_china']})]:
            raise ValueError(f'unknown model {model}')
        current['model'] = model
    if web is not None:
        current['web'] = bool(web)
    if max_cost is not None:
        current['max_cost'] = _cost(max_cost)
    if effort is not None:
        if effort not in EFFORTS:
            raise ValueError(f'unknown effort {effort}')
        current['effort'] = effort
    if session_limit is not None:
        current['session_limit'] = _range(session_limit, SESSION_LIMIT_RANGE, DEFAULT_SESSION_LIMIT)
    if mode is not None and mode in MODES:
        current['mode'] = mode
    if share is not None:
        current['share'] = bool(share)
    if gallery is not None:
        current['gallery'] = bool(gallery)
    if panel is not None:
        current['panel'] = _panel({**current.get('panel', {}), **panel})
    if keys_hint is not None:
        current['keys_hint'] = bool(keys_hint)
    return _write(current, removed)


def add_spending(amount):
    """Add what one request cost to the running total; returns the new total."""
    current = load()
    amount = _money(amount)
    if amount and not current.get(UNREADABLE):
        current['spent'] = round(current['spent'] + amount, 6)
        current['spent_since'] = current['spent_since'] or datetime.date.today().isoformat()
        _write(current)
    return current['spent']


def reset_spending():
    """Start the running total again from today."""
    current = load()
    current['spent'], current['spent_since'] = 0.0, datetime.date.today().isoformat()
    return _write(current)


def _write(current, removed=()):
    """Save current (load's dict). removed: providers whose key the person removed."""
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {'model': current['model'], 'web': current['web'], 'max_cost': current['max_cost'],
               'spent': current['spent'], 'spent_since': current['spent_since'],
               'effort': current['effort'], 'session_limit': current['session_limit'], 'mode': current['mode']}
    if current.get('share') is not None:
        payload['share'] = bool(current['share'])
    if current.get('gallery') is not None:
        payload['gallery'] = bool(current['gallery'])
    payload['models_on'] = current.get('models_on', True) is not False
    payload['allow_china'] = current.get('allow_china') is True
    if current.get('panel') and current['panel'] != _panel(None):  # only once it was dragged
        payload['panel'] = _panel(current['panel'])
    if current.get('catalog'):
        payload['catalog'] = current['catalog']
    if current.get('keys_hint'):
        payload['keys_hint'] = True
    if current.get('skills_off'):
        payload['skills_off'] = _names(current['skills_off'])
    # Each key in the password store, else (none, or it refused this one) in the file.
    store = keychain()
    stored, plain = [], {}
    for provider, key in current['keys'].items():
        if key and store is not None and _store_key(store, provider, key):
            stored.append(provider)
        elif key:
            plain[provider] = key
    # The keys the file says are in the store, and that load() could not read just now (the
    # store locked or refusing, or no store in this process): still there, so still listed,
    # never deleted, unless the person removed them. The rest that are not saved again were
    # removed, moved to the file, or are gone from the store: off it.
    before = _read().get('keychain')
    for provider in [str(p) for p in before] if isinstance(before, list) else []:
        if provider in stored:
            continue
        if provider not in plain and provider not in removed and (store is None or provider in _unreadable):
            stored.append(provider)
        elif store is not None:
            _forget_key(store, provider)
    if stored:
        payload['keychain'] = sorted(stored)
    if plain.get('anthropic'):
        payload['api_key'] = plain['anthropic']
    others = {k: v for k, v in plain.items() if k != 'anthropic'}
    if others:
        payload['api_keys'] = others
    _write_private(path, payload)
    return current


REPLACE_TRIES = 6  # Windows: another process may hold claude.json open for a moment


def _write_private(path, payload):
    """Write the file whole or not at all (a crash halfway cannot lose the settings), and
    readable by its owner only (mkstemp makes it so, before anything is in it). On Windows
    the file may be open in another process for a moment, which refuses the replace: it is
    tried again, and only after that written in place, from text already made whole."""
    text = json.dumps(payload, indent=2)
    fd, temp = tempfile.mkstemp(prefix='.claude-', suffix='.json', dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        for attempt in range(REPLACE_TRIES):
            try:
                os.replace(temp, path)
                return
            except PermissionError:
                time.sleep(0.05 * (attempt + 1))
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def masked(key):
    """'sk-ant-…a1b2' for showing which key is saved without showing it."""
    key = key or ''
    return f'{key[:7]}…{key[-4:]}' if len(key) > 12 else ('•' * len(key))
