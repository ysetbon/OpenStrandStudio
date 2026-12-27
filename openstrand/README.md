# openstrand command

Make, check, recolor and render OpenStrand Studio projects from a terminal.
It runs the app's own code (`src/`) and the sample generators (`scripts/`), so
a project made here opens in the app exactly as it was built. It is also the
tool the Claude Code skill in `.claude/skills/openstrand-designer/` uses.

Run it from the repository root (needs the packages in `requirements.txt`):

```
python -m openstrand make turks_head --leads 3 --bights 5 --color gold --out designs/mat.json
python -m openstrand make mxn --m 4 --n 3 --hand lh --stretch --out designs/bracelet.json
python -m openstrand make heart --color crimson --out designs/heart.json
python -m openstrand make sample hopf_link --out designs/rings.json
python -m openstrand draw my_design.json --out designs/mine.json
python -m openstrand draw-steps slip_knot.json --out-dir designs/slip_knot
python -m openstrand tie figure-eight --color crimson --out-dir designs/figure8
python -m openstrand tie "square knot" --colors teal,gold --out-dir designs/square
python -m openstrand identify designs/figure8/figure_eight_knot_step_6.json
python -m openstrand masks designs/figure8/figure_eight_knot_step_6.json
python -m openstrand edit-mask designs/knot.json erase --mask 1_1_2_1 --covers 3_1
python -m openstrand samples turks
python -m openstrand info designs/bracelet.json
python -m openstrand recolor designs/bracelet.json --set 4,5,6,7 --color red
python -m openstrand validate designs/bracelet.json
python -m openstrand render designs/bracelet.json --out designs/bracelet.png
```

| Command | Does |
| --- | --- |
| `make turks_head` | A Turk's head ring knot, woven over and under. Published sizes are copied; others are fitted (a minute or two). |
| `make mxn` | An MxN stitch from `mxn_samples/` (m, n from 1 to 8, lh or rh, `--stretch`). |
| `make heart` | A ribbon heart from one cord (fitted, a few seconds). |
| `make sample NAME` | A ready-made design from `knot_samples/` or `mxn_samples/`, or a craft library entry by any of its names. |
| `draw SPEC` | Your own design from cords given as points, x(t)/y(t) curves, shapes or tools (a hook, a needle); woven over and under, alternating, as each cord's `pattern` says (O or U at every crossing it passes) or by the cords' heights, with a report of every crossing and each cord's crossings in order; `arrows` on top. See `.claude/skills/openstrand-designer/drawing.md`. |
| `make-steps FILE` | Turn a design into steps: the cord drawn further in each, with an arrow on its working end. `--count` (2 to 20), `--no-arrows`; writes `step_N.json` and `steps.png` into `--out-dir`. |
| `draw-steps SPEC` | A tutorial whose pictures differ from step to step (a crochet stitch, a slip knot on a hook, a knot shown stage by stage): every step its own drawing, all in one design. A step lists the cords that are new or moved, `keep` for those that stay, tools as cords (`hook`, `needle`, `stick`: a straight stick with a shaped tip, woven like a cord) and `arrows` (the move to make: on top, never woven; in the app a hidden strand showing its full arrow). Writes `step_N.json` and `steps.png`, all the steps side by side. See "Steps drawn one by one" in `drawing.md`. |
| `tie KNOT` | Tying steps for a knot, one project per step, every step checked to be that knot (`invariants.py`, `identify.py`). A stopper knot in one cord is worked out by simulating a real cord (`simulate.py`): laid move by move with an arrow on the working end, drawn up, then pulled tight. A knot that joins cords or makes a loop (square knot, sheet bend, fisherman's knot, bowline, macrame square knot...) comes from a checked drawing (`bends.py`), shown loose. `--list` for the library; `--path FILE` for any other knot in one cord. |
| `identify FILE` | Which knot a project shows, read from its strands, masks and layers the way the app draws them (erase boxes included): the ready-made knot it is, crossing for crossing, or which crossings differ; each cord's pattern and its own knot; and how every two cords cross. |
| `masks FILE` | Every mask (its two strands, which is on top, centre, erase boxes) and every place one is drawn wrong, with coordinates and the edit that fixes it. `--repair` does the safe fixes; `--json` for machines. See "Masks" below. |
| `edit-mask FILE OP` | One mask edit with the app's own code: `erase` (`--at x,y`, `--covers STRAND`, `--around x,y` or `--box ...`), `reset`, `swap`, `delete`, `create --first A --second B`. Checks again after it; `--preview` writes nothing. |
| `samples [TEXT]` | Lists the ready-made designs: the craft library (`craft_library/`), found by any name people use, each with the command that makes it, then the published files by name. |
| `info FILE` | Sets, colors, which way each set runs, strands, masks, size. `--json` for machines. |
| `validate FILE` | Loads the project with the app's loader and lists problems. |
| `recolor FILE` | `--colors red,gold` (set 1, set 2, ...) or `--set 1,2 --color red`. |
| `render FILE` | Draws the project with the app's real canvas to PNG, shadows included. |

Results are one short line; failures print `error: ...` with what to change and
exit with status 1. `--verbose` shows the app's own console output.

Rendering opens a hidden window with fresh settings, so your own OpenStrand
settings are never read or changed. Without a display it draws offscreen.

## Knots

Two libraries, one command (`tie`, the agent's `tie_knot`):

- `tying.py`: stopper knots tied in one cord (overhand, figure-eight, double
  overhand, stevedore, triple overhand), from a recipe: a rough path and its
  over/under pattern. `simulate.py` lays the cord out and pulls it tight; the
  cord never passes through itself, so every stage is the same knot, and
  `invariants.py` says which (its Alexander polynomial, worked out exactly
  from the crossings). The overhand, double and triple overhand are a loop
  whose two legs twist round each other 3, 5 and 7 half turns (3_1, 5_1,
  7_1); pulled tight, such a twist jams when two of its crossings meet.
- `bends.py`: knots that join cords or make a loop (square or reef knot,
  granny knot, sheet bend, fisherman's or magic knot, double fisherman's
  knot, bowline, macrame square knot), each a drawing: for every cord the
  points it passes through and how high it lies there. A drawing is never
  judged by eye. Its crossing code (`invariants.code`: every cord's
  crossings in order, over or under at each, and each crossing's hand) must
  be the reference written beside it; the built design, and every tying
  step, is read back from its strands, masks and layers (`identify.code`)
  and must have that code; and `masks.check` must find nothing wrong.
  `tests/test_bends.py` checks the references against what is known of each
  knot: a square knot closes to the square knot and not the granny (told
  apart by the Jones polynomial), a bowline with its loop cut is a sheet
  bend, each cord of a fisherman's knot is an overhand knot with the other
  cord through it.

`identify` compares any design's crossing code with these drawings
(`invariants.compare`: the same knot however the cords are numbered or run,
seen from the back or mirrored), so it can say "Square knot (reef knot): all
6 crossings go as in the checked drawing of this knot", or "Laid like a
square knot (reef knot), but 1 of its 6 crossings goes the other way round:
at (296, 365) cord 1 should go over cord 2". Cords are numbered as their sets
are, so cord 1 is the cord a drawing's report calls cord 1.
For designs laid some other way it still says how every two cords cross:
how often, which is on top, and whether one passes through a loop of the
other (`invariants.through`); a cord that lies over another everywhere is
not joined to it.

`draw` weaves over, under, over by default. A knot that does not alternate
is drawn with a `pattern` on its cords: a letter for each crossing a cord
passes, O over or U under.

## Masks

A mask (a `MaskedStrand`) paints a piece of its first strand over its second
where they cross. In a tight knot, a stretched stitch or any design whose cords
touch, that piece can land on a strand beside the crossing, and a joint inside
a crossing can leave part of it drawn the other way. `masks.py` finds and
fixes these from the app's own drawing:

1. The project is loaded with the app's loader and painted, in the app's
   order, with the app's own paths and clipping, into a paint map: which
   strand or mask shows at each pixel (2 per canvas unit). Around each mask it
   is painted again without that mask.
2. Every crossing of the cords' centre lines says which side goes over: from
   the design (`draw` keeps its crossings as `design_crossings` in the
   project), else the crossing's own mask, else what most of it shows. Every
   pixel both sides cover, within the crossing's reach along each cord, must
   show the side on top; where the same cords cross several times close
   together, each pixel belongs to the crossing nearest it along both cords.
3. Where the map disagrees is a problem, with its place in canvas
   coordinates: a mask hiding a strand that should show (`covers_strand`),
   part of a crossing showing the strand that should be under (`wrong_way`),
   a mask over two crossings of its strands with one the other way
   (`two_crossings`), a crossing drawn the other way round from the design
   (`wrong_crossing`). Strips thinner than 4 px, where two strands of one cord
   barely differ, are left out. Where only the drawing says which strand goes
   over, the place is reported without an edit: a mask made from that guess
   would become the crossing's own mask and approve itself.
4. Each problem comes with the edit that fixes it. An erase box is stored by
   its four corners, so it can lie at any angle: the tool tries short quads
   along a strand (the erased part then ends on that strand's outline), a box
   turned to split the place from what stays, and a plain box, measures each
   on the map (what it misses, what it takes of the piece that should stay,
   the cut edges it leaves) and keeps the best, or refuses when none is clean.
   A new mask (`create`, `swap`) is trimmed at once where it would paint the
   wrong way.

Everything is worked out in small windows of the map, so an 8x8 stretched
stitch (128 masks, 576 crossings) is checked in about ten seconds and a knot in
a fraction of one. `tie` runs the safe fixes on its finished steps.

## The agent

`openstrand agent` asks the agent to build or change a design with the commands
above. The agent reads the request (and any reference image), uses a sample or a
generator when one fits, and otherwise designs it: it searches the web for
what the thing is and how it is built (or reasons it out when nothing turns
up), plans the cords and crossings, draws them, looks at each render, fixes
what is off and stops when it is right. The loop is in `openstrand/agent.py`;
`guide.md` and `drawing.md` in `.claude/skills/openstrand-designer/` are its
built-in knowledge.

```
python -m openstrand agent "5x3 right hand bracelet in teal and gold"
python -m openstrand agent "make this" --image photo.jpg --model haiku
python -m openstrand agent "this knot, front and back" --image front.jpg --image back.jpg
python -m openstrand agent "make the gold ribbons red" --start designs/bracelet.json
```

- `--image` can be given more than once: up to 10 reference images with one
  request (6 with Claude Haiku 5.5, whose price rises past 100K tokens of
  prompt). Every provider's API takes far more; ten is where the pictures still
  help: they go back to the model with every round of a request, and past a
  handful it reads each one less closely. The number per model is `max_images`
  in `openstrand/providers.py`. A picture larger than 2,576 px on its long edge
  is shrunk to that before it is sent (no model reads more), so a phone's
  photos need no resizing first.

- Runs on the model you pick with `--model` (an id or an alias), with your own
  key for its provider, from the provider's environment variable or the key
  saved in the app under Settings > Models. You pay the provider for what it
  uses; each run prints its cost and stops at `--max-cost` (default $2.00). Near that limit,
  or the limit of 24 rounds, the model is told to finish what it has. When the API fails after
  a design was made, the `done` event still carries that design, with the error.

  | `--model` | model | provider, API | key |
  |---|---|---|---|
  | `sonnet` (default), `haiku` | Claude Sonnet 5.5, Claude Haiku 5.5 | Anthropic, Messages API | `ANTHROPIC_API_KEY` |
  | `gpt`, `gpt-6.1-sol`, `gpt-6-astra` | GPT-6.1 Terra, GPT-6.1 Sol, GPT-6 Astra | OpenAI, Responses API | `OPENAI_API_KEY` |
  | `grok` | Grok 4.7 | xAI, Responses API | `XAI_API_KEY` |
  | `gemini` or `neon`, `carbon`, `argon`, `hydrogen` | Gemini 4 Neon, Gemini 4 Carbon, Gemini 4 Argon, Gemini 4 Hydrogen | Google, Gemini API (`generateContent`) | `GEMINI_API_KEY` |
  | `kimi` | Kimi K3.1 Pro | Moonshot AI, Anthropic-compatible | `MOONSHOT_API_KEY` |
  | `deepseek` | DeepSeek V4.1 Flash (`deepseek-flash`) | DeepSeek, Anthropic-compatible | `DEEPSEEK_API_KEY` |
  | `qwen` | Qwen3.8 Max | Alibaba Cloud Model Studio, Anthropic-compatible | `DASHSCOPE_API_KEY` |

  `openstrand/providers.py` has the endpoints and prices, and a client for
  each that answers like the anthropic SDK, so the agent loop is the same for
  every model. The Responses API and Gemini API clients use Python's own urllib:
  nothing more to install. Gemini runs on Google's own API, not its
  OpenAI-compatible one, so its function calls' thought signatures go back to it
  exactly as they came. Its function `parameters` refuse an object with no
  properties (400 "should be non-empty for OBJECT type"), so a tool that takes
  nothing sends none and one with an open-ended object goes as full JSON Schema
  (`parametersJsonSchema`). An Anthropic-compatible endpoint that refuses the
  thinking setting (Kimi K3.1 always thinks) or pictures (Alibaba lists Qwen3.8
  Max as text only) gets the request again without it, and from then on without
  it (`CompatClient`): pictures are then said in words. A refusal of one
  picture's type or size (`Unsupported image type: image/webp`) is not one of
  these: it is raised, and no picture is taken out.
- **Refresh models** (a button in Settings > Models, and on its own once a day,
  silently: 15 seconds after the app starts, then checked hourly; no window or
  note, only the lists change and the terminal log says what changed) asks each
  provider you have a key for which models it offers now (`providers.list_models`:
  Anthropic and OpenAI `/v1/models`, xAI `/v1/language-models`, Google
  `/v1beta/models`, Kimi `/v1/models`, DeepSeek `/models`; Qwen's list is not documented, so its
  built-in model stays unless the call works). It keeps only chat models (no
  embedding, speech, image or dated snapshot ids). It adds new ones, tagged "new",
  and marks the ones a provider is retiring with their date. Models a provider
  retired or no longer lists are hidden, and so are old ones it still lists
  (`providers.old`): Google's list keeps models it shut down (`gemini-2.5-flash`
  is listed and answers 404), so a model older than its provider's oldest
  current generation (`OLDEST`: GPT-6, Gemini 3.5, Grok 4.3, Kimi K3, Qwen3.8),
  one named in `GONE` (models only sent on to newer ones, such as
  `gemini-3.7-flash` and `deepseek-chat`) or a new one already given a
  shutdown date is never offered. A model a request finds gone (a 404, 410 or
  400 whose message has the model as the subject of what is gone, such as
  "models/gemini-2.5-flash is not found" or "The model X is no longer
  available"; never one about a parameter, a file or what the key may use,
  `providers.gone`) leaves the list for good (`gone` in
  the saved catalog, kept by later refreshes) and the saved model moves on;
  the error says which model the app now uses. The agent the app starts reads
  the same list; if it cannot, it says so in its log and still runs a model the
  app offered when its id is a current one of a provider's (`providers.adopt`,
  at an estimated price), so a model Refresh found never fails as "unknown
  model", unless the list says otherwise (`providers.excluded`: found gone,
  retiring, or no longer listed by its provider). It stays offered for the
  rest of the run when the settings are read again (the keys, the skills
  switched off), until a request finds it gone. Typed at the command line, an
  id it does not know is still an error.
  A model without a published price
  (only xAI publishes them) gets the price of its provider's dearest built-in
  model (an Opus 2.5 times Sonnet), tagged "price estimated", so a spending limit
  is never run past. The answer is kept in `claude.json`; the agent uses the
  same list (`providers.use_catalog`). A provider that fails keeps what it
  offered last time. If the saved model is no longer offered, it moves to that
  provider's first model (the button's status says so).
- Web search is on for every model (`--no-web` turns it off). Each uses its own
  provider's search with the same key: Claude's web search and fetch, the
  `web_search` tool of OpenAI, xAI and DeepSeek, Google Search and URL context on
  Gemini. Kimi's and Qwen's endpoints for the agent have none, so there `web_search`
  asks the provider's Responses API, sending only the question. A search costs up
  to about $0.014 (DeepSeek's is free) beside the tokens of what it found. Kimi,
  DeepSeek and Qwen search but do not open an address you give. An API that
  refuses the tool is asked again without it, and the panel says so.
  The model thinks at `--effort high` by default (a thinking budget on the
  Anthropic-compatible endpoints, reasoning effort on the Responses API, a
  thinking level on the Gemini API: low, medium or high, where xhigh and max are high).
- Results go to `--out-dir` (default `designs/`): `design.json` and `design.png`.
- `--json-events` prints one JSON line per step; the app's agent panel reads
  these.
- `--no-skills` sends the whole of the guides with every request (see Skills).

### Skills

What the agent knows beyond how to work is kept in skills (`openstrand/skills.py`): Markdown
files it reads only when a request needs them. A request used to carry the whole of the
guides, 35,361 characters; with skills it carries 15,438 and reads the rest when it needs it.
`--no-skills` sends everything with every request, as before.

```
python -m openstrand skills            # all of them: what each is for, its size, on or off
python -m openstrand skills crochet    # one, as the agent reads it
```

Four kinds, in `.claude/skills/openstrand-designer/skills/` (beside the guides Claude Code
reads, so one shelf serves both) and in the person's own folder:

- **Guides**, cut from what every request carried: `drawing` (`drawing.md` without its steps
  part), `step-tutorials` (the rules for step-by-step pictures, and `drawing.md`'s "Steps
  drawn one by one"), `knots` and `mask-repair`. `agent.INSTRUCTIONS` is still the whole
  text, put together from these files. Always offered: they cannot be switched off.
- **Crafts**: `macrame`, `crochet`, `knitting`, `chinese-knotting`, `boondoggle`, `rope-work`
  (splices, whippings and the old names of knots, from rope books out of copyright): the
  craft's words, how its pieces are built from cords, and its traps.
- **Jobs**: `read-a-photo`, `fix-my-tab` (only inside the app), `palette`, `knot-table`.
- **The person's own**: one `.md` file each in the `skills` folder of the OpenStrand
  settings folder (Settings > Models opens it, with a note on how to write one). At most 30,
  each at most 20,000 characters; one that cannot be read, or has a built-in skill's name,
  is left out and `openstrand skills` says why.

A skill file starts with a few lines between two `---` lines: `name`, `kind`,
`description` (when to read it: this line is what the agent sees in its list), and any of
`words` (a request that says one of them brings the skill), `with: image` (so does a
request with a picture), `tools` (the tools that wait for it), `always: yes` (part of every
request), `app: yes` (only inside the app).

A skill reaches the model in three ways:

1. **With the request**: it says one of the skill's words ("crochet", "knot", "tutorial"),
   or has a picture. The skill's text goes after the request, before the model is asked.
   Four at most.
2. **Asked for**: the model calls `load_skill` with names from the list in its instructions.
3. **Waited for**: `draw_design` and `draw_steps` wait for `drawing`, `draw_steps` and
   `make_steps` for `step-tutorials`, `edit_mask` for `mask-repair`. Called before its skill
   was read, such a tool does nothing and answers with the skill; the model calls it again.
   So nothing is ever drawn without the drawing guide. The ready-made tools
   (`search_samples`, `make_*`, `tie_knot`, `render`) never wait.

Each skill read is a `skill` event (`names`, and `how`: `request`, `asked` or `tool`), and
the `done` event lists them in `skills`. Settings > Models has a row for them: a menu of
the crafts, the jobs and the person's own, each with a tick, and **Open my skills folder**.
A skill without its tick is not in the agent's list and cannot be read
(`claude.json`: `skills_off`).

### In the app

The agent's button (the OpenStrand logo), next to Settings, shows and hides the agent (so does
Ctrl+J). The agent floats over the bottom of the canvas, so the drawing never
moves. Describe a design (Enter sends, Shift+Enter starts a new line; attach
reference images if you have some: the Image button takes several, up to the
number the chosen model takes). The agent runs in its own background
process, so the app stays responsive; each step shows with the color of the
matching app button, and while the agent is hidden an arc turns around its button.
The finished design opens in a new tab through the same loader as Load, so its
strands, masks, groups and layer panel are exactly as in a saved project. With
**Start from the canvas** on, the current canvas goes to the agent as the design
to change. The app remembers whether the agent was showing.

Settings > Models holds the API keys (on this computer only, never in
projects: in the system's password store, macOS Keychain, Windows Credential
Manager or the Secret Service, when the `keyring` package finds one, else in
`claude.json` in the OpenStrand settings folder, readable by the user alone),
the model, web search, the spending limit per request, and what the agent has
cost in all with a Reset button. Its first switch, **Use the OpenStrand
agent**, turns the agent off altogether (see below). The installed app runs the agent too: it
starts its own program again with `--openstrand-agent`, which runs this `agent` command and
nothing else, with the package, the anthropic SDK and the agent's data (`agent_data/`, from
`src/agent_bundle.py`) packed with it.

A key only ever goes to its own provider (`providers.py`, "Safe requests"):
each request is checked as it leaves (HTTPS, to the host its endpoint names,
certificate checked), no redirect is followed, and environment variables can
neither move a client (`ANTHROPIC_BASE_URL`, which Claude Code users of
DeepSeek or Kimi often have set) nor add another credential to its requests.
The one exception is for the tests: `OPENSTRAND_TEST_API` points the agent at
a local stand-in API, and only on this computer itself (`127.0.0.1`,
`localhost` or `::1`; any other host is refused).

Sharing with the developer (`src/agent_sharing.py`) is offered only once the
developer has set `SHARE_URL` and `SHARE_PUBLIC_KEY` there (the Worker's
README says how), and then off until the person says yes, on a card under
the agent's first answer or in Settings > Models; a yes holds for each request
after it, until they turn it off. For each request, whichever model answered,
the design the agent made (all of it, the person's canvas too when the agent changed
it; never a canvas, tab or past step that the agent only read: the agent's
`changed` says which), its picture and the agent's answer, with the model, the
app's version and language and whether the request worked, are encrypted on this computer
with the developer's public key and sent to the developer's Cloudflare Worker
(`cloudflare/share-worker`). The setting is read again just before a share
leaves, so one turned off meanwhile stays here. The request itself, the
person's pictures, keys and files, every folder path, an error's text and the
time are never sent, though the agent's answer may repeat words or bare file
names from the request or the canvas. An API key an answer repeats is cut out
(`agent_settings.own_keys`: the person's own keys, whatever their shape, and
any `sk-...` or `xai-...` key).

The public gallery (`gallery/`, on GitHub Pages) is a second, separate yes,
asked only after the first and only once the developer has set `GALLERY_URL`.
A share then says the developer may show its design there, and only when the
model made that design from nothing of the person's (the agent's `new`: False
once the request read their canvas, a tab or a past step). Nothing becomes
public by itself: the developer looks at each one and publishes a cleaned copy
by hand (`scripts/share_inbox.py publish`), with a picture drawn again from
that copy, the model and the app's version, and never the answer.

Two switches in Settings > Models decide what may be sent at all, and every
request asks them just before it leaves (`providers.POLICY`, which
`agent_settings.refusal` answers from the saved settings), in the app and in
the agent it starts alike. **Use the OpenStrand agent** is the one switch for
the agent (an earlier version had a second box that only hid its button; a
person who had unticked it finds the agent off). Turned off, it sends nothing
to any model: no request, no Refresh models, no share; a request already
running stops. Off is off everywhere: the agent's button leaves the main
window, Ctrl+J does nothing, the panel cannot be opened, and
`openstrand agent` refuses before it loads a package or reads a key (the
other `openstrand` commands never contact a model and still work). A
`claude.json` that is there and cannot be read counts as off, never as on,
and is not written over except by the person's own save
(`agent_settings._read`). **Allow Kimi, DeepSeek and Qwen (based in China)** is off until
the person ticks it: their models are hidden and anything for them is refused.
`openstrand agent` from a terminal follows the same settings.

### The agent and the app's tabs (the bridge)

The agent runs in its own process, so it cannot touch the app's windows. When
the app starts it (`--app`), the agent also gets tools that act on the running
app: `list_tabs`, `read_tab`, `read_tab_step`, `open_in_new_tab`, `rename_tab`,
`switch_tab`, `close_tab`, `edit_mask_in_tab`, `edit_strand_in_tab`, `edit_layers_in_tab`,
`edit_groups_in_tab`, `show_group`, `app_window`, `read_settings` and
`app_settings`. Each call goes out as a JSON line (`{"type": "app_call", ...}`);
the panel hands it to `AppBridge` (`src/agent_bridge/`, one module per area: tabs,
strands, masks, layers, groups, window, settings), which runs it on
the app's main thread with the app's own code (the real `TabManager`, the
same loader as Load) and answers on the agent's stdin
(`openstrand/app/client.py`, `AppClient`; the tools the agent sees are in `openstrand/app/`,
by the same areas). Only those actions exist, only
designs made in the request can open, and the panel's mode decides: plan
mode only looks, ask mode shows a card or an Allow / Deny for each change,
auto does it.

`read_tab` gives the tab as it is at that moment: every strand with its start,
end and control points, every mask, the tab's undo history, and a version (a
fingerprint of its strands and groups). The person keeps working while the agent
does, so an edit in the tab names the version it was worked out on, and the
bridge refuses it when the tab changed since: the agent reads it again.
`read_tab_step` loads any step of the tab's undo history (before the person's
latest change, or a step they undid) as a copy. `edit_strand_in_tab` moves a
strand's ends and handles with Move mode's own code, as a drag does (strands
joined at a moved end follow, erase boxes follow their crossing), one undo step.

`close_tab` closes a tab the person asked to have closed, and is the one tab
action that could lose their work, so the app hedges it itself
(`src/agent_bridge/tabs.py`), whatever the agent understood:

- One tab per call, named by its id and its title as `list_tabs` gives them
  now. When the two do not match, nothing closes: a guessed or remembered id
  cannot close another tab.
- A tab with unsaved changes stays open, and the agent is told to say so. It
  closes only with `discard_unsaved: true`, which the agent is told to pass
  only when the person said to close without saving or to discard, and with
  the tab's version: if the person changed the tab since the agent listed
  it, it stays open. "Close all tabs" alone closes the saved ones.
- The app's own "Unsaved changes" dialog never opens for the agent (it would
  wait for a click while the agent waits for the answer); the checks above
  stand in for it.
- Plan mode never closes; ask mode shows an Allow / Deny card for each tab,
  which says when the tab is unsaved.
- Every closed tab stays on a card in the conversation, whole (design, undo
  history, file, unsaved state): **Reopen** puts it back at its place. The
  card lasts until a new session is started.

The other areas are the app's own panels and buttons, called the way a click
calls them:

- `edit_layers_in_tab`: the layer panel's right-click menu (hide, shadows,
  colors, widths, side lines, arrows, dashes, circles, full arrows, end styles,
  Strand Style, fold the start edge, close the knot, copy and paste strand
  data). `strand_style` takes a preset (`classic`, `bevel`, `tube`, `soft`, or
  a material: `rope`, `braid`, `leather`, `gloss`, `wood`, `stripes`, `yarn`,
  `strap`), the values
  `{edge, highlight, shade, light, texture, pattern, scale}` or null (follow the project or the
  top strand); scope `"layer"` is Strand Style (This Layer Only)…, `"set"` is
  Strand Style… (every strand of the set and their masks), and `"all"` makes it
  the project default. `read_tab` shows each
  end style with its values, each layer's own strand style and, last, the
  project's.
- `edit_groups_in_tab` and `show_group`: the group panel (create, rename,
  delete, move, snap, rotate, strand angles, shadows, mask grid, duplicate).
- `app_window`: the main window. View ops (zoom, center, grid, layer names,
  the tab edge, the Strands/Masks switch, modes, select) change only what the
  person sees and run in any mode; edit ops (undo, redo, control points,
  shadows, New Strand from a start to an end, delete, Delete All, New Level,
  locks, clearing the history) change the tab; `save` and `save_image` write
  a file to a path.
- `read_settings` and `app_settings`: the Settings dialog, set through its own
  widgets and the code its OK button runs, so the dialog shows what the agent set
  (dark mode is `{"theme": "dark"}`). Settings make no undo step; the reply
  gives the old values. The exception is `strand_style` and
  `strand_style_default` (the "Strands & Style" page): they are the open
  project's look too, so they make one undo step in its tab. The bridge loads
  that section from the open project before every read and change, as opening
  the dialog does, so a section left from another tab or before an undo is never
  applied over the project.

Where a button asks first (Delete All) or opens a dialog (Save, Image, a color,
the default width), the bridge answers that dialog with the agent's request
without showing it (`base.patched`), and the button's own code runs on.

The agent reads its stdin only while a call waits for the app's answer, and
loads numpy before it starts reading. On Windows a read left waiting holds the
pipe, and a DLL that looks at the standard handles as it loads (numpy's do)
waits for it: that is how the knot tools once hung in the app for good.

### Progress

A long tool says how far it has got (`openstrand/progress.py`): the fraction
done, what it is doing, and about once a second a small picture of the cord it
works on. `tie_knot` shows the cord laid out and pulled tight, then each step
as it is drawn; `draw_design` shows the design while it fits the strands (it
cannot know its total, so its bar slides). The panel draws the picture with a
bar, the time left and the tool's own time on its row, and the bar under the
conversation too; a finished tool's row says how long it took, and Stop marks
the tool stopped. The events go out on the agent's real stdout, kept aside,
since tools run with stdout pointed at nothing to hide the app's chatter. In a
terminal, `openstrand agent` prints a line per stage.

A finished tool keeps a picture on its row when one says something; the mouse
over it shows it larger. In the app, the tools that make, change, check or read
a design (`load_sample`, `make_*`, `draw_design`, `draw_steps`, `tie_knot`,
`edit_mask`, a preview included, `recolor`, `make_steps`, `render`,
`identify_knot`, `check_masks`, `read_tab`, `read_tab_step`) end with the
design drawn by the app's real canvas, cut to the design (`Workspace.snapshot`,
once per version); `draw_steps` with all its steps side by side.
The panel pictures the app tools itself: the canvas as an edit, a tab switch or
a view change left it (without the agent floating over it), the group panel for
`show_group`, the window (or the Settings page shown) for `app_settings`. Tools
that answer with words (`search_samples`, `knot_library`, `describe`,
`validate`, `list_tabs`, `rename_tab`, `read_settings`) have none.

`make_steps` (`openstrand/steps.py`) turns a design into tying steps: the cord
drawn so far along its path, every crossing with its finished over and under,
and an arrow on the working end. With the bridge, the agent opens each step in a
tab of its own ("Step 1 · first loop", ...). The knots `tie_knot` knows by
name come with their own steps, checked one by one; `make_steps` is for
everything else, and says what each step shows (how much of each cord, where
the working end is), so its tabs can be titled without looking at them.

`draw_steps` (`openstrand/storyboard.py`) is for tutorials whose pictures
differ from step to step: a crochet stitch, a slip knot on a hook, a knot shown
stage by stage. The agent sends every step in one call, each with the cords
that are new or moved, `keep` for those that stay as they were, hooks and
needles as cords (`{"tool": "hook", ...}`) and `arrows` for the move to make
next. Each step is drawn as its own design (`draw.build`), its masks checked
and the safe fixes made, and the answer carries one picture of all the steps,
numbered and titled, so the agent checks the whole tutorial in one look
instead of a render per picture. `replace` then changes single steps (or adds
one) without sending the others again. Before it, the agent drew such
tutorials one `draw_design` per picture, with hooks and arrows as cords, which
were then woven into the design.

`check_masks` and `edit_mask` work on the current design. After `tie_knot`,
or on anything crowded, the agent checks the masks and fixes each problem with
the edit the check names (with `preview` first when unsure), then renders and
looks. When the person points at a mask in their own tab, the agent reads it
(`read_tab` carries the tab's curve settings, so its copy has the same paths),
checks it, and either opens a fixed copy in a new tab or, with
`edit_mask_in_tab`, changes the mask in that tab: worked out on the agent's copy,
done with the canvas's own mask code (Reset Mask, `create_masked_layer`,
`delete_masked_layer`, erase boxes by corners), one undo step, after Allow in
ask mode.

Tests: `python -m pytest tests/test_openstrand_cli.py tests/test_openstrand_draw.py tests/test_knot_tools.py tests/test_bends.py tests/test_agent.py tests/test_agent_skills.py tests/test_mask_tools.py`

The agent's app tools on a real window: `tests/test_agent_app_areas.py` (each op of the
layer menu, the group panel, the window's buttons and Settings) and
`tests/test_agent_style_history.py` (every end style and strand style, each change undone to
exactly the tab before it and redone to exactly the tab after it, save and load, groups) and
`tests/test_agent_style_matrix.py` (every combination: each end shape with and without a knot
on either end, tilt, depth, offset and the side line across their range, every preset at every
scope, every texture on other bands, each value at its limits, every bad value).
`python tests/agent_style_gallery.py OUT_FOLDER --results history.xml matrix.xml` draws what
the last two check into a page of pictures (pytest's `--junitxml` gives the results).
