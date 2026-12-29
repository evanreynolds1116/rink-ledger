{#
    Whether a shift covers an event. When both fall on the same second, a faceoff
    counts the players coming on, and anything else the players going off.
    Rules: docs/adr/0009-shift-boundaries.md
#}
{% macro is_on_ice(event_type, event_seconds, shift_start, shift_end) -%}
    case
        when {{ event_type }} = 'faceoff'
            then {{ shift_start }} <= {{ event_seconds }} and {{ event_seconds }} < {{ shift_end }}
        else {{ shift_start }} < {{ event_seconds }} and {{ event_seconds }} <= {{ shift_end }}
    end
{%- endmacro %}
