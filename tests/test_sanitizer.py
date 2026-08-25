from unitum.sanitizer import sanitize, SecretSanitizer


def test_sanitize_openai_key():
    raw = "Found API key sk-proj-1234567890abcdef1234567890 in config"
    cleaned = sanitize(raw)
    assert "sk-proj" not in cleaned
    assert "[REDACTED_API_KEY]" in cleaned


def test_sanitize_github_token():
    raw = "Deploying with token ghp_123456789012345678901234567890123456"
    cleaned = sanitize(raw)
    assert "ghp_" not in cleaned
    assert "[REDACTED_GITHUB_TOKEN]" in cleaned


def test_sanitize_jwt():
    raw = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    cleaned = sanitize(raw)
    assert "eyJhbGci" not in cleaned
    assert "[REDACTED_JWT]" in cleaned


def test_sanitize_nested_dict():
    data = {
        "task": "Test secret scrubbing",
        "decisions": ["Used key sk-abc12345678901234567890 for auth"],
        "metadata": {"nested_key": "Bearer eyJ1234567890.eyJ1234567890.1234567890"}
    }
    cleaned = sanitize(data)
    assert "[REDACTED_API_KEY]" in cleaned["decisions"][0]
    assert "[REDACTED_JWT]" in cleaned["metadata"]["nested_key"]
