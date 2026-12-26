"""Two copies of the app running at once each keep their own undo steps.

Every copy keeps its steps in one shared folder (temp_states), in files named by
the session's id, a clock second. Two that began a session in the same second got
the same id: each overwrote the other's files, and Undo or Redo brought back the
other copy's drawing, or nothing. These start real processes and let them ask at
the same moment."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "tests", ROOT / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from test_undo_redo_metadata import make_manager
from undo_redo_manager import UndoRedoManager

COPY = """
import json, sys
sys.path[:0] = [%r, %r]
from test_undo_redo_metadata import FakeStrand, make_manager
folder, name = sys.argv[1:]
print('ready', flush=True)
sys.stdin.readline()
manager, canvas = make_manager(folder)
ids = [manager.session_id] + [manager.use_session() for _ in range(3)]
canvas.strands[:] = [FakeStrand(name)]
manager.save_state(allow_empty=True, action='attach.new', targets=[name])
print(json.dumps(ids), flush=True)
sys.stdin.readline()     # every copy has written its step by now
manager._reload_metadata_from_files()
print(json.dumps(manager.metadata_for_step(1)['targets']), flush=True)
""" % (str(ROOT / "tests"), str(ROOT / "src"))


def test_copies_that_start_in_the_same_second_keep_their_own_steps(tmp_path):
    names = ["%d_1" % number for number in range(1, 6)]
    copies = [subprocess.Popen([sys.executable, "-c", COPY, str(tmp_path), name], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) for name in names]

    def answers():
        for copy in copies:  # every copy goes on at once
            copy.stdin.write("\n")
            copy.stdin.flush()
        return [json.loads(copy.stdout.readline()) for copy in copies]

    try:
        assert [copy.stdout.readline().strip() for copy in copies] == ["ready"] * len(copies)
        time.sleep(1 - time.time() % 1)  # the start of a second, so they all share it
        ids = [session_id for own in answers() for session_id in own]
        assert len(set(ids)) == len(ids) == 4 * len(copies), sorted(ids)
        # Each still reads the step it wrote itself.
        assert answers() == [[name] for name in names]
    finally:
        for copy in copies:
            copy.kill()
            copy.wait()
            copy.stdin.close()
            copy.stdout.close()


def test_an_id_still_reads_as_the_time_the_session_began(tmp_path, monkeypatch):
    """The History page shows the id as a date, and sorts by it."""
    # The seconds taken by the tests before this one, in the same process, are not its own.
    monkeypatch.setattr(UndoRedoManager, "_issued_session_ids", set())
    began = datetime.now().replace(microsecond=0)
    manager, _canvas = make_manager(tmp_path)
    ids = [manager.session_id] + [manager.use_session() for _ in range(3)]
    assert ids == sorted(set(ids)) and all(len(name) == 14 for name in ids)
    first = datetime.strptime(ids[0], "%Y%m%d%H%M%S")
    assert 0 <= (first - began).total_seconds() < 10


def test_a_second_another_copy_has_claimed_is_passed_over(tmp_path):
    """Its log is there from the moment it has the id, before any step."""
    manager, _canvas = make_manager(tmp_path)
    assert os.path.exists(manager.journal_path)
    assert not manager._claim_session_id(manager.session_id)
    assert manager._claim_session_id("20200101000000")
    assert not manager._claim_session_id("20200101000000")


def test_coming_back_to_a_tab_keeps_its_id(tmp_path):
    manager, _canvas = make_manager(tmp_path)
    first = manager.session_id
    assert manager.use_session() != first
    assert manager.use_session(first) == first == manager.session_id


def test_a_folder_that_cannot_be_written_still_gives_an_id(tmp_path):
    manager, _canvas = make_manager(tmp_path)
    manager.temp_dir = str(tmp_path / "gone")
    assert len(manager.use_session()) == 14
