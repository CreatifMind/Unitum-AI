from typer.testing import CliRunner
from unitum.cli import app
from unitum.mcp_server import MCPServer

runner = CliRunner()


def test_cli_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "lock" in result.stdout
    assert "unlock" in result.stdout
    assert "intent" in result.stdout
    assert "dead-end" in result.stdout
    assert "search" in result.stdout


def test_cli_lock_and_unlock():
    # Lock
    res_lock = runner.invoke(app, ["lock", "src/test_file.py", "--agent", "test-agent", "--intent", "Testing lock CLI"])
    assert res_lock.exit_code == 0
    assert "Lock acquired" in res_lock.stdout

    # List locks
    res_list = runner.invoke(app, ["locks"])
    assert res_list.exit_code == 0
    assert "test_file" in res_list.stdout

    # Unlock
    res_unlock = runner.invoke(app, ["unlock", "src/test_file.py", "--agent", "test-agent"])
    assert res_unlock.exit_code == 0
    assert "Released lock" in res_unlock.stdout


def test_cli_intent_and_dead_end_and_search():
    # Record intent
    res_intent = runner.invoke(app, ["intent", "Enforce Type Hints", "--rule", "All functions must have return type annotations", "--category", "architecture"])
    assert res_intent.exit_code == 0
    assert "constraint recorded" in res_intent.stdout

    # Record dead end
    res_de = runner.invoke(app, ["dead-end", "asyncio.run in running loop", "--cause", "Event loop already active", "--fix", "Use loop.create_task", "--agent", "claude-code"])
    assert res_de.exit_code == 0
    assert "Dead end recorded" in res_de.stdout

    # Search
    res_search = runner.invoke(app, ["search", "asyncio"])
    assert res_search.exit_code == 0
    assert "asyncio.run" in res_search.stdout


def test_mcp_server_extended_tools():
    server = MCPServer()
    list_tools = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    resp = server.handle_request(list_tools)
    tool_names = [t["name"] for t in resp["result"]["tools"]]

    assert "acquire_file_lock" in tool_names
    assert "release_file_lock" in tool_names
    assert "get_active_locks" in tool_names
    assert "record_dead_end" in tool_names
    assert "query_knowledge_base" in tool_names
    assert "record_intent" in tool_names
