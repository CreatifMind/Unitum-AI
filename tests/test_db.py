import json
import pytest
from pathlib import Path
from unitum.db import DatabaseManager, StateEntry


@pytest.fixture
def temp_db(tmp_path: Path):
    return DatabaseManager(base_dir=tmp_path)


def test_init_database(temp_db: DatabaseManager):
    assert temp_db.db_path.exists()
    assert temp_db.count_entries() == 0


def test_add_entry_and_mirrors(temp_db: DatabaseManager):
    entry = StateEntry(
        agent_id="cursor-agent",
        project_name="unitum-test",
        status="in_progress",
        active_task="Setup SQLite storage engine",
        decisions_made=["Use WAL mode", "Store mirrors as markdown and json"],
        learnings=["WAL mode improves multi-process throughput"],
        files_affected=["src/unitum/db.py"],
    )
    saved = temp_db.add_entry(entry)

    assert saved.entry_id is not None
    assert temp_db.count_entries(project_name="unitum-test") == 1

    # Check mirror files created
    assert temp_db.md_mirror_path.exists()
    assert temp_db.json_mirror_path.exists()

    md_content = temp_db.md_mirror_path.read_text(encoding="utf-8")
    assert "Setup SQLite storage engine" in md_content
    assert "Use WAL mode" in md_content
    assert "cursor-agent" in md_content

    json_content = json.loads(temp_db.json_mirror_path.read_text(encoding="utf-8"))
    assert json_content["total_entries"] == 1
    assert json_content["entries"][0]["agent_id"] == "cursor-agent"


def test_query_active_tasks(temp_db: DatabaseManager):
    temp_db.add_entry(
        StateEntry(
            agent_id="agent-1",
            project_name="proj",
            status="in_progress",
            active_task="Task 1",
        )
    )
    temp_db.add_entry(
        StateEntry(
            agent_id="agent-2",
            project_name="proj",
            status="completed",
            active_task="Task 2",
        )
    )
    temp_db.add_entry(
        StateEntry(
            agent_id="agent-3",
            project_name="proj",
            status="blocked",
            active_task="Task 3",
        )
    )

    active = temp_db.get_active_tasks(project_name="proj")
    assert len(active) == 2
    task_names = [e.active_task for e in active]
    assert "Task 1" in task_names
    assert "Task 3" in task_names
    assert "Task 2" not in task_names
