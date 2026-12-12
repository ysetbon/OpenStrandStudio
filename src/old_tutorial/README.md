# Old tutorial videos

Archived copies of the four tutorial videos that shipped with OpenStrand
Studio 1.109. They were recorded on 2026-07-15 from the 1.109 build with
`automation_tests/record_tutorial_videos.py` and were replaced on 2026-09-07 by
re-recordings of the exact same four scenarios against the 1.110 `main.py`.

The app never reads this folder: the Settings > Tutorial page plays
`src/mp4/tutorial_N.mp4` on Windows and `src/mov/tutorial_N.mov` on macOS,
and the PyInstaller specs bundle only those two folders.

| File | Scenario | Recorder flag |
| --- | --- | --- |
| tutorial_1 | Setting themes and language | `--scenario settings` |
| tutorial_2 | Right-click layer panel buttons for descriptions | `--scenario buttons` |
| tutorial_3 | First strands and a mask (2_2 under 1_1) | `--scenario mask` |
| tutorial_4 | Closing a knot from two attached strands | `--scenario knot` |

## 1.110 videos (`1_110/`)

The four videos that shipped with 1.110 and 1.111 (English only, recorded on
2026-09-07). They show the old toolbar with its Mask button. 1.112 replaced
them with new recordings of the same four scenarios, one set per app
language: the mask tutorial now uses the Masks tab and New Mask. The new
ones live in `src/mp4/<lang>/` and `src/mov/<lang>/` and are produced with
`automation_tests/record_all_tutorials.sh`.

## December 2026 re-recording

All four tutorials were recorded again in every app language against the
current app (the tall Settings dialog that now scrolls, the current Layer
panel and Masks tab), and a fifth one was added:

| File | Scenario | Recorder flag |
| --- | --- | --- |
| tutorial_5 | Getting an Anthropic API key from the Claude Console, adding it in Settings > Models, then asking the OpenStrand agent for a design | `--scenario agent` |

The agent tutorial uses a made-up key and a local stand-in for the model
service (`OPENSTRAND_TEST_API`), so recording it needs no key and sends
nothing over the network; the agent's tools (New Strand, Check masks, Image)
really run. The browser in it is drawn by the recorder: the link in
Settings > Models opens a window that shows the Console's API keys page and
its three dialogs (Connect to the Claude API > Somewhere else, Create API
key, Save your API key), rebuilt from the real page as it looked in December
2026 with a stand-in account. If the Console changes, update
`_build_browser` in the recorder and record tutorial 5 again.

In the mask and knot tutorials the Attach button is no longer clicked: the
app is already in Attach mode after a strand is drawn, and the captions say
so. The earlier per-language videos are kept in git history only.
