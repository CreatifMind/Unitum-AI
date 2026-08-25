import json
from unitum.db import StateEntry
from unitum.formatter import ContextFormatter


def test_formatter_empty():
    formatter = ContextFormatter([], project_name="empty-proj")
    md = formatter.to_markdown()
    assert "empty-proj" in md
    assert "No shared context recorded" in md


def test_formatter_markdown_and_prompt_context():
    entries = [
        StateEntry(
            agent_id="claude-code",
            project_name="demo-app",
            status="completed",
            active_task="Implemented user auth",
            decisions_made=["JWT auth with HS256", "Refresh tokens in HTTP-only cookie"],
            learnings=["SameSite cookie policy requires HTTPS in Safari"],
            files_affected=["auth.py", "routes.py"],
        ),
        StateEntry(
            agent_id="cursor-agent",
            project_name="demo-app",
            status="in_progress",
            active_task="Building dashboard frontend",
            decisions_made=["Use Tailwind and Lucide icons"],
            learnings=[],
            files_affected=["Dashboard.tsx"],
        ),
    ]

    formatter = ContextFormatter(entries, project_name="demo-app")
    md = formatter.to_markdown()

    assert "Unitum Shared Context Bus: [demo-app]" in md
    assert "Building dashboard frontend" in md
    assert "JWT auth with HS256" in md
    assert "SameSite cookie policy requires HTTPS" in md
    assert "Dashboard.tsx" in md

    # Test prompt context budgeting
    prompt_ctx = formatter.to_prompt_context(max_lines=15)
    assert len(prompt_ctx.splitlines()) <= 16


def test_formatter_json():
    entries = [
        StateEntry(
            agent_id="gemini-cli",
            project_name="test-repo",
            status="pivot",
            active_task="Switched from PostgreSQL to SQLite for local mode",
        )
    ]
    formatter = ContextFormatter(entries, project_name="test-repo")
    json_str = formatter.to_json()
    data = json.loads(json_str)

    assert data["project_name"] == "test-repo"
    assert data["total_entries"] == 1
    assert data["entries"][0]["agent_id"] == "gemini-cli"
