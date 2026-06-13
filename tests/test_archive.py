import gzip
import json

from lastfm_archiver.archive import ArchiveWriter
from lastfm_archiver.db import connect, initialize


def test_write_api_page_and_jsonl(tmp_path):
    with connect(tmp_path / "db.sqlite") as conn:
        initialize(conn)
        writer = ArchiveWriter(tmp_path, "2026-06-13T10-00-00Z", "2026-06-13T10:00:00Z")
        path = writer.write_api_page(conn, "user.getInfo", {"user": "rickdisco"}, 1, {"user": {"name": "rickdisco"}}, 1)

    assert path.exists()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        assert json.load(handle)["user"]["name"] == "rickdisco"
