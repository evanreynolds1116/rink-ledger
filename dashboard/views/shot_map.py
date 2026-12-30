"""Where shots come from, and where they go in."""

import math

import altair as alt
import pandas as pd
import streamlit as st
from common import colors, load, season_name

SQUARE = 3  # feet, as in the rink_x and rink_y dimensions
BLUE_LINE, GOAL_LINE, END_BOARDS = 25, 89, 100
MEASURES = {
    "Shots": ("unblocked_attempts", ",.0f"),
    "Goals": ("goals", ",.0f"),
    "Goal rate": ("goal_rate", ".0%"),
}


def arc(x: float, y: float, radius: float, start: int, stop: int) -> list[tuple[float, float]]:
    angles = [math.radians(a) for a in range(start, stop + 1, 5)]
    return [(x + radius * math.cos(a), y + radius * math.sin(a)) for a in angles]


def rink() -> alt.Chart:
    """The attacking zone, seen from center ice with the net at the top."""
    corner = 28
    boards = [
        (BLUE_LINE, -42.5),
        *arc(END_BOARDS - corner, -42.5 + corner, corner, 270, 360),
        *arc(END_BOARDS - corner, 42.5 - corner, corner, 0, 90),
        (BLUE_LINE, 42.5),
        (BLUE_LINE, -42.5),
    ]
    # Where the goal line meets the curved boards.
    edge = 42.5 - corner + math.sqrt(corner**2 - (GOAL_LINE - END_BOARDS + corner) ** 2)
    shapes = {
        "boards": boards,
        "goal line": [(GOAL_LINE, -edge), (GOAL_LINE, edge)],
        "net": [(GOAL_LINE, -3), (GOAL_LINE + 3.3, -3), (GOAL_LINE + 3.3, 3), (GOAL_LINE, 3)],
        "crease": arc(GOAL_LINE, 0, 6, 90, 270),
        "left circle": arc(69, 22, 15, 0, 360),
        "right circle": arc(69, -22, 15, 0, 360),
    }
    points = pd.DataFrame(
        [(name, i, x, y) for name, path in shapes.items() for i, (x, y) in enumerate(path)],
        columns=["shape", "step", "x", "y"],
    )
    return (
        alt.Chart(points)
        .mark_line(color=colors()["muted"], strokeWidth=1.2, opacity=0.8)
        .encode(x="y:Q", y="x:Q", order="step:Q", detail="shape:N")
    )


st.title("Where goals come from")
st.write(
    "Every unblocked 5v5 shot in the attacking zone, in 3-foot squares. Shots come from all over "
    "the zone, but most goals are scored from close in front of the net."
)

data = load("shot_map")
left, right = st.columns(2)
with left:
    seasons = [None, *sorted(data["season_id"].dropna().unique(), reverse=True)]
    season = st.selectbox(
        "Season", seasons, format_func=lambda s: "All seasons" if s is None else season_name(s)
    )
with right:
    measure = st.segmented_control(
        "Color by", list(MEASURES), default="Goal rate", required=True, key="measure"
    )
field, number = MEASURES[measure]

in_season = data["season_id"].isna() if season is None else data["season_id"] == season
squares = data[in_season & (data["x"] >= BLUE_LINE)]
enough = 100 if season is None else 30
if measure == "Goal rate":
    squares = squares[squares["unblocked_attempts"] >= enough]
squares = squares.assign(x2=squares["x"] + SQUARE, y2=squares["y"] + SQUARE)

# The busiest squares in front of the net would wash out the rest, so cap the scale there.
top = 0.2 if measure == "Goal rate" else float(squares[field].quantile(0.99))
heat = (
    alt.Chart(squares)
    .mark_rect()
    .encode(
        # Facing the net, the positive side of the rink is on the left.
        x=alt.X("y:Q", scale=alt.Scale(domain=[43, -43]), axis=None),
        x2="y2:Q",
        y=alt.Y("x:Q", scale=alt.Scale(domain=[24, 101]), axis=None),
        y2="x2:Q",
        color=alt.Color(
            f"{field}:Q",
            title=measure,
            scale=alt.Scale(domain=[0, top], range=colors()["ramp"], clamp=True),
            legend=alt.Legend(format=number, orient="bottom", gradientLength=220),
        ),
        tooltip=[
            alt.Tooltip("unblocked_attempts:Q", title="Shots", format=",.0f"),
            alt.Tooltip("goals:Q", title="Goals", format=",.0f"),
            alt.Tooltip("goal_rate:Q", title="Goal rate", format=".1%"),
        ],
    )
)
# The same scale both ways, so the circles are round. Phones get a smaller rink.
width = 300 if "Mobile" in st.context.headers.get("User-Agent", "") else 560
height = round(width * 77 / 86)
st.altair_chart(
    (heat + rink())
    .properties(width=width, height=height, autosize="pad")
    .configure_view(strokeWidth=0),
    width="content",
)

cap = f"{top:.0%}" if measure == "Goal rate" else f"{top:,.0f}"
notes = [f"The color scale stops at {cap}, so squares in the last color may be higher."]
if measure == "Goal rate":
    notes.append(f"Squares with fewer than {enough} shots are left blank.")
notes.append(
    "Blocked shots are left out, because they are recorded where they were blocked. "
    "Shots from outside the zone are not shown."
)
st.caption(" ".join(notes))

with st.expander("Show as a table"):
    st.dataframe(
        squares.sort_values(field, ascending=False)[
            ["x", "y", "unblocked_attempts", "goals", "goal_rate"]
        ],
        hide_index=True,
        column_config={
            "x": st.column_config.NumberColumn("Feet from center ice"),
            "y": st.column_config.NumberColumn("Feet from the middle"),
            "unblocked_attempts": st.column_config.NumberColumn("Shots", format="localized"),
            "goals": st.column_config.NumberColumn("Goals", format="localized"),
            "goal_rate": st.column_config.NumberColumn("Goal rate", format="percent"),
        },
    )
