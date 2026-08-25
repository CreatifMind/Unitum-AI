# ⚡ Unitum-AI

> **A zero-friction, cross-agent shared working memory and contextual state bus.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![MCP Compliant](https://img.shields.io/badge/MCP-Protocol%20Compliant-brightgreen.svg)](https://modelcontextprotocol.io/)

---

## 📖 Operational Philosophy: "Zero Workflow Friction"

Modern software engineering workflows increasingly deploy multiple specialized AI agents:
- **Cursor IDE** for in-editor interactive refactoring and autocomplete.
- **Claude Code CLI** for terminal-driven autonomous task loops.
- **Gemini / Codex / OpenAI CLI** for broad architectural exploration and documentation.
- **Human Developers** steering the ship and reviewing diffs.

Without a shared state bus, agents suffer from **contextual amnesia**: they overwrite each other's decisions, repeat failed experiments, duplicate ongoing tasks, and require manual copy-pasting of architectural intent.

**Unitum-AI** solves this without requiring proprietary wrappers around your agents. It operates as a passive contextual state bus backed by local SQLite with Write-Ahead Logging (WAL) and auto-compiling Markdown/JSON mirrors (`~/.unitum/SHARED_CONTEXT.md` and `~/.unitum/state.json`). Agents ingest state passively via file watchers, system prompt injection, or native Model Context Protocol (MCP) tools.

---

## 🏗️ Architecture & Data-Flow

```
                   ┌───────────────────────────────┐
                   │    Human Developer (CLI)     │
                   └───────────────┬───────────────┘
                                   │ unitum log / status
                                   ▼
┌──────────────────┐       ┌───────────────┐       ┌──────────────────┐
│   Cursor IDE     │◄─────►│   Unitum-AI   │◄─────►│ Claude Code CLI  │
│ (.cursorrules/MDC│       │   State Bus   │       │   (CLAUDE.md)    │
└──────────────────┘       └───────┬───────┘       └──────────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
              ▼                    ▼                    ▼
     ┌────────────────┐   ┌─────────────────┐   ┌────────────────┐
     │ SQLite Engine  │   │ Markdown Mirror │   │   MCP Server   │
     │ (~/.unitum/    │   │ (~/.unitum/     │   │ (STDIO JSON-   │
     │   state.db)    │   │ SHARED_CONTEXT) │   │     RPC)       │
     └────────────────┘   └─────────────────┘   └────────────────┘
              │                                         │
              ▼                                         ▼
     ┌────────────────┐                        ┌────────────────┐
     │  Remote Sync   │                        │ Gemini / LLM   │
     │(Supabase/Relay)│                        │ CLI Injection  │
     └────────────────┘                        └────────────────┘
```

---

## ⚡ Quickstart

### 1. Installation

Install directly with `pip` or `pipx`:

```bash
# Clone and install in editable mode
git clone https://github.com/CreatifMind/Unitum-AI.git
cd Unitum-AI
pip install -e .
```

### 2. Initialize in your Repository

Navigate to any codebase and initialize Unitum:

```bash
unitum init --project my-awesome-project
```

This creates:
- `~/.unitum/state.db` (High-performance SQLite engine with WAL mode)
- `~/.unitum/SHARED_CONTEXT.md` (Instant passive markdown mirror)
- `~/.unitum/state.json` (Structured JSON representation)
- `.cursorrules` & `.cursor/rules/unitum.mdc` (Cursor IDE integration)
- `CLAUDE.md` (Claude Code instructions)

---

## 🛠️ CLI Command Reference

### Record Progress & Decisions
Agents or developers log active focus, architectural decisions, and learnings:
```bash
unitum log \
  --agent cursor-agent \
  --task "Migrated auth system to JWT" \
  --status completed \
  --decision "Used RS256 asymmetric keys for distributed verification" \
  --learning "Safari drops SameSite=Strict cookies on cross-origin redirects" \
  --files "src/auth.py,src/middleware.py"
```

### View Live Terminal Dashboard
Inspect active tasks, who is working on what, and recent architectural decisions:
```bash
unitum status
```

### Inject Context into System Prompts
Emit dense, token-budgeted markdown optimized for LLM system prompts:
```bash
unitum context --lines 35
```

### Sync with Remote Testers / Collaboration Room
Share state with team members or testers via a lightweight HTTP relay or Supabase endpoint:
```bash
unitum sync --remote https://your-relay-api.com --api-key YOUR_SECRET_KEY
```

### Run Model Context Protocol (MCP) Server
Launch standard JSON-RPC 2.0 MCP server over STDIO:
```bash
unitum serve-mcp
```

---

## 🔌 Agent Integration Blueprints

### 1. Cursor IDE Integration
Unitum provides two mechanisms for Cursor:
- **`.cursorrules` / `.cursor/rules/unitum.mdc`**: Teaches Cursor to read `~/.unitum/SHARED_CONTEXT.md` before answering and log updates upon completing major tasks.
- **Cursor MCP Server**: Add the following to Cursor Settings -> MCP Servers:
  - **Name**: `unitum`
  - **Type**: `stdio`
  - **Command**: `unitum`
  - **Args**: `["serve-mcp"]`

### 2. Claude Code CLI Integration
Claude Code automatically reads `CLAUDE.md` in your repository root. Add the following alias or workflow:
```bash
# Before running a task:
unitum context --lines 25

# After finishing:
unitum log --agent claude-code --task "<task>" --status completed
```

### 3. Gemini / OpenAI / LLM CLI Integration
Use the included wrapper script to prepend cross-agent memory to any CLI tool:
```bash
# Integrations wrapper
./integrations/unitum_wrap.sh gemini "Analyze project structure and write documentation"
./integrations/unitum_wrap.sh llm -m gpt-4o "Implement the next scheduled feature"
```

---

## 👥 Remote Tester & Collaboration Setup (Supabase / Webhook)

To share working memory with friends or testers working in parallel:

1. Deploy a minimal HTTP relay or use Supabase PostgreSQL REST endpoint.
2. Initialize Unitum on each machine with the shared room URL:
   ```bash
   unitum init --project team-alpha --remote https://api.myrelay.io --api-key SECRET_ROOM_KEY
   ```
3. Run `unitum sync` to pull updates from teammates and push local agent actions.

---

## 🧪 Testing

Run the automated test suite with `pytest`:

```bash
pytest -v
```

---

## 📄 License

MIT License. Designed and engineered for open agentic collaboration.
