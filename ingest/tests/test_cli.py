import datetime as dt

import pytest

from rink.cli import build_parser, main


def parse(*argv: str):
    return build_parser().parse_args(list(argv))


def test_season_accepts_consecutive_years():
    assert parse("load", "--season", "20252026").season == "20252026"


@pytest.mark.parametrize("bad", ["2025", "20252027", "2025-2026", "abcdabcd"])
def test_season_rejects_bad_ids(bad):
    with pytest.raises(SystemExit):
        parse("load", "--season", bad)


def test_date_is_parsed():
    assert parse("load", "--date", "2026-12-11").date == dt.date(2026, 12, 11)


def test_season_and_date_are_mutually_exclusive():
    with pytest.raises(SystemExit):
        parse("load", "--season", "20252026", "--date", "2026-12-11")


def test_load_needs_a_target():
    with pytest.raises(SystemExit):
        parse("load")


def test_backfill_with_date_is_refused():
    with pytest.raises(SystemExit):
        main(["load", "--date", "2026-12-11", "--backfill"])
