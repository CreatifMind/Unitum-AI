"""
Database management, SQLite storage engine (v2.0), WAL mode, and FTS5 search for Unitum-AI.
Implements the 4 Tensona-grade memory pillars with secret sanitization and auto-mirrors.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from unitum.models import FileLock, ProjectIntent, SessionEvent, SolvedKnowledge, StateEntry, utc_now_iso
from unitum.sanitizer import sanitize

DEFAULT_GLOBAL_DIR = Path.home() / ".unitum"


class DatabaseManager:
    """Manages SQLite storage, FTS5 full-text indexing, WAL concurrency, and auto-mirrors."""

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = Path(base_dir).resolve() if base_dir else DEFAULT_GLOBAL_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.base_dir / "state.db"
        self.md_mirror_path = self.base_dir / "SHARED_CONTEXT.md"
        self.json_mirror_path = self.base_dir / "state.json"
        self.locks_mirror_path = self.base_dir / "LOCK_REGISTRY.json"
        self.config_path = self.base_dir / "config.json"
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a configured SQLite connection with WAL mode and row factory."""
        conn = sqlite3.connect(str(self.db_path), timeout=20.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_db(self) -> None:
        """Creates the 4-pillar relational schema, indexes, and FTS5 virtual tables."""
        with self._get_connection() as conn:
            # 1. Legacy & Aggregate State Entries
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
            conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_project ON state_entries(project_name);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_timestamp ON state_entries(timestamp DESC);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_agent ON state_entries(agent_id);")

            # 2. Repository Intent & Constraints
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS project_intent (
                    intent_id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    constraint_body TEXT NOT NULL,
                    enforced_by TEXT NOT NULL,
                    project_name TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_intent_project ON project_intent(project_name);")

            # 3. Solved Knowledge & Dead Ends
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS solved_knowledge (
                    knowledge_id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    trigger_pattern TEXT NOT NULL,
                    root_cause TEXT NOT NULL,
                    resolution_or_alternative TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    project_name TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_project ON solved_knowledge(project_name);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_type ON solved_knowledge(type);")

            # FTS5 Virtual Table for Instant Search
            try:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                        knowledge_id UNINDEXED,
                        type,
                        trigger_pattern,
                        root_cause,
                        resolution_or_alternative,
                        agent_id,
                        project_name
                    );
                    """
                )
            except Exception:
                pass  # FTS5 fallback if not compiled in custom SQLite

            # 4. Live Resource Leases (File Locks)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS file_locks (
                    lock_id TEXT PRIMARY KEY,
                    file_path TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    session_id TEXT,
                    active_intent TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    project_name TEXT NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_locks_path ON file_locks(file_path);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_locks_expires ON file_locks(expires_at);")

            # 5. Session Events Stream
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_events (
                    event_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    project_name TEXT NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_project ON session_events(project_name);")

            conn.commit()

    # -------------------------------------------------------------------------
    # State Entries
    # -------------------------------------------------------------------------

    def add_entry(self, entry: StateEntry) -> StateEntry:
        """Sanitizes and records a new state entry into SQLite, syncing mirrors."""
        entry.active_task = sanitize(entry.active_task)
        entry.decisions_made = sanitize(entry.decisions_made)
        entry.learnings = sanitize(entry.learnings)

        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO state_entries (
                    entry_id, timestamp, agent_id, session_id, project_name,
                    status, decisions_made, learnings, active_task, files_affected, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.entry_id,
                    entry.timestamp,
                    entry.agent_id,
                    entry.session_id or "",
                    entry.project_name,
                    entry.status,
                    json.dumps(entry.decisions_made),
                    json.dumps(entry.learnings),
                    entry.active_task,
                    json.dumps(entry.files_affected),
                    json.dumps(entry.metadata),
                ),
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
            return [
                StateEntry(
                    entry_id=r["entry_id"],
                    timestamp=r["timestamp"],
                    agent_id=r["agent_id"],
                    session_id=r["session_id"] or None,
                    project_name=r["project_name"],
                    status=r["status"],
                    decisions_made=json.loads(r["decisions_made"] or "[]"),
                    learnings=json.loads(r["learnings"] or "[]"),
                    active_task=r["active_task"],
                    files_affected=json.loads(r["files_affected"] or "[]"),
                    metadata=json.loads(r["metadata"] or "{}"),
                )
                for r in rows
            ]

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

    # -------------------------------------------------------------------------
    # Pillar 1: Repository Intent & Architecture Constraints
    # -------------------------------------------------------------------------

    def add_intent(self, intent: ProjectIntent) -> ProjectIntent:
        """Saves or updates a project architectural rule / constraint."""
        intent.title = sanitize(intent.title)
        intent.constraint_body = sanitize(intent.constraint_body)

        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO project_intent (
                    intent_id, category, title, constraint_body, enforced_by, project_name, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    intent.intent_id,
                    intent.category,
                    intent.title,
                    intent.constraint_body,
                    intent.enforced_by,
                    intent.project_name,
                    intent.updated_at,
                ),
            )
            conn.commit()

        self.sync_mirrors(project_name=intent.project_name)
        return intent

    def get_intents(self, project_name: Optional[str] = None) -> List[ProjectIntent]:
        """Retrieves active architectural intents and constraints."""
        query = "SELECT * FROM project_intent WHERE 1=1"
        params: List[Any] = []
        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)
        query += " ORDER BY updated_at DESC"

        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            return [
                ProjectIntent(
                    intent_id=r["intent_id"],
                    category=r["category"],
                    title=r["title"],
                    constraint_body=r["constraint_body"],
                    enforced_by=r["enforced_by"],
                    project_name=r["project_name"],
                    updated_at=r["updated_at"],
                )
                for r in cursor.fetchall()
            ]

    # -------------------------------------------------------------------------
    # Pillar 2: Solved Knowledge & Dead Ends (with FTS5)
    # -------------------------------------------------------------------------

    def add_knowledge(self, item: SolvedKnowledge) -> SolvedKnowledge:
        """Persists a verified solution or dead end with FTS5 search index."""
        item.trigger_pattern = sanitize(item.trigger_pattern)
        item.root_cause = sanitize(item.root_cause)
        item.resolution_or_alternative = sanitize(item.resolution_or_alternative)

        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO solved_knowledge (
                    knowledge_id, type, trigger_pattern, root_cause,
                    resolution_or_alternative, agent_id, project_name, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.knowledge_id,
                    item.type,
                    item.trigger_pattern,
                    item.root_cause,
                    item.resolution_or_alternative,
                    item.agent_id,
                    item.project_name,
                    item.timestamp,
                ),
            )

            # Update FTS5 index
            try:
                conn.execute(
                    """
                    INSERT INTO knowledge_fts (
                        knowledge_id, type, trigger_pattern, root_cause,
                        resolution_or_alternative, agent_id, project_name
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.knowledge_id,
                        item.type,
                        item.trigger_pattern,
                        item.root_cause,
                        item.resolution_or_alternative,
                        item.agent_id,
                        item.project_name,
                    ),
                )
            except Exception:
                pass

            conn.commit()

        self.sync_mirrors(project_name=item.project_name)
        return item

    def get_knowledge(
        self,
        item_type: Optional[str] = None,
        limit: int = 50,
        project_name: Optional[str] = None,
    ) -> List[SolvedKnowledge]:
        """Retrieves solved knowledge or dead ends."""
        query = "SELECT * FROM solved_knowledge WHERE 1=1"
        params: List[Any] = []
        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)
        if item_type:
            query += " AND type = ?"
            params.append(item_type)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            return [
                SolvedKnowledge(
                    knowledge_id=r["knowledge_id"],
                    type=r["type"],
                    trigger_pattern=r["trigger_pattern"],
                    root_cause=r["root_cause"],
                    resolution_or_alternative=r["resolution_or_alternative"],
                    agent_id=r["agent_id"],
                    project_name=r["project_name"],
                    timestamp=r["timestamp"],
                )
                for r in cursor.fetchall()
            ]

    def search_knowledge(self, query_text: str, limit: int = 10, project_name: Optional[str] = None) -> List[SolvedKnowledge]:
        """Performs full-text search against knowledge and dead-end base."""
        with self._get_connection() as conn:
            try:
                sql = """
                    SELECT k.* FROM solved_knowledge k
                    JOIN knowledge_fts fts ON k.knowledge_id = fts.knowledge_id
                    WHERE knowledge_fts MATCH ?
                """
                params = [query_text]
                if project_name:
                    sql += " AND k.project_name = ?"
                    params.append(project_name)
                sql += " ORDER BY k.timestamp DESC LIMIT ?"
                params.append(limit)
                cursor = conn.execute(sql, params)
                rows = cursor.fetchall()
                if rows:
                    return [
                        SolvedKnowledge(
                            knowledge_id=r["knowledge_id"],
                            type=r["type"],
                            trigger_pattern=r["trigger_pattern"],
                            root_cause=r["root_cause"],
                            resolution_or_alternative=r["resolution_or_alternative"],
                            agent_id=r["agent_id"],
                            project_name=r["project_name"],
                            timestamp=r["timestamp"],
                        )
                        for r in rows
                    ]
            except Exception:
                pass

            # Fallback to LIKE substring search if FTS syntax matches fail
            fallback_sql = """
                SELECT * FROM solved_knowledge
                WHERE (trigger_pattern LIKE ? OR root_cause LIKE ? OR resolution_or_alternative LIKE ?)
            """
            wildcard = f"%{query_text}%"
            f_params = [wildcard, wildcard, wildcard]
            if project_name:
                fallback_sql += " AND project_name = ?"
                f_params.append(project_name)
            fallback_sql += " ORDER BY timestamp DESC LIMIT ?"
            f_params.append(limit)
            cursor = conn.execute(fallback_sql, f_params)
            return [
                SolvedKnowledge(
                    knowledge_id=r["knowledge_id"],
                    type=r["type"],
                    trigger_pattern=r["trigger_pattern"],
                    root_cause=r["root_cause"],
                    resolution_or_alternative=r["resolution_or_alternative"],
                    agent_id=r["agent_id"],
                    project_name=r["project_name"],
                    timestamp=r["timestamp"],
                )
                for r in cursor.fetchall()
            ]

    # -------------------------------------------------------------------------
    # Pillar 3: Resource Leases & File Locks
    # -------------------------------------------------------------------------

    def save_lock(self, lock: FileLock) -> FileLock:
        """Saves or updates a file lease."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO file_locks (
                    lock_id, file_path, agent_id, session_id, active_intent,
                    acquired_at, expires_at, project_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lock.lock_id,
                    lock.file_path,
                    lock.agent_id,
                    lock.session_id or "",
                    lock.active_intent,
                    lock.acquired_at,
                    lock.expires_at,
                    lock.project_name,
                ),
            )
            conn.commit()

        self.sync_mirrors(project_name=lock.project_name)
        return lock

    def get_lock_by_path(self, file_path: str, project_name: Optional[str] = None) -> Optional[FileLock]:
        """Retrieves active lock for a specific file if unexpired."""
        query = "SELECT * FROM file_locks WHERE file_path = ?"
        params: List[Any] = [file_path]
        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)

        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            r = cursor.fetchone()
            if not r:
                return None

            # Check expiration
            expires_at = datetime.fromisoformat(r["expires_at"])
            if expires_at < datetime.now(timezone.utc):
                # Expired -> reap it
                self.delete_lock(r["lock_id"])
                return None

            return FileLock(
                lock_id=r["lock_id"],
                file_path=r["file_path"],
                agent_id=r["agent_id"],
                session_id=r["session_id"] or None,
                active_intent=r["active_intent"],
                acquired_at=r["acquired_at"],
                expires_at=r["expires_at"],
                project_name=r["project_name"],
            )

    def get_active_locks(self, project_name: Optional[str] = None) -> List[FileLock]:
        """Purges expired leases and returns currently active file locks."""
        self.reap_stale_locks()
        query = "SELECT * FROM file_locks WHERE 1=1"
        params: List[Any] = []
        if project_name:
            query += " AND project_name = ?"
            params.append(project_name)
        query += " ORDER BY acquired_at DESC"

        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            return [
                FileLock(
                    lock_id=r["lock_id"],
                    file_path=r["file_path"],
                    agent_id=r["agent_id"],
                    session_id=r["session_id"] or None,
                    active_intent=r["active_intent"],
                    acquired_at=r["acquired_at"],
                    expires_at=r["expires_at"],
                    project_name=r["project_name"],
                )
                for r in cursor.fetchall()
            ]

    def delete_lock(self, lock_id: str) -> None:
        """Removes a lock entry."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM file_locks WHERE lock_id = ?", (lock_id,))
            conn.commit()
        self.sync_mirrors()

    def reap_stale_locks(self) -> int:
        """Purges any expired leases from the database."""
        now_iso = utc_now_iso()
        with self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM file_locks WHERE expires_at < ?", (now_iso,))
            deleted = cursor.rowcount
            conn.commit()
        return deleted

    # -------------------------------------------------------------------------
    # Auto-Mirrors & Configurations
    # -------------------------------------------------------------------------

    def sync_mirrors(self, project_name: Optional[str] = None) -> None:
        """Compiles SHARED_CONTEXT.md, state.json, and LOCK_REGISTRY.json atomically."""
        from unitum.formatter import ContextFormatter

        proj = project_name or self.get_current_project()
        entries = self.get_entries(limit=30, project_name=proj)
        intents = self.get_intents(project_name=proj)
        knowledge = self.get_knowledge(limit=20, project_name=proj)
        locks = self.get_active_locks(project_name=proj)

        formatter = ContextFormatter(
            entries=entries,
            intents=intents,
            knowledge=knowledge,
            locks=locks,
            project_name=proj,
        )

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

        # Atomic Locks Registry write
        locks_data = [l.model_dump() for l in locks]
        tmp_locks = self.locks_mirror_path.with_suffix(".tmp")
        tmp_locks.write_text(json.dumps({"active_locks": locks_data, "updated_at": utc_now_iso()}, indent=2), encoding="utf-8")
        tmp_locks.replace(self.locks_mirror_path)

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

    def get_current_project(self) -> str:
        """Returns current configured project name or folder name."""
        config = self.load_config()
        return config.get("current_project") or Path.cwd().name
