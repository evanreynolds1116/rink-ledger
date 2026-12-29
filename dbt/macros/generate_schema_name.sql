{#
    Use the configured schema as is (`staging`, `core`), not dbt's default of
    prefixing it with the target schema (`main_staging`). Each target is its own
    database, so the names cannot collide.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
