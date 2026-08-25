#!/usr/bin/env bash
# ==============================================================================
# Unitum-AI Git Repository Setup & Remote Push Script
# Initializes git repository, commits files, and connects to target remote origin.
# Target: https://github.com/CreatifMind/Unitum-AI.git
# ==============================================================================

set -euo pipefail

TARGET_REPO="https://github.com/CreatifMind/Unitum-AI.git"

echo "=========================================================="
echo "⚡ Unitum-AI: Git Repository Initialization & Remote Push"
echo "=========================================================="

# Ensure script is executable
chmod +x "$0"
if [ -f "integrations/unitum_wrap.sh" ]; then
    chmod +x integrations/unitum_wrap.sh
fi

# 1. Initialize Git repository if needed
if [ ! -d ".git" ]; then
    echo "📦 Initializing local Git repository..."
    git init
else
    echo "ℹ️ Existing Git repository detected."
fi

# 2. Configure default branch to main
echo "🌿 Ensuring 'main' branch..."
git branch -M main || git checkout -b main 2>/dev/null || true

# 3. Add all files
echo "➕ Staging project files..."
git add .

# 4. Create initial commit
if git diff --cached --quiet; then
    echo "ℹ️ No staged changes to commit."
else
    echo "📝 Creating initial commit..."
    git commit -m "feat(core): Initial release of Unitum-AI cross-agent state bus"
fi

# 5. Configure remote origin
echo "🔗 Configuring remote origin: $TARGET_REPO"
if git remote | grep -q "^origin$"; then
    git remote set-url origin "$TARGET_REPO"
else
    git remote add origin "$TARGET_REPO"
fi

# 6. Push to remote
echo "🚀 Pushing to origin main..."
if git push -u origin main; then
    echo "=========================================================="
    echo "✅ Successfully pushed Unitum-AI to $TARGET_REPO"
    echo "=========================================================="
else
    echo "=========================================================="
    echo "⚠️ Git push encountered an authentication or remote check."
    echo "If your GitHub credentials or SSH keys require configuration,"
    echo "run: git push -u origin main"
    echo "=========================================================="
fi
