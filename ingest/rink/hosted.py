"""Copy the warehouse between a local DuckDB file and the hosted copy on MotherDuck.

The nightly run pulls raw data and snapshots, loads and builds locally, and pushes the
results. Rules are in docs/adr/0016-nightly-run.md. A hosted copy can also be a second
DuckDB file, which is how the tests and rehearsals work.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb

from rink.loaders import RAW_TABLES, RawStore

LOCAL, HOSTED_FILE = "local_copy", "hosted_copy"
MOTHERDUCK_PREFIX = "md:"
SNAPSHOTS = "snapshots"
# Rebuilt by dbt, so each push replaces them. Staging and intermediate stay local.
MODEL_SCHEMAS = ("core", "hockey")
LOAD_LOG_IDENTITY = ("run_id", "endpoint", "entity_key", "logged_at")


class HistoryAtRisk(Exception):
    """The copy would lose rows that exist only on the side being written to."""


def _identities() -> dict[str, tuple[str, ...]]:
    """What makes a raw row the same row on both sides."""
    raw = {table: (key, "_payload_hash", "_loaded_at") for table, (key, _) in RAW_TABLES.items()}
    return raw | {"_load_log": LOAD_LOG_IDENTITY}


def _say_nothing(_: str) -> None:
    pass


class Copier:
    def __init__(
        self,
        con: duckdb.DuckDBPyConnection,
        hosted: str,
        report: Callable[[str], None] = _say_nothing,
    ):
        self._con = con
        self._hosted = hosted
        self._report = report  # told what is about to happen, as a copy can take minutes
        for database in (LOCAL, hosted):
            con.execute(f"use {database}")
            RawStore(con, run_id="")  # creates any missing raw tables

    def pull(self) -> dict[str, int]:
        """Bring the hosted raw data and snapshots into the local file."""
        self._refuse_if_target_has_more(source=self._hosted, target=LOCAL)
        copied = self._add_raw_rows(source=self._hosted, target=LOCAL)
        return copied | self._replace_tables((SNAPSHOTS,), source=self._hosted, target=LOCAL)

    def push_raw(self) -> dict[str, int]:
        """Add new raw rows to the hosted copy. Rows are never changed or removed."""
        self._refuse_if_target_has_more(source=LOCAL, target=self._hosted, snapshots=False)
        return self._add_raw_rows(source=LOCAL, target=self._hosted)

    def push_models(self) -> dict[str, int]:
        """Replace the hosted snapshots and finished tables, all or nothing."""
        self._refuse_if_target_has_more(source=LOCAL, target=self._hosted)
        return self._replace_tables((SNAPSHOTS, *MODEL_SCHEMAS), source=LOCAL, target=self._hosted)

    def _refuse_if_target_has_more(self, source: str, target: str, snapshots: bool = True) -> None:
        self._report("checking that no history would be lost")
        checks = {f"raw.{table}": columns for table, columns in _identities().items()}
        if snapshots:
            shared = self._tables(target, SNAPSHOTS)
            checks |= {f"{SNAPSHOTS}.{table}": ("dbt_scd_id",) for table in shared}
        in_source = {f"{SNAPSHOTS}.{table}" for table in self._tables(source, SNAPSHOTS)}
        for table, columns in checks.items():
            if table.startswith(SNAPSHOTS) and table not in in_source:
                extra = self._count(target, table)
            else:
                extra = self._con.execute(
                    f"select count(*) from {target}.{table} as t "
                    f"anti join {source}.{table} as s using ({', '.join(columns)})"
                ).fetchone()[0]
            if extra:
                raise HistoryAtRisk(
                    f"{target} has {extra} rows in {table} that {source} does not. "
                    "Copying would lose or fork that history"
                )

    def _add_raw_rows(self, source: str, target: str) -> dict[str, int]:
        copied = {}
        with self._transaction():
            for table, columns in _identities().items():
                self._report(f"copying raw.{table}")
                copied[f"raw.{table}"] = self._con.execute(
                    f"insert into {target}.raw.{table} by name "
                    f"select s.* from {source}.raw.{table} as s "
                    f"anti join {target}.raw.{table} as t using ({', '.join(columns)})"
                ).fetchone()[0]
        return copied

    def _replace_tables(self, schemas: tuple[str, ...], source: str, target: str) -> dict[str, int]:
        copied = {}
        with self._transaction():
            for schema in schemas:
                self._con.execute(f"create schema if not exists {target}.{schema}")
                wanted = self._tables(source, schema)
                for table in self._tables(target, schema) - wanted:
                    self._con.execute(f"drop table {target}.{schema}.{table}")
                for table in sorted(wanted):
                    name = f"{schema}.{table}"
                    self._report(f"copying {name}")
                    self._con.execute(
                        f"create or replace table {target}.{name} as from {source}.{name}"
                    )
                    copied[name] = self._count(target, name)
                    if copied[name] != self._count(source, name):
                        raise RuntimeError(f"{name} did not copy completely")
        return copied

    def _tables(self, database: str, schema: str) -> set[str]:
        rows = self._con.execute(
            "select table_name from duckdb_tables() where database_name = ? and schema_name = ?",
            [database, schema],
        ).fetchall()
        return {row[0] for row in rows}

    def _count(self, database: str, table: str) -> int:
        return self._con.execute(f"select count(*) from {database}.{table}").fetchone()[0]

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        self._con.execute("begin")
        try:
            yield
        except BaseException:
            self._con.execute("rollback")
            raise
        self._con.execute("commit")


@contextmanager
def open_copier(
    local: str | Path, hosted: str, report: Callable[[str], None] = _say_nothing
) -> Iterator[Copier]:
    """Open both sides. `hosted` is `md:<database>` or the path of a DuckDB file."""
    report(f"connecting to {hosted}")
    with duckdb.connect() as con:
        con.execute(f"attach '{_quoted(local)}' as {LOCAL}")
        if hosted.startswith(MOTHERDUCK_PREFIX):
            database = hosted.removeprefix(MOTHERDUCK_PREFIX)
            if not re.fullmatch(r"[a-z_][a-z0-9_]*", database):
                raise ValueError(f"not a usable database name: {database!r}")
            con.execute(f"attach '{MOTHERDUCK_PREFIX}'")  # reads MOTHERDUCK_TOKEN
            con.execute(f"create database if not exists {database}")
        else:
            database = HOSTED_FILE
            con.execute(f"attach '{_quoted(hosted)}' as {database}")
        yield Copier(con, database, report)


def _quoted(path: str | Path) -> str:
    return str(path).replace("'", "''")
