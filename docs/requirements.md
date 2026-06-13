# Last.fm Personal Archiver Requirements

## 1. Overview

Build a personal Last.fm archiver for the Last.fm user:

```text
rickdisco
```

The archiver will keep an independent, local copy of Last.fm listening data on a Synology NAS.

The archive root will be:

```text
/volume1/Music/Data/Last.fm/
```

The system has two core responsibilities:

1. **Immutable backup archive**
   Raw Last.fm API data is saved to the NAS and never edited. This is the long-term “I can rebuild everything” backup.

2. **Queryable mirror**
   A local SQLite database is kept in sync with Last.fm and can be queried with SQL, Python, notebooks, and future AI tooling.

Parquet exports are optional and deferred. They may be added later for notebooks, DuckDB, pandas, or AI workflows, but they are not required for the MVP.

---

## 2. Goals

The system must:

* Preserve my Last.fm listening history independently of Last.fm.
* Keep an immutable raw archive of API data.
* Keep a queryable SQLite mirror in sync.
* Support a full historical backfill.
* Support scheduled incremental sync.
* Be safe to run repeatedly without creating duplicate scrobbles.
* Be able to rebuild SQLite from the raw archive.
* Run unattended on a Synology NAS.
* Be simple enough to maintain as a personal tool.

---

## 3. Non-goals

The MVP will not:

* Provide a web UI.
* Support multiple Last.fm users.
* Write data back to Last.fm.
* Scrobble music.
* Replace Last.fm as a public profile.
* Integrate Spotify, Discogs, or local music library data.
* Require Docker.
* Require Parquet.
* Run as a hosted service.

---

## 4. Confirmed decisions

| Decision           | Value                                      |
| ------------------ | ------------------------------------------ |
| Last.fm username   | `rickdisco`                                |
| NAS archive root   | `/volume1/Music/Data/Last.fm/`             |
| Deployment style   | Plain Python virtual environment           |
| Scheduler          | Synology DSM Task Scheduler                |
| Database           | SQLite                                     |
| Raw archive format | JSON / JSONL, gzip-compressed              |
| Parquet            | Deferred until needed                      |
| MVP data           | Scrobbles, loved tracks, profile snapshots |

---

## 5. High-level architecture

The system should be implemented as a Python command-line application.

Required commands:

```bash
lastfm-archiver backfill
lastfm-archiver sync
lastfm-archiver rebuild-db
lastfm-archiver backup-db
lastfm-archiver status
```

Optional future command:

```bash
lastfm-archiver export parquet
```

### 5.1 Components

| Component          | Responsibility                                                                  |
| ------------------ | ------------------------------------------------------------------------------- |
| Last.fm API client | Calls Last.fm API methods with pagination, retries, timeouts, and rate limiting |
| Raw archive writer | Writes immutable raw API responses and JSONL records                            |
| SQLite writer      | Normalizes API data into queryable relational tables                            |
| Sync state manager | Tracks watermarks, successful runs, backfill progress, and failures             |
| Rebuilder          | Rebuilds SQLite from the raw archive                                            |
| Exporter           | Optionally generates CSV or Parquet exports                                     |
| Scheduler          | Runs incremental sync using Synology Task Scheduler                             |

---

## 6. Storage layout

The archive root is:

```text
/volume1/Music/Data/Last.fm/
```

Recommended layout:

```text
/volume1/Music/Data/Last.fm/
  app/
    .venv/
    src/

  config/
    lastfm-archiver.env

  raw/
    api-pages/
      endpoint=user.getRecentTracks/
      endpoint=user.getLovedTracks/
      endpoint=user.getInfo/

    jsonl/
      dataset=scrobbles/
      dataset=loved_tracks/
      dataset=profile_snapshots/

  db/
    lastfm.sqlite
    lastfm.sqlite.backups/

  exports/
    csv/
    parquet/

  logs/
    lastfm-archiver.log
    scheduler.log
```

All scripts should quote this path because it contains a dot:

```bash
"/volume1/Music/Data/Last.fm/"
```

---

## 7. Data sources

### 7.1 MVP Last.fm API methods

The MVP will archive these methods:

| Method                 | Purpose                                    | Required |
| ---------------------- | ------------------------------------------ | -------- |
| `user.getRecentTracks` | Full scrobble history and incremental sync | Yes      |
| `user.getLovedTracks`  | Current loved tracks list                  | Yes      |
| `user.getInfo`         | Profile metadata and playcount snapshot    | Yes      |

### 7.2 Deferred API methods

These may be added later:

| Method                      | Purpose                       | Notes                           |
| --------------------------- | ----------------------------- | ------------------------------- |
| `user.getTopArtists`        | Last.fm top artist aggregates | Mostly derivable from scrobbles |
| `user.getTopAlbums`         | Last.fm top album aggregates  | Mostly derivable from scrobbles |
| `user.getTopTracks`         | Last.fm top track aggregates  | Mostly derivable from scrobbles |
| `user.getWeeklyChartList`   | Weekly chart periods          | Useful for Last.fm comparison   |
| `user.getWeeklyTrackChart`  | Weekly track charts           | Optional snapshot               |
| `user.getWeeklyArtistChart` | Weekly artist charts          | Optional snapshot               |
| `user.getWeeklyAlbumChart`  | Weekly album charts           | Optional snapshot               |
| `user.getPersonalTags`      | Personal tags                 | Optional                        |

Recommendation: do not archive top charts in the MVP. The scrobble history is the canonical dataset.

---

## 8. Configuration

Configuration should be stored in:

```text
/volume1/Music/Data/Last.fm/config/lastfm-archiver.env
```

Required values:

```bash
LASTFM_USERNAME=rickdisco
LASTFM_API_KEY=replace_me
ARCHIVE_ROOT=/volume1/Music/Data/Last.fm
SQLITE_PATH=/volume1/Music/Data/Last.fm/db/lastfm.sqlite
```

Recommended defaults:

```bash
LASTFM_PAGE_LIMIT=200
LASTFM_SYNC_OVERLAP_HOURS=48
LASTFM_RATE_LIMIT_REQUESTS_PER_SECOND=1
LASTFM_REQUEST_TIMEOUT_SECONDS=30
LASTFM_RETRY_COUNT=5
LOG_LEVEL=INFO
```

The Last.fm API key must not be committed to source control.

---

## 9. Raw archive requirements

The raw archive is the source of truth.

The application must never edit or delete existing files under:

```text
/volume1/Music/Data/Last.fm/raw/
```

Each run should create new timestamped files.

Duplicate data in the raw archive is acceptable. Deduplication belongs in SQLite, not in the immutable backup.

### 9.1 Raw API page archive

Every API page response should be saved before processing.

Example path:

```text
/volume1/Music/Data/Last.fm/raw/api-pages/endpoint=user.getRecentTracks/year=2026/month=06/run=2026-06-13T10-00-00Z/page-000001.json.gz
```

Each raw page file should contain the complete Last.fm API response exactly as received.

This preserves:

* Pagination metadata.
* Original API structure.
* Fields not yet normalized.
* Evidence for future debugging.
* Data required for rebuilds.

### 9.2 JSONL archive

In addition to raw pages, the app should write normalized JSONL records.

Example path:

```text
/volume1/Music/Data/Last.fm/raw/jsonl/dataset=scrobbles/year=2026/month=06/scrobbles-2026-06-13T10-00-00Z.jsonl.gz
```

Each line should be one complete record envelope.

Example scrobble JSONL record:

```json
{
  "schema_version": 1,
  "dataset": "scrobbles",
  "fetched_at_utc": "2026-06-13T10:00:00Z",
  "source": {
    "service": "lastfm",
    "method": "user.getRecentTracks",
    "params": {
      "user": "rickdisco",
      "from": 1718200000,
      "to": 1718299999,
      "extended": 1,
      "page": 1,
      "limit": 200
    }
  },
  "record": {
    "listened_at_uts": 1718294400,
    "listened_at_utc": "2024-06-13T10:00:00Z",
    "artist_name": "Bonobo",
    "artist_mbid": null,
    "album_name": "Black Sands",
    "album_mbid": null,
    "track_name": "Kiara",
    "track_mbid": null,
    "url": "https://www.last.fm/music/..."
  },
  "raw": {}
}
```

The `raw` object should contain the original Last.fm track object exactly as received.

---

## 10. SQLite database requirements

SQLite is the day-to-day queryable mirror.

The SQLite database should be stored at:

```text
/volume1/Music/Data/Last.fm/db/lastfm.sqlite
```

SQLite is not the source of truth. It must be rebuildable from the raw archive.

---

## 11. SQLite schema

### 11.1 `scrobbles`

Stores one row per scrobble.

```sql
CREATE TABLE IF NOT EXISTS scrobbles (
  scrobble_id TEXT PRIMARY KEY,
  user_name TEXT NOT NULL,

  listened_at_uts INTEGER NOT NULL,
  listened_at_utc TEXT NOT NULL,

  artist_name TEXT NOT NULL,
  artist_name_normalized TEXT NOT NULL,
  artist_mbid TEXT,

  album_name TEXT,
  album_name_normalized TEXT,
  album_mbid TEXT,

  track_name TEXT NOT NULL,
  track_name_normalized TEXT NOT NULL,
  track_mbid TEXT,

  lastfm_url TEXT,
  loved INTEGER,

  raw_json TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,

  first_seen_at_utc TEXT NOT NULL,
  last_seen_at_utc TEXT NOT NULL
);
```

Indexes:

```sql
CREATE INDEX IF NOT EXISTS idx_scrobbles_listened_at_uts
ON scrobbles (listened_at_uts);

CREATE INDEX IF NOT EXISTS idx_scrobbles_artist
ON scrobbles (artist_name_normalized);

CREATE INDEX IF NOT EXISTS idx_scrobbles_album
ON scrobbles (album_name_normalized);

CREATE INDEX IF NOT EXISTS idx_scrobbles_track
ON scrobbles (track_name_normalized);

CREATE INDEX IF NOT EXISTS idx_scrobbles_artist_album
ON scrobbles (artist_name_normalized, album_name_normalized);
```

---

### 11.2 `loved_tracks`

Stores the current known loved tracks mirror.

```sql
CREATE TABLE IF NOT EXISTS loved_tracks (
  loved_track_id TEXT PRIMARY KEY,
  user_name TEXT NOT NULL,

  loved_at_uts INTEGER,
  loved_at_utc TEXT,

  artist_name TEXT NOT NULL,
  artist_name_normalized TEXT NOT NULL,
  artist_mbid TEXT,

  track_name TEXT NOT NULL,
  track_name_normalized TEXT NOT NULL,
  track_mbid TEXT,

  lastfm_url TEXT,

  is_current INTEGER NOT NULL DEFAULT 1,

  raw_json TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,

  first_seen_at_utc TEXT NOT NULL,
  last_seen_at_utc TEXT NOT NULL
);
```

Important: Last.fm loved tracks should be treated as the current known loved list, not a complete historical audit log of love/unlove events.

---

### 11.3 `profile_snapshots`

Stores snapshots from `user.getInfo`.

```sql
CREATE TABLE IF NOT EXISTS profile_snapshots (
  profile_snapshot_id TEXT PRIMARY KEY,
  user_name TEXT NOT NULL,

  fetched_at_utc TEXT NOT NULL,

  real_name TEXT,
  country TEXT,
  age INTEGER,
  subscriber INTEGER,
  playcount INTEGER,
  playlists INTEGER,
  registered_uts INTEGER,
  registered_utc TEXT,
  profile_url TEXT,
  image_json TEXT,

  raw_json TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL
);
```

---

### 11.4 `api_responses`

Tracks raw API responses written to disk.

```sql
CREATE TABLE IF NOT EXISTS api_responses (
  api_response_id TEXT PRIMARY KEY,
  endpoint TEXT NOT NULL,
  params_json TEXT NOT NULL,
  fetched_at_utc TEXT NOT NULL,

  http_status INTEGER,
  lastfm_error_code INTEGER,
  lastfm_error_message TEXT,

  raw_file_path TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  item_count INTEGER
);
```

---

### 11.5 `sync_runs`

Tracks each backfill, sync, rebuild, or export run.

```sql
CREATE TABLE IF NOT EXISTS sync_runs (
  sync_run_id TEXT PRIMARY KEY,
  mode TEXT NOT NULL,

  started_at_utc TEXT NOT NULL,
  finished_at_utc TEXT,

  status TEXT NOT NULL,

  api_calls INTEGER DEFAULT 0,
  raw_files_written INTEGER DEFAULT 0,

  records_fetched INTEGER DEFAULT 0,
  records_inserted INTEGER DEFAULT 0,
  records_updated INTEGER DEFAULT 0,
  records_skipped INTEGER DEFAULT 0,

  error_message TEXT
);
```

Allowed `mode` values:

```text
backfill
sync
rebuild-db
backup-db
export
status
```

Allowed `status` values:

```text
running
success
failed
partial
```

---

### 11.6 `sync_state`

Stores current watermarks and state.

```sql
CREATE TABLE IF NOT EXISTS sync_state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at_utc TEXT NOT NULL
);
```

Suggested keys:

```text
historical_backfill_completed
historical_backfill_completed_at_utc
last_successful_sync_at_utc
latest_scrobble_uts
latest_scrobble_utc
last_loved_tracks_sync_at_utc
last_profile_snapshot_at_utc
schema_version
```

---

## 12. Scrobble identity and deduplication

The system must generate a stable `scrobble_id`.

Recommended identity fields:

```text
user_name
listened_at_uts
artist_mbid if present else normalized artist_name
track_mbid if present else normalized track_name
album_mbid if present else normalized album_name
```

Then hash the joined value with SHA-256.

Example:

```text
sha256("rickdisco|1718294400|artist:bonobo|track:kiara|album:black sands")
```

Rules:

* Running the same sync twice must not duplicate scrobbles.
* Backfill and sync may overlap safely.
* SQLite should upsert existing scrobbles.
* `first_seen_at_utc` should not change after initial insert.
* `last_seen_at_utc` should update when a known scrobble is seen again.
* The raw archive should retain every API response, even if it contains duplicates.

---

## 13. Historical backfill requirements

The historical backfill command is:

```bash
lastfm-archiver backfill
```

The backfill must:

* Fetch all historical scrobbles for `rickdisco`.
* Use `user.getRecentTracks`.
* Use JSON response format.
* Use `limit=200`.
* Use `extended=1` where available.
* Save each raw API page before processing.
* Write JSONL records.
* Insert or update SQLite rows.
* Be resumable if interrupted.
* Be safe to run repeatedly.
* Report count differences between Last.fm and the local DB.

### 13.1 Backfill process

1. Create a new `sync_runs` row with mode `backfill`.
2. Fetch `user.getInfo`.
3. Save raw profile API response.
4. Insert profile snapshot into SQLite.
5. Fetch scrobble pages from `user.getRecentTracks`.
6. Save each raw API page.
7. Write JSONL scrobble envelopes.
8. Upsert scrobbles into SQLite.
9. Continue until all pages are fetched.
10. Update `sync_state`.
11. Mark `historical_backfill_completed=true`.
12. Mark the run as `success`.

### 13.2 Backfill integrity report

At the end of backfill, report:

```text
Run ID
Status
Started at
Finished at
API calls
Raw files written
Records fetched
Records inserted
Records updated
Records skipped
Earliest scrobble
Latest scrobble
SQLite scrobble count
Last.fm reported playcount
Difference between SQLite count and Last.fm playcount
```

A small mismatch is acceptable, but it must be visible.

Possible causes of mismatch:

* Currently-playing records.
* Deleted scrobbles.
* Last.fm corrections.
* Missing timestamps.
* Historical Last.fm inconsistencies.
* Duplicate scrobbles at the same timestamp.

---

## 14. Incremental sync requirements

The incremental sync command is:

```bash
lastfm-archiver sync
```

The sync must:

* Fetch new scrobbles since the last successful sync.
* Use an overlap window.
* Store raw responses before processing.
* Upsert records into SQLite.
* Update sync state only after success.
* Also refresh loved tracks and profile snapshot.

### 14.1 Sync overlap

Use this default:

```bash
LASTFM_SYNC_OVERLAP_HOURS=48
```

Sync process:

1. Read latest known scrobble timestamp from SQLite.
2. Subtract overlap window.
3. Call `user.getRecentTracks` with `from=<latest_known_uts - overlap>`.
4. Page through all returned results.
5. Skip currently-playing records without final scrobble timestamps.
6. Save raw API pages.
7. Write JSONL records.
8. Upsert into SQLite.
9. Refresh loved tracks.
10. Save profile snapshot.
11. Update `sync_state`.
12. Mark run as `success`.

---

## 15. Loved tracks sync requirements

Loved tracks should be refreshed during:

```bash
lastfm-archiver backfill
lastfm-archiver sync
```

The system should:

* Fetch all loved tracks from `user.getLovedTracks`.
* Save raw API pages.
* Write JSONL records.
* Upsert current loved tracks into SQLite.
* Mark missing previously loved tracks as `is_current=0`.

Because Last.fm loved tracks are not a guaranteed full audit trail, the local system should treat this as a current-state mirror.

---

## 16. Profile snapshot requirements

Profile snapshots should be collected during:

```bash
lastfm-archiver backfill
lastfm-archiver sync
```

The system should:

* Fetch `user.getInfo`.
* Save raw API response.
* Insert a new row into `profile_snapshots`.
* Record Last.fm reported playcount.
* Use this for integrity comparison.

---

## 17. Rebuild requirements

The rebuild command is:

```bash
lastfm-archiver rebuild-db
```

The rebuild must:

* Create a new SQLite database from the raw archive.
* Prefer JSONL records if available.
* Fall back to raw API page files if needed.
* Recreate all required tables and indexes.
* Reinsert scrobbles, loved tracks, and profile snapshots.
* Deduplicate records using stable IDs.
* Report final counts.

The rebuild must not require Last.fm to be available.

Recommended safe behavior:

```text
/volume1/Music/Data/Last.fm/db/lastfm.sqlite
/volume1/Music/Data/Last.fm/db/lastfm.rebuild.sqlite
```

Build into `lastfm.rebuild.sqlite` first, then allow manual promotion.

---

## 18. SQLite backup requirements

The backup command is:

```bash
lastfm-archiver backup-db
```

The command should create a timestamped SQLite backup under:

```text
/volume1/Music/Data/Last.fm/db/lastfm.sqlite.backups/
```

Example output:

```text
/volume1/Music/Data/Last.fm/db/lastfm.sqlite.backups/lastfm-20260613T100000Z.sqlite
```

The backup should use SQLite’s backup mechanism rather than copying a live database file directly.

Equivalent shell command:

```bash
sqlite3 "/volume1/Music/Data/Last.fm/db/lastfm.sqlite" ".backup '/volume1/Music/Data/Last.fm/db/lastfm.sqlite.backups/lastfm-$(date -u +%Y%m%dT%H%M%SZ).sqlite'"
```

---

## 19. Status command requirements

The status command is:

```bash
lastfm-archiver status
```

It should report:

```text
Archive root
SQLite path
Last.fm username
Historical backfill completed
Last successful sync
Latest scrobble timestamp
Total scrobbles
Total loved tracks
Latest profile snapshot
Last run status
Raw archive size
Database size
```

---

## 20. Scheduling requirements

The sync should run using Synology DSM Task Scheduler.

Recommended frequency:

```text
Hourly
```

Scheduled command:

```bash
cd "/volume1/Music/Data/Last.fm/app"
. .venv/bin/activate
set -a
. "/volume1/Music/Data/Last.fm/config/lastfm-archiver.env"
set +a

lastfm-archiver sync >> "/volume1/Music/Data/Last.fm/logs/scheduler.log" 2>&1
```

The task should run as a user with read/write access to:

```text
/volume1/Music/Data/Last.fm/
```

The application must return a non-zero exit code on failure.

---

## 21. Python deployment requirements

### 21.1 App folder

The app should live at:

```text
/volume1/Music/Data/Last.fm/app/
```

### 21.2 Virtual environment setup

```bash
mkdir -p "/volume1/Music/Data/Last.fm/app"
cd "/volume1/Music/Data/Last.fm/app"

python3 -m venv .venv
. .venv/bin/activate

pip install -U pip
```

If installing from local source:

```bash
pip install -e .
```

If packaging later:

```bash
pip install lastfm-archiver
```

### 21.3 Recommended Python dependencies

Keep dependencies minimal.

Required:

```text
requests or httpx
python-dotenv
```

Use Python standard library where possible:

```text
sqlite3
json
gzip
hashlib
datetime
pathlib
logging
argparse
```

Avoid heavy dependencies in the MVP.

Do not add pandas, pyarrow, or duckdb until exports or notebooks require them.

---

## 22. Error handling requirements

The system must handle:

* Last.fm rate limiting.
* Temporary Last.fm errors.
* Network timeouts.
* Interrupted runs.
* JSON parsing failures.
* Missing fields.
* Missing MusicBrainz IDs.
* Missing album names.
* Duplicate scrobbles.
* Currently-playing tracks.
* Partial page downloads.
* SQLite write failures.
* NAS permission errors.

The API client should support:

```text
Configurable timeout
Configurable retry count
Exponential backoff
Jitter
Conservative request rate limiting
```

Default rate limit:

```text
1 request per second
```

Sync state must only be advanced after a successful run.

---

## 23. Logging and observability

Application log:

```text
/volume1/Music/Data/Last.fm/logs/lastfm-archiver.log
```

Scheduler log:

```text
/volume1/Music/Data/Last.fm/logs/scheduler.log
```

Each run should produce a concise summary:

```text
Run ID: 2026-06-13T10-00-00Z
Mode: sync
Status: success
API calls: 4
Raw files written: 4
Records fetched: 312
Records inserted: 18
Records updated: 294
Records skipped: 1
Latest scrobble: 2026-06-13T09:58:12Z
Duration: 9s
```

Logs must not contain secrets.

---

## 24. Security and privacy requirements

The system must:

* Keep the Last.fm API key out of source control.
* Store config in a private NAS location.
* Treat listening history as private personal data.
* Avoid publishing raw Last.fm data.
* Avoid excessive API calls.
* Keep logs free of secrets.
* Make API key rotation easy.

Recommended `.gitignore` entries:

```gitignore
.env
*.env
config/
db/
raw/
exports/
logs/
.venv/
```

---

## 25. Parquet decision

Parquet is not required for the MVP.

The MVP outputs are:

1. Raw API page archive.
2. JSONL rebuild archive.
3. SQLite query database.

Parquet may be added later as a generated export.

Potential future command:

```bash
lastfm-archiver export parquet
```

Potential output path:

```text
/volume1/Music/Data/Last.fm/exports/parquet/
```

Potential future datasets:

```text
scrobbles.parquet
loved_tracks.parquet
profile_snapshots.parquet
daily_listening.parquet
monthly_listening.parquet
artist_summary.parquet
album_summary.parquet
track_summary.parquet
```

Parquet files are disposable because they can be regenerated from SQLite or the raw archive.

---

## 26. Useful SQL queries

### 26.1 Top artists overall

```sql
SELECT artist_name, COUNT(*) AS plays
FROM scrobbles
GROUP BY artist_name
ORDER BY plays DESC
LIMIT 50;
```

### 26.2 Top albums overall

```sql
SELECT artist_name, album_name, COUNT(*) AS plays
FROM scrobbles
WHERE album_name IS NOT NULL
GROUP BY artist_name, album_name
ORDER BY plays DESC
LIMIT 50;
```

### 26.3 Top tracks overall

```sql
SELECT artist_name, track_name, COUNT(*) AS plays
FROM scrobbles
GROUP BY artist_name, track_name
ORDER BY plays DESC
LIMIT 50;
```

### 26.4 Listening by month

```sql
SELECT substr(listened_at_utc, 1, 7) AS month, COUNT(*) AS plays
FROM scrobbles
GROUP BY month
ORDER BY month;
```

### 26.5 Most played artists in 2026

```sql
SELECT artist_name, COUNT(*) AS plays
FROM scrobbles
WHERE listened_at_utc >= '2026-01-01'
  AND listened_at_utc < '2027-01-01'
GROUP BY artist_name
ORDER BY plays DESC
LIMIT 50;
```

### 26.6 Albums played most in 2026

```sql
SELECT artist_name, album_name, COUNT(*) AS plays
FROM scrobbles
WHERE listened_at_utc >= '2026-01-01'
  AND listened_at_utc < '2027-01-01'
  AND album_name IS NOT NULL
GROUP BY artist_name, album_name
ORDER BY plays DESC
LIMIT 50;
```

### 26.7 Listening by day of week

```sql
SELECT
  strftime('%w', listened_at_utc) AS day_of_week,
  COUNT(*) AS plays
FROM scrobbles
GROUP BY day_of_week
ORDER BY day_of_week;
```

### 26.8 Recently played loved tracks

```sql
SELECT s.listened_at_utc, s.artist_name, s.track_name
FROM scrobbles s
JOIN loved_tracks l
  ON s.artist_name_normalized = l.artist_name_normalized
 AND s.track_name_normalized = l.track_name_normalized
WHERE l.is_current = 1
ORDER BY s.listened_at_utc DESC
LIMIT 100;
```

---

## 27. Acceptance criteria

### 27.1 Historical backfill

Given the configured username `rickdisco` and a valid Last.fm API key, when I run:

```bash
lastfm-archiver backfill
```

Then:

* Raw API responses are written to the immutable archive.
* JSONL records are written.
* Scrobbles are inserted into SQLite.
* Loved tracks are inserted into SQLite.
* A profile snapshot is inserted into SQLite.
* The run can resume after interruption.
* Running backfill twice does not duplicate scrobbles.
* A summary report shows local scrobble count versus Last.fm reported playcount.

---

### 27.2 Incremental sync

Given a completed backfill, when I run:

```bash
lastfm-archiver sync
```

Then:

* New scrobbles since the previous sync are fetched.
* A 48-hour overlap window is used by default.
* Raw responses are archived.
* JSONL records are written.
* SQLite is updated without duplicates.
* Loved tracks are refreshed.
* A profile snapshot is created.
* Sync state is advanced only after success.

---

### 27.3 Rebuild

Given only the raw archive, when I run:

```bash
lastfm-archiver rebuild-db
```

Then:

* A new SQLite database can be created.
* Scrobble counts match the previous database, except for intentional schema or normalization changes.
* The rebuild does not require Last.fm to be available.

---

### 27.4 Querying

Given the SQLite database, I can query my data with SQL.

Examples:

```bash
sqlite3 "/volume1/Music/Data/Last.fm/db/lastfm.sqlite"
```

Then:

```sql
SELECT artist_name, COUNT(*) AS plays
FROM scrobbles
GROUP BY artist_name
ORDER BY plays DESC
LIMIT 20;
```

---

### 27.5 Scheduled sync

Given the Synology scheduled task is configured, when the hourly task runs:

Then:

* `lastfm-archiver sync` executes.
* Output is appended to `logs/scheduler.log`.
* Failures return a non-zero exit code.
* Successful syncs update the SQLite database and raw archive.

---

## 28. Suggested implementation phases

### Phase 1: Project skeleton

* Create Python package.
* Add CLI entry point.
* Add config loading.
* Add logging.
* Add archive folder creation.
* Add SQLite schema creation.

### Phase 2: Last.fm API client

* Implement `user.getRecentTracks`.
* Implement `user.getLovedTracks`.
* Implement `user.getInfo`.
* Add pagination.
* Add retries.
* Add rate limiting.
* Add timeout handling.

### Phase 3: Raw archive

* Write raw API page files.
* Write JSONL records.
* Add SHA-256 checksums.
* Track raw files in `api_responses`.

### Phase 4: SQLite mirror

* Implement scrobble normalization.
* Implement stable scrobble IDs.
* Implement upserts.
* Implement loved tracks mirror.
* Implement profile snapshots.
* Add indexes.

### Phase 5: Backfill

* Implement full historical backfill.
* Make it resumable.
* Add progress reporting.
* Add integrity summary.

### Phase 6: Incremental sync

* Implement sync state.
* Implement overlap window.
* Refresh loved tracks.
* Refresh profile snapshot.
* Add run summary.

### Phase 7: Synology scheduling

* Create virtual environment.
* Configure `.env`.
* Add scheduled task.
* Confirm logs.
* Confirm hourly sync.

### Phase 8: Rebuild and backup

* Implement `rebuild-db`.
* Implement `backup-db`.
* Test rebuild from raw archive.
* Test SQLite backup.

### Phase 9: Future exports

* Add CSV exports if useful.
* Add Parquet only if needed.
* Add notebook examples.
* Add AI-friendly summary files.

---

## 29. Future ideas

Possible later extensions:

* Discogs collection import.
* Spotify playlist creation.
* Local FLAC library matching.
* MusicBrainz enrichment.
* Album recommendation exports.
* “Albums to buy” CSV.
* “Albums to add digitally” CSV.
* Listening taste summaries.
* Natural-language querying over SQLite.
* Weekly listening reports.
* Artist/album gap analysis.
* Local dashboard.

These are intentionally out of scope for the MVP.

---

## 30. Final MVP summary

Build a plain Python Last.fm archiver that runs on Synology and stores data under:

```text
/volume1/Music/Data/Last.fm/
```

For user:

```text
rickdisco
```

The MVP must provide:

```bash
lastfm-archiver backfill
lastfm-archiver sync
lastfm-archiver rebuild-db
lastfm-archiver backup-db
lastfm-archiver status
```

The core outputs are:

```text
raw API pages
JSONL rebuild archive
SQLite query database
logs
```

Parquet is deferred until there is a real analysis workflow that needs it.
