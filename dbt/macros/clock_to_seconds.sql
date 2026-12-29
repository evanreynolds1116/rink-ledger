{# Convert the API's `MM:SS` clock strings to seconds. #}
{% macro clock_to_seconds(clock) -%}
    cast(split_part({{ clock }}, ':', 1) as integer) * 60
    + cast(split_part({{ clock }}, ':', 2) as integer)
{%- endmacro %}
