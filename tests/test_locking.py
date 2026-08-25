import pytest
from pathlib import Path
from unitum.db import DatabaseManager
from unitum.locking import LockManager


@pytest.fixture
def temp_db(tmp_path: Path):
    return DatabaseManager(base_dir=tmp_path)


def test_acquire_and_release_lock(temp_db: DatabaseManager):
    mgr = LockManager(temp_db)
    success, lock, msg = mgr.acquire_lock("src/auth.py", agent_id="cursor-agent", active_intent="Refactoring JWT")
    assert success is True
    assert lock.file_path == "src/auth.py"
    assert lock.agent_id == "cursor-agent"

    # Same agent renews lock
    success, lock2, msg2 = mgr.acquire_lock("src/auth.py", agent_id="cursor-agent", active_intent="Still refactoring")
    assert success is True

    # Different agent attempts to lock -> collision conflict
    success, lock3, msg3 = mgr.acquire_lock("src/auth.py", agent_id="claude-code", active_intent="Trying to edit auth")
    assert success is False
    assert "COLLISION CONFLICT" in msg3

    # Release lock
    rel_ok, rel_msg = mgr.release_lock("src/auth.py", agent_id="cursor-agent")
    assert rel_ok is True

    # Now claude-code can acquire
    success, lock4, msg4 = mgr.acquire_lock("src/auth.py", agent_id="claude-code", active_intent="Acquiring now")
    assert success is True
    assert lock4.agent_id == "claude-code"


def test_check_conflicts(temp_db: DatabaseManager):
    mgr = LockManager(temp_db)
    mgr.acquire_lock("src/db.py", agent_id="cursor-agent", active_intent="Schema migration")

    conflicts = mgr.check_conflicts(["src/db.py", "src/api.py"], agent_id="claude-code")
    assert len(conflicts) == 1
    assert conflicts[0]["file_path"] == "src/db.py"
    assert conflicts[0]["locked_by"] == "cursor-agent"

    # Same agent has zero conflicts with its own locks
    self_conflicts = mgr.check_conflicts(["src/db.py"], agent_id="cursor-agent")
    assert len(self_conflicts) == 0
