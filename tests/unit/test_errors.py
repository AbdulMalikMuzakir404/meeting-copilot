import pytest

from engine.errors import classify


class AuthenticationError(Exception): ...
class RateLimitError(Exception): ...
class APIConnectionError(Exception): ...
class NotFoundError(Exception): ...


@pytest.mark.parametrize("exc, code", [
    (AuthenticationError("Error code: 401 - invalid x-api-key"), "auth"),
    (RuntimeError("Your credit balance is too low to access the Anthropic API"), "billing"),
    (RuntimeError("Error code: 429 - insufficient_quota: You exceeded your current quota"), "billing"),
    (RateLimitError("Error code: 429 - rate_limit_error"), "rate_limit"),
    (APIConnectionError("Connection error."), "network"),
    (TimeoutError("Claude Code did not respond in 120 s"), "timeout"),
    (RuntimeError("Claude Code failed: Not logged in · Please run /login"), "not_logged_in"),
    (RuntimeError("Claude Code is not installed or not found."), "not_installed"),
    (NotFoundError("Error code: 404 - model: claude-opus-9 not_found_error"), "model"),
    (RuntimeError("No knowledge files. Add files or folders in Settings → Knowledge."), "no_knowledge"),
    (RuntimeError("something odd"), "unknown"),
])
def test_classify(exc, code):
    assert classify(exc) == code
