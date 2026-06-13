import pytest

from lastfm_archiver import commands
from lastfm_archiver.config import Config
from lastfm_archiver.db import connect, initialize
from lastfm_archiver.runs import get_state, set_state


def test_backfill_resumes_from_saved_page(tmp_path, monkeypatch):
    config = Config("rickdisco", "key", tmp_path, tmp_path / "db" / "lastfm.sqlite")
    with connect(config.sqlite_path) as conn:
        initialize(conn)
        set_state(conn, "historical_backfill_next_page", "3")
        conn.commit()
    client = FakeClient()
    monkeypatch.setattr(commands, "build_client", lambda _: client)

    assert commands.backfill(config) == 0

    assert client.recent_start_page == 3
    with connect(config.sqlite_path) as conn:
        assert get_state(conn, "historical_backfill_completed") == "true"
        assert get_state(conn, "historical_backfill_next_page") == "1"


def test_sync_does_not_advance_state_after_failure(tmp_path, monkeypatch):
    config = Config("rickdisco", "key", tmp_path, tmp_path / "db" / "lastfm.sqlite")
    monkeypatch.setattr(commands, "build_client", lambda _: FailingClient())

    with pytest.raises(RuntimeError):
        commands.sync(config)

    with connect(config.sqlite_path) as conn:
        assert get_state(conn, "last_successful_sync_at_utc") is None
        run = conn.execute("SELECT status, error_message FROM sync_runs ORDER BY started_at_utc DESC LIMIT 1").fetchone()
        assert run["status"] == "failed"
        assert "boom" in run["error_message"]


class FakeClient:
    recent_start_page = None

    def get_info(self, user):
        return {"user": {"name": user, "playcount": "1"}}

    def iter_recent_tracks(self, user, limit, from_uts=None, start_page=1):
        self.recent_start_page = start_page
        yield start_page, {"user": user, "limit": limit, "page": start_page}, {"recenttracks": {"track": []}}, []

    def iter_loved_tracks(self, user, limit):
        return iter(())


class FailingClient(FakeClient):
    def iter_recent_tracks(self, user, limit, from_uts=None, start_page=1):
        raise RuntimeError("boom")
