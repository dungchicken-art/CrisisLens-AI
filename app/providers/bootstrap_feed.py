from __future__ import annotations

import json
from pathlib import Path


class BootstrapProvider:
    name = "bootstrap"

    def __init__(self, data_path: Path) -> None:
        self.data_path = Path(data_path)

    def fetch(self) -> list[dict]:
        with self.data_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return payload["articles"]

