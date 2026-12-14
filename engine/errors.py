"""Turn any failure into a stable error code the app can explain in plain words (and in two languages).
Works on exception class names and messages, so it needs no SDK imports."""

AUTH, BILLING, RATE_LIMIT, NETWORK, TIMEOUT = "auth", "billing", "rate_limit", "network", "timeout"
NOT_LOGGED_IN, NOT_INSTALLED, MODEL, PERMISSION, NO_KNOWLEDGE, UNKNOWN = (
    "not_logged_in", "not_installed", "model", "permission", "no_knowledge", "unknown")
KNOWLEDGE_TOO_LARGE = "knowledge_too_large"

# (code, class names, message fragments) — checked in order; the first match wins
RULES = [
    (KNOWLEDGE_TOO_LARGE, (), ("knowledge is too large",)),
    (NOT_LOGGED_IN, (), ("not logged in", "please run /login", "/login")),
    (NOT_INSTALLED, (), ("is not installed", "not found. install", "claude code is not installed")),
    (BILLING, (), ("credit balance", "insufficient_quota", "billing", "exceeded your current quota", "payment")),
    (AUTH, ("AuthenticationError", "PermissionDeniedError"), ("invalid x-api-key", "invalid api key", "incorrect api key",
                                                              "authentication", "401", "api key")),
    (RATE_LIMIT, ("RateLimitError",), ("rate limit", "rate_limit", "429", "overloaded")),
    (TIMEOUT, ("APITimeoutError", "TimeoutError", "TimeoutExpired"), ("timed out", "timeout", "did not respond")),
    (NETWORK, ("APIConnectionError", "ConnectionError", "ConnectError"), ("connection", "network", "name resolution",
                                                                           "nodename nor servname", "unreachable")),
    (MODEL, ("NotFoundError",), ("model not found", "not_found_error", "does not exist", "unknown model", "invalid model")),
    (PERMISSION, (), ("input monitoring", "screen & system audio", "screen recording", "declined tccs")),
    (NO_KNOWLEDGE, (), ("no knowledge", "knowledge not loaded")),
]


def classify(exc_or_text):
    """-> one of the codes above."""
    name = type(exc_or_text).__name__ if isinstance(exc_or_text, BaseException) else ""
    text = str(exc_or_text).lower()
    for code, names, fragments in RULES:
        if name in names or any(f in text for f in fragments):
            return code
    return UNKNOWN
