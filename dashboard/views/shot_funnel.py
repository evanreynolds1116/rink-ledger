"""How far each team's shot attempts get."""

import altair as alt
import pandas as pd
import streamlit as st
from common import colors, load, pick_season, reference_line, show
from teams import team_heading

STAGES = {
    "Attempts": "shot_attempts",
    "Not blocked": "unblocked_attempts",
    "On goal": "shots_on_goal",
    "Goals": "goals",
}
STEPS = {
    "Gets past blockers": ("unblocked_rate", "Share of attempts that were not blocked"),
    "Hits the net": ("on_goal_rate", "Share of unblocked attempts that were on goal"),
    "Scores": ("shooting_pct", "Share of shots on goal that scored"),
}

st.title("Shot funnel")
st.write(
    "Every shot attempt has to get past the blockers, hit the net and beat the goalie. "
    "Where does each team lose the most?"
)

data = load("funnel")
one, two = st.columns([1, 3])
with one:
    season = pick_season(data)
data = data[data["season_id"] == season]
league, teams = data[data["team"] == "League"].iloc[0], data[data["team"] != "League"]
with two:
    team = st.selectbox("Team", sorted(teams["team"]), key="team")
row = teams[teams["team"] == team].iloc[0]

st.html(team_heading(team))
tiles = st.columns(3)
for tile, (step, (field, meaning)) in zip(tiles, STEPS.items(), strict=True):
    gap = (row[field] - league[field]) * 100
    tile.metric(step, f"{row[field]:.1%}", f"{gap:+.1f} points vs. league")
    tile.caption(f"{meaning}. League: {league[field]:.1%}.")

c = colors()
funnel = pd.DataFrame({"stage": list(STAGES), "count": [row[f] for f in STAGES.values()]})
bars = alt.Chart(funnel).encode(
    x=alt.X("count:Q", axis=None, scale=alt.Scale(domain=[0, row["shot_attempts"] * 1.1])),
    y=alt.Y("stage:N", sort=list(STAGES), title=None, axis=alt.Axis(ticks=False, domain=False)),
    tooltip=[
        alt.Tooltip("stage:N", title="Stage"),
        alt.Tooltip("count:Q", title="Count", format=",.0f"),
    ],
)
st.subheader("From attempt to goal")
show(
    (
        bars.mark_bar(color=c["series"], size=24, cornerRadiusEnd=4)
        + bars.mark_text(align="left", dx=6, color=c["ink"], fontSize=13).encode(
            text=alt.Text("count:Q", format=",.0f")
        )
    ).properties(height=180)
)

st.subheader("Compare every team")
step = st.segmented_control("Step", list(STEPS), default="Hits the net", required=True, key="step")
field, meaning = STEPS[step]
st.write(f"{meaning}.")
dots = alt.Chart(teams).encode(
    x=alt.X(
        f"{field}:Q",
        title=None,
        scale=alt.Scale(zero=False),
        axis=alt.Axis(format=".0%", tickMinStep=0.01),
    ),
    y=alt.Y(
        "team:N",
        sort="-x",
        title=None,
        axis=alt.Axis(ticks=False, domain=False, grid=True, labelLimit=200),
    ),
    color=alt.condition(alt.datum.team == team, alt.value(c["series"]), alt.value(c["muted"])),
    tooltip=[
        alt.Tooltip("team:N", title="Team"),
        alt.Tooltip(f"{field}:Q", title=step, format=".1%"),
    ],
)
average = reference_line(league[field], f"League, {league[field]:.1%}", vertical=True)
show((average + dots.mark_point(filled=True, size=90, opacity=1)).properties(height=680))
st.caption(
    f"{team} in blue. Each arena's own scorers record blocks and misses, so small gaps between "
    "teams may be down to the scorer. As in the boxscore, penalty shots count as goals and "
    "shots on goal, but not as attempts."
)

with st.expander("Show as a table"):
    st.dataframe(
        data[["team", *STAGES.values(), *(field for field, _ in STEPS.values())]],
        hide_index=True,
        height=460,
        column_config={
            "team": "Team",
            **{f: st.column_config.NumberColumn(n, format="localized") for n, f in STAGES.items()},
            **{
                f: st.column_config.NumberColumn(n, format="percent") for n, (f, _) in STEPS.items()
            },
        },
    )
