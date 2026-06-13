from __future__ import annotations

import argparse
import sys

from .commands import backfill, backup_db, rebuild_db, status, sync
from .config import ensure_directories, load_config
from .logging_config import configure_logging

COMMANDS = ("backfill", "sync", "rebuild-db", "backup-db", "status")


def _make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lastfm-archiver")
    parser.add_argument("--env-file", help="Path to env file")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in COMMANDS:
        subparsers.add_parser(command)
    return parser


def main(argv: list[str] | None = None) -> int:
    env_parser = argparse.ArgumentParser(add_help=False)
    env_parser.add_argument("--env-file")
    known, rest = env_parser.parse_known_args(argv)
    env_file = known.env_file

    parser = _make_parser()
    args = parser.parse_args(rest)
    require_api_key = args.command in {"backfill", "sync"}
    try:
        config = load_config(env_file, require_api_key=require_api_key)
        ensure_directories(config)
        configure_logging(config.logs_root, config.log_level)
        if args.command == "backfill":
            return backfill(config)
        if args.command == "sync":
            return sync(config)
        if args.command == "rebuild-db":
            return rebuild_db(config)
        if args.command == "backup-db":
            return backup_db(config)
        if args.command == "status":
            return status(config)
        return 2
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
