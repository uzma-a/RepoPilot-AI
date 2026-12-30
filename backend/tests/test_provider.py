import httpx
import pytest

from app.core.config import get_settings
from app.llm import provider


def test_retries_then_names_the_network_error(monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        raise httpx.ConnectTimeout("handshake timed out")

    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    monkeypatch.setattr(provider.httpx, "post", fail)
    monkeypatch.setattr(provider.time, "sleep", lambda s: None)
    with pytest.raises(provider.LLMError, match="ConnectTimeout"):
        provider.generate_json("s", "p", {})
    assert len(calls) == provider.ATTEMPTS
