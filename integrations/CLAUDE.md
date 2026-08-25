# CLAUDE.md - Unitum AI Memory Protocol

This project uses **Unitum-AI** for cross-agent memory synchronization between Claude Code, Cursor, Gemini CLI, and Human Developers.

## Guidelines for Claude Code

### 1. Ingest State on Initialization
Before proposing plans or modifying files, check current cross-agent status:
```bash
unitum context --lines 30
```
Or check active tasks:
```bash
unitum status
```

### 2. Log Progress & Decisions
When you finish implementing a feature, fix a bug, or discover an architectural requirement, log your action into the shared bus:
```bash
unitum log --agent claude-code \
           --task "Implemented feature X" \
           --status completed \
           --decision "Chose approach A over approach B because of performance" \
           --learning "Found edge case in data parsing" \
           --files "path/to/file1.py,path/to/file2.py"
```

### 3. Custom Slash Command Helper
You can run `unitum status` anytime to get a fast overview of what other agents or developers did recently.
