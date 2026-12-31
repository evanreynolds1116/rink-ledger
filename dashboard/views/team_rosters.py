"""Who is on each team now, with their season so far."""

import pandas as pd
import streamlit as st
from common import age, load, season_name
from teams import TEAMS, team_heading

GROUPS = {"Forwards": ["C", "L", "R"], "Defense": ["D"], "Goalies": ["G"]}


def height(inches: pd.Series) -> pd.Series:
    """73 becomes 6'01", so that sorting the column as text still works."""
    return inches.map(lambda i: "" if pd.isna(i) else f"{int(i) // 12}'{int(i) % 12:02d}\"")


def drafted(row: pd.Series) -> str:
    if pd.isna(row["draft_year"]):
        return "Undrafted"
    pick = row["draft_overall_pick"]
    return f"{row['draft_year']:.0f}" + ("" if pd.isna(pick) else f", no. {pick:.0f}")


st.title("Team rosters")

rosters = load("rosters")
through = pd.Timestamp(load("about")["games_through"].iloc[0])
# The last name listed is the team's current one.
names = {abbrev: TEAMS[abbrev][0][-1] for abbrev in rosters["team"].unique()}
team = st.selectbox("Team", sorted(names, key=names.get), format_func=names.get, key="roster_team")
players = rosters[rosters["team"] == team].sort_values(["sweater_number", "player"])
players = players.assign(
    age=age(pd.to_datetime(players["birth_date"]), through),
    height=height(players["height_inches"]),
    drafted=players.apply(drafted, axis=1),
)
season = season_name(players["season_id"].iloc[0])

st.html(team_heading(names[team]))
st.caption(
    f"The {len(players)} players on the NHL's roster when this site was last updated. Games, "
    f"goals and points are for the {season} regular season, with every team they played for."
)

column = st.column_config.NumberColumn
for group, positions in GROUPS.items():
    rows = players[players["position"].isin(positions)]
    is_goalies = group == "Goalies"
    shown = ["sweater_number", "player"]
    shown += ["position"] if group == "Forwards" else []
    shown += ["games_played"]
    shown += [] if is_goalies else ["goals", "points", "expected_goals_for_pct"]
    shown += ["age", "shoots_catches", "height", "weight_pounds", "birth_country", "drafted"]
    st.subheader(f"{group} ({len(rows)})")
    st.dataframe(
        rows[shown],
        hide_index=True,
        height="content",
        column_config={
            "sweater_number": column("No.", format="%.0f", width=45),
            "player": st.column_config.TextColumn("Player", width=165),
            "position": st.column_config.TextColumn(
                "Pos.", width=45, help="Center, left or right wing"
            ),
            "shoots_catches": "Catches" if is_goalies else "Shoots",
            "age": column("Age", format="%.0f"),
            "height": "Height",
            "weight_pounds": column("Weight", format="%.0f", help="Pounds"),
            "birth_country": st.column_config.TextColumn("Born", help="Country of birth"),
            "drafted": st.column_config.TextColumn("Drafted", help="Year and overall pick"),
            "games_played": column("Games", format="%.0f"),
            "goals": column("Goals", format="%.0f"),
            "points": column("Points", format="%.0f"),
            "expected_goals_for_pct": column(
                "5v5 xGF%",
                format="percent",
                help="Share of expected goals that were the team's with the player on the ice.",
            ),
        },
    )
