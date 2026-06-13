from lastfm_archiver.db import connect, initialize
from lastfm_archiver.normalize import normalize_loved_track, normalize_scrobble
from lastfm_archiver.writers import refresh_loved_tracks, upsert_scrobbles


def test_scrobble_upsert_preserves_first_seen(tmp_path):
    raw = {"artist": {"#text": "Bonobo"}, "album": {"#text": "Black Sands"}, "name": "Kiara", "date": {"uts": "1718294400"}}
    record = normalize_scrobble("rickdisco", raw)
    with connect(tmp_path / "db.sqlite") as conn:
        initialize(conn)
        assert upsert_scrobbles(conn, [record], "2024-01-01T00:00:00Z") == (1, 0)
        assert upsert_scrobbles(conn, [record], "2024-01-02T00:00:00Z") == (0, 1)
        row = conn.execute("SELECT first_seen_at_utc, last_seen_at_utc, COUNT(*) AS count FROM scrobbles").fetchone()

    assert row["count"] == 1
    assert row["first_seen_at_utc"] == "2024-01-01T00:00:00Z"
    assert row["last_seen_at_utc"] == "2024-01-02T00:00:00Z"


def test_loved_tracks_missing_marked_not_current(tmp_path):
    one = normalize_loved_track("rickdisco", {"artist": {"#text": "A"}, "name": "One"})
    two = normalize_loved_track("rickdisco", {"artist": {"#text": "A"}, "name": "Two"})
    with connect(tmp_path / "db.sqlite") as conn:
        initialize(conn)
        refresh_loved_tracks(conn, "rickdisco", [one, two], "2024-01-01T00:00:00Z")
        refresh_loved_tracks(conn, "rickdisco", [one], "2024-01-02T00:00:00Z")
        current = conn.execute("SELECT COUNT(*) AS count FROM loved_tracks WHERE is_current = 1").fetchone()["count"]

    assert current == 1
