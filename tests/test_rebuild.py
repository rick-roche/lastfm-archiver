import gzip
import json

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
