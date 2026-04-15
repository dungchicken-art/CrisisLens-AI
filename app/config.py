from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"


@dataclass(frozen=True)
class Settings:
    project_name: str = "CrisisLens AI"
    db_path: Path = Path(os.getenv("CRISISLENS_DB_PATH", DEFAULT_DATA_DIR / "crisislens.db"))
    bootstrap_on_start: bool = os.getenv("CRISISLENS_BOOTSTRAP_ON_START", "true").lower() == "true"
    default_query: str = os.getenv(
        "CRISISLENS_DEFAULT_QUERY",
        "Iran OR Strait of Hormuz OR Bushehr OR cyber OR maritime",
    )
    data_dir: Path = DEFAULT_DATA_DIR
    bootstrap_data_path: Path = APP_DIR / "data" / "bootstrap_articles.json"


settings = Settings()

