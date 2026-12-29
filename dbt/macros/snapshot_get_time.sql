{#
    dbt-duckdb stamps snapshots in the computer's local time. Every other timestamp in
    this project is UTC, so use UTC here too.
#}
{% macro duckdb__snapshot_get_time() -%}
    cast(current_timestamp at time zone 'UTC' as timestamp)
{%- endmacro %}
