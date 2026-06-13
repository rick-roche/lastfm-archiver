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

CREATE INDEX IF NOT EXISTS idx_scrobbles_listened_at_uts ON scrobbles (listened_at_uts);
CREATE INDEX IF NOT EXISTS idx_scrobbles_artist ON scrobbles (artist_name_normalized);
CREATE INDEX IF NOT EXISTS idx_scrobbles_album ON scrobbles (album_name_normalized);
CREATE INDEX IF NOT EXISTS idx_scrobbles_track ON scrobbles (track_name_normalized);
CREATE INDEX IF NOT EXISTS idx_scrobbles_artist_album ON scrobbles (artist_name_normalized, album_name_normalized);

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

CREATE TABLE IF NOT EXISTS sync_state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at_utc TEXT NOT NULL
);
