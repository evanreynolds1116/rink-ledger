from dbt_summary import summarize


def results(*pairs: tuple[str, str]) -> dict:
    return {"results": [{"unique_id": i, "status": status} for i, status in pairs]}


def test_success_counts_each_kind():
    text = summarize(
        results(
            ("model.rink_ledger.dim_team", "success"),
            ("test.rink_ledger.unique_dim_team_team_id.abc123", "pass"),
            ("unit_test.rink_ledger.dim_team.franchise_name", "pass"),
        ),
        "changed models",
    )
    assert "✅ dbt build passed" in text
    assert "Scope: changed models." in text
    assert "| Models | 1 | 0 | 0 | 0 |" in text
    assert "| Unit tests | 1 | 0 | 0 | 0 |" in text
    assert "`dim_team`" in text
    assert "Needs attention" not in text


def test_failures_are_named_before_what_they_skipped():
    text = summarize(
        results(
            ("model.rink_ledger.fct_events", "skipped"),
            ("test.rink_ledger.not_null_x.abc", "fail"),
            ("model.rink_ledger.dim_game", "error"),
        ),
        "everything",
    )
    assert "❌ dbt build 2 failed" in text
    assert text.index("`dim_game`: error") < text.index("`not_null_x`: fail")
    assert text.index("`not_null_x`: fail") < text.index("`fct_events`: skipped")
    assert "Models built" not in text


def test_unit_tests_are_listed_by_their_own_name():
    text = summarize(results(("unit_test.rink_ledger.dim_team.franchise_name", "fail")), "x")
    assert "`franchise_name`: fail" in text


def test_warnings_are_listed_but_do_not_fail():
    text = summarize(results(("test.rink_ledger.accepted_values_y.abc", "warn")), "everything")
    assert "✅ dbt build passed" in text
    assert "`accepted_values_y`: warn" in text


def test_long_problem_lists_are_cut():
    text = summarize(
        results(*((f"test.rink_ledger.t{n}.x", "fail") for n in range(25))), "everything"
    )
    assert text.count(": fail") == 20
    assert "and 5 more" in text


def test_nothing_changed():
    assert "nothing to build" in summarize(results(), "changed models")


def test_dbt_never_ran():
    assert "dbt did not run" in summarize(None, "everything")
