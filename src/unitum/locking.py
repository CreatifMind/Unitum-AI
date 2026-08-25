"""
Distributed resource lease and collision detection engine for Unitum-AI.
Prevents multi-agent edit conflicts across Cursor, Claude Code, and CLI workers.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from unitum.models import FileLock


def normalize_file_path(path: str) -> str:
    """Normalizes relative or absolute file paths for consistent lock keys."""
    p = Path(path).as_posix().strip()
    return p


class LockManager:
    """Manages file leases, TTL expiration, and multi-agent conflict detection."""

    def __init__(self, db_manager):
        self.db = db_manager

    def acquire_lock(
        self,
        file_path: str,
        agent_id: str,
        active_intent: str,
        ttl_seconds: int = 300,
        session_id: Optional[str] = None,
        project_name: Optional[str] = None,
    ) -> Tuple[bool, Optional[FileLock], Optional[str]]:
        """
        Attempts to acquire a lease on a file path.
        Returns: (success: bool, lock: Optional[FileLock], message: Optional[str])
        """
        norm_path = normalize_file_path(file_path)
        proj = project_name or self.db.get_current_project()

        # Clean expired locks first
        self.db.reap_stale_locks()

        existing = self.db.get_lock_by_path(norm_path, project_name=proj)
        now_dt = datetime.now(timezone.utc)
        expires_dt = now_dt + timedelta(seconds=ttl_seconds)

        if existing:
            # Check if held by the same agent -> renew lease
            if existing.agent_id == agent_id:
                existing.expires_at = expires_dt.isoformat()
                existing.active_intent = active_intent
                self.db.save_lock(existing)
                return True, existing, f"Renewed lease on '{norm_path}' until {existing.expires_at}"
            else:
                # Active conflict with another agent
                return False, existing, (
                    f"COLLISION CONFLICT: File '{norm_path}' is actively locked by '{existing.agent_id}' "
                    f"until {existing.expires_at} (Intent: {existing.active_intent})"
                )

        # Create new lock
        new_lock = FileLock(
            file_path=norm_path,
            agent_id=agent_id,
            session_id=session_id,
            active_intent=active_intent,
            acquired_at=now_dt.isoformat(),
            expires_at=expires_dt.isoformat(),
            project_name=proj,
        )
        self.db.save_lock(new_lock)
        return True, new_lock, f"Acquired lock on '{norm_path}' for {ttl_seconds}s"

    def release_lock(
        self,
        file_path: str,
        agent_id: Optional[str] = None,
        force: bool = False,
        project_name: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Releases a file lock held by an agent or forces release."""
        norm_path = normalize_file_path(file_path)
        proj = project_name or self.db.get_current_project()

        existing = self.db.get_lock_by_path(norm_path, project_name=proj)
        if not existing:
            return True, f"File '{norm_path}' is not locked."

        if not force and agent_id and existing.agent_id != agent_id:
            return False, f"Cannot release lock: held by '{existing.agent_id}', not '{agent_id}'"

        self.db.delete_lock(existing.lock_id)
        return True, f"Released lock on '{norm_path}'."

    def check_conflicts(
        self,
        file_paths: List[str],
        agent_id: str,
        project_name: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """
        Checks a list of files for active locks held by OTHER agents.
        Returns a list of conflict descriptor dicts.
        """
        proj = project_name or self.db.get_current_project()
        self.db.reap_stale_locks()
        conflicts = []

        for f in file_paths:
            norm = normalize_file_path(f)
            lock = self.db.get_lock_by_path(norm, project_name=proj)
            if lock and lock.agent_id != agent_id:
                conflicts.append({
                    "file_path": norm,
                    "locked_by": lock.agent_id,
                    "active_intent": lock.active_intent,
                    "expires_at": lock.expires_at,
                })
        return conflicts
