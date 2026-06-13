# AGENTS.md — lastfm-archiver

Plain Python CLI tool that archives Last.fm listening history as immutable raw files and a queryable SQLite mirror.

## Setup

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

Requires Python >= 3.9. System Python on macOS 12+ (3.9.6) works.

## Test

```bash
pytest
```

10 tests, no special flags. No integration or network test dependencies.

## CLI

Entry point: `lastfm_archiver.cli:main`, registered as `lastfm-archiver`.

Commands:

| Command | Needs API key |
|---|---|
| `lastfm-archiver backfill` | yes |
| `lastfm-archiver sync` | yes |
| `lastfm-archiver status` | no |
| `lastfm-archiver backup-db` | no |
| `lastfm-archiver rebuild-db` | no |

All accept `--env-file PATH`.

## Configuration

Env vars loaded via `python-dotenv`. `--env-file` loads before reading env.

Required: `LASTFM_USERNAME`, `ARCHIVE_ROOT`
Optional override: `SQLITE_PATH` (defaults to `$ARCHIVE_ROOT/db/lastfm.sqlite`)

Notable defaults in `config.py`:

| Var | Default |
|---|---|
| `LASTFM_PAGE_LIMIT` | 200 |
| `LASTFM_SYNC_OVERLAP_HOURS` | 48 |
| `LASTFM_RATE_LIMIT_REQUESTS_PER_SECOND` | 1 |
| `LASTFM_REQUEST_TIMEOUT_SECONDS` | 30 |
| `LASTFM_RETRY_COUNT` | 5 |

NAS dot-paths must be quoted: `"/volume1/Music/Data/Last.fm/"`

## Architecture

- **src-layout** under `src/lastfm_archiver/`
- Schema exported via `importlib.resources.files` from `schema.sql` (package data configured in `pyproject.toml`)
- Pure synchronous `requests`, no asyncio
- No ORM — raw `sqlite3` with `Row` factory and `PRAGMA foreign_keys = ON`

### Data flow (backfill / sync)

```
Last.fm API  →  raw gzip pages  →  JSONL archive  →  SQLite upsert
```

### Key modules

| Module | Responsibility |
|---|---|
| `lastfm.py` | `LastFmClient` — pagination, retries, rate limiting (1 req/s default), exponential backoff + jitter |
| `archive.py` | `ArchiveWriter` — writes `.json.gz` per page, `.jsonl.gz` per dataset, records in `api_responses` table |
| `normalize.py` | Extracts/cleans fields, generates stable SHA-256 IDs, skips currently-playing tracks |
| `writers.py` | Upserts scrobbles, refreshes loved tracks as current-state mirror, inserts profile snapshots |
| `runs.py` | Tracks execution in `sync_runs` table, manages `sync_state` watermarks |
| `commands.py` | Orchestrates commands; commits only on success, rolls back on failure |

### Scrobble dedup

Stable ID = `SHA-256("user|uts|artist_mbid-or-normalized|track_mbid-or-normalized|album_mbid-or-normalized")`.

Upsert preserves `first_seen_at_utc`, updates `last_seen_at_utc`. Running twice is safe.

### Loved tracks

Last.fm loved tracks are a **current-state mirror**, not an audit log. Each refresh:
- Upserts current loved tracks with `is_current=1`
- Marks tracks no longer in the response as `is_current=0`

### Currently-playing tracks

Skipped silently by `normalize_scrobble` when `@attr.nowplaying == "true"`.

## Paths under ARCHIVE_ROOT

```
raw/api-pages/endpoint=user.getRecentTracks/year=YYYY/month=MM/run=TS/page-NNNNNN.json.gz
raw/jsonl/dataset=scrobbles/year=YYYY/month=MM/scrobbles-TS.jsonl.gz
db/lastfm.sqlite
db/lastfm.sqlite.backups/lastfm-YYYYMMDDTHHMMSSZ.sqlite
db/lastfm.rebuild.sqlite      (created by rebuild-db, not auto-promoted)
logs/lastfm-archiver.log
```

## rebuild-db

Reads JSONL files only (not raw API pages). Builds into `lastfm.rebuild.sqlite` alongside the live DB. Does **not** contact Last.fm.

## backup-db

Uses `sqlite3.Connection.backup()` (online backup API), not a file copy.

## Status output

Prints to stdout. Reports raw archive size by walking directory tree.

## Not present (yet)

- No lint, typecheck, or formatter config
- No CI
- No Makefile
- No pre-commit
- No pyproject.toml pytest config (uses defaults)
- No test fixtures directory
