"""Turn dbt's run results into a short Markdown summary for a pull request.

python .github/scripts/dbt_summary.py dbt/target/run_results.json "changed models"
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PROBLEMS = ("error", "fail", "warn", "skipped")
MAX_LISTED = 20
LABELS = {"model": "Models", "seed": "Seeds", "snapshot": "Snapshots", "test": "Data tests"}
LABELS["unit_test"] = "Unit tests"


def name(unique_id: str) -> str:
    """Ids are `model.<project>.<name>`, `test.<project>.<name>.<hash>` or
    `unit_test.<project>.<model>.<name>`."""
    parts = unique_id.split(".")
    return parts[3] if parts[0] == "unit_test" else parts[2]


def summarize(run_results: dict | None, scope: str) -> str:
    """`run_results` is None if dbt never got as far as building."""
    if run_results is None:
        reason = "An earlier step failed, or dbt could not start. See the check's log."
        return f"### ❌ dbt did not run\n\n{reason}"
    results = run_results["results"]
    if not results:
        return f"### ✅ dbt build: nothing to build\n\nScope: {scope}."

    counts = Counter((r["unique_id"].split(".")[0], r["status"]) for r in results)
    statuses = Counter(r["status"] for r in results)
    failed = statuses["error"] + statuses["fail"]
    icon, verdict = ("❌", f"{failed} failed") if failed else ("✅", "passed")

    lines = [f"### {icon} dbt build {verdict}", "", f"Scope: {scope}.", ""]
    lines += ["| | Passed | Warned | Failed | Skipped |", "| --- | --- | --- | --- | --- |"]
    for kind, label in LABELS.items():
        row = {status: n for (k, status), n in counts.items() if k == kind}
        if row:
            passed = row.get("success", 0) + row.get("pass", 0)
            bad = row.get("error", 0) + row.get("fail", 0)
            lines.append(
                f"| {label} | {passed} | {row.get('warn', 0)} | {bad} | {row.get('skipped', 0)} |"
            )

    # Failures first, and skipped last: they are only a result of the failures.
    problems = sorted(
        (r for r in results if r["status"] in PROBLEMS),
        key=lambda r: PROBLEMS.index(r["status"]),
    )
    if problems:
        lines += ["", "**Needs attention**", ""]
        lines += [f"- `{name(r['unique_id'])}`: {r['status']}" for r in problems[:MAX_LISTED]]
        if len(problems) > MAX_LISTED:
            lines.append(f"- and {len(problems) - MAX_LISTED} more")

    models = [
        name(r["unique_id"])
        for r in results
        if r["unique_id"].startswith("model.") and r["status"] == "success"
    ]
    if models:
        listed = ", ".join(f"`{m}`" for m in models)
        lines += ["", f"<details><summary>Models built ({len(models)})</summary>", ""]
        lines += [listed, "", "</details>"]
    return "\n".join(lines)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    sys.stdout.reconfigure(encoding="utf-8")
    print(summarize(json.loads(path.read_text("utf-8")) if path.exists() else None, sys.argv[2]))
