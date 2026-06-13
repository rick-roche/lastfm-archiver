from __future__ import annotations

import random
import time
from typing import Any, Iterator

import requests


class LastFmClient:
    base_url = "https://ws.audioscrobbler.com/2.0/"

    def __init__(self, api_key: str, timeout: float, retry_count: int, rate_limit_rps: float):
        self.api_key = api_key
        self.timeout = timeout
        self.retry_count = retry_count
        self.min_interval = 1.0 / rate_limit_rps if rate_limit_rps > 0 else 0.0
        self._last_request_at = 0.0

    def call(self, method: str, **params: Any) -> dict[str, Any]:
        request_params = {"method": method, "api_key": self.api_key, "format": "json", **params}
        safe_params = {k: v for k, v in request_params.items() if k != "api_key"}
        last_error: Exception | None = None
        for attempt in range(self.retry_count + 1):
            self._rate_limit()
            try:
                response = requests.get(self.base_url, params=request_params, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                if data.get("error") in {8, 11, 16, 29} and attempt < self.retry_count:
                    self._sleep(attempt)
                    continue
                return data
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                if attempt >= self.retry_count:
                    break
                self._sleep(attempt)
        raise RuntimeError(f"Last.fm request failed for {method} with params {safe_params}: {last_error}")

    def get_info(self, user: str) -> dict[str, Any]:
        return self.call("user.getInfo", user=user)

    def iter_recent_tracks(self, user: str, limit: int, from_uts: int | None = None, start_page: int = 1) -> Iterator[tuple[int, dict[str, Any], dict[str, Any], list[dict[str, Any]]]]:
        yield from self._iter_paged("user.getRecentTracks", "recenttracks", "track", start_page=start_page, user=user, limit=limit, extended=1, from_=from_uts)

    def iter_loved_tracks(self, user: str, limit: int) -> Iterator[tuple[int, dict[str, Any], dict[str, Any], list[dict[str, Any]]]]:
        yield from self._iter_paged("user.getLovedTracks", "lovedtracks", "track", user=user, limit=limit)

    def _iter_paged(self, method: str, root_key: str, item_key: str, start_page: int = 1, **params: Any) -> Iterator[tuple[int, dict[str, Any], dict[str, Any], list[dict[str, Any]]]]:
        page = start_page
        clean_params = {("from" if k == "from_" else k): v for k, v in params.items() if v is not None}
        while True:
            response = self.call(method, **clean_params, page=page)
            root = response.get(root_key, {})
            attrs = root.get("@attr", {})
            items = root.get(item_key, [])
            if isinstance(items, dict):
                items = [items]
            yield page, {**clean_params, "page": page}, response, items
            total_pages = int(attrs.get("totalPages") or page)
            if page >= total_pages:
                break
            page += 1

    def _rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request_at = time.monotonic()

    def _sleep(self, attempt: int) -> None:
        time.sleep(min(60.0, (2**attempt) + random.uniform(0, 0.5)))
