{#
    Turn the rink so the event's team attacks toward positive x. Returns two
    columns, x_coord_attacking and y_coord_attacking.
    Rules: docs/adr/0004-event-coordinates-clock-and-score.md
#}
{% macro normalize_coords(x, y, is_home_event, home_team_defending_side) -%}
    {%- set direction -%}
        case
            when {{ is_home_event }} is null or {{ home_team_defending_side }} is null then null
            when {{ is_home_event }} = ({{ home_team_defending_side }} = 'left') then 1
            else -1
        end
    {%- endset -%}
    {{ x }} * {{ direction }} as x_coord_attacking,
    {{ y }} * {{ direction }} as y_coord_attacking
{%- endmacro %}
