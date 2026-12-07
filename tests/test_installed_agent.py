"""The agent in an installed (frozen) app: the app starts itself again as the agent's
process (main.AGENT_WORKER_FLAG), finds the agent's data beside it, and puts no folder
outside the app on the module path."""
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for folder in (ROOT, SRC):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

FLAG = "--openstrand-agent"


def run_frozen(code, tmp_path, executable=None):
    """Run code as an installed app would: sys.frozen set, and the repository's folders
    on the path by hand (an installed app has its modules inside)."""
    script = textwrap.dedent(f"""
        import sys
        sys.frozen = True
        {'sys.executable = ' + repr(str(executable)) if executable else ''}
        sys.path[:0] = [{str(ROOT)!r}, {str(SRC)!r}, {str(ROOT / 'scripts')!r}]
    """) + textwrap.dedent(code)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", APPDATA=str(tmp_path / "appdata"),
               OPENSTRAND_KEYCHAIN="off")
    env.pop("PYTHONPATH", None)
    return subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True,
                          text=True, timeout=300)


def test_the_flag_is_the_same_in_the_panel_and_in_main():
    import agent_panel
    main = (SRC / "main.py").read_text(encoding="utf-8")
    assert re.search(r"^AGENT_WORKER_FLAG = '--openstrand-agent'$", main, re.M)
    assert agent_panel.AGENT_WORKER_FLAG == FLAG


def test_an_installed_app_starts_itself_as_the_agent(monkeypatch):
    import agent_panel
    program, args = agent_panel.agent_command("a heart", "claude-haiku-5-5", "out", effort="low")
    assert program == sys.executable and args[:4] == ["-m", "openstrand", "agent", "a heart"]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    program, frozen = agent_panel.agent_command("a heart", "claude-haiku-5-5", "out", effort="low")
    assert program == sys.executable
    # The same request, with the flag in place of "-m openstrand agent".
    assert frozen == [FLAG, *args[3:]]


def test_the_worker_runs_the_agent_command_and_nothing_else(tmp_path):
    main = str(SRC / "main.py")
    run = run_frozen(f"""
        import runpy
        sys.argv = [{main!r}, {FLAG!r}, '--help']
        runpy.run_path({main!r}, run_name='__main__')
    """, tmp_path)
    assert run.returncode == 0, run.stderr[-2000:]
    assert "--json-events" in run.stdout and "--max-cost" in run.stdout  # the agent command's help
    # Another command's name is only words for the agent; its arguments are refused.
    run = run_frozen(f"""
        import runpy
        sys.argv = [{main!r}, {FLAG!r}, 'render', 'design.json']
        runpy.run_path({main!r}, run_name='__main__')
    """, tmp_path)
    assert run.returncode == 2 and "unrecognized arguments: design.json" in run.stderr
    assert not (tmp_path / "design.png").exists()


def test_an_installed_app_reads_the_agent_data_beside_it_and_adds_nothing_to_the_path(tmp_path):
    data = tmp_path / "app" / "agent_data" / "craft_library"
    data.mkdir(parents=True)
    (data / "catalog.json").write_text("[]", encoding="utf-8")
    run = run_frozen("""
        before = list(sys.path)
        import openstrand, generate_creative_samples, generate_knot_samples
        from openstrand import library
        print(json.dumps({'root': str(openstrand.ROOT), 'library': str(library.FOLDER),
                          'added': [p for p in sys.path if p not in before]}))
    """.replace("import openstrand", "import json, openstrand", 1), tmp_path,
                     executable=tmp_path / "app" / "OpenStrandStudio")
    assert run.returncode == 0, run.stderr[-2000:]
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert Path(found["root"]) == (tmp_path / "app" / "agent_data").resolve()
    assert Path(found["library"]) == data.resolve()
    assert found["added"] == []


def test_the_build_packs_only_what_the_agent_reads():
    import agent_bundle
    files = {str(inside).replace(os.sep, "/"): path for path, inside in agent_bundle.data_files()}
    assert "craft_library/catalog.json" in files
    assert ".claude/skills/openstrand-designer/guide.md" in files
    assert ".claude/skills/openstrand-designer/drawing.md" in files
    assert any(name.startswith(".claude/skills/openstrand-designer/skills/") for name in files)
    assert any(name.startswith("mxn_samples/lh/starting/json/") for name in files)
    assert any(name.startswith("knot_samples/") for name in files)
    # The pictures the agent's searches show (openstrand.agent.sample_picture).
    assert "mxn_samples/lh/k1_continuation/images/mxn_lh_1x1_k1_continuation.png" in files
    assert "knot_samples/knots/images/figure_eight_4_1.png" in files
    # The app sample the library builds one entry from.
    assert "src/samples/chinese_cloverleaf.json" in files
    for name, path in files.items():
        assert ROOT.resolve() in path.resolve().parents
        top = name.split("/")[0]
        assert top in ("craft_library", ".claude", "knot_samples", "mxn_samples", "src"), name
        if top in ("knot_samples", "mxn_samples"):
            # A published sample, and the picture a search shows of it: nothing else.
            if name.endswith(".png"):
                assert "/images/" in name, name
                json_name = name.replace("/images/", "/json/")[:-len(".png")] + ".json"
                assert json_name in files, name
            else:
                assert name.endswith(".json") and "/json/" in name, name
        assert not any(part.startswith(".") for part in name.split("/")[3 if top == ".claude" else 0:]), name
    assert not any(name.startswith(".claude/") and not name.startswith(".claude/skills/openstrand-designer/")
                   for name in files)


def test_staging_keeps_the_data_and_drops_the_indentation(tmp_path, monkeypatch):
    import agent_bundle
    picked = [(p, i) for p, i in agent_bundle.data_files()
              if str(i).replace(os.sep, "/") in ("craft_library/catalog.json", "src/samples/chinese_cloverleaf.json",
                                                 ".claude/skills/openstrand-designer/guide.md")]
    monkeypatch.setattr(agent_bundle, "data_files", lambda: picked)
    (tmp_path / "agent_data" / "stale.txt").parent.mkdir()
    (tmp_path / "agent_data" / "stale.txt").write_text("from an earlier build")
    folder = agent_bundle.stage(tmp_path)
    assert folder == tmp_path / "agent_data" and not (folder / "stale.txt").exists()
    for path, inside in picked:
        out = folder / inside
        if path.suffix == ".json":
            assert json.loads(out.read_text(encoding="utf-8")) == json.loads(path.read_text(encoding="utf-8"))
            assert "\n" not in out.read_text(encoding="utf-8")
        else:
            assert out.read_bytes() == path.read_bytes()
