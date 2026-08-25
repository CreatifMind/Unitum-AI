#!/usr/bin/env bash
# ==============================================================================
# Unitum-AI CLI LLM Wrapper Script
# Injects shared cross-agent memory directly into standard LLM CLI prompt prefixes.
# Usage:
#   ./unitum_wrap.sh gemini "How do I add a new endpoint?"
#   ./unitum_wrap.sh llm -m gpt-4o "Review current architecture"
# ==============================================================================

set -euo pipefail

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <cli-command> [arguments...]"
    echo "Example: $0 gemini \"Refactor database models\""
    exit 1
fi

# Fetch concise shared context from Unitum state bus
CONTEXT=$(unitum context --lines 30 --format md 2>/dev/null || true)

SYSTEM_PREFIX="[SYSTEM SHARED CONTEXT INJECTED BY UNITUM-AI]
${CONTEXT}
[END SHARED CONTEXT]

"

# Execute target command with context prepended if reading from prompt argument
TARGET_BIN="$1"
shift

if [ "$#" -gt 0 ]; then
    USER_PROMPT="$*"
    COMBINED_PROMPT="${SYSTEM_PREFIX}${USER_PROMPT}"
    exec "$TARGET_BIN" "$COMBINED_PROMPT"
else
    # Fallback to interactive or stdin streaming
    echo -e "${SYSTEM_PREFIX}"
    exec "$TARGET_BIN"
fi
