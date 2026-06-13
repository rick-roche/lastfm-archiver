from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    username: str
    api_key: str
    archive_root: Path
    sqlite_path: Path
    page_limit: int = 200
    sync_overlap_hours: int = 48
    rate_limit_rps: float = 1.0
    request_timeout_seconds: float = 30.0
    retry_count: int = 5
    log_level: str = "INFO"

    @property
    def raw_root(self) -> Path:
        return self.archive_root / "raw"

    @property
    def logs_root(self) -> Path:
        return self.archive_root / "logs"

    @property
    def backups_root(self) -> Path:
        return self.sqlite_path.parent / "lastfm.sqlite.backups"


def load_config(env_file: str | None = None, require_api_key: bool = True) -> Config:
    if env_file:
        load_dotenv(env_file)

    username = _required("LASTFM_USERNAME")
    api_key = os.getenv("LASTFM_API_KEY", "")
    if require_api_key and not api_key:
        raise ValueError("LASTFM_API_KEY is required")

    archive_root = Path(_required("ARCHIVE_ROOT"))
    sqlite_path = Path(os.getenv("SQLITE_PATH", str(archive_root / "db" / "lastfm.sqlite")))

    return Config(
        username=username,
        api_key=api_key,
        archive_root=archive_root,
        sqlite_path=sqlite_path,
        page_limit=int(os.getenv("LASTFM_PAGE_LIMIT", "200")),
        sync_overlap_hours=int(os.getenv("LASTFM_SYNC_OVERLAP_HOURS", "48")),
        rate_limit_rps=float(os.getenv("LASTFM_RATE_LIMIT_REQUESTS_PER_SECOND", "1")),
        request_timeout_seconds=float(os.getenv("LASTFM_REQUEST_TIMEOUT_SECONDS", "30")),
        retry_count=int(os.getenv("LASTFM_RETRY_COUNT", "5")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )


def ensure_directories(config: Config) -> None:
    for path in (
        config.archive_root / "raw" / "api-pages",
        config.archive_root / "raw" / "jsonl",
        config.sqlite_path.parent,
        config.backups_root,
        config.archive_root / "exports" / "csv",
        config.archive_root / "exports" / "parquet",
        config.logs_root,
    ):
        path.mkdir(parents=True, exist_ok=True)


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is required")
    return value
