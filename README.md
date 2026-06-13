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
lastfm-archiver --env-file /volume1/Music/Data/Last.fm/config/lastfm-archiver.env backfill
lastfm-archiver --env-file /volume1/Music/Data/Last.fm/config/lastfm-archiver.env sync
lastfm-archiver --env-file /volume1/Music/Data/Last.fm/config/lastfm-archiver.env rebuild-db
lastfm-archiver --env-file /volume1/Music/Data/Last.fm/config/lastfm-archiver.env backup-db
lastfm-archiver --env-file /volume1/Music/Data/Last.fm/config/lastfm-archiver.env status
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

## Operational Notes

`backfill` stores progress in `sync_state.historical_backfill_next_page` after each completed scrobble page. If interrupted, the next `backfill` resumes from the last completed page so the boundary overlaps; completed pages are safe to overlap because SQLite upserts scrobbles by stable ID.

`rebuild-db` creates `db/lastfm.rebuild.sqlite` and does not promote it over the live database. It prefers JSONL files and falls back to raw API page archives when JSONL is unavailable.

Suggested Synology DSM scheduled task:

```bash
cd "/volume1/Music/Data/Last.fm/app"
. .venv/bin/activate
lastfm-archiver --env-file "/volume1/Music/Data/Last.fm/config/lastfm-archiver.env" sync >> "/volume1/Music/Data/Last.fm/logs/scheduler.log" 2>&1
```
