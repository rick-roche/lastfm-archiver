from __future__ import annotations

import json
from typing import Any

from .util import canonical_json, iso_from_uts, sha256_text


def normalize_text(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = " ".join(value.casefold().strip().split())
    return normalized or None


def extract_text(value: Any) -> str | None:
    if isinstance(value, dict):
        text = value.get("#text") or value.get("name")
    else:
        text = value
    if text in (None, ""):
        return None
    return str(text)


def extract_mbid(value: Any) -> str | None:
    if isinstance(value, dict):
        mbid = value.get("mbid")
    else:
        mbid = None
    return str(mbid) if mbid else None


def scrobble_id(user_name: str, record: dict[str, Any]) -> str:
    artist = record.get("artist_mbid") or f"artist:{record['artist_name_normalized']}"
    track = record.get("track_mbid") or f"track:{record['track_name_normalized']}"
    album_norm = record.get("album_name_normalized") or ""
    album = record.get("album_mbid") or f"album:{album_norm}"
    return sha256_text("|".join([user_name, str(record["listened_at_uts"]), artist, track, album]))


def loved_track_id(user_name: str, record: dict[str, Any]) -> str:
    artist = record.get("artist_mbid") or f"artist:{record['artist_name_normalized']}"
    track = record.get("track_mbid") or f"track:{record['track_name_normalized']}"
    return sha256_text("|".join([user_name, artist, track]))


def normalize_scrobble(user_name: str, track: dict[str, Any]) -> dict[str, Any] | None:
    attr = track.get("@attr")
    if attr and attr.get("nowplaying") == "true":
        return None
    date = track.get("date") or {}
    uts = date.get("uts")
    if not uts:
        return None

    artist_name = extract_text(track.get("artist"))
    track_name = extract_text(track.get("name"))
    if not artist_name or not track_name:
        return None

    album_name = extract_text(track.get("album"))
    record = {
        "user_name": user_name,
        "listened_at_uts": int(uts),
        "listened_at_utc": iso_from_uts(uts),
        "artist_name": artist_name,
        "artist_name_normalized": normalize_text(artist_name),
        "artist_mbid": extract_mbid(track.get("artist")) or track.get("artist_mbid") or None,
        "album_name": album_name,
        "album_name_normalized": normalize_text(album_name),
        "album_mbid": extract_mbid(track.get("album")) or None,
        "track_name": track_name,
        "track_name_normalized": normalize_text(track_name),
        "track_mbid": track.get("mbid") or None,
        "lastfm_url": track.get("url") or None,
        "loved": _to_int(track.get("loved")),
        "raw_json": canonical_json(track),
        "raw_sha256": sha256_text(canonical_json(track)),
    }
    record["scrobble_id"] = scrobble_id(user_name, record)
    return record


def normalize_loved_track(user_name: str, track: dict[str, Any]) -> dict[str, Any] | None:
    artist_name = extract_text(track.get("artist"))
    track_name = extract_text(track.get("name"))
    if not artist_name or not track_name:
        return None
    uts = track.get("date", {}).get("uts")
    record = {
        "user_name": user_name,
        "loved_at_uts": int(uts) if uts else None,
        "loved_at_utc": iso_from_uts(uts),
        "artist_name": artist_name,
        "artist_name_normalized": normalize_text(artist_name),
        "artist_mbid": extract_mbid(track.get("artist")) or None,
        "track_name": track_name,
        "track_name_normalized": normalize_text(track_name),
        "track_mbid": track.get("mbid") or None,
        "lastfm_url": track.get("url") or None,
        "raw_json": canonical_json(track),
        "raw_sha256": sha256_text(canonical_json(track)),
    }
    record["loved_track_id"] = loved_track_id(user_name, record)
    return record


def normalize_profile(user_name: str, user: dict[str, Any], fetched_at_utc: str) -> dict[str, Any]:
    registered = user.get("registered") or {}
    raw_json = canonical_json(user)
    profile_id = sha256_text(f"{user_name}|{fetched_at_utc}|{raw_json}")
    return {
        "profile_snapshot_id": profile_id,
        "user_name": user_name,
        "fetched_at_utc": fetched_at_utc,
        "real_name": user.get("realname") or None,
        "country": user.get("country") or None,
        "age": _to_int(user.get("age")),
        "subscriber": _to_int(user.get("subscriber")),
        "playcount": _to_int(user.get("playcount")),
        "playlists": _to_int(user.get("playlists")),
        "registered_uts": _to_int(registered.get("unixtime")),
        "registered_utc": iso_from_uts(registered.get("unixtime")),
        "profile_url": user.get("url") or None,
        "image_json": json.dumps(user.get("image")) if user.get("image") is not None else None,
        "raw_json": raw_json,
        "raw_sha256": sha256_text(raw_json),
    }


def _to_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
