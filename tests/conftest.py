"""What every test shares."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

# The tests save made-up API keys: never in this computer's real password store (macOS
# Keychain, Windows Credential Manager, the Secret Service), where they would replace the
# person's own. agent_settings keeps them in the test's own settings folder instead.
os.environ["OPENSTRAND_KEYCHAIN"] = "off"

SRC = Path(__file__).resolve().parents[1] / "src"
_spare = []  # a folder of the tests' own, for a test on macOS that sets no APPDATA


@pytest.fixture(autouse=True)
def no_model_run_by_its_id_left_over():
    """A model a test ran by its id (providers.adopt) stays offered for the rest of the
    process, as it must in the agent: not into the next test."""
    yield
    providers = sys.modules.get("openstrand.providers")
    if providers is not None and getattr(providers, "ADOPTED", None):
        providers.ADOPTED.clear()
        providers.use_catalog({})


@pytest.fixture(autouse=True)
def agent_settings_never_the_real_ones(monkeypatch):
    """On macOS the app keeps claude.json in ~/Library whatever APPDATA says, so the tests,
    which give each run an APPDATA folder of its own, would read and write the person's real
    settings, their keys among them. In the tests it follows APPDATA there too, as on Windows
    and Linux, and is never the real folder."""
    if sys.platform != "darwin":
        return
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))
    import agent_settings
    if not _spare:
        _spare.append(tempfile.mkdtemp(prefix="oss_test_settings_"))
    monkeypatch.setattr(agent_settings, "settings_directory",
                        lambda: os.path.join(os.environ.get("APPDATA") or _spare[0], "OpenStrandStudio"))
