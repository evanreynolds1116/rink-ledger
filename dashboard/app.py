"""The Rink Ledger dashboard. Run it with `uv run streamlit run dashboard/app.py`."""

import streamlit as st
from common import REPO, load

st.set_page_config(page_title="Rink Ledger", page_icon=":material/sports_hockey:", layout="wide")

page = st.navigation(
    [
        st.Page("views/shot_map.py", title="Shot map", icon=":material/target:", default=True),
        st.Page("views/team_trends.py", title="Team trends", icon=":material/show_chart:"),
        st.Page("views/team_rosters.py", title="Team rosters", icon=":material/groups:"),
        st.Page("views/player_cards.py", title="Player cards", icon=":material/person:"),
        st.Page("views/shot_funnel.py", title="Shot funnel", icon=":material/filter_alt:"),
    ]
)

with st.sidebar:
    through = load("about")["games_through"].iloc[0]
    st.caption(
        f"Regular-season games through {through:%B} {through.day}, {through.year}, from the NHL's "
        "public data. Not affiliated with the NHL."
    )
    st.caption(f"[What each metric means]({REPO}/blob/main/docs/metrics.md) · [Code]({REPO})")

page.run()
