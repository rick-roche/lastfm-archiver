import gzip
import json
import sqlite3

from lastfm_archiver.commands import rebuild_db
from lastfm_archiver.config import Config
from lastfm_archiver.normalize import normalize_scrobble


def test_rebuild_from_jsonl(tmp_path):
    raw = {"artist": {"#text": "Bonobo"}, "album": {"#text": "Black Sands"}, "name": "Kiara", "date": {"uts": "1718294400"}}
    record = normalize_scrobble("rickdisco", raw)
    path = tmp_path / "raw" / "jsonl" / "dataset=scrobbles" / "year=2024" / "month=06"
    path.mkdir(parents=True)
    with gzip.open(path / "scrobbles-test.jsonl.gz", "wt", encoding="utf-8") as handle:
        handle.write(json.dumps({"dataset": "scrobbles", "fetched_at_utc": "2024-06-13T10:00:00Z", "record": record, "raw": raw}) + "\n")
    config = Config("rickdisco", "", tmp_path, tmp_path / "db" / "lastfm.sqlite")

    assert rebuild_db(config) == 0
    assert (tmp_path / "db" / "lastfm.rebuild.sqlite").exists()


def test_rebuild_loved_tracks_replays_snapshots(tmp_path):
    first = tmp_path / "raw" / "jsonl" / "dataset=loved_tracks" / "year=2024" / "month=06"
    first.mkdir(parents=True)
    with gzip.open(first / "loved_tracks-first.jsonl.gz", "wt", encoding="utf-8") as handle:
        handle.write(_envelope("loved_tracks", "2024-06-13T10:00:00Z", {"artist": {"#text": "A"}, "name": "One"}))
        handle.write(_envelope("loved_tracks", "2024-06-13T10:00:00Z", {"artist": {"#text": "A"}, "name": "Two"}))
        handle.write(_envelope("loved_tracks", "2024-06-14T10:00:00Z", {"artist": {"#text": "A"}, "name": "One"}))
    config = Config("rickdisco", "", tmp_path, tmp_path / "db" / "lastfm.sqlite")

    assert rebuild_db(config) == 0

    with sqlite3.connect(tmp_path / "db" / "lastfm.rebuild.sqlite") as conn:
        current = conn.execute("SELECT track_name FROM loved_tracks WHERE is_current = 1").fetchall()
    assert current == [("One",)]


def test_rebuild_falls_back_to_raw_api_pages(tmp_path):
    scrobble_page = tmp_path / "raw" / "api-pages" / "endpoint=user.getRecentTracks" / "year=2024" / "month=06" / "run=2024-06-13T10-00-00Z"
    loved_page = tmp_path / "raw" / "api-pages" / "endpoint=user.getLovedTracks" / "year=2024" / "month=06" / "run=2024-06-13T10-00-00Z"
    profile_page = tmp_path / "raw" / "api-pages" / "endpoint=user.getInfo" / "year=2024" / "month=06" / "run=2024-06-13T10-00-00Z"
    scrobble_page.mkdir(parents=True)
    loved_page.mkdir(parents=True)
    profile_page.mkdir(parents=True)
    _write_gzip_json(scrobble_page / "page-000001.json.gz", {"recenttracks": {"track": [{"artist": {"#text": "Bonobo"}, "album": {"#text": "Black Sands"}, "name": "Kiara", "date": {"uts": "1718294400"}}]}})
    _write_gzip_json(loved_page / "page-000001.json.gz", {"lovedtracks": {"track": [{"artist": {"#text": "Bonobo"}, "name": "Kiara"}]}})
    _write_gzip_json(profile_page / "page-000001.json.gz", {"user": {"name": "rickdisco", "playcount": "1"}})
    config = Config("rickdisco", "", tmp_path, tmp_path / "db" / "lastfm.sqlite")

    assert rebuild_db(config) == 0

    with sqlite3.connect(tmp_path / "db" / "lastfm.rebuild.sqlite") as conn:
        assert conn.execute("SELECT COUNT(*) FROM scrobbles").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM loved_tracks WHERE is_current = 1").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM profile_snapshots").fetchone()[0] == 1


def _envelope(dataset: str, fetched_at: str, raw: dict) -> str:
    return json.dumps({"dataset": dataset, "fetched_at_utc": fetched_at, "raw": raw}) + "\n"


def _write_gzip_json(path, data):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(data, handle)
