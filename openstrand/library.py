"""The craft library: ready-made designs found by any name people use.

craft_library/catalog.json lists designs by craft (boondoggle, macrame,
Chinese knotting, knitting, crochet): a name, the other names people use,
one line about it and how it is built. The knot recipes beside it
(craft_library/<craft>/recipes/, see recipes.py), each with its tying steps,
and the knots `tie` makes from its own libraries are listed too. A request for "scoubidou", "cobra knot" or
"mystic knot" then finds its design by looking it up, not by drawing it.

It is a backend library: only the openstrand command and the agent read it.
Nothing in it is listed on the Samples page of the app's settings, and it is
not part of the app's installers (tests/test_craft_library.py checks both).

    from openstrand import library
    for entry in library.search('box stitch'):
        print(library.line(entry))
"""
import json
import re
import unicodedata

from . import ROOT

FOLDER = ROOT / 'craft_library'
CATALOG = FOLDER / 'catalog.json'
PICTURES = FOLDER / 'pictures'  # one small picture per entry (scripts/build_library_pictures.py)
BUILDS = ('file', 'steps', 'sample', 'mxn', 'turks_head', 'tie', 'make')

# Words in a request that say nothing about which design is meant.
_ASIDE = {'a', 'an', 'the', 'of', 'in', 'for', 'with', 'and', 'how', 'to', 'tie', 'make', 'do', 'i', 'me', 'show',
          'tutorial', 'pattern', 'design', 'sample', 'samples'}
# Words most entries share: they count only when the request has nothing else.
_COMMON = {'knot', 'knots', 'stitch', 'stitches'}


class LibraryError(ValueError):
    pass


def words(text):
    """Lower-case words without accents or apostrophes: "Turk's Macramé" -> turks, macrame.
    Words of any script: a request in Hebrew or Chinese is words too, not an empty search."""
    plain = ''.join(c for c in unicodedata.normalize('NFKD', str(text)) if not unicodedata.combining(c))
    return re.findall(r'[^\W_]+', re.sub("['\u2019\u02bc]", '', plain.lower()))


def read_catalog(path=CATALOG):
    """The catalog file as written: {'crafts': {craft: about}, 'entries': [...]}."""
    return json.loads(path.read_text(encoding='utf-8'))


def _knots():
    """An entry for every knot `tie` makes, from the knot libraries themselves."""
    from . import bends, tying
    out = []
    for key, title, _, _, aliases, about in tying.library():
        out.append(dict(name=title.lower(), craft='knots', title=title, also=list(aliases), about=about,
                        build={'tie': key}))
    for key, title, kind, _, _, _, about in bends.library():  # its names there are only the first few
        craft = 'macrame' if 'filler' in kind else 'knots'
        also = [a for a in (bends.LIBRARY[key].get('also'), *bends.LIBRARY[key]['aliases']) if a]
        out.append(dict(name=title.lower(), craft=craft, title=title, also=list(dict.fromkeys(also)),
                        about=about, build={'tie': key}))
    return out


def _recipes():
    """An entry for every knot recipe of the craft library (craft_library/<craft>/recipes/)."""
    from . import recipes
    return [dict(name=name, craft=recipe['craft'], title=recipe['title'], also=list(recipe['aliases']),
                 about=recipe['about'], build={'tie': recipe['title'].lower()}, patterns=list(recipe['patterns']),
                 steps=len(recipe['steps']))
            for name, recipe in recipes.library().items()]


def entries():
    """Every entry: the catalog's, the craft library's knot recipes, then the other knots `tie` makes."""
    return [dict(e) for e in read_catalog()['entries']] + _recipes() + _knots()


def crafts():
    """{craft: one line about it} for the crafts the catalog knows."""
    return dict(read_catalog()['crafts'])


def _texts(entry):
    """The entry's words by weight: its names, its other names, the rest."""
    return (words(entry['name']) + words(entry['title']),
            [w for a in entry.get('also', ()) for w in words(a)],
            words(entry['craft']) + words(entry.get('about', '')))


def _names(entry):
    """Every name of an entry, as words."""
    return [words(n) for n in [entry['name'], entry['title']] + list(entry.get('also', ()))]


def _matches(asked, word):
    """Whether a word of the request finds a word of an entry: as part of it, or holding it.
    A number finds only the same number: the 6 and 1 of "6_1" are not in "ABOK #1763". So does
    a word of up to three letters ("mat" is not in "mathematics", nor "bow" in "bowline"), and
    a word most entries share is not looked for inside another: "reefknot" is not every knot."""
    if asked == word or word == asked + 's':
        return True
    if asked.isdigit() or len(asked) <= 3 and asked.isascii():
        return False
    return asked in word or (len(word) > 3 and word not in _COMMON and word in asked)


def _written_together(asked, entry):
    """Whether a word is a name of the entry, or the start of one, without its spaces: "reefknot"."""
    return len(asked) > 4 and any(''.join(name).startswith(asked) for name in _names(entry))


def _numbers(asked):
    """The numbers written together in a request, each run as a list: "knot 6_1" -> [[6, 1]]."""
    runs = [[]]
    for word in asked:
        if word.isdigit():
            runs[-1].append(word)
        elif runs[-1]:
            runs.append([])
    return [run for run in runs if len(run) > 1]


def _holds(name, run):
    return any(name[k:k + len(run)] == run for k in range(len(name) - len(run) + 1))


def search(text):
    """Entries that match every telling word of text, best first: one whose name is
    what was asked, then names before other names before descriptions. Empty text
    gives all."""
    asked = [w for w in words(text) if w not in _ASIDE]
    telling = [w for w in asked if w not in _COMMON] or asked
    if not telling:  # "" or "make a design"; but "?" or a picture of a knot names nothing
        return entries() if words(text) or not str(text).strip() else []
    together = _numbers(asked)
    found = []
    for position, entry in enumerate(entries()):
        # "7_7" is that knot of the knot table, not every design with a 7 in a name.
        if not all(any(_holds(name, run) for name in _names(entry)) for run in together):
            continue
        groups = _texts(entry)
        # A name written with other spaces is that name, though "bow" alone does not find a bowline.
        joined = [''.join(name) for name in _names(entry)]
        respaced = ''.join(asked) in joined or ''.join(telling) in joined
        score = 0
        for word in telling:
            looked = groups[:2] if word.isdigit() else groups  # "17 crossings" is not a design's name
            weights = [weight for weight, group in zip((4, 3, 1), looked) if any(_matches(word, w) for w in group)]
            if not weights and (respaced or _written_together(word, entry)):
                weights = [4]
            if not weights:
                break
            score += max(weights)
        else:
            # "square stitch" is the box stitch, not the square knot: the whole name, and
            # the common word (knot, stitch) asked for, settle it.
            whole = asked in _names(entry) or ''.join(asked) in joined
            score += 20 * whole + sum(w in groups[0] + groups[1] for w in asked if w in _COMMON)
            found.append((-score, position, entry))
    return [entry for _, _, entry in sorted(found, key=lambda f: f[:2])]


def near(text, most=5):
    """For a request nothing matches: the entries whose names hold one of its telling words, and
    that word: [(word, entry)], those of its first words first. "double crochet" has no entry,
    but crochet has two. A word many entries share ("double") says nothing: it is left out."""
    asked = [w for w in dict.fromkeys(words(text)) if w not in _ASIDE | _COMMON and not w.isdigit()]
    out, taken = [], set()
    for word in asked:
        found = [e for e in search(word) if any(_matches(word, w) for n in _names(e) + [words(e['craft'])] for w in n)]
        if len(found) <= 12 or any(word == w for e in found[:1] for w in words(e['craft'])):
            out += [(word, e) for e in found if e['name'] not in taken]
            taken |= {e['name'] for e in found}
    return out[:most]


def find(name):
    """The entry with this name, title or other name (however it is spelled), or None."""
    asked = words(name)
    return next((entry for entry in entries() if asked in _names(entry)), None)


def how(entry, cli=False):
    """The tool call (or the command, with cli) that makes the entry."""
    build = entry['build']
    kind, value = next(iter(build.items()))
    if kind in ('file', 'sample'):
        return f'make sample {entry["name"]}' if cli else f'load_sample name="{entry["name"]}"'
    if kind == 'steps':
        return (f'make sample {entry["name"]} --out-dir DIR' if cli
                else f'load_sample name="{entry["name"]}" (with its {len(value)} steps)')
    if kind == 'mxn':
        extra = ''.join(f' --{k} {v}' if cli else f', {k}="{v}"' for k, v in value.items() if k == 'hand')
        stretch = (' --stretch' if cli else ', stretch=true') if value.get('stretch') else ''
        return (f'make mxn --m {value["m"]} --n {value["n"]}{extra}{stretch}' if cli
                else f'make_mxn m={value["m"]}, n={value["n"]}{extra}{stretch}')
    if kind == 'turks_head':
        return (f'make turks_head --leads {value["leads"]} --bights {value["bights"]}' if cli
                else f'make_turks_head leads={value["leads"]}, bights={value["bights"]}')
    if kind == 'tie':
        return f'tie "{value}"' if cli else f'tie_knot knot="{value}" (with its tying steps)'
    size = '' if value == 'heart' else ' with the size asked for'
    return f'make {value}{size}' if cli else f'make_{value}{size}'


def line(entry, cli=False):
    """One line about an entry: name, craft, what people call it, what it is, how to get it."""
    also = f' (also: {", ".join(entry["also"][:6])})' if entry.get('also') else ''
    about = entry.get('about', '').split('. ')[0].rstrip('.')
    return (f'{entry["name"]} · {entry["craft"]} · {entry["title"]}{also} · {about} · '
            f'get it: {how(entry, cli)}')


def picture_name(entry):
    """The file name of an entry's picture: its name, lower case, letters and digits joined by _."""
    plain = unicodedata.normalize('NFKD', entry['name']).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-z0-9]+', '_', plain.lower()).strip('_') + '.png'


def picture_of(entry):
    """The entry's picture, made before anyone asks for it, or None: a search shows it,
    though a knot is only tied when it is loaded."""
    path = PICTURES / picture_name(entry)
    return path if path.is_file() else None


def _inside(entry, file):
    path = (ROOT / file).resolve()
    if ROOT.resolve() not in path.parents:
        raise LibraryError(f'{entry["name"]}: its file is outside the repository')
    return path


def path_of(entry):
    """The project file of an entry built from a file (for a tutorial drawn step by step,
    its last step), inside the repository."""
    if 'steps' in entry['build']:
        return _inside(entry, entry['build']['steps'][-1]['file'])
    return _inside(entry, entry['build']['file'])


def steps_of(entry):
    """[(caption, project)] of a tutorial drawn step by step in the app, in order; [] for
    any other entry."""
    from . import project
    return [(step['caption'], project.read(_inside(entry, step['file'])))
            for step in entry['build'].get('steps', ())]


def build(entry):
    """(project, warnings, source) for an entry a file or a generator makes."""
    from . import generators, project
    kind, value = next(iter(entry['build'].items()))
    if kind in ('file', 'steps'):  # a tutorial drawn step by step: its last step
        return project.read(path_of(entry)), [], entry['name']
    if kind == 'sample':
        return generators.sample(value)
    if kind == 'mxn':
        return generators.mxn(value['m'], value['n'], value.get('hand', 'lh'), bool(value.get('stretch')))
    if kind == 'turks_head':
        from . import colors
        return generators.turks_head(value['leads'], value['bights'], colors.parse(value.get('color', 'teal')))
    raise LibraryError(f'"{entry["name"]}" is not one ready-made file: use {how(entry)} '
                       f'(the command: openstrand {how(entry, cli=True)})')
