{# The DATE `n` days before a DATE expression, in both engines. #}
{% macro days_before(date_expr, n) -%}
  {%- if target.type == 'bigquery' -%} date_sub({{ date_expr }}, interval {{ n }} day)
  {%- else -%} cast({{ date_expr }} as date) - {{ n }}
  {%- endif -%}
{%- endmacro %}
