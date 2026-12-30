"""Command-line entry point: `rink load`, `rink pull` and `rink push`."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
import uuid

import duckdb
import httpx

from rink.client import NhlClient
from rink.hosted import MOTHERDUCK_PREFIX, HistoryAtRisk, open_copier
from rink.loaders import RawStore
from rink.pipeline import LoadAborted, Loader

# Shared with dbt/profiles.yml so both use the same warehouse file.
DEFAULT_DATABASE = "rink_ledger.duckdb"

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
    target.add_argument(
        "--date", type=iso_date, help="Load this date and re-pull the 7 days before it."
    )
    load.add_argument(
        "--backfill",
        action="store_true",
        help="Re-pull games already loaded instead of skipping them.",
    )

    pull = commands.add_parser("pull", help="Copy raw data and snapshots from MotherDuck.")
    push = commands.add_parser("push", help="Copy the local warehouse to MotherDuck.")
    push.add_argument(
        "what",
        choices=["raw", "models", "all"],
        help="raw: new raw rows. models: snapshots and finished tables.",
    )
    database = os.environ.get("MOTHERDUCK_DATABASE", "rink_ledger")
    for command in (pull, push):
        command.add_argument(
            "--hosted",
            default=f"{MOTHERDUCK_PREFIX}{database}",
            help="md:<database>, or a DuckDB file to rehearse with. Default: %(default)s.",
        )
    return parser


def load(args: argparse.Namespace) -> int:
    database = os.environ.get("RINK_DUCKDB_PATH", DEFAULT_DATABASE)
    run_id = uuid.uuid4().hex
    with (
        duckdb.connect(database) as con,
        httpx.Client(timeout=30, follow_redirects=True) as http,
    ):
        loader = Loader(NhlClient(http), RawStore(con, run_id), today=dt.date.today())
        try:
            if args.season:
                loader.load_season(args.season, backfill=args.backfill)
            else:
                loader.load_date(args.date)
        except LoadAborted as exc:
            print(f"Stopped early: {exc}. Run the same command to continue.", file=sys.stderr)
            return 1
        finally:
            print(f"run {run_id} -> {database}: {dict(loader.outcomes)}")
    return 1 if loader.outcomes["failed"] else 0


def say_now(message: str) -> None:
    """Print without waiting for the output buffer, so a slow copy never looks stuck."""
    print(message, flush=True)


def copy(args: argparse.Namespace) -> int:
    local = os.environ.get("RINK_DUCKDB_PATH", DEFAULT_DATABASE)
    if args.command == "push" and not os.path.exists(local):
        print(f"There is no warehouse at {local}.", file=sys.stderr)
        return 1
    try:
        with open_copier(local, args.hosted, report=say_now) as copier:
            if args.command == "pull":
                steps = [copier.pull]
            else:
                steps = {"raw": [copier.push_raw], "models": [copier.push_models]}.get(
                    args.what, [copier.push_raw, copier.push_models]
                )
            for step in steps:
                for table, rows in step().items():
                    say_now(f"  {table}: {rows} rows copied")
    except HistoryAtRisk as exc:
        print(f"Nothing copied: {exc}.", file=sys.stderr)
        return 1
    print(f"{args.command} done: {local} and {args.hosted}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "load" and args.backfill and args.date:
        parser.error("--backfill only applies to --season; --date always re-pulls")
    return load(args) if args.command == "load" else copy(args)


if __name__ == "__main__":
    raise SystemExit(main())
