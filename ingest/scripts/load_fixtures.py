"""Load the saved fixtures into an empty warehouse, so dbt can build offline.

CI runs this before `dbt build`. It writes to RINK_DUCKDB_PATH, like `rink load`:

    uv run python ingest/scripts/load_fixtures.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import duckdb

from rink.cli import DEFAULT_DATABASE
from rink.loaders import RAW_TABLES, Key, RawStore

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def load_fixtures(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Store each fixture that has a raw table. Returns rows added per table."""
    store = RawStore(con, run_id="fixtures")
    # A fixture stored now would look newer than real data and replace it in staging.
    if any(store.loaded_keys(table) for table in RAW_TABLES):
        raise SystemExit("This warehouse already has data. Fixtures only go into an empty one.")

    added = dict.fromkeys(RAW_TABLES, 0)
    manifest = json.loads((FIXTURES / "manifest.json").read_text())
    for name, meta in manifest["files"].items():
        table = meta["endpoint"]
        if table not in RAW_TABLES:
            continue
        body = (FIXTURES / name).read_bytes()
        key: Key
        if table == "schedule":
            key = dt.date.fromisoformat(json.loads(body)["gameWeek"][0]["date"])
        else:
            key = json.loads(body)["id"]
        store.save(table, key, meta["requested_url"], body)
        added[table] += 1
    return added


if __name__ == "__main__":
    database = os.environ.get("RINK_DUCKDB_PATH", DEFAULT_DATABASE)
    with duckdb.connect(database) as connection:
        print(f"{database}: {load_fixtures(connection)}")
