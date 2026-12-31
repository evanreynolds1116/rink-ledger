# ADR 0019: How the AI demo gets its numbers

- **Date:** 2026-12-30
- **Status:** Accepted. The plan left the choice between an MCP server and a CLI open.

## Context

The plan wants plain-English hockey questions answered by an LLM that can only call
MetricFlow. A model that writes its own SQL can pick the wrong table, count shootouts or
add up percentages, and the answer still looks right.

## Options

| Option | For | Against |
| --- | --- | --- |
| Give the model the database | Answers anything | Skips the metric definitions |
| CLI that calls an LLM API | One command | Needs an API key and a loop of our own |
| Let the model write `mf query` commands | Little code | Filter text goes straight into the SQL, so `= 'x' or 1=1` works |
| **MCP server with structured requests** | Works with any MCP assistant, needs no key here | The assistant is set up separately |

## Decisions

1. **An MCP server with three read-only tools:** `list_metrics`, `find_values` and
   `query_metrics`. The assistant brings the model, so this project holds no API key.
2. **The model fills in fields and never writes SQL.** Metric and field names must be ones
   dbt defines. Filter values are quoted, and refused if they could start a template.
3. **MetricFlow writes the SQL, on an empty database.** The real file is opened read-only
   while each query runs, so the server cannot change data or block `dbt build` in between.
4. **Minimums are a second metric query over the same games.** MetricFlow's own metric
   filter ignores the query's other filters (ADR 0017), so playoff minutes would count
   towards a regular season minimum.
5. **Each result says what it covers:** season, game type, strength, last game date, rows
   before the limit, definitions, and the MetricFlow query behind it.

## Consequences

- Every number the server returns traces to a defined metric. The model still words the
  answer, so it can misread a result. In trial runs on 2026-12-30 every number in its tables
  was right, but one answer added a wrong claim about what is normal for defensemen. The
  server's instructions now tell it to report the result without explaining it.
- A question with no matching metric gets an error that says so. Adding a metric in dbt
  makes it available here with no change to the server.
- CI compares the README's three questions with plain SQL. It does not call a model.
- A minimum on `ice_time_minutes` counts all strengths. One on `skater_minutes` follows the
  question's 5v5 filter (ADR 0021).
