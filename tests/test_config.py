from lastfm_archiver.config import load_config


def test_load_config_defaults(monkeypatch, tmp_path):
    monkeypatch.setenv("LASTFM_USERNAME", "rickdisco")
    monkeypatch.setenv("LASTFM_API_KEY", "key")
    monkeypatch.setenv("ARCHIVE_ROOT", str(tmp_path))

    config = load_config()

    assert config.username == "rickdisco"
    assert config.page_limit == 200
    assert config.sqlite_path == tmp_path / "db" / "lastfm.sqlite"
