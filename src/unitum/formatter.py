"""
Context formatter for Unitum-AI.
Generates token-optimized, dense Markdown and JSON views of cross-agent state
tailored for LLM system prompts and passive file-based ingestion.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import List, Optional, Set
from unitum.db import StateEntry


class ContextFormatter:
    """Formats a list of StateEntry objects into LLM-optimized Markdown and JSON payloads."""

    def __init__(self, entries: List[StateEntry], project_name: Optional[str] = None):
        self.entries = sorted(entries, key=lambda e: e.timestamp, reverse=True)
        self.project_name = project_name or (self.entries[0].project_name if self.entries else "default")

    def to_markdown(self, max_entries: int = 15, concise: bool = False) -> str:
        """Generates a dense, token-budgeted Markdown document."""
        if not self.entries:
            return (
                f"# Unitum Cross-Agent State: {self.project_name}\n\n"
                f"_No shared context recorded yet. Use `unitum log` to initialize state._\n"
            )

        lines: List[str] = []
        lines.append(f"# Unitum Shared Context Bus: [{self.project_name}]")
        lines.append(f"> Auto-compiled state for multi-agent coordination. Read before planning or editing code.\n")

        # 1. Active Tasks & Agents
        active_entries = [e for e in self.entries if e.status in ("in_progress", "blocked")]
        lines.append("## ⚡ Current Active Focus & Blockers")
        if active_entries:
            seen_agents: Set[str] = set()
            for entry in active_entries:
                if entry.agent_id in seen_agents:
                    continue
                seen_agents.add(entry.agent_id)
                status_badge = "🔴 BLOCKED" if entry.status == "blocked" else "🟢 ACTIVE"
                lines.append(f"- **{entry.agent_id}** [{status_badge}]: {entry.active_task}")
                if entry.files_affected:
                    files_str = ", ".join(f"`{f}`" for f in entry.files_affected[:4])
                    lines.append(f"  - _Touching:_ {files_str}")
        else:
            latest = self.entries[0]
            lines.append(f"- _No active blockers. Last task by `{latest.agent_id}`: {latest.active_task} ({latest.status})_")
        lines.append("")

        # 2. Key Architectural & Code Decisions
        decisions: List[str] = []
        for e in self.entries:
            for d in e.decisions_made:
                if d and d not in decisions:
                    decisions.append(f"- **[{e.agent_id}]** {d}")
        
        if decisions:
            lines.append("## 🏛️ Key Architectural & Implementation Decisions")
            lines.extend(decisions[:8])
            lines.append("")

        # 3. Accumulated Learnings & Gotchas
        learnings: List[str] = []
        for e in self.entries:
            for l in e.learnings:
                if l and l not in learnings:
                    learnings.append(f"- **[{e.agent_id}]** {l}")

        if learnings:
            lines.append("## 💡 Discovered Learnings & Nuances")
            lines.extend(learnings[:8])
            lines.append("")

        # 4. Recent Timeline / History
        lines.append("## 📜 Recent Activity Log")
        display_entries = self.entries[:max_entries]
        for e in display_entries:
            time_str = e.timestamp.replace("T", " ").split(".")[0]
            status_icon = {
                "in_progress": "⏳",
                "completed": "✅",
                "blocked": "🚫",
                "pivot": "🔄",
            }.get(e.status, "📌")

            lines.append(f"### {status_icon} `{time_str}` | `{e.agent_id}` ({e.status})")
            lines.append(f"- **Task:** {e.active_task}")
            if e.decisions_made and not concise:
                lines.append(f"- **Decisions:** {'; '.join(e.decisions_made)}")
            if e.learnings and not concise:
                lines.append(f"- **Learnings:** {'; '.join(e.learnings)}")
            if e.files_affected:
                lines.append(f"- **Files touched:** {', '.join(f'`{f}`' for f in e.files_affected)}")
            lines.append("")

        return "\n".join(lines).strip() + "\n"

    def to_json(self) -> str:
        """Generates full structured JSON payload."""
        data = {
            "project_name": self.project_name,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "total_entries": len(self.entries),
            "entries": [e.model_dump() for e in self.entries],
        }
        return json.dumps(data, indent=2)

    def to_prompt_context(self, max_lines: int = 40) -> str:
        """Generates a compact, ultra-dense snippet intended for system prompt injection."""
        full_md = self.to_markdown(max_entries=8, concise=True)
        lines = full_md.splitlines()
        if len(lines) > max_lines:
            truncated = lines[:max_lines]
            truncated.append("... [additional historical context truncated by Unitum]")
            return "\n".join(truncated)
        return full_md
