"""
Context formatter and prompt synthesizer for Unitum-AI v2.0.
Generates token-budgeted, Tensona-grade Markdown and JSON context representations.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import List, Optional, Set

from unitum.models import FileLock, ProjectIntent, SolvedKnowledge, StateEntry


class ContextFormatter:
    """Compiles multi-agent state into dense, token-budgeted Markdown and JSON payloads."""

    def __init__(
        self,
        entries: Optional[List[StateEntry]] = None,
        intents: Optional[List[ProjectIntent]] = None,
        knowledge: Optional[List[SolvedKnowledge]] = None,
        locks: Optional[List[FileLock]] = None,
        project_name: Optional[str] = None,
    ):
        self.entries = sorted(entries or [], key=lambda e: e.timestamp, reverse=True)
        self.intents = intents or []
        self.knowledge = sorted(knowledge or [], key=lambda k: k.timestamp, reverse=True)
        self.locks = locks or []
        self.project_name = project_name or (self.entries[0].project_name if self.entries else "default")

    def to_markdown(self, max_entries: int = 10, concise: bool = False) -> str:
        """Generates a structured, high-density Markdown document."""
        lines: List[str] = []
        lines.append(f"# Unitum-AI State Bus: [{self.project_name}]")
        lines.append(f"> Real-time shared memory, resource leases, project intent, and dead-end registry.\n")

        # 1. Active File Leases (Collision Radar)
        lines.append("## 🔒 Active Resource Leases & File Locks")
        if self.locks:
            for l in self.locks:
                lines.append(f"- **`{l.file_path}`** [LOCKED by `{l.agent_id}`]")
                lines.append(f"  - _Intent:_ {l.active_intent} (Expires: `{l.expires_at}`)")
        else:
            lines.append("- _No active file locks. All resource trees unlocked._")
        lines.append("")

        # 2. Repository Intent & Architectural Constraints
        if self.intents:
            lines.append("## 🏛️ Repository Intent & System Constraints")
            for intent in self.intents[:6]:
                lines.append(f"- **[{intent.category.upper()}] {intent.title}**: {intent.constraint_body} _(Enforced by: {intent.enforced_by})_")
            lines.append("")

        # 3. Dead Ends & Known Pitfalls to Avoid
        dead_ends = [k for k in self.knowledge if k.type == "dead_end"]
        if dead_ends:
            lines.append("## 🚫 Discovered Dead Ends & Pitfalls (DO NOT REPEAT)")
            for d in dead_ends[:5]:
                lines.append(f"- **{d.trigger_pattern}**: {d.root_cause} ➜ _Alternative:_ {d.resolution_or_alternative}")
            lines.append("")

        # 4. Solved Knowledge & Verified Fixes
        verified = [k for k in self.knowledge if k.type in ("verified_solution", "library_quirk")]
        if verified:
            lines.append("## 💡 Solved Knowledge & Working Fixes")
            for v in verified[:5]:
                lines.append(f"- **{v.trigger_pattern}**: {v.resolution_or_alternative} _(Cause: {v.root_cause})_")
            lines.append("")

        # 5. Live Active Focus & Ongoing Tasks
        active_entries = [e for e in self.entries if e.status in ("in_progress", "blocked")]
        lines.append("## ⚡ Current Agent Focus")
        if active_entries:
            seen_agents: Set[str] = set()
            for entry in active_entries:
                if entry.agent_id in seen_agents:
                    continue
                seen_agents.add(entry.agent_id)
                badge = "🔴 BLOCKED" if entry.status == "blocked" else "🟢 IN PROGRESS"
                lines.append(f"- **{entry.agent_id}** [{badge}]: {entry.active_task}")
                if entry.files_affected:
                    files_str = ", ".join(f"`{f}`" for f in entry.files_affected[:4])
                    lines.append(f"  - _Files:_ {files_str}")
        else:
            lines.append("- _No active blockers. Agents currently idle or tasks completed._")
        lines.append("")

        # 6. Recent Chronological Timeline
        lines.append("## 📜 Recent Activity Stream")
        for e in self.entries[:max_entries]:
            time_str = e.timestamp.replace("T", " ").split(".")[0]
            status_icon = {
                "in_progress": "⏳",
                "completed": "✅",
                "blocked": "🚫",
                "pivot": "🔄",
            }.get(e.status, "📌")

            lines.append(f"- `{time_str}` {status_icon} **{e.agent_id}** ({e.status}): {e.active_task}")
            if e.decisions_made and not concise:
                lines.append(f"  - _Decisions:_ {'; '.join(e.decisions_made)}")
            if e.files_affected and not concise:
                lines.append(f"  - _Files:_ {', '.join(f'`{f}`' for f in e.files_affected)}")

        return "\n".join(lines).strip() + "\n"

    def to_json(self) -> str:
        """Generates full structured JSON payload."""
        data = {
            "project_name": self.project_name,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "active_locks": [l.model_dump() for l in self.locks],
            "project_intents": [i.model_dump() for i in self.intents],
            "solved_knowledge": [k.model_dump() for k in self.knowledge],
            "total_entries": len(self.entries),
            "entries": [e.model_dump() for e in self.entries],
        }
        return json.dumps(data, indent=2)

    def to_prompt_context(self, max_lines: int = 40) -> str:
        """Generates a compact, ultra-dense snippet intended for system prompt injection."""
        full_md = self.to_markdown(max_entries=6, concise=True)
        lines = full_md.splitlines()
        if len(lines) > max_lines:
            truncated = lines[:max_lines]
            truncated.append("... [additional context truncated by Unitum-AI]")
            return "\n".join(truncated)
        return full_md
