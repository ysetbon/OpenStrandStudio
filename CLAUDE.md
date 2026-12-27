# OpenStrand Studio

A PyQt5 desktop app for drawing knots, weaves and strand patterns (`src/`), and the `openstrand`
command and its agent (`openstrand/`), which build the same projects without the window.

## Where things are

- `src/main.py`: the app. `src/agent_panel.py`: the agent's panel. `src/agent_bridge/`: what the agent
  may do in the open window. `src/translations.py`: every text of the app, in 12 languages.
- `openstrand/agent.py`: the agent's loop, tools and prompt. `openstrand/providers.py`: the models and
  their APIs. `openstrand/README.md`: every command, and how the agent works.
- `.claude/skills/openstrand-designer/`: the guide and skills the agent reads. The agent in the app
  reads the same files, so a change there changes the agent.
- `craft_library/`: the designs `search_samples` finds. Read its `README.md` before adding one.

## Tests

Run headless: `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_openstrand_cli.py -q`

- `tests/test_agent.py` and `tests/test_craft_library.py` take 5 to 10 minutes each: run the tests you
  need with `-k`, and several files side by side.
- Tests that open the window rewrite `user_settings.txt`. Put it back with
  `git checkout -- user_settings.txt`; never commit it.
- No test calls a real model: replies are scripted.

## After changing

- The craft library: `python scripts/build_library_pictures.py --missing`, then
  `python scripts/build_samples_library.py` (a few minutes), and commit what they write.
- A design is never written by hand: draw it with the command, then check it with `validate`, `masks`
  and `identify`, and look at the render.
- A text of the app: add it in every language.
