from __future__ import annotations

import sqlite3
from typing import Iterable


def upsert_scrobbles(conn: sqlite3.Connection, records: Iterable[dict], seen_at_utc: str) -> tuple[int, int]:
    inserted = 0
    updated = 0
    for record in records:
        exists = conn.execute("SELECT 1 FROM scrobbles WHERE scrobble_id = ?", (record["scrobble_id"],)).fetchone()
        conn.execute(
            """
            INSERT INTO scrobbles (
              scrobble_id, user_name, listened_at_uts, listened_at_utc,
              artist_name, artist_name_normalized, artist_mbid,
              album_name, album_name_normalized, album_mbid,
              track_name, track_name_normalized, track_mbid,
              lastfm_url, loved, raw_json, raw_sha256,
              first_seen_at_utc, last_seen_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scrobble_id) DO UPDATE SET
              loved = excluded.loved,
              raw_json = excluded.raw_json,
              raw_sha256 = excluded.raw_sha256,
              last_seen_at_utc = excluded.last_seen_at_utc
            """,
            (
                record["scrobble_id"], record["user_name"], record["listened_at_uts"], record["listened_at_utc"],
                record["artist_name"], record["artist_name_normalized"], record["artist_mbid"],
                record["album_name"], record["album_name_normalized"], record["album_mbid"],
                record["track_name"], record["track_name_normalized"], record["track_mbid"],
                record["lastfm_url"], record["loved"], record["raw_json"], record["raw_sha256"],
                seen_at_utc, seen_at_utc,
            ),
        )
        if exists:
            updated += 1
        else:
            inserted += 1
    return inserted, updated


def refresh_loved_tracks(conn: sqlite3.Connection, user_name: str, records: Iterable[dict], seen_at_utc: str) -> tuple[int, int]:
    current_ids: set[str] = set()
    inserted = 0
    updated = 0
    for record in records:
        current_ids.add(record["loved_track_id"])
        exists = conn.execute("SELECT 1 FROM loved_tracks WHERE loved_track_id = ?", (record["loved_track_id"],)).fetchone()
        conn.execute(
            """
            INSERT INTO loved_tracks (
              loved_track_id, user_name, loved_at_uts, loved_at_utc,
              artist_name, artist_name_normalized, artist_mbid,
              track_name, track_name_normalized, track_mbid,
              lastfm_url, is_current, raw_json, raw_sha256,
              first_seen_at_utc, last_seen_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
            ON CONFLICT(loved_track_id) DO UPDATE SET
              loved_at_uts = excluded.loved_at_uts,
              loved_at_utc = excluded.loved_at_utc,
              lastfm_url = excluded.lastfm_url,
              is_current = 1,
              raw_json = excluded.raw_json,
              raw_sha256 = excluded.raw_sha256,
              last_seen_at_utc = excluded.last_seen_at_utc
            """,
            (
                record["loved_track_id"], record["user_name"], record["loved_at_uts"], record["loved_at_utc"],
                record["artist_name"], record["artist_name_normalized"], record["artist_mbid"],
                record["track_name"], record["track_name_normalized"], record["track_mbid"],
                record["lastfm_url"], record["raw_json"], record["raw_sha256"], seen_at_utc, seen_at_utc,
            ),
        )
        if exists:
            updated += 1
        else:
            inserted += 1
    if current_ids:
        placeholders = ",".join("?" for _ in current_ids)
        conn.execute(
            f"UPDATE loved_tracks SET is_current = 0, last_seen_at_utc = ? WHERE user_name = ? AND loved_track_id NOT IN ({placeholders})",
            (seen_at_utc, user_name, *current_ids),
        )
    else:
        conn.execute("UPDATE loved_tracks SET is_current = 0, last_seen_at_utc = ? WHERE user_name = ?", (seen_at_utc, user_name))
    return inserted, updated


def insert_profile_snapshot(conn: sqlite3.Connection, record: dict) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO profile_snapshots (
          profile_snapshot_id, user_name, fetched_at_utc, real_name, country, age,
          subscriber, playcount, playlists, registered_uts, registered_utc,
          profile_url, image_json, raw_json, raw_sha256
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record["profile_snapshot_id"], record["user_name"], record["fetched_at_utc"], record["real_name"],
            record["country"], record["age"], record["subscriber"], record["playcount"], record["playlists"],
            record["registered_uts"], record["registered_utc"], record["profile_url"], record["image_json"],
            record["raw_json"], record["raw_sha256"],
        ),
    )
