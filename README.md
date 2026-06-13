# Last.fm Archiver

Personal Last.fm archiver for preserving raw Last.fm API responses and maintaining a queryable SQLite mirror.

## Development

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Commands

```bash
lastfm-archiver backfill
lastfm-archiver sync
lastfm-archiver rebuild-db
lastfm-archiver backup-db
lastfm-archiver status
```

## Configuration

Create a private env file on the NAS, for example `/volume1/Music/Data/Last.fm/config/lastfm-archiver.env`:

```bash
LASTFM_USERNAME=replace_me
LASTFM_API_KEY=replace_me
ARCHIVE_ROOT=/volume1/Music/Data/Last.fm
SQLITE_PATH=/volume1/Music/Data/Last.fm/db/lastfm.sqlite
```

Then run commands with `--env-file` or source the file before execution.
