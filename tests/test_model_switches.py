"""Settings > Models: the switch that keeps every AI model off the internet, and the one for
the providers based in China (off until the person allows them). providers.POLICY asks
agent_settings before every request leaves, so nothing they forbid is ever sent: not by
the app, not by the agent it starts, not by a share with the developer."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from openstrand import providers  # noqa: E402
import agent_settings  # noqa: E402
import agent_sharing  # noqa: E402


# The app's own copy of providers.py, which agent_settings loads (the same module as
# openstrand.providers in the agent, but another copy when a test imported agent_settings first).
APP = agent_settings.providers


@pytest.fixture
def settings(tmp_path, monkeypatch):
    """This test's own settings, asked before every request as in the app and the agent."""
    monkeypatch.setenv("APPDATA", str(tmp_path))
    for copy in {id(providers): providers, id(APP): APP}.values():
        monkeypatch.setattr(copy, "POLICY", agent_settings.refusal)
    for spec in providers.PROVIDERS.values():
        monkeypatch.delenv(spec.env, raising=False)
    return Path(agent_settings.settings_path())


def test_the_providers_based_in_china_are_off_until_the_person_allows_them(settings):
    saved = agent_settings.load()
    assert saved["models_on"] is True and saved["allow_china"] is False
    offered = dict(agent_settings.models())
    assert "claude-sonnet-5-5" in offered and "gpt-6.1-terra" in offered and "grok-4.7" in offered
    assert not {"kimi-k3.1-pro", "deepseek-flash", "qwen3.8-max"} & set(offered)
    with pytest.raises(ValueError, match="unknown model"):
        agent_settings.save(model="deepseek-flash")
    with pytest.raises(providers.NotAllowed, match="DeepSeek is turned off"):
        providers.check_allowed("deepseek")
    providers.check_allowed("anthropic")
    agent_settings.save(allow_china=True, model="kimi-k3.1-pro")
    assert agent_settings.load()["model"] == "kimi-k3.1-pro" and "qwen3.8-max" in dict(agent_settings.models())
    providers.check_allowed("moonshot")
    agent_settings.save(allow_china=False)  # off again: the saved model moves off Kimi
    assert agent_settings.load()["model"] == "claude-sonnet-5-5"
    with pytest.raises(providers.NotAllowed, match=r"Moonshot AI \(Kimi\) is turned off"):
        providers.check_allowed("moonshot")
    # Someone who used DeepSeek with an earlier version: back on Claude until they allow it.
    settings.write_text(json.dumps({"model": "deepseek-flash", "api_keys": {"deepseek": "sk-ds-1234567890"}}),
                        encoding="utf-8")
    assert agent_settings.load()["model"] == "claude-sonnet-5-5"
    assert agent_settings.load()["keys"] == {"deepseek": "sk-ds-1234567890"}  # the key itself stays


def test_with_models_off_nothing_is_sent_anywhere(settings, monkeypatch):
    agent_settings.save(provider_key=("xai", "xai-test-1234567890"), models_on=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-ds-from-env")
    for provider in (*providers.PROVIDERS, None):  # None: a share with the developer
        with pytest.raises(providers.NotAllowed, match="The OpenStrand agent is turned off"):
            providers.check_allowed(provider)
    assert not agent_settings.refresh_due()  # no daily Refresh models
    asked = []
    monkeypatch.setattr(APP, "refresh", lambda keys, timeout=30.0: asked.append(dict(keys)) or {"providers": {}})
    agent_settings.fetch_catalog()
    with pytest.raises(APP.NotAllowed):
        agent_sharing.send(b"OSS1" + bytes(2000), "https://openstrand-share.example.workers.dev/v1/share")
    # On again: only the providers allowed are asked (not DeepSeek, whose key is in the environment).
    agent_settings.save(models_on=True)
    assert agent_settings.refresh_due()
    agent_settings.fetch_catalog()
    assert asked == [{}, {"xai": "xai-test-1234567890"}]
    agent_settings.save(allow_china=True)
    agent_settings.fetch_catalog()
    assert asked[-1] == {"xai": "xai-test-1234567890", "deepseek": "sk-ds-from-env"}


def test_one_switch_turns_the_agent_off_and_the_earlier_hide_box_counts_as_off(settings):
    """There is one switch (models_on). An earlier version had a second box that only hid the
    button (show_button): whoever unticked it finds the agent off everywhere, not back in
    the toolbar, until they tick the one switch, which is then all that is saved."""
    assert agent_settings.agent_on() and "show_button" not in agent_settings.load()
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps({"show_button": False, "share": True}), encoding="utf-8")
    assert not agent_settings.agent_on() and agent_settings.load()["models_on"] is False
    assert "turned off" in agent_settings.refusal("anthropic") and not agent_settings.sharing_on()
    agent_settings.save(models_on=True)
    assert agent_settings.agent_on() and agent_settings.refusal("anthropic") is None
    assert "show_button" not in json.loads(settings.read_text(encoding="utf-8"))
    with pytest.raises(TypeError):
        agent_settings.save(show_button=False)  # no such setting any more


@pytest.mark.parametrize("saved, model, said", [
    ({"models_on": False}, "haiku", "The OpenStrand agent is turned off"),
    ({"show_button": False}, "haiku", "The OpenStrand agent is turned off"),  # the earlier version's box
    ({}, "deepseek", "DeepSeek is turned off"),
    ('{"models_on": false, "damaged', "haiku", "claude.json) could not be read"),  # never read as "on"
])
def test_the_agent_sends_nothing_the_settings_forbid(tmp_path, saved, model, said):
    pytest.importorskip("anthropic")
    # Where the agent looks: APPDATA's folder, or on macOS the home's Library (both this test's own).
    for folder in (tmp_path / "appdata" / "OpenStrandStudio",
                   tmp_path / "home" / "Library" / "Application Support" / "OpenStrandStudio"):
        folder.mkdir(parents=True)
        (folder / "claude.json").write_text(saved if isinstance(saved, str) else json.dumps(saved),
                                            encoding="utf-8")
    env = dict(os.environ, APPDATA=str(tmp_path / "appdata"), HOME=str(tmp_path / "home"),
               ANTHROPIC_API_KEY="sk-ant-test", DEEPSEEK_API_KEY="sk-ds-test", QT_QPA_PLATFORM="offscreen")
    env.pop("OPENSTRAND_TEST_API", None)
    run = subprocess.run([sys.executable, "-m", "openstrand", "agent", "a heart", "--model", model,
                          "--out-dir", str(tmp_path / "out")], cwd=ROOT, env=env, capture_output=True,
                         text=True, timeout=300)
    assert run.returncode == 1 and said in run.stderr, run.stderr[-2000:]


def test_settings_that_cannot_be_read_keep_ai_models_off_and_are_never_written_over(settings, monkeypatch):
    """claude.json that is there and cannot be read is not "nothing saved": the switch the
    person turned off stays off, the button stays away, and nothing but their own save
    writes the file again (a save from what could not be read would lose what it held)."""
    path = str(settings)
    monkeypatch.setattr(agent_settings.time, "sleep", lambda seconds: None)
    assert agent_settings.refusal("anthropic") is None and agent_settings.agent_on()  # no file yet
    agent_settings.save(models_on=False, max_cost=5)
    assert "turned off" in agent_settings.refusal("anthropic") and not agent_settings.agent_on()
    good = open(path, encoding="utf-8").read()
    for damaged in ("", '{"models_on": fal', "[1, 2]"):
        with open(path, "w", encoding="utf-8") as f:
            f.write(damaged)
        assert "could not be read" in agent_settings.refusal("anthropic")
        assert "could not be read" in agent_settings.refusal(None)  # no share either
        assert agent_settings.load()["models_on"] is False and not agent_settings.agent_on()
        assert not agent_settings.sharing_on()
        agent_settings.add_spending(0.25)  # what the panel does after a request: not over this file
        assert open(path, encoding="utf-8").read() == damaged
    # Held or half written for a moment only: it is asked for again, and read.
    tries = []

    def back(seconds):
        tries.append(seconds)
        with open(path, "w", encoding="utf-8") as f:
            f.write(good)
    monkeypatch.setattr(agent_settings.time, "sleep", back)
    saved = agent_settings.load()
    assert tries and saved["models_on"] is False and saved["max_cost"] == 5.0 and "unreadable" not in saved
    # A file that stays damaged: the person ticks the box again, and that writes it anew.
    monkeypatch.setattr(agent_settings.time, "sleep", lambda seconds: None)
    with open(path, "w", encoding="utf-8") as f:
        f.write("{damaged")
    agent_settings.save(models_on=True)
    assert agent_settings.refusal("anthropic") is None and agent_settings.agent_on()
    assert json.load(open(path, encoding="utf-8"))["models_on"] is True


FLASH_LIST = {"providers": {"google": {"models": [{"id": m} for m in (
    "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-4-hydrogen", "gemini-3.8-flash")]}}}


def test_the_model_an_agent_runs_stays_when_a_later_read_of_the_list_fails(settings, monkeypatch):
    """gemini-3.8-flash, found by Refresh models, stopped after four steps with "unknown model
    gemini-3.8-flash": reading the skills switched off read claude.json again while the app
    was writing it (Windows holds it for a moment), found no list, and every model Refresh
    found went with it. The model the agent runs (pin) stays; a list read once is not read again."""
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps({"model": "gemini-3.8-flash", "catalog": FLASH_LIST}), encoding="utf-8")
    catalog, problem = agent_settings.read_catalog()
    assert problem is None
    APP.use_catalog(catalog)
    assert APP.pin("gemini-3.8-flash") == "gemini-3.8-flash"
    real_open = open

    def held(path, *a, **k):  # the app is replacing claude.json: every open is refused
        if str(path) == str(settings):
            raise PermissionError(13, "The process cannot access the file", str(path))
        return real_open(path, *a, **k)
    monkeypatch.setattr("builtins.open", held)
    monkeypatch.setattr(agent_settings.time, "sleep", lambda s: None)
    assert agent_settings.read_catalog()[0] == {}  # tried again, and still held
    agent_settings.load()  # what skills.py does mid-run
    assert APP.provider_of("gemini-3.8-flash").key == "google"
    assert "gemini-3.5-flash-lite" not in APP.MODELS  # only the model it runs, not a guess


def test_a_list_read_once_is_not_read_again(settings, monkeypatch):
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps({"catalog": FLASH_LIST}), encoding="utf-8")
    data = agent_settings._read()
    monkeypatch.setattr(agent_settings, "read_catalog", lambda: pytest.fail("claude.json read a second time"))
    assert "gemini-3.8-flash" in [m for m, _ in agent_settings.models(data)]


def test_the_list_is_read_again_after_a_moment_held(settings, monkeypatch):
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps({"catalog": FLASH_LIST}), encoding="utf-8")
    real_open, refused = open, []

    def held_once(path, *a, **k):
        if str(path) == str(settings) and not refused:
            refused.append(path)
            raise PermissionError(13, "The process cannot access the file", str(path))
        return real_open(path, *a, **k)
    monkeypatch.setattr("builtins.open", held_once)
    monkeypatch.setattr(agent_settings.time, "sleep", lambda s: None)
    catalog, problem = agent_settings.read_catalog()
    assert refused and problem is None and catalog == FLASH_LIST


def test_a_pinned_model_keeps_the_prices_last_listed_when_a_later_read_fails():
    """Refresh lists the model the agent runs at new prices; a read after that fails: the
    model stays, at the new prices, not those it had when it was pinned."""
    try:
        APP.use_catalog(FLASH_LIST)
        APP.pin("gemini-3.8-flash")
        repriced = {"providers": {"google": {"models": [{"id": "gemini-3.8-flash", "prices": [1, 2, 1, 0.1]}]}}}
        APP.use_catalog(repriced)
        assert APP.PRICES["gemini-3.8-flash"] == (1, 2, 1, 0.1)
        APP.use_catalog({})  # the next read failed
        assert APP.PRICES["gemini-3.8-flash"] == (1, 2, 1, 0.1)
    finally:
        APP.ADOPTED.clear()
        APP.use_catalog({})
