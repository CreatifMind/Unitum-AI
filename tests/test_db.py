import json
import pytest
from pathlib import Path
from unitum.db import DatabaseManager
from unitum.models import ProjectIntent, SolvedKnowledge, StateEntry


@pytest.fixture
def temp_db(tmp_path: Path):
    return DatabaseManager(base_dir=tmp_path)


def test_intent_persistence(temp_db: DatabaseManager):
    intent = ProjectIntent(
        category="security",
        title="Sanitize API Keys",
        constraint_body="All secrets must be redacted before saving state.",
        enforced_by="sanitizer_middleware",
        project_name="unitum-test",
    )
    saved = temp_db.add_intent(intent)
    assert saved.intent_id is not None

    intents = temp_db.get_intents(project_name="unitum-test")
    assert len(intents) == 1
    assert intents[0].title == "Sanitize API Keys"


def test_solved_knowledge_and_fts5_search(temp_db: DatabaseManager):
    k1 = SolvedKnowledge(
        type="dead_end",
        trigger_pattern="LibreSSL urllib3 warning on macOS",
        root_cause="LibreSSL 2.8.3 lacks OpenSSL 1.1.1 features",
        resolution_or_alternative="Filter warning via warnings.filterwarnings",
        agent_id="claude-code",
        project_name="unitum-test",
    )
    k2 = SolvedKnowledge(
        type="verified_solution",
        trigger_pattern="SQLite concurrent writes in multi-agent setup",
        root_cause="Default rollback journal locks entire database",
        resolution_or_alternative="Enable PRAGMA journal_mode=WAL with busy_timeout=5000",
        agent_id="cursor-agent",
        project_name="unitum-test",
    )

    temp_db.add_knowledge(k1)
    temp_db.add_knowledge(k2)

    results = temp_db.search_knowledge("LibreSSL", project_name="unitum-test")
    assert len(results) >= 1
    assert "LibreSSL" in results[0].trigger_pattern

    wal_results = temp_db.search_knowledge("concurrent", project_name="unitum-test")
    assert len(wal_results) >= 1
    assert "WAL" in wal_results[0].resolution_or_alternative
