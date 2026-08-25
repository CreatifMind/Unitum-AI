"""
Privacy and secret sanitization engine for Unitum-AI.
Automatically scrubs sensitive API keys, bearer tokens, JWTs, and private keys
before storing to SQLite or syncing to remote peers.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Union

# Common high-entropy secret patterns
SECRET_PATTERNS = [
    # OpenAI & AI providers API keys
    (re.compile(r"sk-[a-zA-Z0-9_-]{20,}", re.IGNORECASE), "[REDACTED_API_KEY]"),
    (re.compile(r"sk-ant-[a-zA-Z0-9_-]{20,}", re.IGNORECASE), "[REDACTED_ANTHROPIC_KEY]"),
    # GitHub Tokens
    (re.compile(r"gh[pousr][_-][a-zA-Z0-9]{30,}", re.IGNORECASE), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"github_pat_[a-zA-Z0-9_]{30,}", re.IGNORECASE), "[REDACTED_GITHUB_PAT]"),
    # AWS Keys
    (re.compile(r"(?:AKIA|ABIA|ACCA|ASIA)[0-9A-Z]{16}", re.IGNORECASE), "[REDACTED_AWS_KEY]"),
    # JSON Web Tokens
    (re.compile(r"eyJ[a-zA-Z0-9_-]{10,}\.eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}", re.IGNORECASE), "[REDACTED_JWT]"),
    # Generic Bearer Tokens
    (re.compile(r"Bearer\s+[a-zA-Z0-9_\-\.]{20,}", re.IGNORECASE), "Bearer [REDACTED_TOKEN]"),
    # Private Key blocks
    (re.compile(r"-----BEGIN (?:RSA|OPENSSH|EC|PGP|DSA )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA|OPENSSH|EC|PGP|DSA )?PRIVATE KEY-----", re.IGNORECASE), "[REDACTED_PRIVATE_KEY]"),
    # Common password/secret env assignments in logs
    (re.compile(r"(api_key|apikey|password|secret_key|auth_token)\s*[:=]\s*['\"][^\s'\"]{6,}['\"]", re.IGNORECASE), r"\1='[REDACTED_SECRET]'"),
]


class SecretSanitizer:
    """Pipelines text and structured dicts through high-entropy secret redaction."""

    @classmethod
    def sanitize_text(cls, text: str) -> str:
        """Applies regex scrubbing rules to a plain text string."""
        if not text or not isinstance(text, str):
            return text

        sanitized = text
        for pattern, replacement in SECRET_PATTERNS:
            sanitized = pattern.sub(replacement, sanitized)
        return sanitized

    @classmethod
    def sanitize_object(cls, obj: Any) -> Any:
        """Recursively sanitizes strings inside lists, dicts, or Pydantic models."""
        if isinstance(obj, str):
            return cls.sanitize_text(obj)
        elif isinstance(obj, list):
            return [cls.sanitize_object(item) for item in obj]
        elif isinstance(obj, dict):
            return {k: cls.sanitize_object(v) for k, v in obj.items()}
        return obj


def sanitize(content: Union[str, Dict[str, Any], List[Any]]) -> Union[str, Dict[str, Any], List[Any]]:
    """Convenience helper to sanitize any text or data structure."""
    return SecretSanitizer.sanitize_object(content)
