"""How each team's 5v5 play changes over a season."""

import altair as alt
import streamlit as st
from common import colors, load, pick_season, reference_line, show
from teams import team_heading

MEASURES = {
    "Expected goals share": (
        "team_expected_goals_for_pct",
        ".1%",
        0.5,
        "The team's share of all expected goals. Above 50% means it had the better chances.",
    ),
    "Shot attempt share": (
        "team_corsi_for_pct",
        ".1%",
        0.5,
        "The team's share of all shot attempts (Corsi). Trailing teams shoot more, which "
        "flatters them.",
    ),
    "PDO": (
        "team_pdo",
        ".3f",
        1.0,
        "Shooting % plus save %. Mostly luck: it tends to drift back to 1.000.",
    ),
}

MIN_GAMES = 4  # A month with fewer swings too wildly to compare.

st.title("Team trends at 5v5")

seasons, months = load("team_seasons"), load("team_months")
months = months[months["games"] >= MIN_GAMES]
one, two, three = st.columns([1, 2, 3])
with one:
    season = pick_season(seasons)
seasons, months = seasons[seasons["season_id"] == season], months[months["season_id"] == season]
with two:
    best = seasons.sort_values("team_expected_goals_for_pct", ascending=False)["team"].iloc[0]
    teams = sorted(seasons["team"])
    team = st.selectbox("Team", teams, index=teams.index(best), key="team")
with three:
    measure = st.segmented_control(
        "Measure", list(MEASURES), default="Expected goals share", required=True, key="measure"
    )
field, number, even, meaning = MEASURES[measure]
st.write(meaning)

ranked = seasons.sort_values(field, ascending=False).reset_index(drop=True)
place = ranked.index[ranked["team"] == team][0] + 1
value = ranked.loc[place - 1, field]
st.html(team_heading(team))
st.metric(
    f"{measure}, whole season",
    format(value, number),
    f"{place} of {len(ranked)}",
    "off",
    delta_arrow="off",
)

c = colors()
base = alt.Chart(months).encode(
    x=alt.X(
        "yearmonth(month):O",
        title=None,
        axis=alt.Axis(format="%b", labelAngle=0, grid=False),
    ),
    y=alt.Y(
        f"{field}:Q",
        title=None,
        scale=alt.Scale(zero=False),
        axis=alt.Axis(format=number.replace(".1%", ".0%").replace(".3f", ".2f"), tickCount=6),
    ),
    detail="team:N",
    tooltip=[
        alt.Tooltip("team:N", title="Team"),
        alt.Tooltip("yearmonth(month):T", title="Month", format="%B %Y"),
        alt.Tooltip(f"{field}:Q", title=measure, format=number),
        alt.Tooltip("games:Q", title="Games"),
    ],
)
others = base.transform_filter(alt.datum.team != team).mark_line(
    color=c["context"], strokeWidth=1, opacity=0.6
)
mine = base.transform_filter(alt.datum.team == team)
line = mine.mark_line(color=c["series"], strokeWidth=2.5)
dots = mine.mark_point(color=c["series"], filled=True, size=70, opacity=1)
even_label = "Even, 50%" if even == 0.5 else "Average, 1.000"
show((others + reference_line(even, even_label) + line + dots).properties(height=420))
st.caption(
    f"{team} in blue, every other team in gray. "
    f"Months with fewer than {MIN_GAMES} games are left out."
)

with st.expander("Show every team as a table"):
    st.dataframe(
        ranked[["team", "team_expected_goals_for_pct", "team_corsi_for_pct", "team_pdo"]],
        hide_index=True,
        height=460,
        column_config={
            "team": "Team",
            "team_expected_goals_for_pct": st.column_config.NumberColumn("xGF%", format="percent"),
            "team_corsi_for_pct": st.column_config.NumberColumn("CF%", format="percent"),
            "team_pdo": st.column_config.NumberColumn("PDO", format="%.3f"),
        },
    )
