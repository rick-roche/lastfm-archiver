from lastfm_archiver.db import connect, initialize


def test_initialize_schema(tmp_path):
    with connect(tmp_path / "db.sqlite") as conn:
        initialize(conn)
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    assert "scrobbles" in tables
    assert "loved_tracks" in tables
    assert "sync_state" in tables
