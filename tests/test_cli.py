from lastfm_archiver.cli import main


def test_status_cli(tmp_path, monkeypatch):
    monkeypatch.setenv("LASTFM_USERNAME", "rickdisco")
    monkeypatch.setenv("ARCHIVE_ROOT", str(tmp_path))

    assert main(["status"]) == 0
