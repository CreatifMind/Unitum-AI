from typer.testing import CliRunner
from unitum.cli import app
from unitum.mcp_server import MCPServer

runner = CliRunner()


def test_cli_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Unitum-AI" in result.stdout
    assert "init" in result.stdout
    assert "log" in result.stdout
    assert "context" in result.stdout
    assert "status" in result.stdout


def test_cli_init_and_log():
    result = runner.invoke(app, ["init", "--project", "test-suite-cli", "--no-rules"])
    assert result.exit_code == 0
    assert "Unitum-AI successfully initialized" in result.stdout

    log_result = runner.invoke(
        app,
        [
            "log",
            "--agent", "test-agent",
            "--task", "Automated CLI testing",
            "--status", "completed",
            "--decision", "Validated Typer CliRunner",
            "--project", "test-suite-cli",
        ],
    )
    assert log_result.exit_code == 0
    assert "State recorded" in log_result.stdout

    context_result = runner.invoke(app, ["context", "--project", "test-suite-cli"])
    assert context_result.exit_code == 0
    assert "Automated CLI testing" in context_result.stdout

    status_result = runner.invoke(app, ["status", "--project", "test-suite-cli"])
    assert status_result.exit_code == 0


def test_mcp_server_jsonrpc():
    server = MCPServer()
    init_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {}
    }
    resp = server.handle_request(init_request)
    assert resp["result"]["serverInfo"]["name"] == "unitum-ai-mcp"

    list_tools = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}
    }
    resp_tools = server.handle_request(list_tools)
    tool_names = [t["name"] for t in resp_tools["result"]["tools"]]
    assert "get_latest_context" in tool_names
    assert "log_agent_action" in tool_names
    assert "get_active_tasks" in tool_names
