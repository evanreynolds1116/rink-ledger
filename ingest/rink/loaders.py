"""Write API responses into raw.* tables in DuckDB (or MotherDuck).

Grain and versioning rules are in docs/adr/0002-raw-load-rules.md, 0008 and 0012.
All timestamps are UTC.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from collections.abc import Sequence
from typing import Any, Literal

import duckdb

# Raw table -> (key column, key type).
RAW_TABLES = {
    "schedule": ("schedule_start_date", "date"),
    "play_by_play": ("game_id", "bigint"),
    "boxscore": ("game_id", "bigint"),
    "shifts": ("game_id", "bigint"),
    "shift_reports": ("report_key", "varchar"),  # e.g. 2026020154-home
    "standings": ("standings_date", "date"),
    "rosters": ("roster_key", "varchar"),  # e.g. DET-20262027
    "players": ("player_id", "bigint"),
}

Key = int | str | dt.date
Outcome = Literal["inserted", "unchanged", "empty", "failed"]


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


class RawStore:
    def __init__(self, con: duckdb.DuckDBPyConnection, run_id: str):
        self._con = con
        self._run_id = run_id
        con.execute("create schema if not exists raw")
        for table, (key, key_type) in RAW_TABLES.items():
            con.execute(f"""
                create table if not exists raw.{table} (
                    {key} {key_type} not null,
                    payload json not null,
                    _payload_hash varchar not null,
                    _source_url varchar not null,
                    _loaded_at timestamp not null
                )
            """)
        con.execute("""
            create table if not exists raw._load_log (
                run_id varchar not null,
                endpoint varchar not null,
                entity_key varchar not null,
                source_url varchar not null,
                outcome varchar not null,
                http_status integer,
                attempts integer,
                error varchar,
                logged_at timestamp not null
            )
        """)

    def loaded_keys(self, table: str) -> set[Key]:
        key, _ = RAW_TABLES[table]
        return {
            row[0]
            for row in self._con.execute(f"select distinct {key} from raw.{table}").fetchall()
        }

    def latest_payloads(self, table: str, keys: Sequence[Key]) -> dict[Key, Any]:
        """The newest version of each key, parsed. Ask for few keys: payloads are large."""
        key, _ = RAW_TABLES[table]
        rows = self._con.execute(
            f"select {key}, payload from raw.{table} where list_contains(?, {key}) "
            f"qualify row_number() over (partition by {key} order by _loaded_at desc) = 1",
            [list(keys)],
        ).fetchall()
        return {row[0]: json.loads(row[1]) for row in rows}

    def known_player_ids(self) -> set[int]:
        """Everyone in a boxscore or on a roster."""
        rows = self._con.execute("""
            select unnest(
                json_extract(payload, '$.playerByGameStats.*.*[*].playerId')::bigint[]
            ) from raw.boxscore
            union
            select unnest(json_extract(payload, '$.*[*].id')::bigint[]) from raw.rosters
        """).fetchall()
        return {row[0] for row in rows}

    def save(self, table: str, key_value: Key, url: str, body: bytes) -> Outcome:
        """Insert a new version, unless it matches the latest one already stored."""
        key, _ = RAW_TABLES[table]
        payload_hash = hashlib.sha256(body).hexdigest()
        latest = self._con.execute(
            f"select _payload_hash from raw.{table} where {key} = ? "
            "order by _loaded_at desc limit 1",
            [key_value],
        ).fetchone()
        if latest and latest[0] == payload_hash:
            return "unchanged"
        self._con.execute(
            f"insert into raw.{table} ({key}, payload, _payload_hash, _source_url, _loaded_at) "
            "values (?, ?, ?, ?, ?)",
            [key_value, body.decode("utf-8"), payload_hash, url, utc_now()],
        )
        return "inserted"

    def log(
        self,
        endpoint: str,
        key_value: Key,
        url: str,
        outcome: Outcome,
        http_status: int | None,
        attempts: int | None,
        error: str | None = None,
    ) -> None:
        self._con.execute(
            "insert into raw._load_log values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                self._run_id,
                endpoint,
                str(key_value),
                url,
                outcome,
                http_status,
                attempts,
                error,
                utc_now(),
            ],
        )
