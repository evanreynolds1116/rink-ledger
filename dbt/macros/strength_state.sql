{#
    Label a situation from one team's side, for example `5v4` or `6v5 empty net`.
    Rules: docs/adr/0003-strength-state.md
#}
{% macro strength_state(team_skaters, opponent_skaters, team_goalies, opponent_goalies) -%}
    case
        when {{ team_skaters }} + {{ opponent_skaters }} = 1 then 'penalty shot'
        when {{ team_goalies }} + {{ opponent_goalies }} < 2
            then {{ team_skaters }} || 'v' || {{ opponent_skaters }} || ' empty net'
        else {{ team_skaters }} || 'v' || {{ opponent_skaters }}
    end
{%- endmacro %}
