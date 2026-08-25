"""
Typer and Rich powered CLI for Unitum-AI v2.0.
Tensona-grade developer-first cross-agent shared memory, project intent, and collision radar.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

from unitum.db import DatabaseManager
from unitum.formatter import ContextFormatter
from unitum.locking import LockManager
from unitum.mcp_server import run_mcp_server
from unitum.models import ProjectIntent, SolvedKnowledge, StateEntry
from unitum.sync_adapter import SyncAdapter

app = typer.Typer(
    name="unitum",
    help="⚡ Unitum-AI: Developer-first shared memory, project intent, and live context bus.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()


def get_current_project_name(default: str = "default") -> str:
    try:
        return Path.cwd().name
    except Exception:
        return default


@app.command(name="init")
def init_cmd(
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Project name"),
    remote: Optional[str] = typer.Option(None, "--remote", "-r", help="Remote sync relay URL"),
    api_key: Optional[str] = typer.Option(None, "--api-key", "-k", help="Remote API key"),
    local_rules: bool = typer.Option(True, "--rules/--no-rules", help="Create integration rule files"),
):
    """Initialize Unitum-AI v2.0 local engine, FTS5 index, and integration rules."""
    project_name = project or get_current_project_name()
    db = DatabaseManager()

    config = db.load_config()
    config["current_project"] = project_name
    if remote:
        config["remote_url"] = remote
    if api_key:
        config["api_key"] = api_key
    db.save_config(config)

    # Initial intent constraint
    if not db.get_intents(project_name=project_name):
        db.add_intent(
            ProjectIntent(
                category="architecture",
                title="Adopted Unitum State Bus",
                constraint_body="All agents must check active file locks and shared context before editing files.",
                enforced_by="agent_rule",
                project_name=project_name,
            )
        )

    # Seed initial entry if empty
    if db.count_entries(project_name=project_name) == 0:
        db.add_entry(
            StateEntry(
                agent_id="human-dev",
                project_name=project_name,
                status="in_progress",
                active_task=f"Initialized Unitum-AI v2.0 bus for project '{project_name}'",
                decisions_made=["Adopted 4-pillar memory model: Intent, Knowledge, Locks, and Events"],
                learnings=["Collision radar prevents simultaneous conflicting agent writes"],
            )
        )
    else:
        db.sync_mirrors(project_name=project_name)

    if local_rules:
        # Create .cursorrules
        cursorrules_path = Path.cwd() / ".cursorrules"
        if not cursorrules_path.exists():
            cursor_content = (
                "# Unitum-AI Cross-Agent State Protocol\n"
                "# 1. Check ~/.unitum/SHARED_CONTEXT.md before editing code.\n"
                "# 2. Check and acquire file locks via MCP or `unitum lock <file>` before large edits.\n"
                "# 3. Record dead ends via `unitum dead-end` and completed tasks via `unitum log`.\n"
            )
            cursorrules_path.write_text(cursor_content, encoding="utf-8")

        # Create .cursor/rules/unitum.mdc
        cursor_dir = Path.cwd() / ".cursor" / "rules"
        cursor_dir.mkdir(parents=True, exist_ok=True)
        mdc_path = cursor_dir / "unitum.mdc"
        if not mdc_path.exists():
            mdc_content = (
                "---\n"
                "description: Unitum AI Shared Working Memory & Collision Radar\n"
                "globs: *\n"
                "alwaysApply: true\n"
                "---\n\n"
                "# Unitum-AI Multi-Agent Protocol\n\n"
                "1. Always read `~/.unitum/SHARED_CONTEXT.md` before reasoning or file modification.\n"
                "2. Acquire file lease before large refactors: `unitum lock <path> --agent cursor-agent --intent \"<why>\"`\n"
                "3. Release file lease after editing: `unitum unlock <path> --agent cursor-agent`\n"
                "4. When a hypothesis fails, record it: `unitum dead-end \"<error>\" --cause \"<why>\" --fix \"<alternative>\"`\n"
            )
            mdc_path.write_text(mdc_content, encoding="utf-8")

        # Create CLAUDE.md
        claude_path = Path.cwd() / "CLAUDE.md"
        if not claude_path.exists():
            claude_content = (
                "# CLAUDE.md - Unitum AI Memory Protocol\n\n"
                "- Read shared state before planning: `unitum context --lines 25`\n"
                "- Check active locks: `unitum locks`\n"
                "- Log progress: `unitum log --agent claude-code --task \"<task>\" --status completed`\n"
                "- Avoid dead ends: `unitum search \"<query>\"`\n"
            )
            claude_path.write_text(claude_content, encoding="utf-8")

    console.print(
        Panel.fit(
            f"[bold green]✔ Unitum-AI v2.0 initialized for project:[/] [bold cyan]{project_name}[/]\n"
            f"[dim]• SQLite Engine & FTS5:[/] [blue]{db.db_path}[/]\n"
            f"[dim]• Mirrors:[/] [blue]{db.md_mirror_path}[/], [blue]{db.locks_mirror_path}[/]\n"
            f"[dim]• Privacy Shield:[/] [green]Enabled (automatic secret scrubbing)[/]",
            title="[bold yellow]⚡ Unitum State Bus Online[/]",
            border_style="green",
        )
    )


@app.command(name="lock")
def lock_cmd(
    file_path: str = typer.Argument(..., help="File path to lock"),
    agent: str = typer.Option("human-dev", "--agent", "-a", help="Agent identifier"),
    intent: str = typer.Option("Editing file", "--intent", "-i", help="Reason for locking the file"),
    ttl: int = typer.Option(300, "--ttl", "-t", help="Lease duration in seconds (default 300)"),
):
    """Acquire an exclusive resource lease on a file to prevent collision."""
    db = DatabaseManager()
    lock_mgr = LockManager(db)
    success, lock, msg = lock_mgr.acquire_lock(
        file_path=file_path,
        agent_id=agent,
        active_intent=intent,
        ttl_seconds=ttl,
    )
    if success:
        console.print(f"[bold green]✔ Lock acquired:[/] [cyan]{lock.file_path}[/] by [bold]{agent}[/] (TTL: {ttl}s)")
    else:
        console.print(f"[bold red]✖ {msg}[/]")
        raise typer.Exit(code=1)


@app.command(name="unlock")
def unlock_cmd(
    file_path: str = typer.Argument(..., help="File path to unlock"),
    agent: Optional[str] = typer.Option(None, "--agent", "-a", help="Holding agent identifier"),
    force: bool = typer.Option(False, "--force", "-f", help="Force unlock regardless of owner"),
):
    """Release an active file lock."""
    db = DatabaseManager()
    lock_mgr = LockManager(db)
    success, msg = lock_mgr.release_lock(file_path=file_path, agent_id=agent, force=force)
    if success:
        console.print(f"[bold green]✔ {msg}[/]")
    else:
        console.print(f"[bold red]✖ {msg}[/]")
        raise typer.Exit(code=1)


@app.command(name="locks")
def locks_cmd():
    """List all active file leases and collision states."""
    db = DatabaseManager()
    locks = db.get_active_locks()

    table = Table(title="🔒 Active File Leases & Collision Radar", border_style="cyan", show_header=True)
    table.add_column("File Path", style="bold cyan")
    table.add_column("Holder Agent", style="yellow", width=16)
    table.add_column("Active Intent", style="white")
    table.add_column("Expires (UTC)", style="dim", width=22)

    if not locks:
        table.add_row("-", "None", "All files unlocked", "-")
    else:
        for l in locks:
            exp_str = l.expires_at.replace("T", " ").split(".")[0]
            table.add_row(l.file_path, l.agent_id, l.active_intent, exp_str)

    console.print(table)


@app.command(name="intent")
def intent_cmd(
    title: str = typer.Argument(..., help="Short constraint title"),
    rule: str = typer.Option(..., "--rule", "-r", help="Detailed rule or constraint description"),
    category: str = typer.Option("architecture", "--category", "-c", help="architecture, security, performance, workflow"),
    enforce: str = typer.Option("agent_rule", "--enforce", "-e", help="linter, compiler, agent_rule, human"),
):
    """Register an architectural rule or project constraint."""
    db = DatabaseManager()
    intent = ProjectIntent(
        title=title,
        constraint_body=rule,
        category=category,
        enforced_by=enforce,
        project_name=db.get_current_project(),
    )
    db.add_intent(intent)
    console.print(f"[bold green]✔ Architectural constraint recorded:[/] [bold cyan]{title}[/] ([yellow]{category}[/])")


@app.command(name="dead-end")
def dead_end_cmd(
    trigger: str = typer.Argument(..., help="Searchable error keyword or hypothesis"),
    cause: str = typer.Option(..., "--cause", "-c", help="Why the hypothesis/attempt failed"),
    fix: str = typer.Option(..., "--fix", "-f", help="Alternative solution or what to do instead"),
    agent: str = typer.Option("human-dev", "--agent", "-a", help="Contributing agent"),
):
    """Record a failed hypothesis or dead end so other agents avoid repeating it."""
    db = DatabaseManager()
    item = SolvedKnowledge(
        type="dead_end",
        trigger_pattern=trigger,
        root_cause=cause,
        resolution_or_alternative=fix,
        agent_id=agent,
        project_name=db.get_current_project(),
    )
    db.add_knowledge(item)
    console.print(f"[bold yellow]🚫 Dead end recorded:[/] [cyan]{trigger}[/] ➜ [bold]{fix}[/]")


@app.command(name="search")
def search_cmd(
    query: str = typer.Argument(..., help="Search query for solved knowledge and dead ends"),
    limit: int = typer.Option(10, "--limit", "-n", help="Maximum results"),
):
    """Full-text search (FTS5) across solved knowledge and dead ends."""
    db = DatabaseManager()
    results = db.search_knowledge(query, limit=limit)

    table = Table(title=f"🔍 Knowledge Search Results for: '{query}'", border_style="magenta", show_header=True)
    table.add_column("Type", style="bold", width=14)
    table.add_column("Trigger / Problem", style="cyan", width=25)
    table.add_column("Cause & Resolution", style="white")
    table.add_column("Agent", style="dim", width=14)

    if not results:
        console.print(f"[yellow]No matching knowledge or dead ends found for '{query}'.[/yellow]")
        return

    for r in results:
        type_color = "red" if r.type == "dead_end" else "green"
        type_text = f"[{type_color}]{r.type.upper()}[/{type_color}]"
        desc = f"[dim]Cause:[/] {r.root_cause}\n[bold green]➜ Fix:[/] {r.resolution_or_alternative}"
        table.add_row(type_text, r.trigger_pattern, desc, r.agent_id)

    console.print(table)


@app.command(name="log")
def log_cmd(
    agent: Optional[str] = typer.Option(None, "--agent", "-a", help="Agent identifier"),
    task: Optional[str] = typer.Option(None, "--task", "-t", help="Active focus summary"),
    status: Optional[str] = typer.Option("in_progress", "--status", "-s", help="in_progress, completed, blocked, pivot"),
    decision: Optional[List[str]] = typer.Option(None, "--decision", "-d", help="Architectural decision"),
    learning: Optional[List[str]] = typer.Option(None, "--learning", "-l", help="Discovered learning"),
    files: Optional[str] = typer.Option(None, "--files", "-f", help="Comma-separated files touched"),
):
    """Record agent activity, decisions, and status."""
    db = DatabaseManager()
    agent_id = agent or os.environ.get("UNITUM_AGENT_ID") or Prompt.ask("[bold cyan]Agent ID[/bold cyan]", default="human-dev")
    active_task = task or Prompt.ask("[bold cyan]Active Task Summary[/bold cyan]")

    file_list = [f.strip() for f in files.split(",") if f.strip()] if files else []
    entry = StateEntry(
        agent_id=agent_id,
        project_name=db.get_current_project(),
        status=status or "in_progress",
        active_task=active_task,
        decisions_made=list(decision) if decision else [],
        learnings=list(learning) if learning else [],
        files_affected=file_list,
    )
    db.add_entry(entry)
    console.print(f"[bold green]✔ State recorded:[/] [cyan]{agent_id}[/] -> [yellow]{active_task}[/] ([magenta]{entry.status}[/])")


@app.command(name="context")
def context_cmd(
    lines: int = typer.Option(40, "--lines", "-n", help="Maximum lines of context to emit"),
    format_type: str = typer.Option("md", "--format", help="Output format: 'md' or 'json'"),
):
    """Emit clean, token-efficient shared context for LLM system prompts."""
    db = DatabaseManager()
    proj = db.get_current_project()
    entries = db.get_entries(limit=30, project_name=proj)
    intents = db.get_intents(project_name=proj)
    knowledge = db.get_knowledge(limit=20, project_name=proj)
    locks = db.get_active_locks(project_name=proj)

    formatter = ContextFormatter(entries, intents, knowledge, locks, project_name=proj)
    if format_type.lower() == "json":
        print(formatter.to_json())
    else:
        print(formatter.to_prompt_context(max_lines=lines))


@app.command(name="status")
def status_cmd():
    """Display high-density terminal dashboard of state, locks, and constraints."""
    db = DatabaseManager()
    proj = db.get_current_project()
    locks = db.get_active_locks(project_name=proj)
    intents = db.get_intents(project_name=proj)
    entries = db.get_entries(limit=10, project_name=proj)

    # 1. Locks table
    if locks:
        locks_tbl = Table(title="🔒 Active File Locks", border_style="red", show_header=True)
        locks_tbl.add_column("Path", style="bold cyan")
        locks_tbl.add_column("Agent", style="yellow", width=14)
        locks_tbl.add_column("Intent", style="white")
        for l in locks:
            locks_tbl.add_row(l.file_path, l.agent_id, l.active_intent)
        console.print(locks_tbl)
        console.print("")

    # 2. Activity Stream
    history_tbl = Table(title=f"📜 Recent State Stream ({proj})", border_style="cyan", show_header=True)
    history_tbl.add_column("Time (UTC)", style="dim", width=19)
    history_tbl.add_column("Agent", style="cyan", width=14)
    history_tbl.add_column("Status", style="yellow", width=12)
    history_tbl.add_column("Task & Decisions", style="white")

    for e in entries[:6]:
        time_str = e.timestamp.replace("T", " ").split(".")[0]
        details = f"[bold]{e.active_task}[/bold]"
        if e.decisions_made:
            details += f"\n[dim cyan]🏛 Decided:[/] {'; '.join(e.decisions_made)}"
        history_tbl.add_row(time_str, e.agent_id, e.status, details)
    console.print(history_tbl)


@app.command(name="sync")
def sync_cmd(
    push: bool = typer.Option(False, "--push"),
    pull: bool = typer.Option(False, "--pull"),
    remote: Optional[str] = typer.Option(None, "--remote", "-r"),
    api_key: Optional[str] = typer.Option(None, "--api-key", "-k"),
):
    """Sync local state with remote collaboration room."""
    db = DatabaseManager()
    config = db.load_config()
    remote_url = remote or config.get("remote_url")
    key = api_key or config.get("api_key")

    if not remote_url:
        console.print("[bold red]Error:[/] No remote URL configured. Use [bold green]unitum init --remote <url>[/bold green]")
        raise typer.Exit(code=1)

    adapter = SyncAdapter(remote_url=remote_url, api_key=key, project_name=db.get_current_project())
    mode = "push" if (push and not pull) else ("pull" if (pull and not push) else "both")

    with console.status(f"[bold cyan]Synchronizing ({mode})...[/bold cyan]"):
        try:
            pushed, pulled = adapter.sync(db, mode=mode)
            console.print(f"[bold green]✔ Sync successful:[/] Pushed {pushed}, Pulled {pulled} entries.")
        except Exception as e:
            console.print(f"[bold red]Sync failed:[/] {str(e)}")
            raise typer.Exit(code=1)


@app.command(name="ui")
def ui_cmd(
    port: int = typer.Option(8765, "--port", "-p", help="Port to bind dashboard to"),
    open_browser: bool = typer.Option(True, "--open/--no-open"),
):
    """Launch Linear-grade real-time web dashboard on localhost."""
    from unitum.web import serve_dashboard
    db = DatabaseManager()
    console.print(
        Panel.fit(
            f"[bold green]⚡ Unitum-AI State Bus Dashboard Live![/]\n"
            f"[dim]• URL:[/] [bold cyan]http://127.0.0.1:{port}[/]\n"
            f"[dim]• Features:[/] Collision Radar, FTS5 Search, Dead-End Registry, Live Locks\n"
            f"[dim]• Press Ctrl+C to stop.[/]",
            title="[bold yellow]Unitum-AI Localhost Visualizer[/]",
            border_style="cyan",
        )
    )
    serve_dashboard(port=port, open_browser=open_browser, db=db)


@app.command(name="serve-mcp")
def serve_mcp_cmd():
    """Run Model Context Protocol (MCP) server over STDIO."""
    db = DatabaseManager()
    run_mcp_server(db=db)


if __name__ == "__main__":
    app()
