"""Command-line entry point: `rink load --season 20252026`.

Phase 0 only parses and validates arguments. The loaders arrive in Phase 1.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys

SEASON_PATTERN = re.compile(r"^(\d{4})(\d{4})$")


def season(value: str) -> str:
    """Accept an NHL season id like 20252026: two consecutive years."""
    match = SEASON_PATTERN.match(value)
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise argparse.ArgumentTypeError(
            f"season must look like 20252026 (two consecutive years), got {value!r}"
        )
    return value


def iso_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"date must be YYYY-MM-DD, got {value!r}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rink", description="Load NHL API data into DuckDB.")
    commands = parser.add_subparsers(dest="command", required=True)

    load = commands.add_parser("load", help="Load raw data for a season or a date.")
    target = load.add_mutually_exclusive_group(required=True)
    target.add_argument("--season", type=season, help="Season id, e.g. 20252026.")
    target.add_argument("--date", type=iso_date, help="Single date, e.g. 2026-12-11.")
    load.add_argument(
        "--backfill",
        action="store_true",
        help="Re-pull games already loaded instead of skipping them.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "load":
        print("rink load is not implemented yet (Phase 1).", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
