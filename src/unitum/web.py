"""
Embedded Web Dashboard and Real-time Visualizer for Unitum-AI.
Serves a zero-dependency, ultra-modern glassmorphic SPA on localhost.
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

from unitum.db import DatabaseManager, StateEntry
from unitum.formatter import ContextFormatter

HTML_DASHBOARD = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Unitum-AI | Cross-Agent Shared Memory Bus</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-base: #0a0c10;
            --bg-surface: #12161f;
            --bg-glass: rgba(18, 22, 31, 0.75);
            --border-glass: rgba(255, 255, 255, 0.08);
            --border-glow: rgba(99, 102, 241, 0.3);
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
            --accent-primary: #6366f1;
            --accent-glow: #818cf8;
            --accent-gradient: linear-gradient(135deg, #6366f1 0%, #a855f7 50%, #ec4899 100%);
            --emerald-accent: #10b981;
            --emerald-glow: rgba(16, 185, 129, 0.2);
            --amber-accent: #f59e0b;
            --rose-accent: #f43f5e;
            --radius-md: 14px;
            --radius-lg: 20px;
            --radius-sm: 8px;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Outfit', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: var(--bg-base);
            color: var(--text-primary);
            min-height: 100vh;
            background-image: 
                radial-gradient(at 0% 0%, rgba(99, 102, 241, 0.12) 0px, transparent 50%),
                radial-gradient(at 100% 0%, rgba(236, 72, 153, 0.08) 0px, transparent 50%),
                radial-gradient(at 50% 100%, rgba(16, 185, 129, 0.06) 0px, transparent 50%);
            background-attachment: fixed;
            overflow-x: hidden;
        }

        /* Top Header */
        header {
            position: sticky;
            top: 0;
            z-index: 100;
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            background: var(--bg-glass);
            border-bottom: 1px solid var(--border-glass);
            padding: 1rem 2rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .brand {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .brand-logo {
            width: 40px;
            height: 40px;
            background: var(--accent-gradient);
            border-radius: var(--radius-sm);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 20px;
            box-shadow: 0 0 25px rgba(99, 102, 241, 0.5);
            animation: pulse-glow 3s infinite alternate;
        }

        @keyframes pulse-glow {
            0% { box-shadow: 0 0 15px rgba(99, 102, 241, 0.3); }
            100% { box-shadow: 0 0 30px rgba(168, 85, 247, 0.6); }
        }

        .brand-title {
            font-size: 1.35rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            background: linear-gradient(to right, #ffffff, #cbd5e1);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .brand-badge {
            font-size: 0.7rem;
            background: rgba(99, 102, 241, 0.15);
            border: 1px solid var(--border-glow);
            color: var(--accent-glow);
            padding: 2px 8px;
            border-radius: 20px;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            font-weight: 600;
        }

        .header-controls {
            display: flex;
            align-items: center;
            gap: 1rem;
        }

        .live-pill {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 0.85rem;
            background: var(--emerald-glow);
            border: 1px solid rgba(16, 185, 129, 0.3);
            color: var(--emerald-accent);
            padding: 6px 14px;
            border-radius: 30px;
            font-weight: 500;
        }

        .live-dot {
            width: 8px;
            height: 8px;
            background-color: var(--emerald-accent);
            border-radius: 50%;
            box-shadow: 0 0 10px var(--emerald-accent);
            animation: blink 1.5s infinite;
        }

        @keyframes blink {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.4; transform: scale(0.8); }
        }

        .btn-refresh {
            background: var(--bg-surface);
            border: 1px solid var(--border-glass);
            color: var(--text-secondary);
            padding: 8px 16px;
            border-radius: var(--radius-sm);
            font-size: 0.85rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s ease;
            font-family: inherit;
        }

        .btn-refresh:hover {
            color: var(--text-primary);
            border-color: var(--accent-glow);
            background: rgba(99, 102, 241, 0.1);
        }

        /* Container & Grid */
        .dashboard-container {
            max-width: 1440px;
            margin: 2rem auto;
            padding: 0 2rem;
            display: flex;
            flex-direction: column;
            gap: 2rem;
        }

        /* Stats Bar */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 1.25rem;
        }

        .stat-card {
            background: var(--bg-glass);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            padding: 1.25rem 1.5rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }

        .stat-card:hover {
            transform: translateY(-2px);
            border-color: var(--border-glow);
        }

        .stat-info {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .stat-label {
            font-size: 0.8rem;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            font-weight: 600;
        }

        .stat-value {
            font-size: 1.8rem;
            font-weight: 700;
            color: var(--text-primary);
            font-family: 'JetBrains Mono', monospace;
        }

        .stat-icon {
            width: 46px;
            height: 46px;
            border-radius: var(--radius-sm);
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border-glass);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.4rem;
        }

        /* Main Workspace 2-Column Layout */
        .workspace-grid {
            display: grid;
            grid-template-columns: 1fr 400px;
            gap: 2rem;
            align-items: start;
        }

        @media (max-width: 1080px) {
            .workspace-grid {
                grid-template-columns: 1fr;
            }
        }

        /* Section Cards */
        .panel-card {
            background: var(--bg-glass);
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-lg);
            padding: 1.75rem;
            display: flex;
            flex-direction: column;
            gap: 1.25rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
            margin-bottom: 2rem;
        }

        .panel-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border-glass);
            padding-bottom: 1rem;
        }

        .panel-title {
            font-size: 1.15rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        /* Active Focus Cards */
        .agents-list {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 1rem;
        }

        .agent-card {
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            padding: 1.25rem;
            display: flex;
            flex-direction: column;
            gap: 10px;
            transition: all 0.2s ease;
        }

        .agent-card:hover {
            border-color: var(--border-glow);
            background: rgba(99, 102, 241, 0.04);
        }

        .agent-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .agent-tag {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            font-weight: 600;
            color: var(--accent-glow);
            background: rgba(99, 102, 241, 0.1);
            padding: 3px 10px;
            border-radius: 6px;
            border: 1px solid rgba(99, 102, 241, 0.2);
        }

        .status-badge {
            font-size: 0.75rem;
            padding: 3px 8px;
            border-radius: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }

        .status-in_progress {
            background: rgba(99, 102, 241, 0.15);
            color: #818cf8;
            border: 1px solid rgba(99, 102, 241, 0.3);
        }
        .status-completed {
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }
        .status-blocked {
            background: rgba(244, 63, 94, 0.15);
            color: #fb7185;
            border: 1px solid rgba(244, 63, 94, 0.3);
        }
        .status-pivot {
            background: rgba(245, 158, 11, 0.15);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.3);
        }

        .agent-task {
            font-size: 0.95rem;
            line-height: 1.45;
            color: var(--text-primary);
        }

        .agent-files {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin-top: 4px;
        }

        .file-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid var(--border-glass);
            color: var(--text-secondary);
            padding: 2px 6px;
            border-radius: 4px;
        }

        /* Timeline Items */
        .timeline-container {
            display: flex;
            flex-direction: column;
            gap: 1rem;
        }

        .timeline-item {
            position: relative;
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            padding: 1.25rem;
            display: flex;
            flex-direction: column;
            gap: 8px;
            transition: all 0.2s ease;
        }

        .timeline-item:hover {
            background: rgba(255, 255, 255, 0.035);
            border-color: rgba(255, 255, 255, 0.12);
        }

        .timeline-meta {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.8rem;
            color: var(--text-muted);
        }

        .timeline-timestamp {
            font-family: 'JetBrains Mono', monospace;
        }

        .timeline-task {
            font-size: 1rem;
            font-weight: 500;
            color: var(--text-primary);
        }

        .timeline-details {
            display: flex;
            flex-direction: column;
            gap: 6px;
            margin-top: 4px;
            padding-top: 8px;
            border-top: 1px solid rgba(255, 255, 255, 0.04);
        }

        .detail-row {
            font-size: 0.85rem;
            line-height: 1.4;
            display: flex;
            align-items: baseline;
            gap: 8px;
        }

        .detail-label {
            font-weight: 600;
            color: var(--text-secondary);
            min-width: 85px;
        }

        .detail-content {
            color: var(--text-primary);
        }

        /* Sidebar Interactive Logger */
        .form-group {
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .form-label {
            font-size: 0.8rem;
            color: var(--text-secondary);
            font-weight: 500;
        }

        .form-control {
            background: rgba(0, 0, 0, 0.4);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-sm);
            padding: 10px 12px;
            color: var(--text-primary);
            font-family: inherit;
            font-size: 0.9rem;
            transition: all 0.2s ease;
        }

        .form-control:focus {
            outline: none;
            border-color: var(--accent-primary);
            box-shadow: 0 0 12px rgba(99, 102, 241, 0.3);
        }

        select.form-control {
            cursor: pointer;
        }

        .btn-submit {
            background: var(--accent-gradient);
            border: none;
            color: white;
            padding: 12px 20px;
            border-radius: var(--radius-sm);
            font-weight: 600;
            font-size: 0.95rem;
            cursor: pointer;
            transition: all 0.2s ease;
            box-shadow: 0 4px 20px rgba(99, 102, 241, 0.4);
            font-family: inherit;
            margin-top: 6px;
        }

        .btn-submit:hover {
            transform: translateY(-1px);
            box-shadow: 0 6px 25px rgba(99, 102, 241, 0.6);
        }

        .btn-submit:active {
            transform: translateY(0);
        }

        /* Code Mirror Drawer */
        .mirror-box {
            background: rgba(0, 0, 0, 0.5);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-sm);
            padding: 1rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            color: #cbd5e1;
            max-height: 240px;
            overflow-y: auto;
            white-space: pre-wrap;
            line-height: 1.5;
        }

        .empty-state {
            text-align: center;
            padding: 2rem;
            color: var(--text-muted);
            font-size: 0.9rem;
        }
    </style>
</head>
<body>

    <header>
        <div class="brand">
            <div class="brand-logo">⚡</div>
            <div>
                <span class="brand-title">Unitum-AI</span>
                <span class="brand-badge">State Bus</span>
            </div>
        </div>

        <div class="header-controls">
            <div class="live-pill">
                <div class="live-dot"></div>
                <span id="liveStatus">Active Socket</span>
            </div>
            <button class="btn-refresh" onclick="loadState()">↻ Refresh</button>
        </div>
    </header>

    <div class="dashboard-container">
        
        <!-- Metrics Ribbon -->
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-info">
                    <span class="stat-label">Active Agents</span>
                    <span class="stat-value" id="metricAgents">0</span>
                </div>
                <div class="stat-icon">🤖</div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <span class="stat-label">Ongoing Tasks</span>
                    <span class="stat-value" id="metricTasks">0</span>
                </div>
                <div class="stat-icon">⚡</div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <span class="stat-label">Decisions Logged</span>
                    <span class="stat-value" id="metricDecisions">0</span>
                </div>
                <div class="stat-icon">🏛️</div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <span class="stat-label">Learnings Recorded</span>
                    <span class="stat-value" id="metricLearnings">0</span>
                </div>
                <div class="stat-icon">💡</div>
            </div>
        </div>

        <!-- Main Workspace Grid -->
        <div class="workspace-grid">
            
            <!-- Left Column: Active Focus & Timeline -->
            <div>
                <!-- Active Focus Section -->
                <div class="panel-card">
                    <div class="panel-header">
                        <h2 class="panel-title">⚡ Current Agent Focus & Blockers</h2>
                        <span style="font-size: 0.8rem; color: var(--text-muted);">Real-time memory sync</span>
                    </div>
                    <div class="agents-list" id="activeAgentsList">
                        <div class="empty-state">Loading active agents...</div>
                    </div>
                </div>

                <!-- Timeline Section -->
                <div class="panel-card">
                    <div class="panel-header">
                        <h2 class="panel-title">📜 Cross-Agent Activity Stream</h2>
                        <span style="font-size: 0.8rem; color: var(--text-muted);">Chronological state log</span>
                    </div>
                    <div class="timeline-container" id="timelineList">
                        <div class="empty-state">Loading timeline...</div>
                    </div>
                </div>
            </div>

            <!-- Right Column: Interactive Logger & Live Mirror -->
            <div>
                <!-- Quick State Logger -->
                <div class="panel-card">
                    <div class="panel-header">
                        <h2 class="panel-title">🚀 Dispatch Agent State</h2>
                    </div>
                    <form id="logForm" onsubmit="handleLogSubmit(event)" style="display: flex; flex-direction: column; gap: 1rem;">
                        <div class="form-group">
                            <label class="form-label">Agent Identifier</label>
                            <select id="agentId" class="form-control">
                                <option value="cursor-agent">cursor-agent</option>
                                <option value="claude-code">claude-code</option>
                                <option value="gemini-cli">gemini-cli</option>
                                <option value="human-dev">human-dev</option>
                                <option value="codex-worker">codex-worker</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Status</label>
                            <select id="taskStatus" class="form-control">
                                <option value="in_progress">in_progress</option>
                                <option value="completed">completed</option>
                                <option value="blocked">blocked</option>
                                <option value="pivot">pivot</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Active Task / Focus</label>
                            <input type="text" id="taskInput" class="form-control" placeholder="e.g. Refactor auth service to RS256 JWT" required>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Architectural Decision (Optional)</label>
                            <input type="text" id="decisionInput" class="form-control" placeholder="e.g. Store session tokens in HttpOnly cookie">
                        </div>

                        <div class="form-group">
                            <label class="form-label">Discovered Learning (Optional)</label>
                            <input type="text" id="learningInput" class="form-control" placeholder="e.g. Safari drops cookies on cross-origin redirects">
                        </div>

                        <div class="form-group">
                            <label class="form-label">Touched Files (comma-separated)</label>
                            <input type="text" id="filesInput" class="form-control" placeholder="e.g. src/auth.py, src/api.py">
                        </div>

                        <button type="submit" class="btn-submit">⚡ Append to State Bus</button>
                    </form>
                </div>

                <!-- Live Auto-Mirror Preview -->
                <div class="panel-card">
                    <div class="panel-header">
                        <h2 class="panel-title">📄 SHARED_CONTEXT.md</h2>
                        <span style="font-size: 0.75rem; color: var(--text-muted); font-family: monospace;">~/.unitum/</span>
                    </div>
                    <div class="mirror-box" id="mirrorPreview">Generating prompt context...</div>
                </div>
            </div>

        </div>

    </div>

    <script>
        async function loadState() {
            try {
                const res = await fetch('/api/state');
                if (!res.ok) throw new Error('Failed to fetch state');
                const data = await res.json();
                renderDashboard(data);

                const ctxRes = await fetch('/api/context');
                if (ctxRes.ok) {
                    const ctx = await ctxRes.text();
                    document.getElementById('mirrorPreview').innerText = ctx;
                }
            } catch (err) {
                console.error(err);
                document.getElementById('liveStatus').innerText = 'Sync Error';
            }
        }

        function renderDashboard(data) {
            const entries = data.entries || [];
            
            // Metrics calculation
            const uniqueAgents = new Set(entries.map(e => e.agent_id)).size;
            const activeTasks = entries.filter(e => e.status === 'in_progress' || e.status === 'blocked').length;
            let totalDecisions = 0;
            let totalLearnings = 0;
            entries.forEach(e => {
                totalDecisions += (e.decisions_made || []).length;
                totalLearnings += (e.learnings || []).length;
            });

            document.getElementById('metricAgents').innerText = uniqueAgents;
            document.getElementById('metricTasks').innerText = activeTasks;
            document.getElementById('metricDecisions').innerText = totalDecisions;
            document.getElementById('metricLearnings').innerText = totalLearnings;

            // Active Agents Rendering
            const activeList = document.getElementById('activeAgentsList');
            const activeEntries = entries.filter(e => e.status === 'in_progress' || e.status === 'blocked');
            
            if (activeEntries.length === 0) {
                activeList.innerHTML = '<div class="empty-state">No agents currently blocked or in progress. All tasks logged as completed.</div>';
            } else {
                activeList.innerHTML = activeEntries.map(e => `
                    <div class="agent-card">
                        <div class="agent-header">
                            <span class="agent-tag">${escapeHtml(e.agent_id)}</span>
                            <span class="status-badge status-${e.status}">${escapeHtml(e.status)}</span>
                        </div>
                        <div class="agent-task">${escapeHtml(e.active_task)}</div>
                        ${(e.files_affected && e.files_affected.length > 0) ? `
                            <div class="agent-files">
                                ${e.files_affected.map(f => `<span class="file-pill">${escapeHtml(f)}</span>`).join('')}
                            </div>
                        ` : ''}
                    </div>
                `).join('');
            }

            // Timeline Rendering
            const timelineList = document.getElementById('timelineList');
            if (entries.length === 0) {
                timelineList.innerHTML = '<div class="empty-state">No state entries recorded yet. Use the form on the right to dispatch an agent action.</div>';
            } else {
                timelineList.innerHTML = entries.map(e => {
                    const time = e.timestamp.replace('T', ' ').split('.')[0];
                    return `
                        <div class="timeline-item">
                            <div class="timeline-meta">
                                <div>
                                    <span class="agent-tag" style="margin-right: 8px;">${escapeHtml(e.agent_id)}</span>
                                    <span class="status-badge status-${e.status}">${escapeHtml(e.status)}</span>
                                </div>
                                <span class="timeline-timestamp">${escapeHtml(time)}</span>
                            </div>
                            <div class="timeline-task">${escapeHtml(e.active_task)}</div>
                            
                            ${(e.decisions_made?.length || e.learnings?.length || e.files_affected?.length) ? `
                                <div class="timeline-details">
                                    ${(e.decisions_made && e.decisions_made.length) ? `
                                        <div class="detail-row">
                                            <span class="detail-label">🏛 Decided:</span>
                                            <span class="detail-content">${e.decisions_made.map(escapeHtml).join('; ')}</span>
                                        </div>
                                    ` : ''}
                                    ${(e.learnings && e.learnings.length) ? `
                                        <div class="detail-row">
                                            <span class="detail-label">💡 Learned:</span>
                                            <span class="detail-content">${e.learnings.map(escapeHtml).join('; ')}</span>
                                        </div>
                                    ` : ''}
                                    ${(e.files_affected && e.files_affected.length) ? `
                                        <div class="detail-row">
                                            <span class="detail-label">📁 Files:</span>
                                            <span class="detail-content">${e.files_affected.map(f => `<code>${escapeHtml(f)}</code>`).join(', ')}</span>
                                        </div>
                                    ` : ''}
                                </div>
                            ` : ''}
                        </div>
                    `;
                }).join('');
            }
        }

        async function handleLogSubmit(e) {
            e.preventDefault();
            const agentId = document.getElementById('agentId').value;
            const status = document.getElementById('taskStatus').value;
            const task = document.getElementById('taskInput').value.trim();
            const decision = document.getElementById('decisionInput').value.trim();
            const learning = document.getElementById('learningInput').value.trim();
            const files = document.getElementById('filesInput').value.trim();

            const payload = {
                agent_id: agentId,
                status: status,
                active_task: task,
                decisions_made: decision ? [decision] : [],
                learnings: learning ? [learning] : [],
                files_affected: files ? files.split(',').map(f => f.trim()).filter(Boolean) : []
            };

            try {
                const res = await fetch('/api/log', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                if (!res.ok) throw new Error('Log dispatch failed');
                
                // Clear input fields
                document.getElementById('taskInput').value = '';
                document.getElementById('decisionInput').value = '';
                document.getElementById('learningInput').value = '';
                document.getElementById('filesInput').value = '';

                // Reload state immediately
                await loadState();
            } catch (err) {
                alert('Failed to record state: ' + err.message);
            }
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

        // Auto-refresh poll every 2.5s for real-time multi-agent responsiveness
        loadState();
        setInterval(loadState, 2500);
    </script>
</body>
</html>
"""


class UnitumRequestHandler(http.server.BaseHTTPRequestHandler):
    """Custom HTTP handler serving dashboard and REST endpoints."""

    def __init__(self, *args, db: Optional[DatabaseManager] = None, **kwargs):
        self.db = db or DatabaseManager()
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(HTML_DASHBOARD.encode("utf-8"))

        elif path == "/api/state":
            entries = self.db.get_entries(limit=50)
            data = {
                "project_name": self.db.load_config().get("current_project", "default"),
                "entries": [e.model_dump() for e in entries],
            }
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif path == "/api/context":
            entries = self.db.get_entries(limit=30)
            formatter = ContextFormatter(entries)
            md_text = formatter.to_markdown()
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(md_text.encode("utf-8"))

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/log":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            try:
                data = json.loads(body.decode("utf-8"))
                entry = StateEntry(
                    agent_id=data.get("agent_id", "human-dev"),
                    status=data.get("status", "in_progress"),
                    active_task=data.get("active_task", "Updated state from web visualizer"),
                    decisions_made=data.get("decisions_made", []),
                    learnings=data.get("learnings", []),
                    files_affected=data.get("files_affected", []),
                    project_name=data.get("project_name", self.db.load_config().get("current_project", "default")),
                )
                self.db.add_entry(entry)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok", "entry_id": entry.entry_id}).encode("utf-8"))
            except Exception as e:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args) -> None:
        # Suppress noisy standard request logging to keep console clean
        return


def serve_dashboard(port: int = 8765, open_browser: bool = False, db: Optional[DatabaseManager] = None) -> None:
    """Starts the Web Visualizer HTTP server on localhost."""
    db_instance = db or DatabaseManager()
    
    # Factory to inject DB into handler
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
