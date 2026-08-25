"""
Data models for Unitum-AI v2.0 memory pillars.
Implements ProjectIntent, SolvedKnowledge, FileLock, SessionEvent, and StateEntry.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    """Returns current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


class ProjectIntent(BaseModel):
    """Architectural constraint, project rule, or system design mandate."""
    intent_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    category: str = Field(default="architecture", description="architecture, security, performance, workflow")
    title: str = Field(description="Short human-readable constraint title")
    constraint_body: str = Field(description="Detailed rule or constraint description")
    enforced_by: str = Field(default="agent_rule", description="linter, compiler, agent_rule, human")
    project_name: str = Field(default="default")
    updated_at: str = Field(default_factory=utc_now_iso)


class SolvedKnowledge(BaseModel):
    """Searchable verified solution, dead end, or dependency quirk."""
    knowledge_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str = Field(default="verified_solution", description="verified_solution, dead_end, library_quirk")
    trigger_pattern: str = Field(description="Searchable keyword, error trace, or dependency name")
    root_cause: str = Field(description="Why the issue occurred or why a hypothesis failed")
    resolution_or_alternative: str = Field(description="Working fix or recommended alternative")
    agent_id: str = Field(description="Contributing agent or developer")
    project_name: str = Field(default="default")
    timestamp: str = Field(default_factory=utc_now_iso)


class FileLock(BaseModel):
    """Live resource lease preventing multi-agent edit collisions."""
    lock_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_path: str = Field(description="Normalized relative or absolute file path")
    agent_id: str = Field(description="Holding agent identifier")
    session_id: Optional[str] = Field(default=None)
    active_intent: str = Field(description="Reason for editing this file")
    acquired_at: str = Field(default_factory=utc_now_iso)
    expires_at: str = Field(description="ISO timestamp when lease auto-expires")
    project_name: str = Field(default="default")


class SessionEvent(BaseModel):
    """Raw event stream item."""
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=utc_now_iso)
    agent_id: str = Field(description="Agent identifier")
    event_type: str = Field(description="task_start, task_complete, lock_acquire, lock_release, dead_end, pivot")
    payload: Dict[str, Any] = Field(default_factory=dict)
    project_name: str = Field(default="default")


class StateEntry(BaseModel):
    """Legacy and aggregate state entry for backward compatibility."""
    entry_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=utc_now_iso)
    agent_id: str = Field(description="Identifier of the acting agent or user")
    session_id: Optional[str] = Field(default=None)
    project_name: str = Field(default="default")
    status: str = Field(default="in_progress", description="in_progress, completed, blocked, pivot")
    decisions_made: List[str] = Field(default_factory=list)
    learnings: List[str] = Field(default_factory=list)
    active_task: str = Field(description="Single-line summary of current focus or activity")
    files_affected: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
