"""
Remote synchronization adapter for Unitum-AI.
Enables distributed multi-agent workflows and tester collaboration via HTTP/REST/Supabase endpoints.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple
import requests
from unitum.db import DatabaseManager, StateEntry


class SyncAdapter:
    """Handles pushing and pulling state entries to a remote Unitum relay or Supabase room."""

    def __init__(
        self,
        remote_url: str,
        api_key: Optional[str] = None,
        project_name: Optional[str] = None,
        timeout: float = 10.0,
    ):
        self.remote_url = remote_url.rstrip("/")
        self.api_key = api_key
        self.project_name = project_name or "default"
        self.timeout = timeout

    @property
    def headers(self) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Unitum-AI-CLI/0.1.0",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
            headers["apikey"] = self.api_key
        return headers

    def push(self, entries: List[StateEntry]) -> Dict[str, Any]:
        """Pushes a list of local state entries to the remote endpoint."""
        if not entries:
            return {"status": "ok", "pushed": 0}

        payload = {
            "project_name": self.project_name,
            "entries": [e.model_dump() for e in entries],
        }

        # Compatible with standard Unitum HTTP relay or Supabase REST endpoint
        url = f"{self.remote_url}/sync" if not self.remote_url.endswith("/sync") else self.remote_url
        response = requests.post(url, json=payload, headers=self.headers, timeout=self.timeout)
        response.raise_for_status()
        return response.json() if response.content else {"status": "ok", "pushed": len(entries)}

    def pull(self, limit: int = 50) -> List[StateEntry]:
        """Pulls recent state entries from the remote endpoint."""
        url = f"{self.remote_url}/sync" if not self.remote_url.endswith("/sync") else self.remote_url
        params = {"project_name": self.project_name, "limit": limit}
        response = requests.get(url, params=params, headers=self.headers, timeout=self.timeout)
        response.raise_for_status()

        data = response.json()
        entries_data = data.get("entries", []) if isinstance(data, dict) else data
        
        pulled_entries: List[StateEntry] = []
        for item in entries_data:
            try:
                pulled_entries.append(StateEntry(**item))
            except Exception:
                continue
        return pulled_entries

    def sync(self, db: DatabaseManager, mode: str = "both") -> Tuple[int, int]:
        """
        Executes synchronization against local DB.
        mode: 'push', 'pull', or 'both'
        Returns: (pushed_count, pulled_count)
        """
        pushed_count = 0
        pulled_count = 0

        if mode in ("pull", "both"):
            remote_entries = self.pull()
            for entry in remote_entries:
                db.add_entry(entry)
                pulled_count += 1

        if mode in ("push", "both"):
            local_entries = db.get_entries(limit=50, project_name=self.project_name)
            if local_entries:
                self.push(local_entries)
                pushed_count = len(local_entries)

        db.sync_mirrors(project_name=self.project_name)
        return pushed_count, pulled_count
