"""
Typer and Rich powered CLI for Unitum-AI.
Zero-friction cross-agent shared memory and contextual state bus.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional
import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.prompt import Prompt

from unitum.db import DatabaseManager, StateEntry
from unitum.formatter import ContextFormatter
from unitum.mcp_server import run_mcp_server
from unitum.sync_adapter import SyncAdapter

app = typer.Typer(
    name="unitum",
    help="⚡ Unitum-AI: Zero-friction cross-agent shared working memory and contextual state bus.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()


def get_current_project_name(default: str = "default") -> str:
    """Infers current project name from git repo or folder name if not specified."""
    try:
        cwd = Path.cwd()
        return cwd.name
    except Exception:
        return default


@app.command(name="init")
def init_cmd(
    project: Optional[str] = typer.Option(
        None, "--project", "-p", help="Project name (defaults to current directory name)"
    ),
    remote: Optional[str] = typer.Option(
        None, "--remote", "-r", help="Optional remote sync URL (e.g. Supabase or HTTP relay endpoint)"
    ),
    api_key: Optional[str] = typer.Option(
        None, "--api-key", "-k", help="Optional API key for remote sync"
    ),
    local_rules: bool = typer.Option(
        True, "--rules/--no-rules", help="Generate local .cursorrules & CLAUDE.md integration files in current directory"
    ),
):
    """Initialize Unitum local storage, configuration, and IDE integration files in current repo."""
    project_name = project or get_current_project_name()
    db = DatabaseManager()

    config = db.load_config()
    config["current_project"] = project_name
    if remote:
        config["remote_url"] = remote
    if api_key:
        config["api_key"] = api_key
    db.save_config(config)

    # Initial state entry if empty
    if db.count_entries(project_name=project_name) == 0:
        db.add_entry(
            StateEntry(
                agent_id="human-dev",
                project_name=project_name,
                status="in_progress",
                active_task=f"Initialized Unitum state bus for project '{project_name}'",
                decisions_made=["Adopted Unitum-AI for multi-agent contextual synchronization"],
                learnings=["Zero-friction passive context reading via shared mirrors & MCP"],
            )
        )
    else:
        db.sync_mirrors(project_name=project_name)

    if local_rules:
        # Create .cursorrules
        cursorrules_path = Path.cwd() / ".cursorrules"
        if not cursorrules_path.exists():
            cursor_content = (
                "# Unitum-AI Cross-Agent State Rule\n"
                "# 1. Read ~/.unitum/SHARED_CONTEXT.md at start of any major coding session.\n"
                "# 2. Log major decisions or task completion using `unitum log`.\n"
            )
            cursorrules_path.write_text(cursor_content, encoding="utf-8")

        # Create .cursor/rules/unitum.mdc
        cursor_dir = Path.cwd() / ".cursor" / "rules"
        cursor_dir.mkdir(parents=True, exist_ok=True)
        mdc_path = cursor_dir / "unitum.mdc"
        if not mdc_path.exists():
            mdc_content = (
                "---\n"
                "description: Unitum AI Shared Working Memory Rule\n"
                "globs: *\n"
                "---\n\n"
                "# Unitum AI Multi-Agent Coordination\n\n"
                "Before planning or modifying code:\n"
                "1. Always inspect `~/.unitum/SHARED_CONTEXT.md` for active tasks and architectural decisions.\n"
                "2. When completing a task or deciding architecture, log it via:\n"
                "   `unitum log --agent cursor-agent --task \"<summary>\" --status completed`\n"
            )
            mdc_path.write_text(mdc_content, encoding="utf-8")

        # Create CLAUDE.md
        claude_path = Path.cwd() / "CLAUDE.md"
        if not claude_path.exists():
            claude_content = (
                "# Claude Code - Unitum AI Memory Protocol\n\n"
                "## Shared Context Bus\n"
                "- Before starting work, check shared state: `unitum context --lines 25`\n"
                "- When finishing a feature, record your changes: `unitum log --agent claude-code --task \"<task>\" --decision \"<decision>\" --status completed`\n"
            )
            claude_path.write_text(claude_content, encoding="utf-8")

    console.print(
        Panel.fit(
            f"[bold green]✔ Unitum-AI successfully initialized for project:[/] [bold cyan]{project_name}[/]\n"
            f"[dim]• Database:[/] [blue]{db.db_path}[/]\n"
            f"[dim]• Markdown Mirror:[/] [blue]{db.md_mirror_path}[/]\n"
            f"[dim]• JSON Mirror:[/] [blue]{db.json_mirror_path}[/]\n"
            f"[dim]• Integrations:[/] .cursorrules, .cursor/rules/unitum.mdc, CLAUDE.md",
            title="[bold yellow]⚡ Unitum Initialized[/]",
            border_style="green",
        )
    )


@app.command(name="log")
def log_cmd(
    agent: Optional[str] = typer.Option(
        None, "--agent", "-a", help="Agent identifier (e.g. cursor-agent, claude-code, gemini-cli, human-dev)"
    ),
    task: Optional[str] = typer.Option(
        None, "--task", "-t", help="Single-line summary of active focus/task"
    ),
    status: Optional[str] = typer.Option(
        "in_progress", "--status", "-s", help="Task status: in_progress, completed, blocked, pivot"
    ),
    decision: Optional[List[str]] = typer.Option(
        None, "--decision", "-d", help="Architectural or code decision (can specify multiple times)"
    ),
    learning: Optional[List[str]] = typer.Option(
        None, "--learning", "-l", help="Insight or learned nuance (can specify multiple times)"
    ),
    files: Optional[str] = typer.Option(
        None, "--files", "-f", help="Comma-separated file paths touched"
    ),
    project: Optional[str] = typer.Option(
        None, "--project", "-p", help="Target project name"
    ),
):
    """Record what an agent or user decided, learned, and is actively working on."""
    db = DatabaseManager()
    config = db.load_config()
    project_name = project or config.get("current_project") or get_current_project_name()

    # Interactive fallback if required fields are omitted
    agent_id = agent or os.environ.get("UNITUM_AGENT_ID")
    if not agent_id:
        agent_id = Prompt.ask("[bold cyan]Agent ID[/bold cyan]", default="human-dev")

    active_task = task
    if not active_task:
        active_task = Prompt.ask("[bold cyan]Active Task Summary[/bold cyan]")

    file_list = [f.strip() for f in files.split(",") if f.strip()] if files else []
    decisions_list = list(decision) if decision else []
    learnings_list = list(learning) if learning else []

    entry = StateEntry(
        agent_id=agent_id,
        project_name=project_name,
        status=status or "in_progress",
        active_task=active_task,
        decisions_made=decisions_list,
        learnings=learnings_list,
        files_affected=file_list,
    )

    db.add_entry(entry)
    console.print(f"[bold green]✔ State recorded:[/] [cyan]{agent_id}[/] -> [yellow]{active_task}[/] ([magenta]{entry.status}[/])")


@app.command(name="context")
def context_cmd(
    lines: int = typer.Option(
        40, "--lines", "-n", help="Maximum lines of context to emit (for prompt budgeting)"
    ),
    format_type: str = typer.Option(
        "md", "--format", help="Output format: 'md' (Markdown) or 'json'"
    ),
    project: Optional[str] = typer.Option(
        None, "--project", "-p", help="Target project name"
    ),
):
    """Emit clean, token-efficient shared context optimized for LLM system prompt injection."""
    db = DatabaseManager()
    config = db.load_config()
    project_name = project or config.get("current_project") or get_current_project_name()

    entries = db.get_entries(limit=30, project_name=project_name)
    formatter = ContextFormatter(entries, project_name=project_name)

    if format_type.lower() == "json":
        print(formatter.to_json())
    else:
        print(formatter.to_prompt_context(max_lines=lines))


@app.command(name="status")
def status_cmd(
    project: Optional[str] = typer.Option(
        None, "--project", "-p", help="Target project name"
    ),
):
    """Display interactive terminal dashboard showing active tasks, agents, and recent decisions."""
    db = DatabaseManager()
    config = db.load_config()
    project_name = project or config.get("current_project") or get_current_project_name()

    entries = db.get_entries(limit=25, project_name=project_name)
    if not entries:
        console.print(f"[yellow]No entries found for project '[bold]{project_name}[/bold]'. Run [bold green]unitum init[/bold green] to get started.[/yellow]")
        return

    # Active tasks table
    active_entries = [e for e in entries if e.status in ("in_progress", "blocked")]
    
    active_table = Table(title=f"⚡ Active Agent Focus ({project_name})", border_style="cyan", show_header=True)
    active_table.add_column("Agent", style="bold cyan", width=16)
    active_table.add_column("Status", style="bold", width=14)
    active_table.add_column("Active Task", style="white")
    active_table.add_column("Touched Files", style="dim", width=25)

    if active_entries:
        for e in active_entries:
            status_color = "red" if e.status == "blocked" else "green"
            files_str = ", ".join(e.files_affected[:3]) if e.files_affected else "-"
            active_table.add_row(e.agent_id, f"[{status_color}]{e.status.upper()}[/{status_color}]", e.active_task, files_str)
    else:
        active_table.add_row("None", "[green]IDLE[/green]", "All logged tasks completed", "-")

    console.print(active_table)
    console.print("")

    # Recent history table
    history_table = Table(title="📜 Recent State Timeline", border_style="magenta", show_header=True)
    history_table.add_column("Timestamp (UTC)", style="dim", width=20)
    history_table.add_column("Agent", style="cyan", width=14)
    history_table.add_column("Status", style="yellow", width=12)
    history_table.add_column("Task / Decisions / Learnings", style="white")

    for e in entries[:8]:
        time_str = e.timestamp.replace("T", " ").split(".")[0]
        details = f"[bold]{e.active_task}[/bold]"
        if e.decisions_made:
            details += f"\n[dim cyan]🏛 Decided:[/] {'; '.join(e.decisions_made)}"
        if e.learnings:
            details += f"\n[dim yellow]💡 Learned:[/] {'; '.join(e.learnings)}"
        history_table.add_row(time_str, e.agent_id, e.status, details)

    console.print(history_table)


@app.command(name="sync")
def sync_cmd(
    push: bool = typer.Option(False, "--push", help="Push local state to remote relay"),
    pull: bool = typer.Option(False, "--pull", help="Pull remote state to local database"),
    remote: Optional[str] = typer.Option(None, "--remote", "-r", help="Remote sync endpoint URL"),
    api_key: Optional[str] = typer.Option(None, "--api-key", "-k", help="Remote API authorization key"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Target project name"),
):
    """Sync local state with remote database or collaboration room."""
    db = DatabaseManager()
    config = db.load_config()
    project_name = project or config.get("current_project") or get_current_project_name()

    remote_url = remote or config.get("remote_url")
    key = api_key or config.get("api_key")

    if not remote_url:
        console.print("[bold red]Error:[/] No remote URL configured. Run [bold green]unitum init --remote <url>[/bold green] or pass [bold]--remote[/bold].")
        raise typer.Exit(code=1)

    adapter = SyncAdapter(remote_url=remote_url, api_key=key, project_name=project_name)

    mode = "both"
    if push and not pull:
        mode = "push"
    elif pull and not push:
        mode = "pull"

    with console.status(f"[bold cyan]Synchronizing with remote ({mode})...[/bold cyan]"):
        try:
            pushed, pulled = adapter.sync(db, mode=mode)
            console.print(f"[bold green]✔ Sync successful:[/] Pushed {pushed} entries, Pulled {pulled} entries.")
        except Exception as e:
            console.print(f"[bold red]Sync failed:[/] {str(e)}")
            raise typer.Exit(code=1)


@app.command(name="ui")
def ui_cmd(
    port: int = typer.Option(8765, "--port", "-p", help="Port to bind the visualizer dashboard to"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Automatically open visualizer in default browser"),
):
    """Launch real-time interactive web dashboard and visualizer on localhost."""
    from unitum.web import serve_dashboard
    db = DatabaseManager()
    console.print(
        Panel.fit(
            f"[bold green]⚡ Unitum Web Visualizer is live![/]\n"
            f"[dim]• Dashboard URL:[/] [bold cyan]http://127.0.0.1:{port}[/]\n"
            f"[dim]• Real-time updates:[/] [yellow]Enabled (auto-polling & live state mirror)[/]\n"
            f"[dim]• Press Ctrl+C to stop.[/]",
            title="[bold yellow]Unitum-AI Localhost Visualizer[/]",
            border_style="cyan",
        )
    )
    serve_dashboard(port=port, open_browser=open_browser, db=db)


@app.command(name="serve-mcp")
def serve_mcp_cmd():
    """Run Model Context Protocol (MCP) server over STDIO for Cursor and Claude Desktop/Code."""
    db = DatabaseManager()
    run_mcp_server(db=db)


if __name__ == "__main__":
    app()
