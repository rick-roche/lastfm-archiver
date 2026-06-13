from lastfm_archiver.normalize import normalize_scrobble, normalize_text, scrobble_id


def test_normalize_text():
    assert normalize_text("  Black   Sands ") == "black sands"


def test_normalize_scrobble_and_id_stable():
    raw = {
        "artist": {"#text": "Bonobo", "mbid": ""},
        "album": {"#text": "Black Sands", "mbid": ""},
        "name": "Kiara",
        "mbid": "",
        "url": "https://example.test",
        "date": {"uts": "1718294400"},
        "loved": "1",
    }

    record = normalize_scrobble("rickdisco", raw)

    assert record is not None
    assert record["artist_name_normalized"] == "bonobo"
    assert record["scrobble_id"] == scrobble_id("rickdisco", record)


def test_now_playing_skipped():
    assert normalize_scrobble("rickdisco", {"@attr": {"nowplaying": "true"}}) is None
