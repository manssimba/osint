from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import ClassVar

from app.models import Source

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)


class SourceError(Exception):
    """Raised by plugins for expected fetch failures (bad channel, HTTP errors)."""


@dataclass
class RawItem:
    external_id: str
    original_text: str
    url: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    media: list = field(default_factory=list)


class SourcePlugin(ABC):
    type: ClassVar[str]

    @abstractmethod
    async def fetch_new(self, source: Source) -> list[RawItem]:
        """Fetch the latest items for a source, newest last.

        Implementations may read/write ``source.meta`` for per-source state
        (e.g. last seen message id); the worker persists it after a successful
        poll. Deduplication happens at insert time via the
        (source_id, external_id) unique constraint, so returning already-seen
        items is harmless.
        """
