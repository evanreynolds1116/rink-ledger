"""One skater's numbers, this season and before."""

import altair as alt
import pandas as pd
import streamlit as st
from common import colors, load, reference_line, season_name, show
from teams import nameplate

FEW_MINUTES = 200


def number(value: float, form: str) -> str:
    return "–" if pd.isna(value) else format(value, form)


def by_season(data: pd.DataFrame, field: str, title: str, form: str, even: float | None = None):
    c = colors()
    base = alt.Chart(data).encode(
        x=alt.X("season:O", title=None, axis=alt.Axis(labelAngle=0, grid=False)),
        y=alt.Y(
            f"{field}:Q",
            title=None,
            scale=alt.Scale(zero=even is None, nice=True),
            axis=alt.Axis(format=form.replace(".1%", ".0%").replace(".2f", ".1f"), tickCount=5),
        ),
        tooltip=[
            alt.Tooltip("season:O", title="Season"),
            alt.Tooltip(f"{field}:Q", title=title, format=form),
            alt.Tooltip("ice_time_minutes:Q", title="Minutes", format=",.0f"),
        ],
    )
    line = base.mark_line(color=c["series"], strokeWidth=2)
    dots = base.mark_point(color=c["series"], filled=True, size=90, opacity=1)
    labels = base.mark_text(color=c["ink"], dy=-14, fontSize=12).encode(
        text=alt.Text(f"{field}:Q", format=form)
    )
    layers = [line, dots, labels]
    if even is not None:
        layers.insert(0, reference_line(even, "Even, 50%"))
    st.markdown(f"**{title}**")
    show(alt.layer(*layers).properties(height=260))


st.title("Player cards")

skaters = load("skaters")
# The latest season for each player, highest scorers first. Names repeat, so ids decide.
latest = (
    skaters.sort_values(["season_id", "points", "goals"], ascending=False)
    .drop_duplicates("player_id")
    .set_index("player_id")
)
player_id = st.selectbox(
    "Skater",
    latest.index,
    format_func=lambda i: (
        f"{latest.at[i, 'player']} ({latest.at[i, 'position']}, {latest.at[i, 'teams']})"
    ),
    help="Type a name to search. Listed by points in their latest season.",
)
career = skaters[skaters["player_id"] == player_id].sort_values("season_id")
career = career.assign(season=career["season_id"].map(season_name))
now = career.iloc[-1]

st.html(
    nameplate(
        now["player"],
        now["position"],
        now["sweater_number"],
        now["teams"].split(", "),
        now["season"],
    )
)
if now["ice_time_minutes"] < FEW_MINUTES:
    st.info(f"Only {now['ice_time_minutes']:,.0f} minutes played, so rates can swing widely.")

top = st.columns(4)
top[0].metric("Games", number(now["games_played"], ",.0f"))
top[1].metric("Points", number(now["points"], ",.0f"))
top[2].metric("Goals", number(now["goals"], ",.0f"))
top[3].metric(
    "Points per 60",
    number(now["points_per_60"], ".2f"),
    help="Goals and assists per 60 minutes on the ice, at all strengths.",
)
bottom = st.columns(4)
bottom[0].metric(
    "Expected goals share",
    number(now["expected_goals_for_pct"], ".1%"),
    help="Share of expected goals that were the team's while the player was on the ice, at 5v5. "
    "It belongs to everyone on the ice, not this player alone.",
)
bottom[1].metric(
    "Shot attempt share",
    number(now["corsi_for_pct"], ".1%"),
    help="Share of shot attempts that were the team's while the player was on the ice, at 5v5.",
)
bottom[2].metric(
    "PDO",
    number(now["pdo"], ".3f"),
    help="Team shooting % plus save % while on the ice, at 5v5. Mostly luck; 1.000 is typical.",
)
bottom[3].metric(
    "Goals above expected",
    number(now["goals_above_expected"], "+.1f"),
    help="Goals minus expected goals. Empty-net goals and penalty shots have no expected goals, "
    "so they are left out.",
)
if pd.notna(now["goals_with_xg"]):
    st.caption(
        f"Goals above expected compares {now['goals_with_xg']:.0f} goals with "
        f"{now['expected_goals']:.1f} expected. Empty-net goals and penalty shots do not count."
    )

st.subheader("Season by season")
if len(career) > 1:
    left, right = st.columns(2)
    with left:
        by_season(career, "points_per_60", "Points per 60", ".2f")
    with right:
        by_season(career, "expected_goals_for_pct", "Expected goals share at 5v5", ".1%", 0.5)

column = st.column_config.NumberColumn
st.dataframe(
    career.sort_values("season_id", ascending=False)[
        [
            *("season", "teams", "games_played", "ice_time_minutes", "goals", "points"),
            *("points_per_60", "expected_goals", "goals_above_expected"),
            *("corsi_for_pct", "expected_goals_for_pct", "pdo"),
        ]
    ],
    hide_index=True,
    column_config={
        "season": "Season",
        "teams": "Teams",
        "games_played": "Games",
        "ice_time_minutes": column("Minutes", format="%.0f"),
        "goals": column("Goals", format="%.0f"),
        "points": column("Points", format="%.0f"),
        "points_per_60": column("P/60", format="%.2f"),
        "expected_goals": column("xG", format="%.1f"),
        "goals_above_expected": column("Goals above xG", format="%+.1f"),
        "corsi_for_pct": column("5v5 CF%", format="percent"),
        "expected_goals_for_pct": column("5v5 xGF%", format="percent"),
        "pdo": column("5v5 PDO", format="%.3f"),
    },
)
