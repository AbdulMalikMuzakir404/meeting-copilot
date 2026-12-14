"""What every AI provider looks like."""
from dataclasses import dataclass, field
from typing import Callable, Protocol


class Cancelled(Exception):
    """Raised from on_delta to stop a streaming answer (the user asked something new)."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float | None = None  # None when unknown or covered by a subscription
    extra: dict = field(default_factory=dict)


Image = tuple[bytes, str]  # (data, media_type)


class Provider(Protocol):
    def ask(self, system: str, user: str, images: list[Image] | None = None,
            on_delta: Callable[[str], None] | None = None, max_tokens: int = 16000,
            advise: bool = False) -> tuple[str, Usage]:
        """advise: may consult a stronger advisor model first (providers without one ignore it)."""
        ...
