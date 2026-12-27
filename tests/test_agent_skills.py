"""The agent's skills (openstrand/skills.py): what a request carries with and without them,
the three ways a skill reaches the model, the switch in Settings > Models and a person's own.

The model is the scripted client of test_agent.py; the tools do their real work.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="oss_skills_test_")

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src", ROOT / "tests"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from openstrand import agent, skills  # noqa: E402
from test_agent import ScriptedClient, reply, text, tool  # noqa: E402

GUIDES = {"drawing", "knots", "mask-repair", "step-tutorials"}
CRAFTS = {"boondoggle", "chinese-knotting", "crochet", "knitting", "macrame", "rope-work"}
JOBS = {"fix-my-tab", "knot-table", "palette", "read-a-photo"}

TWO_CORDS = {"name": "cross", "cords": [{"points": [[300, 300], [600, 400], [900, 500]], "color": "teal"},
                                        {"points": [[300, 500], [600, 400], [900, 300]], "color": "gold"}]}


def draw(id_):
    """A draw_design call (the design has a "name", which tool() takes for the tool's own)."""
    return SimpleNamespace(type="tool_use", id=id_, name="draw_design", input=dict(TWO_CORDS))


def system_of(**options):
    return agent.Agent(SimpleNamespace(), tempfile.mkdtemp(), web=False, **options).system()[0]["text"]


def run(replies, prompt, tmp_path, shelf=None, **options):
    client = ScriptedClient(replies)
    events = []
    runner = agent.Agent(client, tmp_path, model="claude-sonnet-5-5", on_event=events.append,
                         skills=shelf or skills.shelf(), **options)
    return runner.run(prompt), events, client


def first_message(client):
    return client.calls[0][1]["messages"][0]["content"][-1]["text"]


def results(client, call):
    """The tool results the model was sent before its call number call (from 0)."""
    return [block for block in client.calls[call][1]["messages"][-1]["content"] if block.get("type") == "tool_result"]


# ------------------------------------------------------------------ the shelf
def test_the_shelf_has_the_four_guides_five_crafts_and_four_jobs():
    shelf = skills.shelf()
    by_kind = {kind: {s.name for s in shelf.all() if s.kind == kind} for kind in skills.KINDS}
    assert by_kind == {"guide": GUIDES, "craft": CRAFTS, "job": JOBS, "own": set()}
    assert not shelf.problems
    tools = {t["name"] for t in agent.TOOLS}
    for skill in shelf.all():
        assert len(skill.description) > 60 and len(skill.text()) > 1000, skill.name
        assert set(skill.tools) <= tools, skill.name  # a skill waits only for tools there are


def test_without_skills_a_request_still_carries_every_guide_whole():
    # The rules for knots, steps and masks moved to skill files; put together they are the text
    # every request had before, in the same order, followed by the whole drawing guide.
    marks = ["How to work:", "Knots (how one is tied", "Step-by-step pictures", "Masks (which strand",
             "Drawing a design or its steps, tying"]
    places = [agent.INSTRUCTIONS.index(mark) for mark in marks]
    assert places == sorted(places)
    whole = system_of()
    # (this runner has no web tools: the one step that names them says so instead)
    assert whole.startswith(agent.INSTRUCTIONS.replace(agent.RESEARCH, agent.NO_WEB))
    assert agent.DRAWING.read_text(encoding="utf-8") in whole and "load_skill" not in whole
    assert "Skills:" not in whole


def test_with_skills_the_instructions_list_them_and_keep_only_how_to_work():
    whole, short = system_of(), system_of(skills=skills.shelf())
    assert len(short) < len(whole) / 2
    assert "How to work:" in short and "Call it\nonce and wait." in short
    assert "Knots (how one is tied" not in short and "## Steps drawn one by one" not in short
    assert "## Words people use" in short  # the guide that says what the person's words mean stays
    assert 'using the drawing guide (the skill "drawing")' in short and "drawing guide below" not in short
    for name in GUIDES | CRAFTS | JOBS - {"fix-my-tab"}:
        assert f"\n- {name}: " in short
    assert "\n- fix-my-tab: " not in short  # only inside the app
    # The one rule about knots that cannot wait for its skill is in the list itself.
    assert "is made with tie_knot" in short and "never drawn by hand" in short


def test_the_drawing_guide_is_two_skills_and_the_steps_skill_has_both_its_halves():
    shelf = skills.shelf()
    drawing, steps = shelf.skills["drawing"].text(), shelf.skills["step-tutorials"].text()
    assert "## Over and under by hand: `pattern`" in drawing and "## Worked examples" in drawing
    assert "## Steps drawn one by one" not in drawing
    assert steps.startswith("Step-by-step pictures") and "## Steps drawn one by one" in steps
    assert "Slip knot on a crochet hook" in steps and "## Worked examples" not in steps
    whole = agent.DRAWING.read_text(encoding="utf-8")
    assert len(drawing) + len(steps) > len(whole)  # nothing of the guide is lost between them


def test_tools_in_the_app_and_in_plan_mode():
    def names(**options):
        runner = agent.Agent(SimpleNamespace(), tempfile.mkdtemp(), web=False, **options)
        return [t["name"] for t in runner.tools()]
    assert "load_skill" not in names()
    assert "load_skill" in names(skills=skills.shelf())
    assert "load_skill" in names(skills=skills.shelf(), plan=True)  # reading is all it does
    in_app = system_of(skills=skills.shelf(), app=SimpleNamespace())
    assert "\n- fix-my-tab: " in in_app


# ------------------------------------------------- three ways to reach the model
def test_a_request_brings_the_skills_it_names(tmp_path):
    result, events, client = run([reply(text("Here it is."), stop="end_turn")],
                                 "show me how to crochet a chain stitch", tmp_path)
    sent = first_message(client)
    assert sent.startswith("show me how to crochet a chain stitch")
    assert "Skills read for this request:" in sent
    assert "=== skill: step-tutorials ===" in sent and "=== skill: crochet ===" in sent
    assert "US single crochet (sc)" in sent
    brought = [e for e in events if e["type"] == "skill"]
    assert brought == [{"type": "skill", "names": ["step-tutorials", "crochet"], "how": "request"}]
    assert result["skills"] == ["step-tutorials", "crochet"]


def test_a_plain_request_brings_none(tmp_path):
    result, events, client = run([reply(text("Done."), stop="end_turn")],
                                 "5x3 right hand bracelet in teal and gold", tmp_path)
    assert first_message(client) == "5x3 right hand bracelet in teal and gold"
    assert result["skills"] == [] and not [e for e in events if e["type"] == "skill"]


def test_whole_words_only_and_a_picture_brings_its_skill():
    shelf = skills.shelf()
    assert shelf.for_request("a knotted rope") == []
    assert shelf.for_request("Two KNOTS side by side") == ["knots"]
    assert shelf.for_request("tie a bowline") == ["knots"]
    assert shelf.for_request("make this") == []
    assert shelf.for_request("make this", images=True) == ["read-a-photo"]
    assert shelf.for_request("fix my tab") == []  # only inside the app
    assert shelf.for_request("fix my tab", app=True) == ["fix-my-tab"]
    many = shelf.for_request("a macrame, crochet, knitting and boondoggle tutorial with a mask and a knot")
    assert len(many) == skills.MAX_WITH_REQUEST


def test_the_model_reads_a_skill_with_load_skill(tmp_path):
    result, events, client = run(
        [reply(tool("t1", "load_skill", names=["knots", "nothing-like-it"])),
         reply(tool("t2", "load_skill", names=["knots", "palette"])),
         reply(tool("t3", "load_skill", names=["knots"])),
         reply(text("Read."), stop="end_turn")], "something about cords", tmp_path)
    wrong, = results(client, 1)
    assert wrong["is_error"] and 'there is no skill "nothing-like-it"' in wrong["content"]
    assert "knots" in wrong["content"] and "macrame" in wrong["content"]  # it is told what there is
    read, = results(client, 2)
    assert "=== skill: knots ===\nKnots (how one is tied" in read["content"]
    assert "=== skill: palette ===" in read["content"]
    again, = results(client, 3)
    assert again["content"] == "Already read in this request: knots."
    assert result["skills"] == ["knots", "palette"]
    ends = [(e["ok"], e["summary"]) for e in events if e["type"] == "tool_end"]
    assert ends[1:] == [(True, "Skills: knots, palette"), (True, "Skills: knots")] and ends[0][0] is False


def test_a_tool_waits_for_its_skill_then_does_its_work(tmp_path):
    result, events, client = run(
        [reply(draw("t1")),
         reply(draw("t2")),
         reply(text("Two cords, crossed."), stop="end_turn")], "two cords that cross", tmp_path)
    waited, = results(client, 1)
    assert not waited.get("is_error")
    assert waited["content"].startswith("draw_design did nothing yet: it waits for this skill")
    assert "=== skill: drawing ===" in waited["content"] and "## The canvas" in waited["content"]
    drawn, = results(client, 2)
    assert "crossing" in drawn["content"] and "did nothing yet" not in drawn["content"]
    assert result["ok"] and result["project"] and result["skills"] == ["drawing"]
    ends = [(e["name"], e["summary"]) for e in events if e["type"] == "tool_end"]
    assert ends[0] == ("draw_design", "Read first: drawing") and ends[1][0] == "draw_design"
    assert [e["how"] for e in events if e["type"] == "skill"] == ["tool"]


def test_a_tool_whose_skill_was_read_runs_at_once(tmp_path):
    result, events, client = run(
        [reply(tool("t1", "load_skill", names=["drawing"]), draw("t2")),
         reply(text("Done."), stop="end_turn")], "two cords that cross", tmp_path)
    read, drawn = results(client, 1)
    assert "## The canvas" in read["content"] and "crossing" in drawn["content"]
    assert result["project"] and result["skills"] == ["drawing"]


def test_draw_steps_waits_for_both_its_skills_and_edit_mask_for_its_own():
    shelf = skills.shelf()
    assert shelf.for_tool("draw_steps") == ["drawing", "step-tutorials"]
    assert shelf.for_tool("make_steps") == ["step-tutorials"]
    assert shelf.for_tool("edit_mask") == ["mask-repair"]
    for free in ("search_samples", "make_mxn", "tie_knot", "check_masks", "render", "recolor"):
        assert shelf.for_tool(free) == []  # the ready-made designs never wait


# --------------------------------------------------- switched off, and one's own
def test_a_skill_switched_off_is_not_offered_but_a_guide_cannot_be(tmp_path):
    shelf = skills.shelf(off=["crochet", "drawing", "no-such-skill"])
    assert shelf.off == {"crochet"}  # the agent cannot work without its guides
    listed = shelf.index()
    assert "\n- crochet: " not in listed and "\n- drawing: " in listed and "\n- knitting: " in listed
    assert shelf.for_request("how to crochet a chain") == ["step-tutorials"]
    result, events, client = run([reply(tool("t1", "load_skill", names=["crochet"])),
                                  reply(text("No."), stop="end_turn")], "a stitch", tmp_path, shelf=shelf)
    refused, = results(client, 1)
    assert refused["is_error"] and 'the skill "crochet" is turned off in Settings > Models' in refused["content"]


def test_a_persons_own_skills(tmp_path):
    own = tmp_path / "skills"
    own.mkdir()
    (own / "my-style.md").write_text("---\nname: my-style\ndescription: My house style.\nalways: yes\n---\n"
                                     "Cords are 30 px wide.\n", encoding="utf-8")
    (own / "Wrist Bands.md").write_text("---\nwords: wristband\ntools: render\nsource: ../claude.json\n---\n"
                                        "# Wristbands\nSeven ribbons across.\n", encoding="utf-8")
    (own / "drawing.md").write_text("My notes on drawing.\n", encoding="utf-8")
    (own / "empty.md").write_text("---\nname: empty\n---\n", encoding="utf-8")
    (own / "long.md").write_text("A long one.\n" + "word " * 5000, encoding="utf-8")
    (own / "notes.txt").write_text("not a skill", encoding="utf-8")
    (own / "braids").mkdir()
    (own / "braids" / "SKILL.md").write_text("---\ndescription: My braids.\n---\nThree strands.\n", encoding="utf-8")
    shelf = skills.shelf(own)
    mine = {s.name: s for s in shelf.all() if s.own}
    assert set(mine) == {"my-style", "wrist-bands", "long", "braids"}
    assert mine["wrist-bands"].description == "Wristbands"       # its first line, with no description given
    assert mine["wrist-bands"].tools == () and mine["wrist-bands"].source is None  # its own text only
    assert len(mine["long"].text()) <= skills.MAX_OWN_CHARS
    assert sorted(p.split(":")[0] for p in shelf.problems) == ["drawing.md", "empty.md", "long.md"]
    assert 'the name "drawing" is taken' in "".join(shelf.problems)
    assert len(shelf.skills["drawing"].text()) > 5000              # the built-in one is untouched
    # One with "always: yes" is in every request's instructions, in full, and needs no load_skill.
    listed = shelf.index()
    assert 'The person\'s own skill "my-style", for every request:\n\nCords are 30 px wide.' in listed
    assert "\n- my-style: " not in listed and "\n- braids: My braids." in listed
    assert shelf.for_request("a wristband for my sister") == ["wrist-bands"]
    assert skills.shelf(own, off=["my-style"]).index().count("Cords are 30 px wide.") == 0


def test_no_folder_of_ones_own_is_no_problem(tmp_path):
    shelf = skills.shelf(tmp_path / "not-there")
    assert not shelf.problems and not [s for s in shelf.all() if s.own]


# --------------------------------------------------------- the command and the app
def test_the_setting_is_kept_and_the_command_lists_the_skills(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    import agent_settings
    from openstrand import cli
    assert agent_settings.load()["skills_off"] == []
    agent_settings.save(skills_off=["palette", "palette", ""])
    assert agent_settings.load()["skills_off"] == ["palette"]
    assert json.loads(Path(agent_settings.settings_path()).read_text(encoding="utf-8"))["skills_off"] == ["palette"]
    agent_settings.save(web=False)                                  # another save keeps it
    assert agent_settings.load()["skills_off"] == ["palette"]
    assert skills.saved_shelf().off == {"palette"}

    own = Path(agent_settings.skills_directory())
    own.mkdir(parents=True)
    (own / "mine.md").write_text("---\ndescription: Mine.\n---\nMy way.\n", encoding="utf-8")
    cli.main(["skills"])
    out = capsys.readouterr().out
    assert "Guides (always offered):" in out and "Crafts:" in out and "Jobs:" in out and "Your own:" in out
    assert "drawing · " in out and "needed by draw_design, draw_steps" in out
    assert [line for line in out.splitlines() if line.startswith("  palette")][0].endswith("OFF")
    assert f"one .md file each in {own}" in out
    cli.main(["skills", "--json"])
    listed = {s["name"]: s for s in json.loads(capsys.readouterr().out)["skills"]}
    assert listed["palette"]["on"] is False and listed["mine"]["kind"] == "own" and listed["crochet"]["on"]
    cli.main(["skills", "mine"])
    assert capsys.readouterr().out.strip() == "My way."


def test_no_skills_is_a_flag_of_the_agent_command():
    from openstrand import cli
    parser = cli.build_parser()
    assert parser.parse_args(["agent", "a mat"]).no_skills is False
    assert parser.parse_args(["agent", "a mat", "--no-skills"]).no_skills is True


def test_settings_page_switches_skills_and_opens_the_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    import agent_panel
    import agent_settings
    opened = []
    monkeypatch.setattr(agent_panel.QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()))
    page = agent_panel.AgentSettingsPage("en")
    try:
        names = [a.data() for a in page.skills_menu.actions()]
        assert names == sorted(CRAFTS) + sorted(JOBS)               # the guides are not there to switch
        assert page.skills_button.text() == "10 / 10" and page.skills_label.text() == "Skills"
        page.skills_menu.actions()[names.index("knitting")].setChecked(False)
        assert agent_settings.load()["skills_off"] == ["knitting"] and page.skills_button.text() == "9 / 10"
        page.retranslate("fr")                                      # the list is read again: still off, in place
        assert [a.data() for a in page.skills_menu.actions()] == names
        assert not page.skills_menu.actions()[names.index("knitting")].isChecked()
        assert page.skills_label.text() == "Compétences"

        page.open_skills_folder()
        folder = Path(agent_settings.skills_directory())
        assert opened == [str(folder)] and (folder / "how to write a skill.txt").is_file()
        assert not skills.saved_shelf().problems and not [s for s in skills.saved_shelf().all() if s.own]
        (folder / "my-style.md").write_text(skills.TEMPLATE, encoding="utf-8")  # the note, saved as a skill
        page.show_skills()
        mine = [a.text() for a in page.skills_menu.actions() if a.data() == "my-style"]
        assert mine == ["my-style (à vous) · My own way of drawing designs. Read it before making anything…"]
    finally:
        page.deleteLater()


def test_every_language_has_the_skill_strings():
    from agent_translations import AGENT_TRANSLATIONS
    keys = ("agent_tool_skill", "models_skills_label", "models_skills_hint", "models_skills_folder",
            "models_skills_own")
    for language, strings in AGENT_TRANSLATIONS.items():
        for key in keys:
            assert strings.get(key), (language, key)
        if language != "en":
            assert strings["models_skills_hint"] != AGENT_TRANSLATIONS["en"]["models_skills_hint"]


def test_claude_code_is_told_of_the_same_shelf():
    told = (ROOT / ".claude/skills/openstrand-designer/SKILL.md").read_text(encoding="utf-8")
    for name in CRAFTS | JOBS - {"fix-my-tab"}:
        assert f"skills/{name}.md" in told, name
