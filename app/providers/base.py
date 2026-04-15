from __future__ import annotations

from typing import Protocol


class NewsProvider(Protocol):
    name: str

    def fetch(self) -> list[dict]:
        ...

