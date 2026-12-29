"""Capture one sample response per NHL API endpoint as a test fixture.

Run by hand, never in tests:

    uv run python ingest/scripts/capture_fixtures.py \
        --game-id 2026020510 --date 2026-12-11 --team DET --season 20262027

Each response body is saved byte-for-byte (no reformatting) so tests can
check payload hashing against what the API really sent. manifest.json records
where each fixture came from.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import httpx

from rink.endpoints import shift_reports

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
SECONDS_BETWEEN_REQUESTS = 1.0
WEB = "https://api-web.nhle.com/v1"
STATS = "https://api.nhle.com/stats/rest/en"


def first_roster_player(roster_path: Path) -> str:
    """Pick a player id from the saved roster, failing loudly if the shape changed."""
    roster = json.loads(roster_path.read_bytes())
    for group in ("forwards", "defensemen", "goalies"):
        if roster.get(group):
            return str(roster[group][0]["id"])
    raise SystemExit(f"Roster keys were {sorted(roster)}; pass --player-id explicitly.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game-id", required=True)
    parser.add_argument("--date", required=True, help="YYYY-MM-DD the game was played")
    parser.add_argument("--team", required=True, help="Three-letter abbrev, e.g. DET")
    parser.add_argument("--season", required=True, help="e.g. 20262027")
    parser.add_argument("--player-id", help="Defaults to the first player on the roster")
    args = parser.parse_args()

    g = args.game_id
    requests = [
        ("schedule", f"schedule_{args.date}.json", f"{WEB}/schedule/{args.date}"),
        ("play_by_play", f"play_by_play_{g}.json", f"{WEB}/gamecenter/{g}/play-by-play"),
        ("boxscore", f"boxscore_{g}.json", f"{WEB}/gamecenter/{g}/boxscore"),
        # Not in the original plan: holds the scoring summary. See ADR 0001.
        ("landing", f"landing_{g}.json", f"{WEB}/gamecenter/{g}/landing"),
        ("shifts", f"shifts_{g}.json", f"{STATS}/shiftcharts?cayenneExp=gameId={g}"),
        *(
            (
                "shift_reports",
                f"shift_report_{g}_{side}.html",
                shift_reports.url(shift_reports.key(int(g), side)),
            )
            for side in shift_reports.SIDES
        ),
        (
            "roster",
            f"roster_{args.team}_{args.season}.json",
            f"{WEB}/roster/{args.team}/{args.season}",
        ),
        ("standings", f"standings_{args.date}.json", f"{WEB}/standings/{args.date}"),
    ]

    FIXTURES.mkdir(parents=True, exist_ok=True)
    manifest = {
        "captured_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "files": {},
    }

    with httpx.Client(follow_redirects=True, timeout=30) as client:

        def capture(endpoint: str, filename: str, url: str) -> None:
            response = client.get(url)
            body = response.content
            (FIXTURES / filename).write_bytes(body)
            manifest["files"][filename] = {
                "endpoint": endpoint,
                "requested_url": url,
                "final_url": str(response.url),
                "status": response.status_code,
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
            }
            print(f"{response.status_code} {len(body):>10,} B  {filename}")
            time.sleep(SECONDS_BETWEEN_REQUESTS)

        for request in requests:
            capture(*request)

        roster_file = next(f for endpoint, f, _ in requests if endpoint == "roster")
        player_id = args.player_id or first_roster_player(FIXTURES / roster_file)
        capture("player", f"player_{player_id}.json", f"{WEB}/player/{player_id}/landing")

    (FIXTURES / "manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
