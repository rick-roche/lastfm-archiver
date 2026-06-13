from __future__ import annotations

import gzip
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .util import canonical_json, sha256_bytes, sha256_text


class ArchiveWriter:
    def __init__(self, archive_root: Path, run_id: str, fetched_at_utc: str):
        self.archive_root = archive_root
        self.run_id = run_id
        self.fetched_at_utc = fetched_at_utc
        self.year = fetched_at_utc[:4]
        self.month = fetched_at_utc[5:7]

    def write_api_page(
        self,
        conn: sqlite3.Connection,
        endpoint: str,
        params: dict[str, Any],
        page: int,
        response: dict[str, Any],
        item_count: int | None = None,
        http_status: int | None = 200,
    ) -> Path:
        directory = self.archive_root / "raw" / "api-pages" / f"endpoint={endpoint}" / f"year={self.year}" / f"month={self.month}" / f"run={self.run_id}"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"page-{page:06d}.json.gz"
        payload = json.dumps(response, ensure_ascii=False, indent=2).encode("utf-8")
        with gzip.open(path, "wb") as handle:
            handle.write(payload)
        digest = sha256_bytes(payload)
        lastfm_error_code = response.get("error") if isinstance(response.get("error"), int) else None
        conn.execute(
            """
            INSERT INTO api_responses (api_response_id, endpoint, params_json, fetched_at_utc, http_status,
              lastfm_error_code, lastfm_error_message, raw_file_path, raw_sha256, item_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sha256_text(f"{endpoint}|{canonical_json(params)}|{path}"), endpoint, canonical_json(params), self.fetched_at_utc,
                http_status, lastfm_error_code, response.get("message"), str(path), digest, item_count,
            ),
        )
        return path

    def write_jsonl(self, dataset: str, records: Iterable[dict[str, Any]], source: dict[str, Any]) -> Path | None:
        records = list(records)
        if not records:
            return None
        directory = self.archive_root / "raw" / "jsonl" / f"dataset={dataset}" / f"year={self.year}" / f"month={self.month}"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{dataset}-{self.run_id}.jsonl.gz"
        with gzip.open(path, "at", encoding="utf-8") as handle:
            for record in records:
                envelope = {
                    "schema_version": 1,
                    "dataset": dataset,
                    "fetched_at_utc": self.fetched_at_utc,
                    "source": source,
                    "record": {k: v for k, v in record.items() if k not in {"raw_json"}},
                    "raw": json.loads(record["raw_json"]),
                }
                handle.write(json.dumps(envelope, ensure_ascii=False, sort_keys=True) + "\n")
        return path
