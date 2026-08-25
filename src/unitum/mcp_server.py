"""
Model Context Protocol (MCP) server for Unitum-AI.
Exposes get_latest_context, log_agent_action, and get_active_tasks tools over STDIO
for direct native integration with Cursor, Claude Desktop, and Claude Code.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional
from unitum.db import DatabaseManager, StateEntry
from unitum.formatter import ContextFormatter


class MCPServer:
    """Standard JSON-RPC 2.0 MCP Protocol Server over STDIO."""

    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()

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
                        "version": "0.1.0"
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
                            "description": "Fetches the current cross-agent shared working memory, active tasks, architectural decisions, and learnings for the project.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "project_name": {
                                        "type": "string",
                                        "description": "Optional project or repository name. Defaults to current."
                                    },
                                    "format": {
                                        "type": "string",
                                        "enum": ["markdown", "json"],
                                        "description": "Context output format. Defaults to markdown."
                                    },
                                    "max_lines": {
                                        "type": "integer",
                                        "description": "Maximum number of lines for token budgeting."
                                    }
                                }
                            }
                        },
                        {
                            "name": "log_agent_action",
                            "description": "Records what this agent or user decided, learned, and is actively working on into the shared cross-agent memory bus.",
                            "inputSchema": {
                                "type": "object",
                                "required": ["agent_id", "active_task"],
                                "properties": {
                                    "agent_id": {
                                        "type": "string",
                                        "description": "Agent or user identifier (e.g. cursor-agent, claude-code, gemini-cli, human-dev)."
                                    },
                                    "active_task": {
                                        "type": "string",
                                        "description": "Single-line summary of current focus or activity."
                                    },
                                    "status": {
                                        "type": "string",
                                        "enum": ["in_progress", "completed", "blocked", "pivot"],
                                        "description": "Current status of the task."
                                    },
                                    "decisions_made": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "List of architectural or code decisions made."
                                    },
                                    "learnings": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "Key insights, gotchas, or discovered library quirks."
                                    },
                                    "files_affected": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "List of file paths touched or modified."
                                    },
                                    "project_name": {
                                        "type": "string",
                                        "description": "Target project name."
                                    }
                                }
                            }
                        },
                        {
                            "name": "get_active_tasks",
                            "description": "Lists all currently active or blocked tasks across all agents to avoid duplicate work and detect collisions.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "project_name": {
                                        "type": "string",
                                        "description": "Optional project name."
                                    }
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
                project_name = arguments.get("project_name")
                out_format = arguments.get("format", "markdown")
                max_lines = arguments.get("max_lines", 40)

                entries = self.db.get_entries(limit=30, project_name=project_name)
                formatter = ContextFormatter(entries, project_name=project_name)

                if out_format == "json":
                    content_text = formatter.to_json()
                else:
                    content_text = formatter.to_prompt_context(max_lines=max_lines)

                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": content_text
                            }
                        ]
                    }
                }

            elif tool_name == "log_agent_action":
                entry = StateEntry(
                    agent_id=arguments.get("agent_id", "mcp-agent"),
                    active_task=arguments.get("active_task", ""),
                    status=arguments.get("status", "in_progress"),
                    decisions_made=arguments.get("decisions_made", []),
                    learnings=arguments.get("learnings", []),
                    files_affected=arguments.get("files_affected", []),
                    project_name=arguments.get("project_name", "default"),
                )
                self.db.add_entry(entry)

                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": f"Successfully recorded state entry {entry.entry_id} for agent '{entry.agent_id}'."
                            }
                        ]
                    }
                }

            elif tool_name == "get_active_tasks":
                project_name = arguments.get("project_name")
                active_entries = self.db.get_active_tasks(project_name=project_name)
                tasks_summary = [
                    {
                        "agent_id": e.agent_id,
                        "status": e.status,
                        "active_task": e.active_task,
                        "timestamp": e.timestamp,
                        "files_affected": e.files_affected,
                    }
                    for e in active_entries
                ]
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(tasks_summary, indent=2)
                            }
                        ]
                    }
                }

            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32601,
                        "message": f"Method or tool '{tool_name}' not found."
                    }
                }

        elif method == "ping":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {}
            }

        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method '{method}' not recognized."
                }
            }

    def run_stdio(self) -> None:
        """Runs the STDIO event loop reading line-delimited or Content-Length JSON-RPC messages."""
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
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32700,
                        "message": f"Parse error: {str(e)}"
                    }
                }
                sys.stdout.write(json.dumps(err_resp) + "\n")
                sys.stdout.flush()


def run_mcp_server(db: Optional[DatabaseManager] = None) -> None:
    """Entrypoint function to run the MCP server."""
    server = MCPServer(db=db)
    server.run_stdio()


if __name__ == "__main__":
    run_mcp_server()
