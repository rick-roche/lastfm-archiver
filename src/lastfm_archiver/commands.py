from __future__ import annotations

import gzip
import json
import shutil
import sqlite3
from pathlib import Path

from .archive import ArchiveWriter
from .config import Config
from .db import connect, initialize
from .lastfm import LastFmClient
from .normalize import normalize_loved_track, normalize_profile, normalize_scrobble
from .runs import RunStats, finish_run, get_state, print_summary, set_state, start_run
from .util import backup_timestamp, utc_now_iso
from .writers import insert_profile_snapshot, refresh_loved_tracks, upsert_scrobbles


def build_client(config: Config) -> LastFmClient:
    return LastFmClient(config.api_key, config.request_timeout_seconds, config.retry_count, config.rate_limit_rps)


def backfill(config: Config) -> int:
    with connect(config.sqlite_path) as conn:
        initialize(conn)
        start_page_value = get_state(conn, "historical_backfill_next_page")
    start_page = int(start_page_value) if start_page_value else 1
    return _run_fetch(config, mode="backfill", from_uts=None, start_page=start_page)


def sync(config: Config) -> int:
    with connect(config.sqlite_path) as conn:
        initialize(conn)
        row = conn.execute("SELECT MAX(listened_at_uts) AS latest FROM scrobbles").fetchone()
        latest = row["latest"] if row else None
    overlap_seconds = config.sync_overlap_hours * 3600
    from_uts = max(0, int(latest) - overlap_seconds) if latest else None
    return _run_fetch(config, mode="sync", from_uts=from_uts, start_page=1)


def _run_fetch(config: Config, mode: str, from_uts: int | None, start_page: int) -> int:
    client = build_client(config)
    with connect(config.sqlite_path) as conn:
        initialize(conn)
        stats = start_run(conn, mode)
        fetched_at = stats.started_at_utc
        archive = ArchiveWriter(config.archive_root, stats.sync_run_id, fetched_at)
        try:
            _fetch_profile(conn, client, archive, config, stats)
            _fetch_scrobbles(conn, client, archive, config, stats, from_uts, start_page if mode == "backfill" else 1, mode)
            _fetch_loved_tracks(conn, client, archive, config, stats)
            _update_success_state(conn, config, mode)
            if mode == "backfill":
                set_state(conn, "historical_backfill_completed", "true")
                set_state(conn, "historical_backfill_completed_at_utc", utc_now_iso())
                set_state(conn, "historical_backfill_next_page", "1")
            conn.commit()
            finish_run(conn, stats, "success")
            print_summary(stats, "success")
            _print_integrity(conn)
            return 0
        except Exception as exc:
            conn.rollback()
            finish_run(conn, stats, "failed", str(exc))
            print_summary(stats, "failed")
            raise


def _fetch_profile(conn: sqlite3.Connection, client: LastFmClient, archive: ArchiveWriter, config: Config, stats: RunStats) -> None:
    response = client.get_info(config.username)
    stats.api_calls += 1
    archive.write_api_page(conn, "user.getInfo", {"user": config.username}, 1, response, 1)
    stats.raw_files_written += 1
    user = response.get("user", {})
    record = normalize_profile(config.username, user, stats.started_at_utc)
    archive.write_jsonl("profile_snapshots", [record], {"service": "lastfm", "method": "user.getInfo", "params": {"user": config.username}})
    insert_profile_snapshot(conn, record)
    stats.records_inserted += 1


def _fetch_scrobbles(
    conn: sqlite3.Connection,
    client: LastFmClient,
    archive: ArchiveWriter,
    config: Config,
    stats: RunStats,
    from_uts: int | None,
    start_page: int,
    mode: str,
) -> None:
    total_tracks = 0
    for page, params, response, tracks in client.iter_recent_tracks(config.username, config.page_limit, from_uts=from_uts, start_page=start_page):
        stats.api_calls += 1
        archive.write_api_page(conn, "user.getRecentTracks", params, page, response, len(tracks))
        stats.raw_files_written += 1
        records = []
        for track in tracks:
            record = normalize_scrobble(config.username, track)
            if record is None:
                stats.records_skipped += 1
                continue
            records.append(record)
        archive.write_jsonl("scrobbles", records, {"service": "lastfm", "method": "user.getRecentTracks", "params": params})
        inserted, updated = upsert_scrobbles(conn, records, stats.started_at_utc)
        stats.records_fetched += len(records)
        stats.records_inserted += inserted
        stats.records_updated += updated
        total_tracks += len(records)
        if mode == "backfill":
            set_state(conn, "historical_backfill_next_page", str(page))
        conn.commit()
        print(f"  page {page}: {len(tracks)} tracks ({total_tracks} total)", flush=True)


def _fetch_loved_tracks(conn: sqlite3.Connection, client: LastFmClient, archive: ArchiveWriter, config: Config, stats: RunStats) -> None:
    all_records = []
    for page, params, response, tracks in client.iter_loved_tracks(config.username, config.page_limit):
        stats.api_calls += 1
        archive.write_api_page(conn, "user.getLovedTracks", params, page, response, len(tracks))
        stats.raw_files_written += 1
        records = [record for track in tracks if (record := normalize_loved_track(config.username, track)) is not None]
        archive.write_jsonl("loved_tracks", records, {"service": "lastfm", "method": "user.getLovedTracks", "params": params})
        all_records.extend(records)
    inserted, updated = refresh_loved_tracks(conn, config.username, all_records, stats.started_at_utc)
    stats.records_fetched += len(all_records)
    stats.records_inserted += inserted
    stats.records_updated += updated


def _update_success_state(conn: sqlite3.Connection, config: Config, mode: str) -> None:
    latest = conn.execute("SELECT listened_at_uts, listened_at_utc FROM scrobbles ORDER BY listened_at_uts DESC LIMIT 1").fetchone()
    if latest:
        set_state(conn, "latest_scrobble_uts", str(latest["listened_at_uts"]))
        set_state(conn, "latest_scrobble_utc", latest["listened_at_utc"])
    if mode == "sync":
        set_state(conn, "last_successful_sync_at_utc", utc_now_iso())
    set_state(conn, "last_loved_tracks_sync_at_utc", utc_now_iso())
    set_state(conn, "last_profile_snapshot_at_utc", utc_now_iso())


def status(config: Config) -> int:
    with connect(config.sqlite_path) as conn:
        initialize(conn)
        print(f"Archive root: {config.archive_root}")
        print(f"SQLite path: {config.sqlite_path}")
        print(f"Last.fm username: {config.username}")
        print(f"Historical backfill completed: {get_state(conn, 'historical_backfill_completed') or 'false'}")
        print(f"Last successful sync: {get_state(conn, 'last_successful_sync_at_utc') or ''}")
        print(f"Latest scrobble timestamp: {get_state(conn, 'latest_scrobble_utc') or ''}")
        print(f"Total scrobbles: {_count(conn, 'scrobbles')}")
        print(f"Total loved tracks: {conn.execute('SELECT COUNT(*) AS count FROM loved_tracks WHERE is_current = 1').fetchone()['count']}")
        latest_profile = conn.execute("SELECT MAX(fetched_at_utc) AS value FROM profile_snapshots").fetchone()["value"]
        print(f"Latest profile snapshot: {latest_profile or ''}")
        last_run = conn.execute("SELECT mode, status FROM sync_runs ORDER BY started_at_utc DESC LIMIT 1").fetchone()
        print(f"Last run status: {last_run['mode'] + ' ' + last_run['status'] if last_run else ''}")
        print(f"Raw archive size: {_directory_size(config.raw_root)}")
        print(f"Database size: {config.sqlite_path.stat().st_size if config.sqlite_path.exists() else 0}")
    return 0


def backup_db(config: Config) -> int:
    with connect(config.sqlite_path) as source:
        initialize(source)
        backup_path = config.backups_root / f"lastfm-{backup_timestamp()}.sqlite"
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(backup_path) as target:
            source.backup(target)
    print(str(backup_path))
    return 0


def rebuild_db(config: Config) -> int:
    rebuild_path = config.sqlite_path.parent / "lastfm.rebuild.sqlite"
    if rebuild_path.exists():
        rebuild_path.unlink()
    with connect(rebuild_path) as conn:
        initialize(conn)
        scrobbles = loved = profiles = 0
        seen_datasets: set[str] = set()
        loved_snapshots: dict[str, list[dict]] = {}
        for path in sorted((config.raw_root / "jsonl").glob("dataset=*/*/*/*.jsonl.gz")):
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                for line in handle:
                    envelope = json.loads(line)
                    dataset = envelope.get("dataset")
                    seen_datasets.add(dataset)
                    raw = envelope.get("raw") or {}
                    fetched_at = envelope.get("fetched_at_utc") or utc_now_iso()
                    if dataset == "scrobbles":
                        record = normalize_scrobble(config.username, raw)
                        if record:
                            upsert_scrobbles(conn, [record], fetched_at)
                            scrobbles += 1
                    elif dataset == "loved_tracks":
                        record = normalize_loved_track(config.username, raw)
                        if record:
                            loved_snapshots.setdefault(fetched_at, []).append(record)
                            loved += 1
                    elif dataset == "profile_snapshots":
                        insert_profile_snapshot(conn, normalize_profile(config.username, raw, fetched_at))
                        profiles += 1
        for fetched_at in sorted(loved_snapshots):
            refresh_loved_tracks(conn, config.username, loved_snapshots[fetched_at], fetched_at)

        if "scrobbles" not in seen_datasets:
            scrobbles += _rebuild_scrobbles_from_api_pages(conn, config)
        if "loved_tracks" not in seen_datasets:
            loved += _rebuild_loved_tracks_from_api_pages(conn, config)
        if "profile_snapshots" not in seen_datasets:
            profiles += _rebuild_profiles_from_api_pages(conn, config)
        conn.commit()
        print(f"Rebuilt database: {rebuild_path}")
        print(f"Scrobbles processed: {scrobbles}")
        print(f"Loved tracks processed: {loved}")
        print(f"Profile snapshots processed: {profiles}")
    return 0


def _rebuild_scrobbles_from_api_pages(conn: sqlite3.Connection, config: Config) -> int:
    count = 0
    for path in sorted((config.raw_root / "api-pages" / "endpoint=user.getRecentTracks").glob("year=*/month=*/run=*/page-*.json.gz")):
        response = _read_gzip_json(path)
        fetched_at = _fetched_at_from_api_page(conn, path)
        for track in _items(response, "recenttracks", "track"):
            record = normalize_scrobble(config.username, track)
            if record:
                upsert_scrobbles(conn, [record], fetched_at)
                count += 1
    return count


def _rebuild_loved_tracks_from_api_pages(conn: sqlite3.Connection, config: Config) -> int:
    count = 0
    snapshots: dict[str, list[dict]] = {}
    for path in sorted((config.raw_root / "api-pages" / "endpoint=user.getLovedTracks").glob("year=*/month=*/run=*/page-*.json.gz")):
        response = _read_gzip_json(path)
        fetched_at = _fetched_at_from_api_page(conn, path)
        for track in _items(response, "lovedtracks", "track"):
            record = normalize_loved_track(config.username, track)
            if record:
                snapshots.setdefault(fetched_at, []).append(record)
                count += 1
    for fetched_at in sorted(snapshots):
        refresh_loved_tracks(conn, config.username, snapshots[fetched_at], fetched_at)
    return count


def _rebuild_profiles_from_api_pages(conn: sqlite3.Connection, config: Config) -> int:
    count = 0
    for path in sorted((config.raw_root / "api-pages" / "endpoint=user.getInfo").glob("year=*/month=*/run=*/page-*.json.gz")):
        response = _read_gzip_json(path)
        fetched_at = _fetched_at_from_api_page(conn, path)
        insert_profile_snapshot(conn, normalize_profile(config.username, response.get("user", {}), fetched_at))
        count += 1
    return count


def _read_gzip_json(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def _items(response: dict, root_key: str, item_key: str) -> list[dict]:
    root = response.get(root_key, {})
    items = root.get(item_key, [])
    if isinstance(items, dict):
        return [items]
    return items


def _fetched_at_from_api_page(conn: sqlite3.Connection, path: Path) -> str:
    row = conn.execute("SELECT fetched_at_utc FROM api_responses WHERE raw_file_path = ?", (str(path),)).fetchone()
    if row:
        return row["fetched_at_utc"]
    run_part = next((part for part in path.parts if part.startswith("run=")), None)
    if run_part:
        run_id = run_part.removeprefix("run=")
        date, time_part = run_id.split("T", 1)
        return f"{date}T{time_part.replace('-', ':').removesuffix(':')}"
    return utc_now_iso()


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()["count"])


def _directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _print_integrity(conn: sqlite3.Connection) -> None:
    earliest = conn.execute("SELECT MIN(listened_at_utc) AS value FROM scrobbles").fetchone()["value"]
    latest = conn.execute("SELECT MAX(listened_at_utc) AS value FROM scrobbles").fetchone()["value"]
    count = _count(conn, "scrobbles")
    playcount = conn.execute("SELECT playcount FROM profile_snapshots ORDER BY fetched_at_utc DESC LIMIT 1").fetchone()
    reported = playcount["playcount"] if playcount else None
    print(f"Earliest scrobble: {earliest or ''}")
    print(f"Latest scrobble: {latest or ''}")
    print(f"SQLite scrobble count: {count}")
    print(f"Last.fm reported playcount: {reported if reported is not None else ''}")
    print(f"Difference: {count - reported if reported is not None else ''}")
