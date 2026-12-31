"""Shared by every page: data, names, colors and chart pieces."""

from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

REPO = "https://github.com/evanreynolds1116/rink-ledger"
DATA = Path(__file__).resolve().parent / "data"

LIGHT = {
    "ink": "#191919",
    "muted": "#666666",
    "grid": "#e7e7e7",
    "context": "#d0d0d0",
    "series": "#257de0",
    "ramp": ["#e8f2fe", "#9dc8f7", "#519ced", "#2370cd", "#0e3d7e"],
}
DARK = {
    "ink": "#efefef",
    "muted": "#9c9c9c",
    "grid": "#303030",
    "context": "#4a4a4a",
    "series": "#338ced",
    "ramp": ["#14253a", "#0f4a96", "#2370cd", "#519ced", "#cce3fd"],
}


@st.cache_data
def read(path: str, modified: int) -> pd.DataFrame:
    """Read a file once for each time it changes. `modified` is only part of the cache key."""
    with duckdb.connect() as con:
        return con.execute(f"from '{path}'").df()


def load(name: str) -> pd.DataFrame:
    """One of the files that export.py writes."""
    path = DATA / f"{name}.parquet"
    return read(path.as_posix(), path.stat().st_mtime_ns)


def colors() -> dict:
    return DARK if st.context.theme.type == "dark" else LIGHT


def season_name(season_id: int) -> str:
    """20262027 becomes 2026-27."""
    text = str(int(season_id))
    return f"{text[:4]}-{text[6:]}"


def age(born: pd.Series, on: pd.Timestamp) -> pd.Series:
    """Whole years, counting only birthdays that have come."""
    had_birthday = (born.dt.month < on.month) | (
        (born.dt.month == on.month) & (born.dt.day <= on.day)
    )
    return on.year - born.dt.year - (~had_birthday).astype(int)


def pick_season(data: pd.DataFrame, **options) -> int:
    seasons = sorted(data["season_id"].dropna().unique(), reverse=True)
    return st.selectbox("Season", seasons, format_func=season_name, **options)


def reference_line(value: float, label: str, vertical: bool = False) -> alt.LayerChart:
    """A dashed line with its name beside it."""
    c = colors()
    base = alt.Chart(pd.DataFrame({"label": [label]}))
    line = base.mark_rule(color=c["muted"], strokeDash=[6, 4], strokeWidth=1.5)
    if vertical:
        text = base.mark_text(color=c["muted"], fontSize=12, dy=-8)
        where, end = {"x": alt.datum(value)}, {"y": alt.value(0)}
    else:
        text = base.mark_text(color=c["muted"], fontSize=12, align="left", dx=4, dy=-8)
        where, end = {"y": alt.datum(value)}, {"x": alt.value(0)}
    return line.encode(**where) + text.encode(text="label:N", **where, **end)


def show(chart: alt.TopLevelMixin) -> None:
    st.altair_chart(chart, width="stretch")
