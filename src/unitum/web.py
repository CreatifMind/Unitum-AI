"""
Linear-grade, high-density Web Dashboard and Real-time Visualizer for Unitum-AI v2.0.
Editorial minimalism inspired by Linear, Vercel, and Raycast.
Zero AI slop. 100% developer-focused performance and multi-agent coordination.
"""

from __future__ import annotations

import http.server
import json
import socketserver
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import webbrowser

from unitum.db import DatabaseManager
from unitum.formatter import ContextFormatter
from unitum.locking import LockManager
from unitum.models import FileLock, ProjectIntent, SolvedKnowledge, StateEntry

HTML_DASHBOARD = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Unitum-AI | Developer-First State Bus & Collision Radar</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-base: #090a0c;
            --bg-surface: #111317;
            --bg-surface-elevated: #16181f;
            --bg-surface-active: #1c1f28;
            --border-subtle: #20232a;
            --border-strong: #2c303a;
            --border-focus: #3e4452;
            --text-primary: #f1f5f9;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
            --emerald: #10b981;
            --emerald-subtle: rgba(16, 185, 129, 0.1);
            --amber: #f59e0b;
            --amber-subtle: rgba(245, 158, 11, 0.1);
            --rose: #f43f5e;
            --rose-subtle: rgba(244, 63, 94, 0.1);
            --cyan: #06b6d4;
            --cyan-subtle: rgba(6, 182, 212, 0.1);
            --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            --font-mono: 'Geist Mono', 'JetBrains Mono', monospace;
            --radius-xs: 4px;
            --radius-sm: 6px;
            --radius-md: 8px;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: var(--font-sans);
            background-color: var(--bg-base);
            color: var(--text-primary);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            -webkit-font-smoothing: antialiased;
        }

        /* Top Bar */
        header {
            height: 48px;
            background: var(--bg-surface);
            border-bottom: 1px solid var(--border-subtle);
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 1.25rem;
            position: sticky;
            top: 0;
            z-index: 50;
        }

        .header-left {
            display: flex;
            align-items: center;
            gap: 16px;
        }

        .brand-title {
            font-family: var(--font-mono);
            font-size: 0.85rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: var(--text-primary);
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .brand-pill {
            font-size: 0.65rem;
            padding: 2px 6px;
            background: var(--bg-surface-active);
            border: 1px solid var(--border-strong);
            color: var(--text-secondary);
            border-radius: var(--radius-xs);
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .header-project {
            font-family: var(--font-mono);
            font-size: 0.8rem;
            color: var(--text-muted);
            border-left: 1px solid var(--border-subtle);
            padding-left: 16px;
        }

        .header-right {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .status-indicator {
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 0.75rem;
            font-family: var(--font-mono);
            color: var(--emerald);
        }

        .status-dot {
            width: 6px;
            height: 6px;
            background: var(--emerald);
            border-radius: 50%;
            box-shadow: 0 0 8px var(--emerald);
        }

        /* Metrics Ribbon */
        .metrics-bar {
            background: var(--bg-base);
            border-bottom: 1px solid var(--border-subtle);
            padding: 0.75rem 1.25rem;
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
        }

        .metric-cell {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.5rem 0.75rem;
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-sm);
        }

        .metric-label {
            font-size: 0.75rem;
            color: var(--text-muted);
            font-weight: 500;
        }

        .metric-value {
            font-family: var(--font-mono);
            font-size: 1.1rem;
            font-weight: 600;
            color: var(--text-primary);
        }

        /* Main Workspace Layout */
        .workspace {
            display: grid;
            grid-template-columns: 1fr 380px;
            flex: 1;
            overflow: hidden;
        }

        @media (max-width: 1100px) {
            .workspace {
                grid-template-columns: 1fr;
            }
        }

        .main-content {
            padding: 1.25rem;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 1.25rem;
        }

        .sidebar {
            background: var(--bg-surface);
            border-left: 1px solid var(--border-subtle);
            padding: 1.25rem;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 1.25rem;
        }

        /* Section Container */
        .section-box {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-sm);
            overflow: hidden;
        }

        .section-header {
            padding: 0.65rem 1rem;
            background: var(--bg-surface-elevated);
            border-bottom: 1px solid var(--border-subtle);
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .section-title {
            font-size: 0.8rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--text-secondary);
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .section-badge {
            font-family: var(--font-mono);
            font-size: 0.7rem;
            padding: 1px 6px;
            border-radius: var(--radius-xs);
            background: var(--bg-surface);
            border: 1px solid var(--border-strong);
            color: var(--text-muted);
        }

        /* Data Tables */
        .dense-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.8rem;
            text-align: left;
        }

        .dense-table th {
            padding: 0.5rem 1rem;
            font-size: 0.7rem;
            font-weight: 600;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            border-bottom: 1px solid var(--border-subtle);
            background: rgba(255, 255, 255, 0.01);
        }

        .dense-table td {
            padding: 0.6rem 1rem;
            border-bottom: 1px solid var(--border-subtle);
            vertical-align: top;
        }

        .dense-table tr:last-child td {
            border-bottom: none;
        }

        .dense-table tr:hover td {
            background: rgba(255, 255, 255, 0.02);
        }

        .path-badge {
            font-family: var(--font-mono);
            font-size: 0.75rem;
            color: var(--cyan);
            background: var(--cyan-subtle);
            padding: 2px 6px;
            border-radius: var(--radius-xs);
            border: 1px solid rgba(6, 182, 212, 0.2);
        }

        .agent-badge {
            font-family: var(--font-mono);
            font-size: 0.75rem;
            font-weight: 500;
            color: var(--text-primary);
            background: var(--bg-surface-active);
            padding: 2px 6px;
            border-radius: var(--radius-xs);
            border: 1px solid var(--border-strong);
        }

        .status-badge {
            font-family: var(--font-mono);
            font-size: 0.65rem;
            padding: 2px 6px;
            border-radius: var(--radius-xs);
            text-transform: uppercase;
            font-weight: 600;
            letter-spacing: 0.04em;
        }

        .status-in_progress { background: var(--cyan-subtle); color: var(--cyan); }
        .status-completed { background: var(--emerald-subtle); color: var(--emerald); }
        .status-blocked { background: var(--rose-subtle); color: var(--rose); }
        .status-pivot { background: var(--amber-subtle); color: var(--amber); }

        /* Search Input */
        .search-bar {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 0.5rem 1rem;
            background: var(--bg-surface);
            border-bottom: 1px solid var(--border-subtle);
        }

        .search-input {
            flex: 1;
            background: var(--bg-base);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xs);
            padding: 6px 10px;
            color: var(--text-primary);
            font-family: var(--font-mono);
            font-size: 0.8rem;
        }

        .search-input:focus {
            outline: none;
            border-color: var(--border-focus);
        }

        /* Forms */
        .form-group {
            display: flex;
            flex-direction: column;
            gap: 4px;
            margin-bottom: 0.75rem;
        }

        .form-label {
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            color: var(--text-muted);
            letter-spacing: 0.04em;
        }

        .form-control {
            background: var(--bg-base);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xs);
            padding: 6px 8px;
            color: var(--text-primary);
            font-family: var(--font-sans);
            font-size: 0.8rem;
        }

        .form-control:focus {
            outline: none;
            border-color: var(--border-focus);
        }

        select.form-control {
            font-family: var(--font-mono);
        }

        .btn-action {
            background: var(--bg-surface-active);
            border: 1px solid var(--border-strong);
            color: var(--text-primary);
            padding: 6px 12px;
            border-radius: var(--radius-xs);
            font-size: 0.75rem;
            font-weight: 500;
            cursor: pointer;
            transition: background 0.15s ease;
            font-family: var(--font-sans);
        }

        .btn-action:hover {
            background: var(--border-strong);
        }

        .btn-primary {
            background: #2563eb;
            border-color: #3b82f6;
            color: white;
        }

        .btn-primary:hover {
            background: #1d4ed8;
        }

        .btn-danger {
            background: var(--rose-subtle);
            border-color: rgba(244, 63, 94, 0.3);
            color: var(--rose);
            padding: 2px 6px;
            font-size: 0.7rem;
        }

        .btn-danger:hover {
            background: rgba(244, 63, 94, 0.2);
        }

        .empty-state {
            padding: 1.5rem;
            text-align: center;
            color: var(--text-muted);
            font-size: 0.8rem;
        }

        /* Tabs */
        .tab-bar {
            display: flex;
            border-bottom: 1px solid var(--border-subtle);
            background: var(--bg-surface-elevated);
        }

        .tab-btn {
            padding: 6px 12px;
            font-size: 0.75rem;
            font-weight: 500;
            background: transparent;
            border: none;
            color: var(--text-muted);
            cursor: pointer;
            border-bottom: 2px solid transparent;
            font-family: var(--font-sans);
        }

        .tab-btn.active {
            color: var(--text-primary);
            border-bottom-color: var(--text-primary);
            background: var(--bg-surface);
        }
    </style>
</head>
<body>

    <header>
        <div class="header-left">
            <div class="brand-title">
                <span>UNITUM-AI</span>
                <span class="brand-pill">v2.0</span>
            </div>
            <div class="header-project" id="projectLabel">Project: default</div>
        </div>

        <div class="header-right">
            <div class="status-indicator">
                <div class="status-dot"></div>
                <span>FTS5 STATE BUS ACTIVE</span>
            </div>
            <button class="btn-action" onclick="refreshAll()">↻ Sync</button>
        </div>
    </header>

    <!-- Metrics Ribbon -->
    <div class="metrics-bar">
        <div class="metric-cell">
            <span class="metric-label">Active Resource Leases</span>
            <span class="metric-value" id="metricLocks" style="color: var(--rose);">0</span>
        </div>
        <div class="metric-cell">
            <span class="metric-label">Architecture Constraints</span>
            <span class="metric-value" id="metricIntents" style="color: var(--cyan);">0</span>
        </div>
        <div class="metric-cell">
            <span class="metric-label">Solved Fixes & Nuances</span>
            <span class="metric-value" id="metricKnowledge" style="color: var(--emerald);">0</span>
        </div>
        <div class="metric-cell">
            <span class="metric-label">Discovered Dead Ends</span>
            <span class="metric-value" id="metricDeadEnds" style="color: var(--amber);">0</span>
        </div>
    </div>

    <!-- Main Workspace -->
    <div class="workspace">
        
        <!-- Left Column -->
        <div class="main-content">
            
            <!-- Pillar 3: Active Locks & Collision Radar -->
            <div class="section-box">
                <div class="section-header">
                    <div class="section-title">
                        <span>🔒 Active Resource Leases & Collision Radar</span>
                    </div>
                    <span class="section-badge" id="locksBadge">0 Locks</span>
                </div>
                <table class="dense-table" id="locksTable">
                    <thead>
                        <tr>
                            <th style="width: 35%;">Locked File Path</th>
                            <th style="width: 18%;">Holder Agent</th>
                            <th>Active Intent</th>
                            <th style="width: 18%;">Expires At (UTC)</th>
                            <th style="width: 10%;">Action</th>
                        </tr>
                    </thead>
                    <tbody id="locksBody">
                        <tr><td colspan="5" class="empty-state">No active file locks. All file trees unlocked.</td></tr>
                    </tbody>
                </table>
            </div>

            <!-- Pillar 2: Searchable Knowledge Base & Dead Ends -->
            <div class="section-box">
                <div class="section-header">
                    <div class="section-title">
                        <span>💡 Solved Knowledge & Dead-End Registry</span>
                    </div>
                    <span class="section-badge" id="knowledgeBadge">0 Records</span>
                </div>
                <div class="search-bar">
                    <input type="text" id="searchInput" class="search-input" placeholder="Search trigger patterns, error traces, or bug fixes (FTS5 enabled)..." oninput="handleSearch(this.value)">
                </div>
                <table class="dense-table" id="knowledgeTable">
                    <thead>
                        <tr>
                            <th style="width: 12%;">Type</th>
                            <th style="width: 30%;">Trigger / Pattern</th>
                            <th>Root Cause & Resolution</th>
                            <th style="width: 14%;">Agent</th>
                        </tr>
                    </thead>
                    <tbody id="knowledgeBody">
                        <tr><td colspan="4" class="empty-state">Loading knowledge base...</td></tr>
                    </tbody>
                </table>
            </div>

            <!-- Pillar 1: Repository Intent & Architecture Constraints -->
            <div class="section-box">
                <div class="section-header">
                    <div class="section-title">
                        <span>🏛️ Repository Intent & Architectural Constraints</span>
                    </div>
                    <span class="section-badge" id="intentsBadge">0 Rules</span>
                </div>
                <table class="dense-table" id="intentsTable">
                    <thead>
                        <tr>
                            <th style="width: 15%;">Category</th>
                            <th style="width: 25%;">Constraint Title</th>
                            <th>Rule Body</th>
                            <th style="width: 15%;">Enforced By</th>
                        </tr>
                    </thead>
                    <tbody id="intentsBody">
                        <tr><td colspan="4" class="empty-state">No constraints recorded.</td></tr>
                    </tbody>
                </table>
            </div>

            <!-- Activity Stream -->
            <div class="section-box">
                <div class="section-header">
                    <div class="section-title">
                        <span>📜 Multi-Agent Session Stream</span>
                    </div>
                    <span class="section-badge" id="eventsBadge">0 Events</span>
                </div>
                <table class="dense-table" id="timelineTable">
                    <thead>
                        <tr>
                            <th style="width: 16%;">Timestamp (UTC)</th>
                            <th style="width: 16%;">Agent</th>
                            <th style="width: 12%;">Status</th>
                            <th>Task / Decisions</th>
                        </tr>
                    </thead>
                    <tbody id="timelineBody">
                        <tr><td colspan="4" class="empty-state">Loading activity timeline...</td></tr>
                    </tbody>
                </table>
            </div>

        </div>

        <!-- Right Column: Dispatch Panel -->
        <div class="sidebar">
            
            <div class="section-box">
                <div class="tab-bar">
                    <button class="tab-btn active" onclick="setTab('lock')">Acquire Lease</button>
                    <button class="tab-btn" onclick="setTab('dead_end')">Record Dead End</button>
                    <button class="tab-btn" onclick="setTab('log')">Log Task</button>
                </div>

                <div style="padding: 1rem;">
                    
                    <!-- Tab 1: Lock Form -->
                    <form id="lockForm" onsubmit="handleLockSubmit(event)">
                        <div class="form-group">
                            <label class="form-label">File Path to Lease</label>
                            <input type="text" id="lockPath" class="form-control" placeholder="src/unitum/db.py" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Agent ID</label>
                            <select id="lockAgent" class="form-control">
                                <option value="cursor-agent">cursor-agent</option>
                                <option value="claude-code">claude-code</option>
                                <option value="gemini-cli">gemini-cli</option>
                                <option value="human-dev">human-dev</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Active Intent</label>
                            <input type="text" id="lockIntent" class="form-control" placeholder="Refactoring schema models" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Lease Duration (seconds)</label>
                            <input type="number" id="lockTTL" class="form-control" value="300">
                        </div>
                        <button type="submit" class="btn-action btn-primary" style="width: 100%;">Acquire Exclusive Lease</button>
                    </form>

                    <!-- Tab 2: Dead End Form -->
                    <form id="deadEndForm" onsubmit="handleDeadEndSubmit(event)" style="display: none;">
                        <div class="form-group">
                            <label class="form-label">Trigger / Problem Pattern</label>
                            <input type="text" id="deTrigger" class="form-control" placeholder="urllib3 LibreSSL error on macOS" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Root Cause (Why it failed)</label>
                            <input type="text" id="deCause" class="form-control" placeholder="System python compiled against LibreSSL 2.8.3" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Working Fix / Alternative</label>
                            <input type="text" id="deFix" class="form-control" placeholder="Add warnings.filterwarnings in __init__.py" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Agent ID</label>
                            <select id="deAgent" class="form-control">
                                <option value="claude-code">claude-code</option>
                                <option value="cursor-agent">cursor-agent</option>
                                <option value="gemini-cli">gemini-cli</option>
                                <option value="human-dev">human-dev</option>
                            </select>
                        </div>
                        <button type="submit" class="btn-action btn-primary" style="width: 100%;">Record Dead End</button>
                    </form>

                    <!-- Tab 3: Quick Log Form -->
                    <form id="logForm" onsubmit="handleLogSubmit(event)" style="display: none;">
                        <div class="form-group">
                            <label class="form-label">Agent ID</label>
                            <select id="logAgent" class="form-control">
                                <option value="cursor-agent">cursor-agent</option>
                                <option value="claude-code">claude-code</option>
                                <option value="gemini-cli">gemini-cli</option>
                                <option value="human-dev">human-dev</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Status</label>
                            <select id="logStatus" class="form-control">
                                <option value="in_progress">in_progress</option>
                                <option value="completed">completed</option>
                                <option value="blocked">blocked</option>
                                <option value="pivot">pivot</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Task Summary</label>
                            <input type="text" id="logTask" class="form-control" placeholder="Added FTS5 full-text indexing" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Architectural Decision</label>
                            <input type="text" id="logDecision" class="form-control" placeholder="Use SQLite WAL for concurrency">
                        </div>
                        <button type="submit" class="btn-action btn-primary" style="width: 100%;">Dispatch Log</button>
                    </form>

                </div>
            </div>

            <!-- Auto-Mirror Code Drawer -->
            <div class="section-box">
                <div class="section-header">
                    <div class="section-title">
                        <span>📄 Ingestion Prompt Context</span>
                    </div>
                </div>
                <div style="padding: 0.75rem; font-family: var(--font-mono); font-size: 0.7rem; color: var(--text-secondary); max-height: 200px; overflow-y: auto; white-space: pre-wrap;" id="contextBox">
                    Compiling state...
                </div>
            </div>

        </div>

    </div>

    <script>
        let currentTab = 'lock';

        function setTab(tab) {
            currentTab = tab;
            document.querySelectorAll('.tab-btn').forEach((btn, idx) => {
                btn.classList.toggle('active', (tab === 'lock' && idx === 0) || (tab === 'dead_end' && idx === 1) || (tab === 'log' && idx === 2));
            });
            document.getElementById('lockForm').style.display = tab === 'lock' ? 'block' : 'none';
            document.getElementById('deadEndForm').style.display = tab === 'dead_end' ? 'block' : 'none';
            document.getElementById('logForm').style.display = tab === 'log' ? 'block' : 'none';
        }

        async function refreshAll() {
            await Promise.all([loadState(), loadLocks(), loadKnowledge(), loadIntents(), loadContext()]);
        }

        async function loadLocks() {
            try {
                const res = await fetch('/api/locks');
                const data = await res.json();
                const locks = data.locks || [];
                document.getElementById('metricLocks').innerText = locks.length;
                document.getElementById('locksBadge').innerText = `${locks.length} Active`;

                const tbody = document.getElementById('locksBody');
                if (locks.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="5" class="empty-state">No active file locks. All file trees unlocked.</td></tr>';
                } else {
                    tbody.innerHTML = locks.map(l => {
                        const exp = l.expires_at.replace('T', ' ').split('.')[0];
                        return `
                            <tr>
                                <td><span class="path-badge">${escapeHtml(l.file_path)}</span></td>
                                <td><span class="agent-badge">${escapeHtml(l.agent_id)}</span></td>
                                <td>${escapeHtml(l.active_intent)}</td>
                                <td style="font-family: var(--font-mono); font-size: 0.75rem; color: var(--text-muted);">${escapeHtml(exp)}</td>
                                <td><button class="btn-danger" onclick="releaseLock('${escapeHtml(l.file_path)}')">Release</button></td>
                            </tr>
                        `;
                    }).join('');
                }
            } catch (e) {
                console.error(e);
            }
        }

        async function loadKnowledge(searchQuery = '') {
            try {
                const url = searchQuery ? `/api/search?q=${encodeURIComponent(searchQuery)}` : '/api/knowledge';
                const res = await fetch(url);
                const data = await res.json();
                const items = data.knowledge || [];
                
                const deadEnds = items.filter(k => k.type === 'dead_end').length;
                const verified = items.length - deadEnds;
                document.getElementById('metricKnowledge').innerText = verified;
                document.getElementById('metricDeadEnds').innerText = deadEnds;
                document.getElementById('knowledgeBadge').innerText = `${items.length} Records`;

                const tbody = document.getElementById('knowledgeBody');
                if (items.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No knowledge or dead ends matching query.</td></tr>';
                } else {
                    tbody.innerHTML = items.map(k => {
                        const isDeadEnd = k.type === 'dead_end';
                        const badgeColor = isDeadEnd ? 'var(--rose)' : 'var(--emerald)';
                        const bgSubtle = isDeadEnd ? 'var(--rose-subtle)' : 'var(--emerald-subtle)';
                        return `
                            <tr>
                                <td><span class="status-badge" style="background: ${bgSubtle}; color: ${badgeColor};">${escapeHtml(k.type)}</span></td>
                                <td style="font-family: var(--font-mono); font-weight: 500;">${escapeHtml(k.trigger_pattern)}</td>
                                <td>
                                    <div style="font-size: 0.75rem; color: var(--text-muted);">Cause: ${escapeHtml(k.root_cause)}</div>
                                    <div style="font-weight: 500; color: ${isDeadEnd ? 'var(--amber)' : 'var(--emerald)'};">➜ ${escapeHtml(k.resolution_or_alternative)}</div>
                                </td>
                                <td><span class="agent-badge">${escapeHtml(k.agent_id)}</span></td>
                            </tr>
                        `;
                    }).join('');
                }
            } catch (e) {
                console.error(e);
            }
        }

        async function loadIntents() {
            try {
                const res = await fetch('/api/intent');
                const data = await res.json();
                const intents = data.intents || [];
                document.getElementById('metricIntents').innerText = intents.length;
                document.getElementById('intentsBadge').innerText = `${intents.length} Rules`;

                const tbody = document.getElementById('intentsBody');
                if (intents.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No repository constraints recorded.</td></tr>';
                } else {
                    tbody.innerHTML = intents.map(i => `
                        <tr>
                            <td><span class="status-badge" style="background: var(--cyan-subtle); color: var(--cyan);">${escapeHtml(i.category)}</span></td>
                            <td style="font-weight: 600;">${escapeHtml(i.title)}</td>
                            <td>${escapeHtml(i.constraint_body)}</td>
                            <td><span class="agent-badge">${escapeHtml(i.enforced_by)}</span></td>
                        </tr>
                    `).join('');
                }
            } catch (e) {
                console.error(e);
            }
        }

        async function loadState() {
            try {
                const res = await fetch('/api/state');
                const data = await res.json();
                document.getElementById('projectLabel').innerText = `Project: ${data.project_name || 'default'}`;
                const entries = data.entries || [];
                document.getElementById('eventsBadge').innerText = `${entries.length} Events`;

                const tbody = document.getElementById('timelineBody');
                if (entries.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No session activity recorded yet.</td></tr>';
                } else {
                    tbody.innerHTML = entries.map(e => {
                        const time = e.timestamp.replace('T', ' ').split('.')[0];
                        return `
                            <tr>
                                <td style="font-family: var(--font-mono); font-size: 0.75rem; color: var(--text-muted);">${escapeHtml(time)}</td>
                                <td><span class="agent-badge">${escapeHtml(e.agent_id)}</span></td>
                                <td><span class="status-badge status-${e.status}">${escapeHtml(e.status)}</span></td>
                                <td>
                                    <div style="font-weight: 500;">${escapeHtml(e.active_task)}</div>
                                    ${(e.decisions_made && e.decisions_made.length) ? `
                                        <div style="font-size: 0.75rem; color: var(--text-muted); margin-top: 2px;">
                                            🏛 Decided: ${e.decisions_made.map(escapeHtml).join('; ')}
                                        </div>
                                    ` : ''}
                                </td>
                            </tr>
                        `;
                    }).join('');
                }
            } catch (e) {
                console.error(e);
            }
        }

        async function loadContext() {
            try {
                const res = await fetch('/api/context');
                const text = await res.text();
                document.getElementById('contextBox').innerText = text;
            } catch (e) {}
        }

        async function handleLockSubmit(e) {
            e.preventDefault();
            const path = document.getElementById('lockPath').value.trim();
            const agent = document.getElementById('lockAgent').value;
            const intent = document.getElementById('lockIntent').value.trim();
            const ttl = parseInt(document.getElementById('lockTTL').value, 10) || 300;

            const res = await fetch('/api/lock', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ file_path: path, agent_id: agent, active_intent: intent, ttl_seconds: ttl })
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                alert('Lock Acquisition Failed: ' + (data.message || data.error));
            } else {
                document.getElementById('lockPath').value = '';
                document.getElementById('lockIntent').value = '';
                refreshAll();
            }
        }

        async function releaseLock(filePath) {
            const res = await fetch('/api/unlock', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ file_path: filePath, force: true })
            });
            refreshAll();
        }

        async function handleDeadEndSubmit(e) {
            e.preventDefault();
            const trigger = document.getElementById('deTrigger').value.trim();
            const cause = document.getElementById('deCause').value.trim();
            const fix = document.getElementById('deFix').value.trim();
            const agent = document.getElementById('deAgent').value;

            await fetch('/api/knowledge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ type: 'dead_end', trigger_pattern: trigger, root_cause: cause, resolution_or_alternative: fix, agent_id: agent })
            });

            document.getElementById('deTrigger').value = '';
            document.getElementById('deCause').value = '';
            document.getElementById('deFix').value = '';
            refreshAll();
        }

        async function handleLogSubmit(e) {
            e.preventDefault();
            const agent = document.getElementById('logAgent').value;
            const status = document.getElementById('logStatus').value;
            const task = document.getElementById('logTask').value.trim();
            const decision = document.getElementById('logDecision').value.trim();

            await fetch('/api/log', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ agent_id: agent, status: status, active_task: task, decisions_made: decision ? [decision] : [] })
            });

            document.getElementById('logTask').value = '';
            document.getElementById('logDecision').value = '';
            refreshAll();
        }

        let searchTimeout = null;
        function handleSearch(query) {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                loadKnowledge(query.trim());
            }, 200);
        }

        function escapeHtml(text) {
            if (!text) return '';
            return String(text)
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;")
                .replace(/'/g, "&#039;");
        }

        refreshAll();
        setInterval(refreshAll, 2500);
    </script>
</body>
</html>
"""


class UnitumRequestHandler(http.server.BaseHTTPRequestHandler):
    """Linear-grade REST handler serving dashboard and v2.0 memory endpoints."""

    def __init__(self, *args, db: Optional[DatabaseManager] = None, **kwargs):
        self.db = db or DatabaseManager()
        self.lock_mgr = LockManager(self.db)
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_DASHBOARD.encode("utf-8"))

        elif path == "/api/state":
            entries = self.db.get_entries(limit=50)
            data = {
                "project_name": self.db.get_current_project(),
                "entries": [e.model_dump() for e in entries],
            }
            self._send_json(data)

        elif path == "/api/locks":
            locks = self.db.get_active_locks()
            self._send_json({"locks": [l.model_dump() for l in locks]})

        elif path == "/api/intent":
            intents = self.db.get_intents()
            self._send_json({"intents": [i.model_dump() for i in intents]})

        elif path == "/api/knowledge":
            knowledge = self.db.get_knowledge(limit=50)
            self._send_json({"knowledge": [k.model_dump() for k in knowledge]})

        elif path == "/api/search":
            q = query.get("q", [""])[0]
            results = self.db.search_knowledge(q, limit=20)
            self._send_json({"knowledge": [r.model_dump() for r in results]})

        elif path == "/api/context":
            proj = self.db.get_current_project()
            entries = self.db.get_entries(limit=30, project_name=proj)
            intents = self.db.get_intents(project_name=proj)
            knowledge = self.db.get_knowledge(limit=20, project_name=proj)
            locks = self.db.get_active_locks(project_name=proj)
            formatter = ContextFormatter(entries, intents, knowledge, locks, project_name=proj)
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.end_headers()
            self.wfile.write(formatter.to_markdown().encode("utf-8"))

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        try:
            data = json.loads(body.decode("utf-8")) if body else {}

            if path == "/api/lock":
                success, lock, msg = self.lock_mgr.acquire_lock(
                    file_path=data.get("file_path", ""),
                    agent_id=data.get("agent_id", "human-dev"),
                    active_intent=data.get("active_intent", "Editing file"),
                    ttl_seconds=data.get("ttl_seconds", 300),
                )
                self._send_json({"success": success, "message": msg, "lock": lock.model_dump() if lock else None})

            elif path == "/api/unlock":
                success, msg = self.lock_mgr.release_lock(
                    file_path=data.get("file_path", ""),
                    agent_id=data.get("agent_id"),
                    force=data.get("force", False),
                )
                self._send_json({"success": success, "message": msg})

            elif path == "/api/knowledge":
                item = SolvedKnowledge(
                    type=data.get("type", "verified_solution"),
                    trigger_pattern=data.get("trigger_pattern", ""),
                    root_cause=data.get("root_cause", ""),
                    resolution_or_alternative=data.get("resolution_or_alternative", ""),
                    agent_id=data.get("agent_id", "human-dev"),
                    project_name=self.db.get_current_project(),
                )
                self.db.add_knowledge(item)
                self._send_json({"status": "ok", "knowledge_id": item.knowledge_id})

            elif path == "/api/intent":
                intent = ProjectIntent(
                    category=data.get("category", "architecture"),
                    title=data.get("title", ""),
                    constraint_body=data.get("constraint_body", ""),
                    enforced_by=data.get("enforced_by", "agent_rule"),
                    project_name=self.db.get_current_project(),
                )
                self.db.add_intent(intent)
                self._send_json({"status": "ok", "intent_id": intent.intent_id})

            elif path == "/api/log":
                entry = StateEntry(
                    agent_id=data.get("agent_id", "human-dev"),
                    status=data.get("status", "in_progress"),
                    active_task=data.get("active_task", ""),
                    decisions_made=data.get("decisions_made", []),
                    learnings=data.get("learnings", []),
                    files_affected=data.get("files_affected", []),
                    project_name=self.db.get_current_project(),
                )
                self.db.add_entry(entry)
                self._send_json({"status": "ok", "entry_id": entry.entry_id})

            else:
                self.send_response(404)
                self.end_headers()

        except Exception as e:
            self.send_response(400)
            self._send_json({"error": str(e)})

    def _send_json(self, data: Any, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def log_message(self, format: str, *args) -> None:
        return


def serve_dashboard(port: int = 8765, open_browser: bool = False, db: Optional[DatabaseManager] = None) -> None:
    db_instance = db or DatabaseManager()

    def handler_factory(*args, **kwargs):
        return UnitumRequestHandler(*args, db=db_instance, **kwargs)

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), handler_factory) as httpd:
        url = f"http://127.0.0.1:{port}"
        if open_browser:
            try:
                webbrowser.open(url)
            except Exception:
                pass
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    serve_dashboard(port=8765)
