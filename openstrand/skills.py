"""Skills: what the agent knows about one kind of design or job, read only when a request needs it.

A skill is a Markdown file that starts with a few "key: value" lines between two "---" lines:

    ---
    name: crochet
    kind: craft
    description: when to read it, and the one rule that cannot wait until it is read
    words: crochet, chain stitch, amigurumi
    ---
    the text the agent reads

The built-in ones are in .claude/skills/openstrand-designer/skills/, beside the guides Claude
Code reads, so one shelf serves both. A person's own are Markdown files in the "skills" folder
of the OpenStrand settings folder.

Four kinds:
- guide  cut from what every request used to carry (the drawing guide, the rules for knots,
         step-by-step pictures and masks). Always offered: the agent cannot work without them.
- craft  one craft's words, how its pieces are built from cords, and its traps.
- job    how to do one kind of task: read a photo, fix the person's tab, choose colors.
- own    the person's: their house style, their own designs.

A skill reaches the agent in three ways (openstrand/agent.py):
- the request names it (its "words"), or comes with a picture ("with: image"): it goes with
  the request, before the model is asked at all;
- the model asks for it with the load_skill tool, from the list in its instructions;
- a tool waits for it ("tools"): called before its skill was read, the tool answers with the
  skill instead of doing its work, and the model calls it again. No design is ever drawn
  without the drawing guide.
A skill with "always: yes" is part of the instructions of every request.

More keys: "app: yes" (only inside the running app), "source: ../drawing.md" with "only:" or
"skip:" (the text is a "## " section of another built-in file, or that file without it).
"""
import re
from pathlib import Path

from . import ROOT

BUILT_IN = ROOT / '.claude' / 'skills' / 'openstrand-designer' / 'skills'
KINDS = ('guide', 'craft', 'job', 'own')
MAX_OWN = 30            # the most skills of a person's own that are read
MAX_OWN_CHARS = 20000   # the most of one of them: more is cut, and the list says so
MAX_WITH_REQUEST = 4    # the most skills that go with one request by its words


class Skill:
    def __init__(self, name, kind, description, body, path, words=(), tools=(), image=False,
                 app=False, always=False, source=None):
        self.name, self.kind, self.description = name, kind, description
        self.body = body        # its own text
        self.path = path
        self.words = tuple(words)
        self.tools = tuple(tools)
        self.image = image      # goes with any request that has a reference picture
        self.app = app          # only when the app started the agent
        self.always = always
        self.source = source    # (file, 'only' or 'skip' or None, section title): text from another file

    @property
    def own(self):
        return self.kind == 'own'

    def text(self):
        """All of what the agent reads: its own text, then what it takes from another file."""
        parts = [self.body] if self.body else []
        if self.source:
            path, how, title = self.source
            whole = path.read_text(encoding='utf-8')
            parts.append(_section(whole, title, how) if how else whole.strip())
        return '\n\n'.join(parts)


def _section(text, title, how):
    """The "## title" section of text (how 'only'), or text without it ('skip')."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == f'## {title}'), None)
    if start is None:
        raise ValueError(f'no section "## {title}"')
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith('## ')), len(lines))
    kept = lines[start:end] if how == 'only' else lines[:start] + lines[end:]
    return '\n'.join(kept).strip()


def _slug(text):
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower()).strip('-')[:40]


def _yes(value):
    return str(value).strip().lower() in ('yes', 'true', 'on', '1')


def _list(value):
    return tuple(part.strip() for part in str(value or '').split(',') if part.strip())


def parse(text):
    """({key: value}, body) of a skill file. A file without the "---" lines is all body."""
    lines = text.lstrip('﻿').splitlines()
    fields = {}
    if lines and lines[0].strip() == '---':
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
        if end is not None:
            for line in lines[1:end]:
                key, colon, value = line.partition(':')
                if colon and key.strip() and not key.startswith((' ', '\t', '#')):
                    fields[key.strip().lower()] = value.strip()
            lines = lines[end + 1:]
    return fields, '\n'.join(lines).strip()


def read(path, own=False):
    """The skill in the file path. Raises ValueError with what is wrong with it."""
    path = Path(path)
    fields, body = parse(path.read_text(encoding='utf-8'))
    stem = path.parent.name if path.name.lower() == 'skill.md' else path.stem
    name = _slug(fields.get('name') or stem)
    if not name:
        raise ValueError('it has no name')
    kind = 'own' if own else fields.get('kind', 'guide')
    if kind not in KINDS:
        raise ValueError(f'kind must be one of {", ".join(KINDS[:3])}')
    source = None
    if fields.get('source') and not own:  # a person's own skill is its own text, never another file
        how = 'only' if fields.get('only') else 'skip' if fields.get('skip') else None
        source = ((path.parent / fields['source']).resolve(), how, fields.get('only') or fields.get('skip'))
    if not body and not source:
        raise ValueError('it is empty')
    description = fields.get('description') or next((line.strip('# ').strip() for line in body.splitlines()
                                                     if line.strip('# ').strip()), name)
    return Skill(name, kind, description[:600], body, path, words=[w.lower() for w in _list(fields.get('words'))],
                 tools=() if own else _list(fields.get('tools')), image=fields.get('with', '').lower() == 'image',
                 app=_yes(fields.get('app', '')) and not own, always=_yes(fields.get('always', '')), source=source)


def own_files(folder):
    """The skill files of a person's own folder: every .md in it, and every folder/SKILL.md."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == '.md']
    files += [p / 'SKILL.md' for p in folder.iterdir() if p.is_dir() and (p / 'SKILL.md').is_file()]
    return sorted(files, key=lambda p: str(p).lower())


class Shelf:
    """Every skill there is, and which are switched off (Settings > Models)."""

    def __init__(self, skills, off=(), problems=()):
        self.skills = {skill.name: skill for skill in skills}
        self.off = {name for name in off if name in self.skills and self.skills[name].kind != 'guide'}
        self.problems = list(problems)  # 'file: what is wrong', for a person's own skills

    def on(self, name):
        return name in self.skills and name not in self.off

    def all(self):
        """Every skill, on or off: guides first, then crafts, jobs and the person's own."""
        return sorted(self.skills.values(), key=lambda s: (KINDS.index(s.kind), s.name))

    def offered(self, app=False):
        """The skills the agent may read now, in that order."""
        return [s for s in self.all() if self.on(s.name) and (app or not s.app)]

    def index(self, app=False):
        """The part of the agent's instructions that lists the skills, and the always-on ones in full."""
        offered = self.offered(app)
        listed = [s for s in offered if not s.always]
        text = ''
        if listed:
            text += INTRO + ''.join(f'- {s.name}: {s.description}\n' for s in listed) + '\n'
        for skill in offered:
            if skill.always:
                text += f'{TITLES[skill.kind]} "{skill.name}", for every request:\n\n{skill.text()}\n\n'
        return text

    def for_request(self, words, images=False, app=False):
        """Names of the skills a request brings with it: those it names, and with a picture
        those for pictures. Whole words only: "knot" is not in "knotted"; a plural is."""
        said = ' '.join(str(words).lower().split())
        found = []
        for skill in self.offered(app):
            if skill.always:
                continue
            named = any(re.search(rf'(?<!\w){re.escape(word)}(?:e?s)?(?!\w)', said) for word in skill.words)
            if named or (images and skill.image):
                found.append(skill.name)
        return found[:MAX_WITH_REQUEST]

    def for_tool(self, tool, app=False):
        """Names of the skills that tool waits for."""
        return [s.name for s in self.offered(app) if tool in s.tools and not s.always]

    def text(self, names):
        """The skills names, as the agent reads them."""
        return '\n\n'.join(f'=== skill: {name} ===\n{self.skills[name].text()}' for name in names)

    def missing(self, name, app=False):
        """Why the agent cannot read name, or None when it can."""
        if name not in self.skills:
            return f'there is no skill "{name}"'
        if name in self.off:
            return f'the skill "{name}" is turned off in Settings > Models'
        if self.skills[name].app and not app:
            return f'the skill "{name}" is for inside OpenStrand Studio'
        return None


INTRO = """Skills:
Part of what you need to know is kept in skills, read only when a request needs them. Each line
below is one: its name, then when to read it. Call load_skill with the names before you do what
a skill is for; several names at once is fine, and so is calling it in the same answer as other
tools. A skill read once in a request stays read. Some tools wait for their skill: called
before it was read, such a tool does nothing and answers with the skill, and you call it again.
A skill the request itself asks for comes with the request, under "Skills read for this
request". Where these instructions say a guide is "below", it is in the skill named for it.

"""
TITLES = {'guide': 'The guide', 'craft': 'The craft', 'job': 'The job', 'own': "The person's own skill"}

LOAD_SKILL = {
    'name': 'load_skill',
    'description': 'Read skills from the list under "Skills" in your instructions: what you need to know for '
                   'one kind of design or job. Answers with their text. Call it before you do what a skill '
                   'is for; several names in one call is fine.',
    'input_schema': {'type': 'object', 'properties': {
        'names': {'type': 'array', 'items': {'type': 'string'}, 'description': 'the skills to read, by name'}},
        'required': ['names']},
}


def built_in():
    """The skills that come with OpenStrand, by name. A broken one is a bug: it raises."""
    return [read(path) for path in sorted(BUILT_IN.glob('*.md'))]


def guide_body(name):
    """A built-in skill's own text, as the instructions of a request without skills carry it."""
    return read(BUILT_IN / f'{name}.md').body


def shelf(own=None, off=()):
    """The shelf: the built-in skills, then the person's own from the folder own. One of
    theirs that cannot be read, or has the name of a built-in one, is left out and named in
    .problems; it never stops a request."""
    skills = built_in()
    taken = {skill.name for skill in skills}
    problems = []
    for path in own_files(own) if own else []:
        shown = path.name if path.name.lower() != 'skill.md' else f'{path.parent.name}/{path.name}'
        if sum(1 for s in skills if s.own) >= MAX_OWN:
            problems.append(f'{shown}: left out, only the first {MAX_OWN} of your skills are read')
            continue
        try:
            skill = read(path, own=True)
        except (OSError, UnicodeDecodeError, ValueError) as e:
            problems.append(f'{shown}: {e if isinstance(e, ValueError) else "it cannot be read"}')
            continue
        if skill.name in taken:
            problems.append(f'{shown}: the name "{skill.name}" is taken, give it another')
            continue
        if len(skill.body) > MAX_OWN_CHARS:
            skill.body = skill.body[:MAX_OWN_CHARS].rsplit('\n', 1)[0]
            problems.append(f'{shown}: longer than {MAX_OWN_CHARS:,} characters, the rest is not read')
        taken.add(skill.name)
        skills.append(skill)
    return Shelf(skills, off=off, problems=problems)


def own_folder():
    """The person's skills folder in the OpenStrand settings folder, or None outside the app's code."""
    try:
        import agent_settings
        return Path(agent_settings.skills_directory())
    except Exception:  # noqa: BLE001
        return None


def saved_shelf():
    """The shelf as Settings > Models has it: the person's own skills, and what they switched off."""
    try:
        import agent_settings
        off = agent_settings.load().get('skills_off') or ()
    except Exception:  # noqa: BLE001
        off = ()
    return shelf(own_folder(), off)


TEMPLATE = """---
name: my-style
description: My own way of drawing designs. Read it before making anything for me.
always: yes
---
Write here, in plain words, what the OpenStrand agent should know or do for you.
For example:

- Cords are 30 px wide unless I say otherwise.
- My colors are navy (#1f3a5f) and cream (#f3e9d2).
- Title step tabs "Step 1: ...", "Step 2: ...".

How this file works:
- "always: yes" makes the agent read it with every request. Take that line out and the
  agent reads it only when a request needs it, going by the description above.
- "words: bracelet, wristband" (a line you can add above) makes it go with every request
  that says one of those words.
- One file per skill, any name ending in .md. Switch a skill off in Settings > Models.
"""
