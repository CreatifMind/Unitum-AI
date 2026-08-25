"""
Database management and SQLite storage engine for Unitum-AI.
Supports WAL mode, concurrent agent writes, and auto-compiling markdown/JSON mirrors.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


DEFAULT_GLOBAL_DIR = Path.home() / ".unitum"


class StateEntry(BaseModel):
    """Data model representing an atomic state entry logged by an agent or human."""
    entry_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    agent_id: str = Field(description="Identifier of the acting agent or user (e.g., cursor-agent, claude-code, gemini-cli, human-dev)")
    session_id: Optional[str] = Field(default=None, description="Optional session or conversation identifier")
    project_name: str = Field(default="default", description="Name of the project or workspace")
    status: str = Field(default="in_progress", description="Status: in_progress, completed, blocked, pivot")
    decisions_made: List[str] = Field(default_factory=list, description="Architectural or code decisions committed")
    learnings: List[str] = Field(default_factory=list, description="Key insights, gotchas, or dependency nuances")
    active_task: str = Field(description="Single-line summary of current focus or activity")
    files_affected: List[str] = Field(default_factory=list, description="List of touched or modified file paths")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Custom agent metadata or tool details")

    def to_sqlite_params(self) -> tuple:
        return (
            self.entry_id,
            self.timestamp,
            self.agent_id,
            self.session_id or "",
            self.project_name,
            self.status,
            json.dumps(self.decisions_made),
            json.dumps(self.learnings),
            self.active_task,
            json.dumps(self.files_affected),
            json.dumps(self.metadata),
        )

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> StateEntry:
        return cls(
            entry_id=row["entry_id"],
            timestamp=row["timestamp"],
            agent_id=row["agent_id"],
            session_id=row["session_id"] or None,
            project_name=row["project_name"],
            status=row["status"],
            decisions_made=json.loads(row["decisions_made"] or "[]"),
            learnings=json.loads(row["learnings"] or "[]"),
            active_task=row["active_task"],
            files_affected=json.loads(row["files_affected"] or "[]"),
            metadata=json.loads(row["metadata"] or "{}"),
        )


class DatabaseManager:
    """Manages the SQLite database, WAL mode, queries, and file-based mirrors."""

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = Path(base_dir).resolve() if base_dir else DEFAULT_GLOBAL_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.base_dir / "state.db"
        self.md_mirror_path = self.base_dir / "SHARED_CONTEXT.md"
        self.json_mirror_path = self.base_dir / "state.json"
        self.config_path = self.base_dir / "config.json"
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a configured SQLite connection with WAL mode and row factory."""
        conn = sqlite3.connect(str(self.db_path), timeout=20.0)
        conn.row_factory = sqlite3.Row
        # Enable Write-Ahead Logging for high concurrency across multiple processes/agents
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_db(self) -> None:
        """Creates the necessary schema and indexes."""
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS state_entries (
                    entry_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    session_id TEXT,
                    project_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    decisions_made TEXT NOT NULL,
                    learnings TEXT NOT NULL,
                    active_task TEXT NOT NULL,
                    files_affected TEXT NOT NULL,
                    metadata TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_entries_project ON state_entries(project_name);"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_entries_timestamp ON state_entries(timestamp DESC);"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_entries_agent ON state_entries(agent_id);"
            )
            conn.commit()

    def add_entry(self, entry: StateEntry) -> StateEntry:
        """Appends a new state entry to the SQLite database and syncs mirrors."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO state_entries (
                    entry_id, timestamp, agent_id, session_id, project_name,
                    status, decisions_made, learnings, active_task, files_affected, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                entry.to_sqlite_params(),
            )
            conn.commit()

        self.sync_mirrors(project_name=entry.project_name)
        return entry

    def get_entries(
        self,
        limit: int = 50,
        project_name: Optional[str] = None,
        agent_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[StateEntry]:
        """Retrieves entries sorted by timestamp descending with optional filters."""
        query = "SELECT * FROM state_entries WHERE 1=1"
        params: List[Any] = []

        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)
        if agent_id:
            query += " AND agent_id = ?"
            params.append(agent_id)
        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            return [StateEntry.from_row(row) for row in rows]

    def get_latest_entry(self, project_name: Optional[str] = None) -> Optional[StateEntry]:
        """Returns the single most recent state entry."""
        entries = self.get_entries(limit=1, project_name=project_name)
        return entries[0] if entries else None

    def get_active_tasks(self, project_name: Optional[str] = None) -> List[StateEntry]:
        """Returns the most recent active tasks (status in_progress or blocked)."""
        query = """
            SELECT * FROM state_entries
            WHERE status IN ('in_progress', 'blocked')
        """
        params: List[Any] = []
        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)
        query += " ORDER BY timestamp DESC LIMIT 10"

        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            return [StateEntry.from_row(row) for row in cursor.fetchall()]

    def count_entries(self, project_name: Optional[str] = None) -> int:
        """Returns total entries count."""
        query = "SELECT COUNT(*) as count FROM state_entries WHERE 1=1"
        params: List[Any] = []
        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)
        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            row = cursor.fetchone()
            return row["count"] if row else 0

    def sync_mirrors(self, project_name: Optional[str] = None) -> None:
        """Compiles latest state into SHARED_CONTEXT.md and state.json atomically."""
        from unitum.formatter import ContextFormatter

        entries = self.get_entries(limit=30, project_name=project_name)
        formatter = ContextFormatter(entries, project_name=project_name)

        # Atomic Markdown write
        md_content = formatter.to_markdown()
        tmp_md = self.md_mirror_path.with_suffix(".tmp")
        tmp_md.write_text(md_content, encoding="utf-8")
        tmp_md.replace(self.md_mirror_path)

        # Atomic JSON write
        json_content = formatter.to_json()
        tmp_json = self.json_mirror_path.with_suffix(".tmp")
        tmp_json.write_text(json_content, encoding="utf-8")
        tmp_json.replace(self.json_mirror_path)

    def load_config(self) -> Dict[str, Any]:
        """Loads configuration from ~/.unitum/config.json."""
        if self.config_path.exists():
            try:
                return json.loads(self.config_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def save_config(self, config: Dict[str, Any]) -> None:
        """Saves configuration to ~/.unitum/config.json."""
        self.config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
