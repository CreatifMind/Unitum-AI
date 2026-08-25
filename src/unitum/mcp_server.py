"""
Model Context Protocol (MCP) server for Unitum-AI v2.0.
Exposes high-speed tools for file locking, collision prevention, intent registration,
dead-end search, and shared context over STDIO.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional

from unitum.db import DatabaseManager
from unitum.formatter import ContextFormatter
from unitum.locking import LockManager
from unitum.models import ProjectIntent, SolvedKnowledge, StateEntry


class MCPServer:
    """Standard JSON-RPC 2.0 MCP Protocol Server over STDIO."""

    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()
        self.lock_mgr = LockManager(self.db)

    def handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Handles an incoming JSON-RPC request from an MCP client."""
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {
                            "listChanged": False
                        }
                    },
                    "serverInfo": {
                        "name": "unitum-ai-mcp",
                        "version": "0.2.0"
                    }
                }
            }

        elif method == "notifications/initialized":
            return None

        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": [
                        {
                            "name": "get_latest_context",
                            "description": "Fetches cross-agent working memory, active locks, system constraints, dead ends, and recent tasks.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "format": {"type": "string", "enum": ["markdown", "json"]},
                                    "max_lines": {"type": "integer"}
                                }
                            }
                        },
                        {
                            "name": "acquire_file_lock",
                            "description": "Acquires an exclusive lease on a file before editing to prevent multi-agent collisions.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["file_path", "agent_id", "active_intent"],
                                "properties": {
                                    "file_path": {"type": "string", "description": "Target file path to lock"},
                                    "agent_id": {"type": "string", "description": "Acting agent identifier"},
                                    "active_intent": {"type": "string", "description": "Reason for editing"},
                                    "ttl_seconds": {"type": "integer", "description": "Lease duration in seconds (default 300)"}
                                }
                            }
                        },
                        {
                            "name": "release_file_lock",
                            "description": "Releases an active file lease upon completing modifications.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["file_path", "agent_id"],
                                "properties": {
                                    "file_path": {"type": "string"},
                                    "agent_id": {"type": "string"},
                                    "force": {"type": "boolean"}
                                }
                            }
                        },
                        {
                            "name": "get_active_locks",
                            "description": "Lists all active file leases and collision states across all agents.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {}
                            }
                        },
                        {
                            "name": "record_dead_end",
                            "description": "Records a failed hypothesis, bug cause, or dead end so other agents avoid repeating it.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["trigger_pattern", "root_cause", "resolution_or_alternative", "agent_id"],
                                "properties": {
                                    "trigger_pattern": {"type": "string", "description": "Searchable keyword or error trace"},
                                    "root_cause": {"type": "string", "description": "Why the hypothesis or attempt failed"},
                                    "resolution_or_alternative": {"type": "string", "description": "Working alternative"},
                                    "agent_id": {"type": "string"}
                                }
                            }
                        },
                        {
                            "name": "query_knowledge_base",
                            "description": "Performs full-text search against verified solutions and dead ends.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["query"],
                                "properties": {
                                    "query": {"type": "string"},
                                    "limit": {"type": "integer"}
                                }
                            }
                        },
                        {
                            "name": "record_intent",
                            "description": "Registers an architectural rule or system constraint for the project.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["title", "constraint_body"],
                                "properties": {
                                    "title": {"type": "string"},
                                    "constraint_body": {"type": "string"},
                                    "category": {"type": "string", "enum": ["architecture", "security", "performance", "workflow"]},
                                    "enforced_by": {"type": "string"}
                                }
                            }
                        },
                        {
                            "name": "log_agent_action",
                            "description": "Records task completion, decisions, and discovered learnings into the memory bus.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["agent_id", "active_task"],
                                "properties": {
                                    "agent_id": {"type": "string"},
                                    "active_task": {"type": "string"},
                                    "status": {"type": "string", "enum": ["in_progress", "completed", "blocked", "pivot"]},
                                    "decisions_made": {"type": "array", "items": {"type": "string"}},
                                    "learnings": {"type": "array", "items": {"type": "string"}},
                                    "files_affected": {"type": "array", "items": {"type": "string"}}
                                }
                            }
                        }
                    ]
                }
            }

        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})

            if tool_name == "get_latest_context":
                out_format = arguments.get("format", "markdown")
                max_lines = arguments.get("max_lines", 40)
                proj = self.db.get_current_project()

                entries = self.db.get_entries(limit=30, project_name=proj)
                intents = self.db.get_intents(project_name=proj)
                knowledge = self.db.get_knowledge(limit=20, project_name=proj)
                locks = self.db.get_active_locks(project_name=proj)

                formatter = ContextFormatter(entries, intents, knowledge, locks, project_name=proj)

                if out_format == "json":
                    content = formatter.to_json()
                else:
                    content = formatter.to_prompt_context(max_lines=max_lines)

                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": content}]}}

            elif tool_name == "acquire_file_lock":
                success, lock, msg = self.lock_mgr.acquire_lock(
                    file_path=arguments.get("file_path", ""),
                    agent_id=arguments.get("agent_id", "unknown-agent"),
                    active_intent=arguments.get("active_intent", "Editing file"),
                    ttl_seconds=arguments.get("ttl_seconds", 300),
                )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": msg or ""}],
                        "success": success,
                        "lock": lock.model_dump() if lock else None,
                    }
                }

            elif tool_name == "release_file_lock":
                success, msg = self.lock_mgr.release_lock(
                    file_path=arguments.get("file_path", ""),
                    agent_id=arguments.get("agent_id"),
                    force=arguments.get("force", False),
                )
                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": msg}]}}

            elif tool_name == "get_active_locks":
                locks = self.db.get_active_locks()
                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps([l.model_dump() for l in locks], indent=2)}]}}

            elif tool_name == "record_dead_end":
                item = SolvedKnowledge(
                    type="dead_end",
                    trigger_pattern=arguments.get("trigger_pattern", ""),
                    root_cause=arguments.get("root_cause", ""),
                    resolution_or_alternative=arguments.get("resolution_or_alternative", ""),
                    agent_id=arguments.get("agent_id", "agent"),
                    project_name=self.db.get_current_project(),
                )
                self.db.add_knowledge(item)
                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": f"Recorded dead end: {item.trigger_pattern}"}]}}

            elif tool_name == "query_knowledge_base":
                query = arguments.get("query", "")
                limit = arguments.get("limit", 10)
                results = self.db.search_knowledge(query, limit=limit)
                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps([r.model_dump() for r in results], indent=2)}]}}

            elif tool_name == "record_intent":
                intent = ProjectIntent(
                    title=arguments.get("title", ""),
                    constraint_body=arguments.get("constraint_body", ""),
                    category=arguments.get("category", "architecture"),
                    enforced_by=arguments.get("enforced_by", "agent_rule"),
                    project_name=self.db.get_current_project(),
                )
                self.db.add_intent(intent)
                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": f"Registered project constraint: {intent.title}"}]}}

            elif tool_name == "log_agent_action":
                entry = StateEntry(
                    agent_id=arguments.get("agent_id", "mcp-agent"),
                    active_task=arguments.get("active_task", ""),
                    status=arguments.get("status", "in_progress"),
                    decisions_made=arguments.get("decisions_made", []),
                    learnings=arguments.get("learnings", []),
                    files_affected=arguments.get("files_affected", []),
                    project_name=self.db.get_current_project(),
                )
                self.db.add_entry(entry)
                return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": f"Logged action for agent '{entry.agent_id}'"}]}}

            else:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Tool '{tool_name}' not found."}}

        elif method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method '{method}' not recognized."}}

    def run_stdio(self) -> None:
        """Runs the STDIO event loop."""
        for line in sys.stdin:
            line_str = line.strip()
            if not line_str:
                continue
            try:
                request = json.loads(line_str)
                response = self.handle_request(request)
                if response is not None:
                    sys.stdout.write(json.dumps(response) + "\n")
                    sys.stdout.flush()
            except Exception as e:
                err_resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {str(e)}"}}
                sys.stdout.write(json.dumps(err_resp) + "\n")
                sys.stdout.flush()


def run_mcp_server(db: Optional[DatabaseManager] = None) -> None:
    server = MCPServer(db=db)
    server.run_stdio()


if __name__ == "__main__":
    run_mcp_server()
