"""Team badges and player nameplates, drawn from team colors.

They use no NHL images: the league's logos and photos need its permission.
"""

from html import escape

# Abbreviation: (names in the data, main color, second color).
TEAMS = {
    "ANA": (["Anaheim Ducks"], "#cf4520", "#89734c"),
    "ARI": (["Arizona Coyotes"], "#a9431e", "#ddcba4"),
    "BOS": (["Boston Bruins"], "#010101", "#ffb81c"),
    "BUF": (["Buffalo Sabres"], "#003087", "#ffb81c"),
    "CAR": (["Carolina Hurricanes"], "#cd001a", "#a2aaad"),
    "CBJ": (["Columbus Blue Jackets"], "#041e42", "#c8102e"),
    "CGY": (["Calgary Flames"], "#c8102e", "#f1be48"),
    "CHI": (["Chicago Blackhawks"], "#c8102e", "#010101"),
    "COL": (["Colorado Avalanche"], "#862633", "#236192"),
    "DAL": (["Dallas Stars"], "#00843d", "#a2aaad"),
    "DET": (["Detroit Red Wings"], "#c8102e", "#ffffff"),
    "EDM": (["Edmonton Oilers"], "#00205b", "#cf4520"),
    "FLA": (["Florida Panthers"], "#c8102e", "#b9975b"),
    "LAK": (["Los Angeles Kings"], "#010101", "#a2aaad"),
    "MIN": (["Minnesota Wild"], "#154734", "#a6192e"),
    "MTL": (["Montréal Canadiens"], "#a6192e", "#001e62"),
    "NJD": (["New Jersey Devils"], "#cd001a", "#010101"),
    "NSH": (["Nashville Predators"], "#ffb81c", "#041e42"),
    "NYI": (["New York Islanders"], "#003087", "#fc4c02"),
    "NYR": (["New York Rangers"], "#0033a0", "#c8102e"),
    "OTT": (["Ottawa Senators"], "#c8102e", "#010101"),
    "PHI": (["Philadelphia Flyers"], "#dc4405", "#010101"),
    "PIT": (["Pittsburgh Penguins"], "#ffb81c", "#010101"),
    "SEA": (["Seattle Kraken"], "#041c2c", "#9cdbd9"),
    "SJS": (["San Jose Sharks"], "#00778b", "#e57200"),
    "STL": (["St. Louis Blues"], "#006ac6", "#ffb81c"),
    "TBL": (["Tampa Bay Lightning"], "#00205b", "#ffffff"),
    "TOR": (["Toronto Maple Leafs"], "#00205b", "#ffffff"),
    "UTA": (["Utah Hockey Club", "Utah Mammoth"], "#6cace4", "#010101"),
    "VAN": (["Vancouver Canucks"], "#00205b", "#97999b"),
    "VGK": (["Vegas Golden Knights"], "#333f48", "#b9975b"),
    "WPG": (["Winnipeg Jets"], "#041e42", "#a6192e"),
    "WSH": (["Washington Capitals"], "#c8102e", "#041e42"),
}
ABBREVIATIONS = {name: abbrev for abbrev, (names, _, _) in TEAMS.items() for name in names}
POSITIONS = {"C": "Center", "L": "Left wing", "R": "Right wing", "D": "Defense"}
# A thin gray edge keeps dark badges visible on the dark page. Without the second part, the
# stripe shows again under the top edge.
EDGE = "border:1px solid rgba(128,128,128,.55);background-origin:border-box"


def contrast(one: str, two: str) -> float:
    """The WCAG contrast ratio of two #rrggbb colors, from 1 to 21."""

    def brightness(color: str) -> float:
        parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        red, green, blue = (
            p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts
        )
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    low, high = sorted((brightness(one), brightness(two)))
    return (high + 0.05) / (low + 0.05)


def text_on(color: str) -> str:
    """Black or white, whichever is easier to read on a color."""
    return max("#ffffff", "#000000", key=lambda text: contrast(text, color))


def badge(abbrev: str) -> str:
    """A team's abbreviation on its main color, underlined in its second."""
    _, main, second = TEAMS[abbrev]
    return (
        f'<span style="display:inline-block;padding:.2rem .55rem .12rem;border-radius:.35rem;'
        f"background:linear-gradient({main} 0 calc(100% - 4px),{second} calc(100% - 4px));{EDGE};"
        f'color:{text_on(main)};font-weight:700;font-size:.95rem;letter-spacing:.04em">'
        f"{abbrev}</span>"
    )


def team_heading(name: str) -> str:
    """A badge beside the team's name."""
    return (
        '<div style="display:flex;align-items:center;gap:.6rem;font-size:1.35rem;font-weight:600">'
        f"{badge(ABBREVIATIONS[name])}<span>{escape(name)}</span></div>"
    )


def nameplate(player: str, position: str, number: int, teams: list[str], season: str) -> str:
    """A card like the back of a jersey, in the colors of the first team listed."""
    _, main, second = TEAMS[teams[0]]
    return (
        f'<div style="display:flex;align-items:center;gap:1.4rem;flex-wrap:wrap;'
        f"padding:.9rem 1.4rem 1.2rem;border-radius:.6rem;color:{text_on(main)};"
        f'background:linear-gradient({main} 0 calc(100% - 7px),{second} calc(100% - 7px));{EDGE}">'
        f'<div style="font-size:3.6rem;font-weight:800;line-height:1">{number:.0f}</div>'
        '<div style="flex:1;min-width:12rem">'
        '<div style="font-size:1.6rem;font-weight:700;letter-spacing:.05em;'
        f'text-transform:uppercase;line-height:1.2">{escape(player)}</div>'
        f"<div>{POSITIONS[position]} · {escape(season)}</div></div>"
        f'<div style="display:flex;gap:.4rem">{"".join(badge(team) for team in teams)}</div></div>'
    )
